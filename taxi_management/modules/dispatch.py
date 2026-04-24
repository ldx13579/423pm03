from enum import Enum
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import math
import threading
import time

from ..models import Driver, DriverStatus, Order, OrderStatus


class DispatchMode(Enum):
    NEAREST = "nearest"
    QUEUE = "queue"
    GRAB = "grab"


class DispatchSystem:
    def __init__(self, mode: DispatchMode = DispatchMode.NEAREST):
        self.mode = mode
        self.drivers: Dict[str, Driver] = {}
        self.orders: Dict[str, Order] = {}
        self.pending_orders: List[str] = []
        self.order_queue: List[Tuple[str, datetime]] = []
        self.driver_queue: List[Tuple[str, datetime]] = []
        self.order_expiry_seconds: int = 30
        self.grab_timeout_seconds: int = 10
    
    def register_driver(self, driver: Driver) -> None:
        self.drivers[driver.driver_id] = driver
    
    def unregister_driver(self, driver_id: str) -> None:
        if driver_id in self.drivers:
            del self.drivers[driver_id]
    
    def add_order(self, order: Order) -> Optional[str]:
        self.orders[order.order_id] = order
        self.pending_orders.append(order.order_id)
        
        if self.mode == DispatchMode.QUEUE:
            self.order_queue.append((order.order_id, datetime.now()))
            return self._dispatch_queue_mode(order)
        elif self.mode == DispatchMode.NEAREST:
            return self._dispatch_nearest_mode(order)
        elif self.mode == DispatchMode.GRAB:
            return self._dispatch_grab_mode(order)
        
        return None
    
    def _dispatch_nearest_mode(self, order: Order) -> Optional[str]:
        idle_drivers = self._get_idle_drivers()
        if not idle_drivers:
            return None
        
        nearest_driver = None
        min_distance = float('inf')
        
        for driver in idle_drivers:
            distance = self._calculate_distance(
                order.pickup_latitude, order.pickup_longitude,
                driver.latitude, driver.longitude
            )
            
            if distance < min_distance:
                min_distance = distance
                nearest_driver = driver
        
        if nearest_driver:
            self._assign_order_to_driver(order, nearest_driver)
            return nearest_driver.driver_id
        
        return None
    
    def _dispatch_queue_mode(self, order: Order) -> Optional[str]:
        idle_drivers = self._get_idle_drivers_in_queue()
        
        if not idle_drivers:
            return None
        
        driver = idle_drivers[0]
        self._assign_order_to_driver(order, driver)
        
        for i, (driver_id, _) in enumerate(self.driver_queue):
            if driver_id == driver.driver_id:
                self.driver_queue.pop(i)
                self.driver_queue.append((driver.driver_id, datetime.now()))
                break
        
        return driver.driver_id
    
    def _dispatch_grab_mode(self, order: Order) -> None:
        idle_drivers = self._get_idle_drivers()
        
        for driver in idle_drivers:
            driver.add_pending_order(order.order_id)
    
    def driver_grab_order(self, driver_id: str, order_id: str) -> bool:
        if driver_id not in self.drivers:
            return False
        
        driver = self.drivers[driver_id]
        
        if order_id not in driver.pending_orders:
            return False
        
        if order_id not in self.orders:
            return False
        
        order = self.orders[order_id]
        
        if order.status != OrderStatus.PENDING:
            return False
        
        if driver.status != DriverStatus.IDLE:
            return False
        
        for d in self.drivers.values():
            if order_id in d.pending_orders:
                d.remove_pending_order(order_id)
        
        self._assign_order_to_driver(order, driver)
        
        if order_id in self.pending_orders:
            self.pending_orders.remove(order_id)
        
        return True
    
    def _assign_order_to_driver(self, order: Order, driver: Driver) -> None:
        order.driver_id = driver.driver_id
        order.status = OrderStatus.ASSIGNED
        driver.add_pending_order(order.order_id)
    
    def driver_accept_order(self, driver_id: str, order_id: str) -> bool:
        if driver_id not in self.drivers or order_id not in self.orders:
            return False
        
        driver = self.drivers[driver_id]
        order = self.orders[order_id]
        
        if not driver.accept_order(order_id):
            return False
        
        order.accept(driver_id)
        
        if order_id in self.pending_orders:
            self.pending_orders.remove(order_id)
        
        for d in self.drivers.values():
            if d.driver_id != driver_id and order_id in d.pending_orders:
                d.remove_pending_order(order_id)
        
        return True
    
    def driver_reject_order(self, driver_id: str, order_id: str) -> None:
        if driver_id in self.drivers and order_id in self.orders:
            driver = self.drivers[driver_id]
            driver.remove_pending_order(order_id)
            
            if self.mode == DispatchMode.NEAREST:
                order = self.orders[order_id]
                self._try_next_nearest_driver(order, driver_id)
    
    def _try_next_nearest_driver(self, order: Order, exclude_driver_id: str) -> Optional[str]:
        idle_drivers = self._get_idle_drivers()
        candidates = [d for d in idle_drivers if d.driver_id != exclude_driver_id]
        
        if not candidates:
            return None
        
        nearest_driver = None
        min_distance = float('inf')
        
        for driver in candidates:
            distance = self._calculate_distance(
                order.pickup_latitude, order.pickup_longitude,
                driver.latitude, driver.longitude
            )
            
            if distance < min_distance:
                min_distance = distance
                nearest_driver = driver
        
        if nearest_driver:
            self._assign_order_to_driver(order, nearest_driver)
            return nearest_driver.driver_id
        
        return None
    
    def _get_idle_drivers(self) -> List[Driver]:
        return [
            d for d in self.drivers.values()
            if d.status == DriverStatus.IDLE and not d.under_review
        ]
    
    def _get_idle_drivers_in_queue(self) -> List[Driver]:
        queue_drivers = []
        for driver_id, _ in self.driver_queue:
            if driver_id in self.drivers:
                driver = self.drivers[driver_id]
                if driver.status == DriverStatus.IDLE and not driver.under_review:
                    queue_drivers.append(driver)
        
        idle_drivers = self._get_idle_drivers()
        for driver in idle_drivers:
            if driver not in queue_drivers:
                queue_drivers.append(driver)
                self.driver_queue.append((driver.driver_id, datetime.now()))
        
        return queue_drivers
    
    def _calculate_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        R = 6371.0
        
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        lon1_rad = math.radians(lon1)
        lon2_rad = math.radians(lon2)
        
        dlon = lon2_rad - lon1_rad
        dlat = lat2_rad - lat1_rad
        
        a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        distance = R * c
        return distance
    
    def update_driver_location(self, driver_id: str, lat: float, lon: float) -> bool:
        if driver_id in self.drivers:
            self.drivers[driver_id].update_location(lat, lon)
            return True
        return False
    
    def add_driver_to_queue(self, driver_id: str) -> bool:
        if driver_id in self.drivers:
            for d_id, _ in self.driver_queue:
                if d_id == driver_id:
                    return False
            self.driver_queue.append((driver_id, datetime.now()))
            return True
        return False
    
    def remove_driver_from_queue(self, driver_id: str) -> None:
        self.driver_queue = [
            (d_id, ts) for d_id, ts in self.driver_queue
            if d_id != driver_id
        ]
    
    def check_expired_orders(self) -> List[str]:
        expired_orders = []
        current_time = datetime.now()
        
        for order_id in list(self.pending_orders):
            if order_id not in self.orders:
                continue
            
            order = self.orders[order_id]
            elapsed = (current_time - order.created_at).total_seconds()
            
            if elapsed > self.order_expiry_seconds:
                order.cancel()
                expired_orders.append(order_id)
                self.pending_orders.remove(order_id)
                
                for driver in self.drivers.values():
                    if order_id in driver.pending_orders:
                        driver.remove_pending_order(order_id)
        
        return expired_orders
    
    def get_pending_orders_for_driver(self, driver_id: str) -> List[Order]:
        if driver_id not in self.drivers:
            return []
        
        driver = self.drivers[driver_id]
        return [
            self.orders[oid] for oid in driver.pending_orders
            if oid in self.orders
        ]
    
    def get_driver_status(self, driver_id: str) -> Optional[Dict]:
        if driver_id in self.drivers:
            return self.drivers[driver_id].to_dict()
        return None
    
    def get_order_status(self, order_id: str) -> Optional[Dict]:
        if order_id in self.orders:
            return self.orders[order_id].to_dict()
        return None
    
    def get_all_drivers(self) -> List[Dict]:
        return [d.to_dict() for d in self.drivers.values()]
    
    def get_all_orders(self) -> List[Dict]:
        return [o.to_dict() for o in self.orders.values()]
