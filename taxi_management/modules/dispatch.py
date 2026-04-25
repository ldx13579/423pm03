from enum import Enum
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import math
import threading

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
        self.grab_timeout_seconds: int = 15
        self.assigned_timeout_seconds: int = 20
        
        self._lock = threading.RLock()
        self._event_callbacks: Dict[str, List] = {
            'order_created': [],
            'order_assigned': [],
            'order_accepted': [],
            'order_completed': [],
            'order_cancelled': [],
            'order_expired': [],
            'driver_location_updated': [],
            'driver_status_changed': []
        }
    
    def register_driver(self, driver: Driver) -> None:
        with self._lock:
            self.drivers[driver.driver_id] = driver
    
    def unregister_driver(self, driver_id: str) -> None:
        with self._lock:
            if driver_id in self.drivers:
                del self.drivers[driver_id]
    
    def add_order(self, order: Order) -> Optional[str]:
        with self._lock:
            self.orders[order.order_id] = order
            self.pending_orders.append(order.order_id)
            
            self._trigger_event(
                'order_created',
                order_id=order.order_id,
                pickup_lat=order.pickup_latitude,
                pickup_lon=order.pickup_longitude,
                status=order.status.value
            )
            
            result = None
            if self.mode == DispatchMode.QUEUE:
                self.order_queue.append((order.order_id, datetime.now()))
                result = self._dispatch_queue_mode(order)
            elif self.mode == DispatchMode.NEAREST:
                result = self._dispatch_nearest_mode(order)
            elif self.mode == DispatchMode.GRAB:
                result = self._dispatch_grab_mode(order)
            
            return result
    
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
            if self._try_assign_order_to_driver(order, nearest_driver):
                return nearest_driver.driver_id
        
        return None
    
    def _dispatch_queue_mode(self, order: Order) -> Optional[str]:
        idle_drivers = self._get_idle_drivers_in_queue()
        
        if not idle_drivers:
            return None
        
        for driver in idle_drivers:
            if self._try_assign_order_to_driver(order, driver):
                for i, (driver_id, _) in enumerate(self.driver_queue):
                    if driver_id == driver.driver_id:
                        self.driver_queue.pop(i)
                        self.driver_queue.append((driver.driver_id, datetime.now()))
                        break
                return driver.driver_id
        
        return None
    
    def _dispatch_grab_mode(self, order: Order) -> Optional[str]:
        idle_drivers = self._get_idle_drivers()
        
        if not idle_drivers:
            return None
        
        order.move_to_grab()
        
        for driver in idle_drivers:
            driver.add_pending_order(order.order_id)
        
        if order.order_id in self.pending_orders:
            self.pending_orders.remove(order.order_id)
        
        return "in_grab_pool"
    
    def _try_assign_order_to_driver(self, order: Order, driver: Driver) -> bool:
        if driver.status != DriverStatus.IDLE or driver.under_review:
            return False
        
        if order.order_id in driver.pending_orders:
            return False
        
        order.assign_to_driver(driver.driver_id)
        driver.add_pending_order(order.order_id)
        
        if order.order_id in self.pending_orders:
            self.pending_orders.remove(order.order_id)
        
        self._trigger_event(
            'order_assigned',
            order_id=order.order_id,
            driver_id=driver.driver_id,
            pickup_lat=order.pickup_latitude,
            pickup_lon=order.pickup_longitude
        )
        
        return True
    
    def driver_grab_order(self, driver_id: str, order_id: str) -> bool:
        with self._lock:
            if driver_id not in self.drivers:
                return False
            
            driver = self.drivers[driver_id]
            
            if order_id not in driver.pending_orders:
                return False
            
            if order_id not in self.orders:
                return False
            
            order = self.orders[order_id]
            
            if order.status not in [OrderStatus.PENDING, OrderStatus.IN_GRAB]:
                return False
            
            if driver.status != DriverStatus.IDLE or driver.under_review:
                return False
            
            for d in self.drivers.values():
                if order_id in d.pending_orders:
                    d.remove_pending_order(order_id)
            
            order.assign_to_driver(driver.driver_id)
            order.accept(driver.driver_id)
            driver.status = DriverStatus.BUSY
            
            if order_id in self.pending_orders:
                self.pending_orders.remove(order_id)
            
            self._trigger_event(
                'order_accepted',
                order_id=order_id,
                driver_id=driver_id,
                pickup_lat=order.pickup_latitude,
                pickup_lon=order.pickup_longitude
            )
            
            self._trigger_event(
                'driver_status_changed',
                driver_id=driver_id,
                old_status=DriverStatus.IDLE.value,
                new_status=DriverStatus.BUSY.value,
                lat=driver.latitude,
                lon=driver.longitude
            )
            
            return True
    
    def driver_accept_order(self, driver_id: str, order_id: str) -> bool:
        with self._lock:
            if driver_id not in self.drivers or order_id not in self.orders:
                return False
            
            driver = self.drivers[driver_id]
            order = self.orders[order_id]
            
            if order_id not in driver.pending_orders:
                return False
            
            if order.status != OrderStatus.ASSIGNED:
                return False
            
            if driver.status != DriverStatus.IDLE and driver.status != DriverStatus.BUSY:
                return False
            
            old_status = driver.status
            
            if not driver.accept_order(order_id):
                return False
            
            order.accept(driver_id)
            
            if order_id in self.pending_orders:
                self.pending_orders.remove(order_id)
            
            for d in self.drivers.values():
                if d.driver_id != driver_id and order_id in d.pending_orders:
                    d.remove_pending_order(order_id)
            
            self._trigger_event(
                'order_accepted',
                order_id=order_id,
                driver_id=driver_id,
                pickup_lat=order.pickup_latitude,
                pickup_lon=order.pickup_longitude
            )
            
            if old_status != driver.status:
                self._trigger_event(
                    'driver_status_changed',
                    driver_id=driver_id,
                    old_status=old_status.value,
                    new_status=driver.status.value,
                    lat=driver.latitude,
                    lon=driver.longitude
                )
            
            return True
    
    def driver_reject_order(self, driver_id: str, order_id: str) -> None:
        with self._lock:
            if driver_id not in self.drivers or order_id not in self.orders:
                return
            
            driver = self.drivers[driver_id]
            order = self.orders[order_id]
            
            if order_id not in driver.pending_orders:
                return
            
            driver.remove_pending_order(order_id)
            
            if self.mode == DispatchMode.NEAREST:
                self._try_next_nearest_driver(order, driver_id)
            elif self.mode == DispatchMode.QUEUE:
                if order.status == OrderStatus.ASSIGNED:
                    order.status = OrderStatus.PENDING
                    order.driver_id = None
                    order.assigned_at = None
                    self.pending_orders.append(order.order_id)
            elif self.mode == DispatchMode.GRAB:
                pass
    
    def _try_next_nearest_driver(self, order: Order, exclude_driver_id: str) -> Optional[str]:
        idle_drivers = self._get_idle_drivers()
        candidates = [d for d in idle_drivers if d.driver_id != exclude_driver_id]
        
        if not candidates:
            if order.status == OrderStatus.ASSIGNED:
                order.status = OrderStatus.PENDING
                order.driver_id = None
                order.assigned_at = None
                self.pending_orders.append(order.order_id)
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
            if self._try_assign_order_to_driver(order, nearest_driver):
                return nearest_driver.driver_id
        
        if order.status == OrderStatus.ASSIGNED:
            order.status = OrderStatus.PENDING
            order.driver_id = None
            order.assigned_at = None
            self.pending_orders.append(order.order_id)
        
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
        with self._lock:
            if driver_id in self.drivers:
                driver = self.drivers[driver_id]
                old_lat = driver.latitude
                old_lon = driver.longitude
                driver.update_location(lat, lon)
                
                if old_lat != lat or old_lon != lon:
                    self._trigger_event(
                        'driver_location_updated',
                        driver_id=driver_id,
                        old_lat=old_lat,
                        old_lon=old_lon,
                        new_lat=lat,
                        new_lon=lon,
                        is_idle=(driver.status == DriverStatus.IDLE)
                    )
                
                return True
            return False
    
    def add_driver_to_queue(self, driver_id: str) -> bool:
        with self._lock:
            if driver_id in self.drivers:
                for d_id, _ in self.driver_queue:
                    if d_id == driver_id:
                        return False
                self.driver_queue.append((driver_id, datetime.now()))
                return True
            return False
    
    def remove_driver_from_queue(self, driver_id: str) -> None:
        with self._lock:
            self.driver_queue = [
                (d_id, ts) for d_id, ts in self.driver_queue
                if d_id != driver_id
            ]
    
    def check_expired_orders(self) -> Dict[str, List[str]]:
        with self._lock:
            expired_orders = {
                'pending': [],
                'in_grab': [],
                'assigned': [],
                'total': []
            }
            current_time = datetime.now()
            
            for order_id in list(self.orders.keys()):
                order = self.orders[order_id]
                
                if order.status in [OrderStatus.COMPLETED, OrderStatus.CANCELLED, OrderStatus.EXPIRED]:
                    continue
                
                is_expired = False
                expiry_reason = None
                
                if order.status == OrderStatus.PENDING:
                    elapsed = (current_time - order.created_at).total_seconds()
                    if elapsed > self.order_expiry_seconds:
                        is_expired = True
                        expiry_reason = 'pending'
                
                elif order.status == OrderStatus.IN_GRAB:
                    if order.in_grab_at:
                        elapsed = (current_time - order.in_grab_at).total_seconds()
                        if elapsed > self.grab_timeout_seconds:
                            is_expired = True
                            expiry_reason = 'in_grab'
                
                elif order.status == OrderStatus.ASSIGNED:
                    if order.assigned_at:
                        elapsed = (current_time - order.assigned_at).total_seconds()
                        if elapsed > self.assigned_timeout_seconds:
                            is_expired = True
                            expiry_reason = 'assigned'
                
                if is_expired:
                    order.expire()
                    
                    if expiry_reason in expired_orders:
                        expired_orders[expiry_reason].append(order_id)
                    expired_orders['total'].append(order_id)
                    
                    if order_id in self.pending_orders:
                        self.pending_orders.remove(order_id)
                    
                    self.order_queue = [
                        (oid, ts) for oid, ts in self.order_queue
                        if oid != order_id
                    ]
                    
                    for driver in self.drivers.values():
                        if order_id in driver.pending_orders:
                            driver.remove_pending_order(order_id)
                    
                    self._trigger_event(
                        'order_expired',
                        order_id=order_id,
                        pickup_lat=order.pickup_latitude,
                        pickup_lon=order.pickup_longitude,
                        expiry_reason=expiry_reason
                    )
            
            return expired_orders
    
    def process_pending_queue(self) -> List[str]:
        with self._lock:
            assigned_orders = []
            
            for order_id in list(self.pending_orders):
                if order_id not in self.orders:
                    self.pending_orders.remove(order_id)
                    continue
                
                order = self.orders[order_id]
                
                if order.status != OrderStatus.PENDING:
                    if order_id in self.pending_orders:
                        self.pending_orders.remove(order_id)
                    continue
                
                assigned_driver_id = None
                
                if self.mode == DispatchMode.NEAREST:
                    assigned_driver_id = self._dispatch_nearest_mode(order)
                elif self.mode == DispatchMode.QUEUE:
                    assigned_driver_id = self._dispatch_queue_mode(order)
                elif self.mode == DispatchMode.GRAB:
                    assigned_driver_id = self._dispatch_grab_mode(order)
                
                if assigned_driver_id:
                    assigned_orders.append(order_id)
            
            return assigned_orders
    
    def get_pending_orders_for_driver(self, driver_id: str) -> List[Order]:
        with self._lock:
            if driver_id not in self.drivers:
                return []
            
            driver = self.drivers[driver_id]
            return [
                self.orders[oid] for oid in driver.pending_orders
                if oid in self.orders and 
                   self.orders[oid].status in [OrderStatus.ASSIGNED, OrderStatus.IN_GRAB, OrderStatus.PENDING]
            ]
    
    def get_driver_status(self, driver_id: str) -> Optional[Dict]:
        with self._lock:
            if driver_id in self.drivers:
                return self.drivers[driver_id].to_dict()
            return None
    
    def get_order_status(self, order_id: str) -> Optional[Dict]:
        with self._lock:
            if order_id in self.orders:
                return self.orders[order_id].to_dict()
            return None
    
    def get_all_drivers(self) -> List[Dict]:
        with self._lock:
            return [d.to_dict() for d in self.drivers.values()]
    
    def get_all_orders(self) -> List[Dict]:
        with self._lock:
            return [o.to_dict() for o in self.orders.values()]
    
    def get_orders_by_status(self, status: OrderStatus) -> List[Order]:
        with self._lock:
            return [
                o for o in self.orders.values()
                if o.status == status
            ]
    
    def register_event_callback(self, event_type: str, callback) -> None:
        with self._lock:
            if event_type in self._event_callbacks:
                self._event_callbacks[event_type].append(callback)
    
    def _trigger_event(self, event_type: str, **kwargs) -> None:
        if event_type not in self._event_callbacks:
            return
        
        for callback in self._event_callbacks[event_type]:
            try:
                callback(**kwargs)
            except Exception:
                pass
