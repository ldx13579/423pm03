from enum import Enum
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass, field


class DriverStatus(Enum):
    OFFLINE = "offline"
    IDLE = "idle"
    BUSY = "busy"
    ON_TRIP = "on_trip"


@dataclass
class Driver:
    driver_id: str
    name: str
    phone: str
    license_plate: str
    car_model: str
    rating: float = 5.0
    total_rides: int = 0
    status: DriverStatus = DriverStatus.OFFLINE
    latitude: float = 0.0
    longitude: float = 0.0
    online_since: Optional[datetime] = None
    daily_online_time: timedelta = field(default_factory=timedelta)
    daily_orders: int = 0
    daily_revenue: float = 0.0
    pending_orders: List[str] = field(default_factory=list)
    under_review: bool = False
    review_reason: Optional[str] = None
    
    def update_location(self, lat: float, lon: float) -> None:
        self.latitude = lat
        self.longitude = lon
    
    def go_online(self) -> None:
        self.status = DriverStatus.IDLE
        self.online_since = datetime.now()
    
    def go_offline(self) -> None:
        if self.online_since:
            session_time = datetime.now() - self.online_since
            self.daily_online_time += session_time
        self.status = DriverStatus.OFFLINE
        self.online_since = None
    
    def accept_order(self, order_id: str) -> bool:
        if self.status == DriverStatus.IDLE and order_id in self.pending_orders:
            self.status = DriverStatus.BUSY
            self.pending_orders.remove(order_id)
            return True
        return False
    
    def start_trip(self) -> None:
        self.status = DriverStatus.ON_TRIP
    
    def complete_trip(self, fare: float) -> None:
        self.status = DriverStatus.IDLE
        self.total_rides += 1
        self.daily_orders += 1
        self.daily_revenue += fare
    
    def add_pending_order(self, order_id: str) -> None:
        if order_id not in self.pending_orders:
            self.pending_orders.append(order_id)
    
    def remove_pending_order(self, order_id: str) -> None:
        if order_id in self.pending_orders:
            self.pending_orders.remove(order_id)
    
    def update_rating(self, new_rating: float) -> None:
        if self.total_rides == 0:
            self.rating = new_rating
        else:
            self.rating = (self.rating * self.total_rides + new_rating) / (self.total_rides + 1)
    
    def get_total_online_time(self) -> timedelta:
        total = self.daily_online_time
        if self.online_since:
            total += datetime.now() - self.online_since
        return total
    
    def to_dict(self) -> Dict:
        return {
            'driver_id': self.driver_id,
            'name': self.name,
            'phone': self.phone,
            'license_plate': self.license_plate,
            'car_model': self.car_model,
            'rating': round(self.rating, 2),
            'total_rides': self.total_rides,
            'status': self.status.value,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'online_time': str(self.get_total_online_time()).split('.')[0],
            'daily_orders': self.daily_orders,
            'daily_revenue': round(self.daily_revenue, 2),
            'under_review': self.under_review,
            'review_reason': self.review_reason
        }
