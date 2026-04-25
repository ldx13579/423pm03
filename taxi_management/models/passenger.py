from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Passenger:
    passenger_id: str
    name: str
    phone: str
    latitude: float = 0.0
    longitude: float = 0.0
    total_rides: int = 0
    total_spent: float = 0.0
    
    def update_location(self, lat: float, lon: float) -> None:
        self.latitude = lat
        self.longitude = lon
    
    def add_ride(self, fare: float) -> None:
        self.total_rides += 1
        self.total_spent += fare
    
    def to_dict(self) -> Dict:
        return {
            'passenger_id': self.passenger_id,
            'name': self.name,
            'phone': self.phone,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'total_rides': self.total_rides,
            'total_spent': round(self.total_spent, 2)
        }
