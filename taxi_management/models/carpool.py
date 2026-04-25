from enum import Enum
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math


class CarpoolStatus(Enum):
    WAITING_MATCH = "waiting_match"
    MATCHING = "matching"
    MATCHED = "matched"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class PassengerCarpoolStatus(Enum):
    WAITING = "waiting"
    MATCHED = "matched"
    PICKED_UP = "picked_up"
    DROPPED_OFF = "dropped_off"
    CANCELLED = "cancelled"


@dataclass
class PassengerCarpoolInfo:
    passenger_id: str
    pickup_latitude: float
    pickup_longitude: float
    pickup_address: str
    dropoff_latitude: float
    dropoff_longitude: float
    dropoff_address: str
    seat_count: int = 1
    status: PassengerCarpoolStatus = PassengerCarpoolStatus.WAITING
    joined_at: datetime = field(default_factory=datetime.now)
    picked_up_at: Optional[datetime] = None
    dropped_off_at: Optional[datetime] = None
    original_fare: float = 0.0
    shared_fare: float = 0.0
    discount_percent: float = 0.0
    order_id: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return {
            'passenger_id': self.passenger_id,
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
            'seat_count': self.seat_count,
            'status': self.status.value,
            'joined_at': self.joined_at.strftime('%Y-%m-%d %H:%M:%S'),
            'picked_up_at': self.picked_up_at.strftime('%Y-%m-%d %H:%M:%S') if self.picked_up_at else None,
            'dropped_off_at': self.dropped_off_at.strftime('%Y-%m-%d %H:%M:%S') if self.dropped_off_at else None,
            'original_fare': round(self.original_fare, 2),
            'shared_fare': round(self.shared_fare, 2),
            'discount_percent': round(self.discount_percent, 1),
            'discount_amount': round(self.original_fare - self.shared_fare, 2),
            'order_id': self.order_id
        }


@dataclass
class Carpool:
    carpool_id: str
    driver_id: Optional[str] = None
    status: CarpoolStatus = CarpoolStatus.WAITING_MATCH
    max_capacity: int = 4
    max_detour_km: float = 2.0
    max_wait_minutes: int = 5
    created_at: datetime = field(default_factory=datetime.now)
    matched_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    passengers: List[PassengerCarpoolInfo] = field(default_factory=list)
    pickup_sequence: List[str] = field(default_factory=list)
    dropoff_sequence: List[str] = field(default_factory=list)
    current_pickup_index: int = 0
    current_dropoff_index: int = 0
    total_distance: float = 0.0
    total_duration: float = 0.0
    total_original_fare: float = 0.0
    total_shared_fare: float = 0.0
    total_platform_fee: float = 0.0
    total_driver_earnings: float = 0.0
    order_id: Optional[str] = None
    
    def has_capacity(self, additional_seats: int = 1) -> bool:
        used_seats = sum(p.seat_count for p in self.passengers)
        return used_seats + additional_seats <= self.max_capacity
    
    def add_passenger(self, passenger_info: PassengerCarpoolInfo) -> bool:
        if not self.has_capacity(passenger_info.seat_count):
            return False
        
        self.passengers.append(passenger_info)
        return True
    
    def remove_passenger(self, passenger_id: str) -> bool:
        for i, p in enumerate(self.passengers):
            if p.passenger_id == passenger_id:
                p.status = PassengerCarpoolStatus.CANCELLED
                self.passengers.pop(i)
                return True
        return False
    
    def get_passenger(self, passenger_id: str) -> Optional[PassengerCarpoolInfo]:
        for p in self.passengers:
            if p.passenger_id == passenger_id:
                return p
        return None
    
    def get_passenger_count(self) -> int:
        return len(self.passengers)
    
    def get_used_seats(self) -> int:
        return sum(p.seat_count for p in self.passengers)
    
    def get_central_pickup_point(self) -> Tuple[float, float]:
        if not self.passengers:
            return 0.0, 0.0
        
        avg_lat = sum(p.pickup_latitude for p in self.passengers) / len(self.passengers)
        avg_lon = sum(p.pickup_longitude for p in self.passengers) / len(self.passengers)
        return avg_lat, avg_lon
    
    def get_central_dropoff_point(self) -> Tuple[float, float]:
        if not self.passengers:
            return 0.0, 0.0
        
        avg_lat = sum(p.dropoff_latitude for p in self.passengers) / len(self.passengers)
        avg_lon = sum(p.dropoff_longitude for p in self.passengers) / len(self.passengers)
        return avg_lat, avg_lon
    
    def calculate_shared_fares(
        self,
        base_rate: float = 10.0,
        per_km_rate: float = 2.5,
        per_min_rate: float = 0.5,
        discount_per_passenger: float = 0.15
    ) -> None:
        if not self.passengers:
            return
        
        passenger_count = self.get_passenger_count()
        
        for passenger in self.passengers:
            direct_distance = self._calculate_distance(
                passenger.pickup_latitude, passenger.pickup_longitude,
                passenger.dropoff_latitude, passenger.dropoff_longitude
            )
            
            original_fare = base_rate + direct_distance * per_km_rate
            passenger.original_fare = original_fare
            
            discount = min(discount_per_passenger * (passenger_count - 1), 0.5)
            passenger.discount_percent = discount * 100
            passenger.shared_fare = original_fare * (1 - discount)
        
        self.total_original_fare = sum(p.original_fare for p in self.passengers)
        self.total_shared_fare = sum(p.shared_fare for p in self.passengers)
    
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
    
    def to_dict(self) -> Dict:
        return {
            'carpool_id': self.carpool_id,
            'driver_id': self.driver_id,
            'status': self.status.value,
            'max_capacity': self.max_capacity,
            'used_seats': self.get_used_seats(),
            'passenger_count': self.get_passenger_count(),
            'max_detour_km': self.max_detour_km,
            'max_wait_minutes': self.max_wait_minutes,
            'timestamps': {
                'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                'matched_at': self.matched_at.strftime('%Y-%m-%d %H:%M:%S') if self.matched_at else None,
                'started_at': self.started_at.strftime('%Y-%m-%d %H:%M:%S') if self.started_at else None,
                'completed_at': self.completed_at.strftime('%Y-%m-%d %H:%M:%S') if self.completed_at else None
            },
            'passengers': [p.to_dict() for p in self.passengers],
            'pickup_sequence': self.pickup_sequence,
            'dropoff_sequence': self.dropoff_sequence,
            'current_pickup_index': self.current_pickup_index,
            'current_dropoff_index': self.current_dropoff_index,
            'total_distance': round(self.total_distance, 2),
            'total_duration': round(self.total_duration, 2),
            'total_original_fare': round(self.total_original_fare, 2),
            'total_shared_fare': round(self.total_shared_fare, 2),
            'total_platform_fee': round(self.total_platform_fee, 2),
            'total_driver_earnings': round(self.total_driver_earnings, 2),
            'order_id': self.order_id
        }
