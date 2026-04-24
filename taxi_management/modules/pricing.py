from typing import Dict, List, Optional
from datetime import datetime
import uuid

from ..models import GPSPoint, GPSTrack, Order


class PricingSystem:
    def __init__(self):
        self.base_rate: float = 10.0
        self.per_km_rate: float = 2.5
        self.per_min_rate: float = 0.5
        self.platform_fee_percent: float = 0.2
        self.night_surcharge_start: int = 23
        self.night_surcharge_end: int = 6
        self.night_surcharge_multiplier: float = 1.3
        self.peak_hours: List[int] = [7, 8, 9, 17, 18, 19]
        self.peak_surcharge_multiplier: float = 1.2
        self.tracks: Dict[str, GPSTrack] = {}
    
    def create_track(self, order_id: str, driver_id: str) -> GPSTrack:
        track_id = str(uuid.uuid4())[:8]
        track = GPSTrack(
            track_id=track_id,
            order_id=order_id,
            driver_id=driver_id
        )
        self.tracks[track_id] = track
        return track
    
    def add_gps_point(
        self,
        track_id: str,
        latitude: float,
        longitude: float,
        speed: float = 0.0,
        heading: float = 0.0
    ) -> bool:
        if track_id not in self.tracks:
            return False
        
        self.tracks[track_id].add_point(
            lat=latitude,
            lon=longitude,
            speed=speed,
            heading=heading
        )
        return True
    
    def get_track(self, track_id: str) -> Optional[GPSTrack]:
        return self.tracks.get(track_id)
    
    def get_track_by_order(self, order_id: str) -> Optional[GPSTrack]:
        for track in self.tracks.values():
            if track.order_id == order_id:
                return track
        return None
    
    def calculate_surcharge(self, pickup_time: datetime) -> float:
        hour = pickup_time.hour
        
        if self._is_night_time(hour):
            return self.night_surcharge_multiplier
        
        if hour in self.peak_hours:
            return self.peak_surcharge_multiplier
        
        return 1.0
    
    def _is_night_time(self, hour: int) -> bool:
        if self.night_surcharge_start < self.night_surcharge_end:
            return self.night_surcharge_start <= hour < self.night_surcharge_end
        else:
            return hour >= self.night_surcharge_start or hour < self.night_surcharge_end
    
    def calculate_fare(
        self,
        distance: float,
        duration: float,
        pickup_time: Optional[datetime] = None,
        additional_surcharges: float = 0.0
    ) -> Dict:
        if pickup_time is None:
            pickup_time = datetime.now()
        
        surcharge_multiplier = self.calculate_surcharge(pickup_time)
        
        base_fare = self.base_rate
        distance_fare = distance * self.per_km_rate
        time_fare = duration * self.per_min_rate
        
        subtotal = base_fare + distance_fare + time_fare
        surcharge_amount = subtotal * (surcharge_multiplier - 1)
        total_surcharges = surcharge_amount + additional_surcharges
        
        total_fare = subtotal + total_surcharges
        platform_fee = total_fare * self.platform_fee_percent
        driver_earnings = total_fare - platform_fee
        
        return {
            'base_fare': round(base_fare, 2),
            'distance_fare': round(distance_fare, 2),
            'time_fare': round(time_fare, 2),
            'surcharge_multiplier': round(surcharge_multiplier, 2),
            'surcharge_amount': round(surcharge_amount, 2),
            'additional_surcharges': round(additional_surcharges, 2),
            'total_surcharges': round(total_surcharges, 2),
            'subtotal': round(subtotal, 2),
            'total_fare': round(total_fare, 2),
            'platform_fee': round(platform_fee, 2),
            'driver_earnings': round(driver_earnings, 2)
        }
    
    def calculate_fare_from_track(
        self,
        track: GPSTrack,
        additional_surcharges: float = 0.0
    ) -> Dict:
        distance = track.calculate_distance()
        duration = track.get_duration()
        
        start_point = track.get_start_point()
        pickup_time = start_point.timestamp if start_point else None
        
        return self.calculate_fare(
            distance=distance,
            duration=duration,
            pickup_time=pickup_time,
            additional_surcharges=additional_surcharges
        )
    
    def update_order_with_fare(
        self,
        order: Order,
        track: GPSTrack,
        additional_surcharges: float = 0.0
    ) -> None:
        fare_data = self.calculate_fare_from_track(track, additional_surcharges)
        
        order.base_fare = fare_data['base_fare']
        order.distance_fare = fare_data['distance_fare']
        order.time_fare = fare_data['time_fare']
        order.surcharges = fare_data['total_surcharges']
        order.total_fare = fare_data['total_fare']
        order.platform_fee = fare_data['platform_fee']
        order.driver_earnings = fare_data['driver_earnings']
        order.distance = track.calculate_distance()
        order.duration = track.get_duration()
    
    def get_pricing_config(self) -> Dict:
        return {
            'base_rate': self.base_rate,
            'per_km_rate': self.per_km_rate,
            'per_min_rate': self.per_min_rate,
            'platform_fee_percent': self.platform_fee_percent * 100,
            'night_surcharge': {
                'start_hour': self.night_surcharge_start,
                'end_hour': self.night_surcharge_end,
                'multiplier': self.night_surcharge_multiplier
            },
            'peak_hours': {
                'hours': self.peak_hours,
                'multiplier': self.peak_surcharge_multiplier
            }
        }
    
    def update_pricing_config(
        self,
        base_rate: Optional[float] = None,
        per_km_rate: Optional[float] = None,
        per_min_rate: Optional[float] = None,
        platform_fee_percent: Optional[float] = None
    ) -> None:
        if base_rate is not None:
            self.base_rate = base_rate
        if per_km_rate is not None:
            self.per_km_rate = per_km_rate
        if per_min_rate is not None:
            self.per_min_rate = per_min_rate
        if platform_fee_percent is not None:
            self.platform_fee_percent = platform_fee_percent / 100
    
    def simulate_track(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        num_points: int = 10,
        avg_speed: float = 40.0
    ) -> List[GPSPoint]:
        points = []
        from datetime import timedelta
        
        lat_step = (end_lat - start_lat) / num_points
        lon_step = (end_lon - start_lon) / num_points
        
        distance_per_segment = self._calculate_segment_distance(
            start_lat, start_lon, end_lat, end_lon, num_points
        )
        time_per_segment = (distance_per_segment / avg_speed) * 60
        
        current_time = datetime.now()
        
        for i in range(num_points):
            lat = start_lat + lat_step * (i + 1)
            lon = start_lon + lon_step * (i + 1)
            speed = avg_speed + (0.5 - (i % 2)) * 10
            heading = 0.0
            
            point = GPSPoint(
                latitude=lat,
                longitude=lon,
                timestamp=current_time + timedelta(minutes=time_per_segment * i),
                speed=speed,
                heading=heading
            )
            points.append(point)
        
        return points
    
    def _calculate_segment_distance(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        num_segments: int
    ) -> float:
        import math
        R = 6371.0
        
        lat1_rad = math.radians(start_lat)
        lat2_rad = math.radians(end_lat)
        lon1_rad = math.radians(start_lon)
        lon2_rad = math.radians(end_lon)
        
        dlon = lon2_rad - lon1_rad
        dlat = lat2_rad - lat1_rad
        
        a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        total_distance = R * c
        return total_distance / num_segments
