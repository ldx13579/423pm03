from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import math
import threading
import uuid

from ..models import (
    Carpool, CarpoolStatus,
    PassengerCarpoolInfo, PassengerCarpoolStatus,
    Order, OrderStatus, Driver, DriverStatus
)


class CarpoolSystem:
    def __init__(self):
        self.carpools: Dict[str, Carpool] = {}
        self.waiting_passengers: Dict[str, PassengerCarpoolInfo] = {}
        self.max_match_distance_km: float = 2.0
        self.max_detour_km: float = 2.0
        self.max_wait_minutes: int = 5
        self.discount_per_passenger: float = 0.15
        self.max_capacity: int = 4
        self._lock = threading.RLock()
    
    def request_carpool(
        self,
        passenger_id: str,
        pickup_lat: float,
        pickup_lon: float,
        dropoff_lat: float,
        dropoff_lon: float,
        seats: int = 1,
        detour_tolerance_km: float = 2.0,
        pickup_addr: str = "",
        dropoff_addr: str = ""
    ) -> Tuple[Optional[Carpool], bool]:
        with self._lock:
            original_max_detour = self.max_detour_km
            self.max_detour_km = detour_tolerance_km
            
            try:
                passenger_info = PassengerCarpoolInfo(
                    passenger_id=passenger_id,
                    pickup_latitude=pickup_lat,
                    pickup_longitude=pickup_lon,
                    pickup_address=pickup_addr,
                    dropoff_latitude=dropoff_lat,
                    dropoff_longitude=dropoff_lon,
                    dropoff_address=dropoff_addr,
                    seat_count=seats
                )
                
                matched_carpool = self._find_matching_carpool(passenger_info)
                
                if matched_carpool:
                    self._add_to_carpool(matched_carpool, passenger_info)
                    return matched_carpool, False
                else:
                    carpool = self._create_new_carpool(passenger_info)
                    return carpool, True
            finally:
                self.max_detour_km = original_max_detour
    
    def _find_matching_carpool(
        self,
        passenger_info: PassengerCarpoolInfo
    ) -> Optional[Carpool]:
        for carpool in self.carpools.values():
            if carpool.status != CarpoolStatus.WAITING_MATCH:
                continue
            
            if not carpool.has_capacity(passenger_info.seat_count):
                continue
            
            if not self._is_route_compatible(carpool, passenger_info):
                continue
            
            return carpool
        
        return None
    
    def _is_route_compatible(
        self,
        carpool: Carpool,
        passenger_info: PassengerCarpoolInfo
    ) -> bool:
        if not carpool.passengers:
            return True
        
        central_pickup_lat, central_pickup_lon = carpool.get_central_pickup_point()
        
        pickup_distance = self._calculate_distance(
            central_pickup_lat, central_pickup_lon,
            passenger_info.pickup_latitude, passenger_info.pickup_longitude
        )
        
        if pickup_distance > self.max_match_distance_km:
            return False
        
        central_dropoff_lat, central_dropoff_lon = carpool.get_central_dropoff_point()
        
        dropoff_distance = self._calculate_distance(
            central_dropoff_lat, central_dropoff_lon,
            passenger_info.dropoff_latitude, passenger_info.dropoff_longitude
        )
        
        if dropoff_distance > self.max_match_distance_km:
            return False
        
        first_passenger = carpool.passengers[0]
        original_direct_distance = self._calculate_distance(
            first_passenger.pickup_latitude, first_passenger.pickup_longitude,
            first_passenger.dropoff_latitude, first_passenger.dropoff_longitude
        )
        
        new_route_distance = self._estimate_carpool_distance(carpool, passenger_info)
        detour = new_route_distance - original_direct_distance
        
        if detour > self.max_detour_km:
            return False
        
        return True
    
    def _estimate_carpool_distance(
        self,
        carpool: Carpool,
        new_passenger: PassengerCarpoolInfo
    ) -> float:
        all_points = []
        
        for p in carpool.passengers:
            all_points.append((p.pickup_latitude, p.pickup_longitude, 'pickup'))
            all_points.append((p.dropoff_latitude, p.dropoff_longitude, 'dropoff'))
        
        all_points.append((new_passenger.pickup_latitude, new_passenger.pickup_longitude, 'pickup'))
        all_points.append((new_passenger.dropoff_latitude, new_passenger.dropoff_longitude, 'dropoff'))
        
        if not all_points:
            return 0.0
        
        total_distance = 0.0
        for i in range(1, len(all_points)):
            total_distance += self._calculate_distance(
                all_points[i-1][0], all_points[i-1][1],
                all_points[i][0], all_points[i][1]
            )
        
        return total_distance
    
    def _create_new_carpool(self, passenger_info: PassengerCarpoolInfo) -> Carpool:
        carpool_id = f"CP{uuid.uuid4().hex[:8]}"
        
        carpool = Carpool(
            carpool_id=carpool_id,
            max_capacity=self.max_capacity,
            max_detour_km=self.max_detour_km,
            max_wait_minutes=self.max_wait_minutes,
            status=CarpoolStatus.WAITING_MATCH
        )
        
        carpool.add_passenger(passenger_info)
        self.carpools[carpool_id] = carpool
        
        return carpool
    
    def _add_to_carpool(
        self,
        carpool: Carpool,
        passenger_info: PassengerCarpoolInfo
    ) -> bool:
        if not carpool.add_passenger(passenger_info):
            return False
        
        passenger_info.status = PassengerCarpoolStatus.MATCHED
        
        if carpool.get_used_seats() >= self.max_capacity:
            self._finalize_carpool(carpool)
        
        return True
    
    def _finalize_carpool(self, carpool: Carpool) -> None:
        carpool.status = CarpoolStatus.MATCHED
        carpool.matched_at = datetime.now()
        
        self._optimize_route(carpool)
        
        carpool.calculate_shared_fares(
            discount_per_passenger=self.discount_per_passenger
        )
        
        for p in carpool.passengers:
            if p.passenger_id in self.waiting_passengers:
                del self.waiting_passengers[p.passenger_id]
    
    def _optimize_route(self, carpool: Carpool) -> None:
        if not carpool.passengers:
            return
        
        pickup_points = [
            (p.passenger_id, p.pickup_latitude, p.pickup_longitude)
            for p in carpool.passengers
        ]
        
        pickup_points.sort(key=lambda x: (x[1], x[2]))
        carpool.pickup_sequence = [p[0] for p in pickup_points]
        
        dropoff_points = [
            (p.passenger_id, p.dropoff_latitude, p.dropoff_longitude)
            for p in carpool.passengers
        ]
        dropoff_points.sort(key=lambda x: (x[1], x[2]))
        carpool.dropoff_sequence = [p[0] for p in dropoff_points]
    
    def assign_driver(self, carpool_id: str, driver_id: str) -> bool:
        with self._lock:
            if carpool_id not in self.carpools:
                return False
            
            carpool = self.carpools[carpool_id]
            
            if carpool.status != CarpoolStatus.MATCHED:
                return False
            
            carpool.driver_id = driver_id
            carpool.status = CarpoolStatus.IN_PROGRESS
            carpool.started_at = datetime.now()
            
            return True
    
    def pick_up_passenger(self, carpool_id: str, passenger_id: str) -> bool:
        with self._lock:
            if carpool_id not in self.carpools:
                return False
            
            carpool = self.carpools[carpool_id]
            passenger = carpool.get_passenger(passenger_id)
            
            if not passenger:
                return False
            
            if passenger.status != PassengerCarpoolStatus.MATCHED:
                return False
            
            passenger.status = PassengerCarpoolStatus.PICKED_UP
            passenger.picked_up_at = datetime.now()
            
            return True
    
    def drop_off_passenger(self, carpool_id: str, passenger_id: str) -> bool:
        with self._lock:
            if carpool_id not in self.carpools:
                return False
            
            carpool = self.carpools[carpool_id]
            passenger = carpool.get_passenger(passenger_id)
            
            if not passenger:
                return False
            
            if passenger.status != PassengerCarpoolStatus.PICKED_UP:
                return False
            
            passenger.status = PassengerCarpoolStatus.DROPPED_OFF
            passenger.dropped_off_at = datetime.now()
            
            all_dropped_off = all(
                p.status == PassengerCarpoolStatus.DROPPED_OFF
                for p in carpool.passengers
            )
            
            if all_dropped_off:
                carpool.status = CarpoolStatus.COMPLETED
                carpool.completed_at = datetime.now()
            
            return True
    
    def cancel_carpool_request(self, passenger_id: str) -> bool:
        with self._lock:
            if passenger_id in self.waiting_passengers:
                passenger_info = self.waiting_passengers[passenger_id]
                passenger_info.status = PassengerCarpoolStatus.CANCELLED
                del self.waiting_passengers[passenger_id]
                return True
            
            for carpool in self.carpools.values():
                if carpool.status in [CarpoolStatus.WAITING_MATCH, CarpoolStatus.MATCHED]:
                    passenger = carpool.get_passenger(passenger_id)
                    if passenger:
                        carpool.remove_passenger(passenger_id)
                        
                        if not carpool.passengers:
                            carpool.status = CarpoolStatus.CANCELLED
                        
                        return True
            
            return False
    
    def get_waiting_passengers(self) -> List[PassengerCarpoolInfo]:
        with self._lock:
            return list(self.waiting_passengers.values())
    
    def get_carpool(self, carpool_id: str) -> Optional[Carpool]:
        with self._lock:
            return self.carpools.get(carpool_id)
    
    def get_carpool_by_passenger(self, passenger_id: str) -> Optional[Carpool]:
        with self._lock:
            for carpool in self.carpools.values():
                for p in carpool.passengers:
                    if p.passenger_id == passenger_id:
                        return carpool
            return None
    
    def get_active_carpools(self) -> List[Carpool]:
        with self._lock:
            return [
                c for c in self.carpools.values()
                if c.status in [CarpoolStatus.WAITING_MATCH, CarpoolStatus.MATCHED, CarpoolStatus.IN_PROGRESS]
            ]
    
    def check_expired_requests(self) -> List[Dict]:
        with self._lock:
            expired = []
            now = datetime.now()
            
            for carpool in list(self.carpools.values()):
                if carpool.status == CarpoolStatus.WAITING_MATCH:
                    if carpool.created_at:
                        elapsed = (now - carpool.created_at).total_seconds() / 60
                        if elapsed > self.max_wait_minutes:
                            if carpool.get_passenger_count() >= 1:
                                self._finalize_carpool(carpool)
                                expired.append({
                                    'type': 'carpool_finalized',
                                    'carpool_id': carpool.carpool_id,
                                    'passenger_count': carpool.get_passenger_count(),
                                    'reason': 'wait_timeout'
                                })
            
            for passenger_id in list(self.waiting_passengers.keys()):
                passenger = self.waiting_passengers[passenger_id]
                elapsed = (now - passenger.joined_at).total_seconds() / 60
                
                if elapsed > self.max_wait_minutes:
                    matched = self._find_matching_carpool(passenger)
                    if matched:
                        self._add_to_carpool(matched, passenger)
                    else:
                        carpool = self._create_new_carpool(passenger)
                        self._finalize_carpool(carpool)
                        expired.append({
                            'type': 'passenger_expired',
                            'passenger_id': passenger_id,
                            'carpool_id': carpool.carpool_id,
                            'reason': 'wait_timeout'
                        })
            
            return expired
    
    def get_expiring_soon(self, minutes_remaining: float = 1.0) -> List[Dict]:
        with self._lock:
            expiring = []
            now = datetime.now()
            
            for carpool in self.carpools.values():
                if carpool.status == CarpoolStatus.WAITING_MATCH and carpool.created_at:
                    elapsed = (now - carpool.created_at).total_seconds() / 60
                    remaining = self.max_wait_minutes - elapsed
                    if 0 < remaining <= minutes_remaining:
                        expiring.append({
                            'carpool_id': carpool.carpool_id,
                            'passenger_count': carpool.get_passenger_count(),
                            'remaining_minutes': round(remaining, 1)
                        })
            
            return expiring
    
    def cancel_matching_carpool(self, carpool_id: str, reason: str = "乘客取消") -> bool:
        with self._lock:
            if carpool_id not in self.carpools:
                return False
            
            carpool = self.carpools[carpool_id]
            
            if carpool.status != CarpoolStatus.WAITING_MATCH:
                return False
            
            carpool.status = CarpoolStatus.CANCELLED
            
            for p in carpool.passengers:
                p.status = PassengerCarpoolStatus.CANCELLED
                if p.passenger_id in self.waiting_passengers:
                    del self.waiting_passengers[p.passenger_id]
            
            return True
    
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
    
    def get_stats(self) -> Dict:
        with self._lock:
            waiting_count = len(self.waiting_passengers)
            active_count = len(self.get_active_carpools())
            completed_count = len([
                c for c in self.carpools.values()
                if c.status == CarpoolStatus.COMPLETED
            ])
            
            total_shared_savings = sum(
                p.original_fare - p.shared_fare
                for c in self.carpools.values()
                for p in c.passengers
            )
            
            return {
                'waiting_passengers': waiting_count,
                'active_carpools': active_count,
                'completed_carpools': completed_count,
                'total_carpools': len(self.carpools),
                'total_shared_savings': round(total_shared_savings, 2),
                'config': {
                    'max_capacity': self.max_capacity,
                    'max_match_distance_km': self.max_match_distance_km,
                    'max_detour_km': self.max_detour_km,
                    'max_wait_minutes': self.max_wait_minutes,
                    'discount_per_passenger': self.discount_per_passenger
                }
            }
