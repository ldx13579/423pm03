from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
import math


@dataclass
class GPSPoint:
    latitude: float
    longitude: float
    timestamp: datetime = field(default_factory=datetime.now)
    speed: float = 0.0
    heading: float = 0.0
    
    def to_dict(self) -> Dict:
        return {
            'latitude': self.latitude,
            'longitude': self.longitude,
            'timestamp': self.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            'speed': self.speed,
            'heading': self.heading
        }


@dataclass
class GPSTrack:
    track_id: str
    order_id: str
    driver_id: str
    points: List[GPSPoint] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    
    def add_point(self, lat: float, lon: float, speed: float = 0.0, heading: float = 0.0) -> None:
        point = GPSPoint(
            latitude=lat,
            longitude=lon,
            speed=speed,
            heading=heading
        )
        self.points.append(point)
    
    def calculate_distance(self) -> float:
        if len(self.points) < 2:
            return 0.0
        
        total_distance = 0.0
        for i in range(1, len(self.points)):
            total_distance += self._haversine_distance(
                self.points[i-1].latitude,
                self.points[i-1].longitude,
                self.points[i].latitude,
                self.points[i].longitude
            )
        return total_distance
    
    def _haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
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
    
    def get_duration(self) -> float:
        if len(self.points) < 2:
            return 0.0
        start_time = self.points[0].timestamp
        end_time = self.points[-1].timestamp
        return (end_time - start_time).total_seconds() / 60
    
    def get_avg_speed(self) -> float:
        if not self.points:
            return 0.0
        total_speed = sum(p.speed for p in self.points)
        return total_speed / len(self.points)
    
    def get_start_point(self) -> Optional[GPSPoint]:
        if self.points:
            return self.points[0]
        return None
    
    def get_end_point(self) -> Optional[GPSPoint]:
        if self.points:
            return self.points[-1]
        return None
    
    def to_dict(self) -> Dict:
        return {
            'track_id': self.track_id,
            'order_id': self.order_id,
            'driver_id': self.driver_id,
            'point_count': len(self.points),
            'distance': round(self.calculate_distance(), 3),
            'duration': round(self.get_duration(), 2),
            'avg_speed': round(self.get_avg_speed(), 2),
            'start_point': self.get_start_point().to_dict() if self.get_start_point() else None,
            'end_point': self.get_end_point().to_dict() if self.get_end_point() else None,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
