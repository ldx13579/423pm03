from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import math
import threading
import uuid

from ..models import Heatmap, HeatmapGrid, Order, OrderStatus, Driver, DriverStatus


class HeatmapSystem:
    def __init__(self):
        self.heatmaps: Dict[str, Heatmap] = {}
        self.default_heatmap_id: str = "default"
        self.grid_size_km: float = 1.0
        self._lock = threading.RLock()
        
        self._init_default_heatmap()
    
    def _init_default_heatmap(self) -> None:
        heatmap = Heatmap(
            heatmap_id=self.default_heatmap_id,
            grid_size_km=self.grid_size_km
        )
        self.heatmaps[self.default_heatmap_id] = heatmap
    
    def _get_or_create_grid(
        self,
        lat: float,
        lon: float,
        heatmap_id: Optional[str] = None
    ) -> HeatmapGrid:
        hid = heatmap_id or self.default_heatmap_id
        
        if hid not in self.heatmaps:
            self.heatmaps[hid] = Heatmap(
                heatmap_id=hid,
                grid_size_km=self.grid_size_km
            )
        
        heatmap = self.heatmaps[hid]
        
        for grid in heatmap.grids.values():
            if grid.contains_point(lat, lon):
                return grid
        
        grid_id = self._generate_grid_id(lat, lon)
        
        km_per_degree_lat = 111.0
        km_per_degree_lon = 111.0 * math.cos(math.radians(lat))
        
        half_size_lat = self.grid_size_km / 2 / km_per_degree_lat
        half_size_lon = self.grid_size_km / 2 / km_per_degree_lon
        
        grid_lat = round(lat / half_size_lat) * half_size_lat
        grid_lon = round(lon / half_size_lon) * half_size_lon
        
        grid = HeatmapGrid(
            grid_id=grid_id,
            min_latitude=grid_lat - half_size_lat,
            max_latitude=grid_lat + half_size_lat,
            min_longitude=grid_lon - half_size_lon,
            max_longitude=grid_lon + half_size_lon,
            center_latitude=grid_lat,
            center_longitude=grid_lon
        )
        
        heatmap.grids[grid_id] = grid
        return grid
    
    def _generate_grid_id(self, lat: float, lon: float) -> str:
        lat_int = int(round(lat * 1000))
        lon_int = int(round(lon * 1000))
        return f"G_{lat_int:+07d}_{lon_int:+08d}"
    
    def update_driver_location(
        self,
        driver_id: str,
        lat: float,
        lon: float,
        is_idle: bool = True,
        heatmap_id: Optional[str] = None
    ) -> None:
        with self._lock:
            hid = heatmap_id or self.default_heatmap_id
            heatmap = self.heatmaps.get(hid)
            
            if not heatmap:
                return
            
            for grid in heatmap.grids.values():
                for d_id in list(getattr(grid, '_driver_ids', set())):
                    if d_id == driver_id:
                        grid.driver_count -= 1
                        getattr(grid, '_driver_ids', set()).discard(driver_id)
                        break
            
            grid = self._get_or_create_grid(lat, lon, hid)
            
            if not hasattr(grid, '_driver_ids'):
                grid._driver_ids = set()
            
            if is_idle and driver_id not in grid._driver_ids:
                grid.driver_count += 1
                grid._driver_ids.add(driver_id)
            
            grid.last_updated = datetime.now()
    
    def record_order_request(
        self,
        lat: float,
        lon: float,
        heatmap_id: Optional[str] = None
    ) -> None:
        with self._lock:
            grid = self._get_or_create_grid(lat, lon, heatmap_id)
            grid.order_count += 1
            grid.last_updated = datetime.now()
    
    def record_pending_order(
        self,
        lat: float,
        lon: float,
        heatmap_id: Optional[str] = None
    ) -> None:
        with self._lock:
            grid = self._get_or_create_grid(lat, lon, heatmap_id)
            grid.pending_orders += 1
            grid.last_updated = datetime.now()
    
    def remove_pending_order(
        self,
        lat: float,
        lon: float,
        heatmap_id: Optional[str] = None
    ) -> None:
        with self._lock:
            grid = self._get_or_create_grid(lat, lon, heatmap_id)
            if grid.pending_orders > 0:
                grid.pending_orders -= 1
            grid.last_updated = datetime.now()
    
    def get_hot_areas(
        self,
        min_score: float = 1.5,
        heatmap_id: Optional[str] = None
    ) -> List[Dict]:
        with self._lock:
            hid = heatmap_id or self.default_heatmap_id
            heatmap = self.heatmaps.get(hid)
            
            if not heatmap:
                return []
            
            hot_areas = heatmap.get_hot_areas(min_score)
            return [area.to_dict() for area in hot_areas]
    
    def get_driver_recommendation(
        self,
        driver_lat: float,
        driver_lon: float,
        heatmap_id: Optional[str] = None
    ) -> Optional[Dict]:
        with self._lock:
            hid = heatmap_id or self.default_heatmap_id
            heatmap = self.heatmaps.get(hid)
            
            if not heatmap:
                return None
            
            recommendation = heatmap.get_recommendation_for_driver(driver_lat, driver_lon)
            return recommendation
    
    def get_heatmap(
        self,
        heatmap_id: Optional[str] = None
    ) -> Optional[Dict]:
        with self._lock:
            hid = heatmap_id or self.default_heatmap_id
            heatmap = self.heatmaps.get(hid)
            
            if not heatmap:
                return None
            
            return heatmap.to_dict()
    
    def get_grid_for_point(
        self,
        lat: float,
        lon: float,
        heatmap_id: Optional[str] = None
    ) -> Optional[Dict]:
        with self._lock:
            hid = heatmap_id or self.default_heatmap_id
            heatmap = self.heatmaps.get(hid)
            
            if not heatmap:
                return None
            
            grid = heatmap.get_grid_for_point(lat, lon)
            return grid.to_dict() if grid else None
    
    def refresh_from_drivers_and_orders(
        self,
        drivers: Dict[str, Driver],
        orders: Dict[str, Order],
        heatmap_id: Optional[str] = None
    ) -> None:
        with self._lock:
            hid = heatmap_id or self.default_heatmap_id
            
            if hid in self.heatmaps:
                for grid in self.heatmaps[hid].grids.values():
                    grid.order_count = 0
                    grid.driver_count = 0
                    grid.pending_orders = 0
                    if hasattr(grid, '_driver_ids'):
                        grid._driver_ids.clear()
            
            for driver_id, driver in drivers.items():
                is_idle = driver.status == DriverStatus.IDLE and not driver.under_review
                self.update_driver_location(
                    driver_id=driver_id,
                    lat=driver.latitude,
                    lon=driver.longitude,
                    is_idle=is_idle,
                    heatmap_id=hid
                )
            
            for order_id, order in orders.items():
                if order.status in [OrderStatus.PENDING, OrderStatus.IN_GRAB, OrderStatus.ASSIGNED]:
                    self.record_order_request(
                        lat=order.pickup_latitude,
                        lon=order.pickup_longitude,
                        heatmap_id=hid
                    )
                    
                    if order.status in [OrderStatus.PENDING, OrderStatus.IN_GRAB]:
                        self.record_pending_order(
                            lat=order.pickup_latitude,
                            lon=order.pickup_longitude,
                            heatmap_id=hid
                        )
            
            if hid in self.heatmaps:
                self.heatmaps[hid].last_refreshed = datetime.now()
    
    def get_intensity_color(self, intensity_level: str) -> str:
        colors = {
            'low': '#00FF00',
            'medium': '#FFFF00',
            'high': '#FFA500',
            'very_high': '#FF0000'
        }
        return colors.get(intensity_level, '#00FF00')
    
    def get_stats(self) -> Dict:
        with self._lock:
            total_grids = sum(len(h.grids) for h in self.heatmaps.values())
            hot_areas = self.get_hot_areas()
            
            return {
                'heatmap_count': len(self.heatmaps),
                'total_grids': total_grids,
                'hot_areas_count': len(hot_areas),
                'grid_size_km': self.grid_size_km,
                'hot_areas': hot_areas[:5]
            }
