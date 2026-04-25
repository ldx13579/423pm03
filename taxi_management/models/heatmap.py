from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math


@dataclass
class HeatmapGrid:
    grid_id: str
    min_latitude: float
    max_latitude: float
    min_longitude: float
    max_longitude: float
    center_latitude: float
    center_longitude: float
    order_count: int = 0
    driver_count: int = 0
    pending_orders: int = 0
    last_updated: datetime = field(default_factory=datetime.now)
    
    def get_density_score(self) -> float:
        if self.driver_count == 0:
            return float('inf') if self.order_count > 0 else 0
        return self.order_count / self.driver_count
    
    def get_intensity_level(self) -> str:
        score = self.get_density_score()
        if score == 0:
            return "low"
        elif score <= 1:
            return "medium"
        elif score <= 2:
            return "high"
        else:
            return "very_high"
    
    def contains_point(self, lat: float, lon: float) -> bool:
        return (self.min_latitude <= lat <= self.max_latitude and
                self.min_longitude <= lon <= self.max_longitude)
    
    def to_dict(self) -> Dict:
        return {
            'grid_id': self.grid_id,
            'bounds': {
                'min_lat': self.min_latitude,
                'max_lat': self.max_latitude,
                'min_lon': self.min_longitude,
                'max_lon': self.max_longitude
            },
            'center': {
                'lat': self.center_latitude,
                'lon': self.center_longitude
            },
            'metrics': {
                'order_count': self.order_count,
                'driver_count': self.driver_count,
                'pending_orders': self.pending_orders,
                'density_score': round(self.get_density_score(), 2),
                'intensity_level': self.get_intensity_level()
            },
            'last_updated': self.last_updated.strftime('%Y-%m-%d %H:%M:%S')
        }


@dataclass
class Heatmap:
    heatmap_id: str
    grid_size_km: float = 1.0
    grids: Dict[str, HeatmapGrid] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    last_refreshed: Optional[datetime] = None
    
    def get_grid_for_point(self, lat: float, lon: float) -> Optional[HeatmapGrid]:
        for grid in self.grids.values():
            if grid.contains_point(lat, lon):
                return grid
        return None
    
    def get_hot_areas(self, min_score: float = 1.5) -> List[HeatmapGrid]:
        hot_areas = [
            grid for grid in self.grids.values()
            if grid.get_density_score() >= min_score and grid.order_count > 0
        ]
        hot_areas.sort(key=lambda g: g.get_density_score(), reverse=True)
        return hot_areas
    
    def get_cold_areas(self, max_score: float = 0.5) -> List[HeatmapGrid]:
        cold_areas = [
            grid for grid in self.grids.values()
            if grid.get_density_score() <= max_score and grid.driver_count > 0
        ]
        return cold_areas
    
    def get_recommendation_for_driver(self, driver_lat: float, driver_lon: float) -> Optional[Dict]:
        hot_areas = self.get_hot_areas()
        
        if not hot_areas:
            return None
        
        recommendations = []
        for grid in hot_areas:
            distance = self._calculate_distance(
                driver_lat, driver_lon,
                grid.center_latitude, grid.center_longitude
            )
            
            score = grid.get_density_score() / (distance + 0.1)
            
            recommendations.append({
                'grid': grid,
                'distance_km': round(distance, 2),
                'recommendation_score': round(score, 2)
            })
        
        recommendations.sort(key=lambda r: r['recommendation_score'], reverse=True)
        
        if recommendations:
            best = recommendations[0]
            return {
                'recommended_grid': best['grid'].to_dict(),
                'distance_km': best['distance_km'],
                'nearby_orders': best['grid'].order_count,
                'nearby_drivers': best['grid'].driver_count,
                'intensity': best['grid'].get_intensity_level(),
                'alternatives': [r['grid'].to_dict() for r in recommendations[1:3]]
            }
        
        return None
    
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
            'heatmap_id': self.heatmap_id,
            'grid_size_km': self.grid_size_km,
            'grid_count': len(self.grids),
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'last_refreshed': self.last_refreshed.strftime('%Y-%m-%d %H:%M:%S') if self.last_refreshed else None,
            'hot_areas_count': len(self.get_hot_areas()),
            'grids': [grid.to_dict() for grid in self.grids.values()]
        }
