from enum import Enum
from typing import Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime


class OrderStatus(Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    ACCEPTED = "accepted"
    PICKED_UP = "picked_up"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass
class Order:
    order_id: str
    passenger_id: str
    pickup_latitude: float
    pickup_longitude: float
    dropoff_latitude: float
    dropoff_longitude: float
    pickup_address: str = ""
    dropoff_address: str = ""
    driver_id: Optional[str] = None
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    accepted_at: Optional[datetime] = None
    picked_up_at: Optional[datetime] = None
    dropped_off_at: Optional[datetime] = None
    distance: float = 0.0
    duration: float = 0.0
    base_fare: float = 0.0
    distance_fare: float = 0.0
    time_fare: float = 0.0
    surcharges: float = 0.0
    total_fare: float = 0.0
    platform_fee: float = 0.0
    driver_earnings: float = 0.0
    has_review: bool = False
    review_id: Optional[str] = None
    
    def calculate_fare(
        self,
        base_rate: float = 10.0,
        per_km_rate: float = 2.5,
        per_min_rate: float = 0.5,
        platform_fee_percent: float = 0.2,
        surcharges: float = 0.0
    ) -> None:
        self.base_fare = base_rate
        self.distance_fare = self.distance * per_km_rate
        self.time_fare = self.duration * per_min_rate
        self.surcharges = surcharges
        
        self.total_fare = (
            self.base_fare + 
            self.distance_fare + 
            self.time_fare + 
            self.surcharges
        )
        
        self.platform_fee = self.total_fare * platform_fee_percent
        self.driver_earnings = self.total_fare - self.platform_fee
    
    def accept(self, driver_id: str) -> None:
        self.driver_id = driver_id
        self.status = OrderStatus.ACCEPTED
        self.accepted_at = datetime.now()
    
    def pick_up(self) -> None:
        self.status = OrderStatus.IN_PROGRESS
        self.picked_up_at = datetime.now()
    
    def complete(self, distance: float, duration: float, surcharges: float = 0.0) -> None:
        self.status = OrderStatus.COMPLETED
        self.dropped_off_at = datetime.now()
        self.distance = distance
        self.duration = duration
        self.calculate_fare(surcharges=surcharges)
    
    def cancel(self) -> None:
        self.status = OrderStatus.CANCELLED
    
    def get_trip_duration(self) -> float:
        if self.picked_up_at and self.dropped_off_at:
            return (self.dropped_off_at - self.picked_up_at).total_seconds() / 60
        return 0.0
    
    def to_dict(self) -> Dict:
        return {
            'order_id': self.order_id,
            'passenger_id': self.passenger_id,
            'driver_id': self.driver_id,
            'status': self.status.value,
            'pickup': {
                'latitude': self.pickup_latitude,
                'longitude': self.pickup_longitude,
                'address': self.pickup_address
            },
            'dropoff': {
                'latitude': self.dropoff_latitude,
                'longitude': self.dropoff_longitude,
                'address': self.dropoff_address
            },
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'distance': round(self.distance, 2),
            'duration': round(self.duration, 2),
            'fare': {
                'base': round(self.base_fare, 2),
                'distance': round(self.distance_fare, 2),
                'time': round(self.time_fare, 2),
                'surcharges': round(self.surcharges, 2),
                'total': round(self.total_fare, 2),
                'platform_fee': round(self.platform_fee, 2),
                'driver_earnings': round(self.driver_earnings, 2)
            },
            'has_review': self.has_review,
            'review_id': self.review_id
        }
