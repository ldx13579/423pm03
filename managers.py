from typing import Dict, List, Optional
from datetime import datetime
from models import (
    Driver, Passenger, Order, Location, DriverStatus, OrderStatus, GPSPoint, Surcharge
)


class DriverManager:
    def __init__(self):
        self.drivers: Dict[str, Driver] = {}

    def register_driver(self, name: str, phone: str, license_plate: str, vehicle_model: str) -> Driver:
        driver = Driver(
            name=name,
            phone=phone,
            license_plate=license_plate,
            vehicle_model=vehicle_model
        )
        self.drivers[driver.driver_id] = driver
        return driver

    def get_driver(self, driver_id: str) -> Optional[Driver]:
        return self.drivers.get(driver_id)

    def get_available_drivers(self) -> List[Driver]:
        return [d for d in self.drivers.values() if d.status == DriverStatus.AVAILABLE]

    def update_driver_location(self, driver_id: str, location: Location) -> bool:
        driver = self.get_driver(driver_id)
        if driver:
            driver.current_location = location
            return True
        return False

    def driver_go_online(self, driver_id: str, location: Location) -> bool:
        driver = self.get_driver(driver_id)
        if driver:
            driver.go_online(location)
            return True
        return False

    def driver_go_offline(self, driver_id: str) -> bool:
        driver = self.get_driver(driver_id)
        if driver:
            driver.go_offline()
            return True
        return False


class PassengerManager:
    def __init__(self):
        self.passengers: Dict[str, Passenger] = {}

    def register_passenger(self, name: str, phone: str) -> Passenger:
        passenger = Passenger(name=name, phone=phone)
        self.passengers[passenger.passenger_id] = passenger
        return passenger

    def get_passenger(self, passenger_id: str) -> Optional[Passenger]:
        return self.passengers.get(passenger_id)


class OrderManager:
    def __init__(self, driver_manager: DriverManager, passenger_manager: PassengerManager):
        self.orders: Dict[str, Order] = {}
        self.driver_manager = driver_manager
        self.passenger_manager = passenger_manager

    def create_order(self, passenger_id: str, pickup_location: Location, dropoff_location: Location) -> Order:
        order = Order(
            passenger_id=passenger_id,
            pickup_location=pickup_location,
            dropoff_location=dropoff_location,
            status=OrderStatus.PENDING,
            create_time=datetime.now()
        )
        self.orders[order.order_id] = order
        return order

    def get_order(self, order_id: str) -> Optional[Order]:
        return self.orders.get(order_id)

    def get_pending_orders(self) -> List[Order]:
        return [o for o in self.orders.values() if o.status == OrderStatus.PENDING]

    def get_driver_orders(self, driver_id: str) -> List[Order]:
        return [o for o in self.orders.values() if o.driver_id == driver_id]

    def get_passenger_orders(self, passenger_id: str) -> List[Order]:
        return [o for o in self.orders.values() if o.passenger_id == passenger_id]

    def accept_order(self, order_id: str, driver_id: str) -> bool:
        order = self.get_order(order_id)
        driver = self.driver_manager.get_driver(driver_id)
        if order and driver and order.status == OrderStatus.PENDING:
            order.driver_id = driver_id
            order.status = OrderStatus.ACCEPTED
            order.accept_time = datetime.now()
            return True
        return False

    def start_ride(self, order_id: str) -> bool:
        order = self.get_order(order_id)
        if order and order.status == OrderStatus.ACCEPTED and order.driver_id:
            order.status = OrderStatus.IN_PROGRESS
            order.start_time = datetime.now()
            driver = self.driver_manager.get_driver(order.driver_id)
            if driver:
                driver.start_ride()
            if order.pickup_location:
                gps_point = GPSPoint(
                    location=order.pickup_location,
                    order_id=order_id,
                    sequence=0
                )
                order.gps_trajectory.append(gps_point)
            return True
        return False

    def add_gps_point(self, order_id: str, location: Location) -> bool:
        order = self.get_order(order_id)
        if order and order.status == OrderStatus.IN_PROGRESS:
            sequence = len(order.gps_trajectory)
            gps_point = GPSPoint(
                location=location,
                order_id=order_id,
                sequence=sequence
            )
            order.gps_trajectory.append(gps_point)
            return True
        return False

    def complete_ride(self, order_id: str, base_fare: float, distance_fare: float, 
                      time_fare: float, surcharges: List[Surcharge], 
                      platform_fee_rate: float = 0.2) -> bool:
        order = self.get_order(order_id)
        if order and order.status == OrderStatus.IN_PROGRESS and order.driver_id:
            order.status = OrderStatus.COMPLETED
            order.end_time = datetime.now()
            
            if order.start_time:
                order.duration = (order.end_time - order.start_time).total_seconds() / 60
            
            if len(order.gps_trajectory) >= 2:
                total_distance = 0.0
                for i in range(1, len(order.gps_trajectory)):
                    prev = order.gps_trajectory[i - 1].location
                    curr = order.gps_trajectory[i].location
                    total_distance += prev.distance_to(curr)
                order.distance = total_distance
            elif order.pickup_location and order.dropoff_location:
                order.distance = order.pickup_location.distance_to(order.dropoff_location)
            
            if order.dropoff_location:
                sequence = len(order.gps_trajectory)
                gps_point = GPSPoint(
                    location=order.dropoff_location,
                    order_id=order_id,
                    sequence=sequence
                )
                order.gps_trajectory.append(gps_point)
            
            order.base_fare = base_fare
            order.distance_fare = distance_fare
            order.time_fare = time_fare
            order.surcharges = surcharges
            
            surcharge_total = sum(s.amount for s in surcharges)
            order.total_fare = base_fare + distance_fare + time_fare + surcharge_total
            order.platform_fee = order.total_fare * platform_fee_rate
            
            return True
        return False

    def cancel_order(self, order_id: str) -> bool:
        order = self.get_order(order_id)
        if order and order.status in [OrderStatus.PENDING, OrderStatus.ACCEPTED]:
            order.status = OrderStatus.CANCELLED
            return True
        return False
