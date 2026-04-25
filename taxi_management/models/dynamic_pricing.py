from enum import Enum
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math


class SurgeLevel(Enum):
    NORMAL = "normal"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"
    EXTREME = "extreme"


@dataclass
class SurgeZone:
    zone_id: str
    center_latitude: float
    center_longitude: float
    radius_km: float
    surge_multiplier: float
    surge_level: SurgeLevel
    reason: str = ""
    effective_from: datetime = field(default_factory=datetime.now)
    effective_until: Optional[datetime] = None
    demand_ratio: float = 1.0
    total_orders: int = 0
    available_drivers: int = 0
    
    def is_active(self) -> bool:
        now = datetime.now()
        if self.effective_from > now:
            return False
        if self.effective_until and self.effective_until < now:
            return False
        return True
    
    def contains_point(self, lat: float, lon: float) -> bool:
        distance = self._calculate_distance(
            self.center_latitude, self.center_longitude,
            lat, lon
        )
        return distance <= self.radius_km
    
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
            'zone_id': self.zone_id,
            'center': {
                'latitude': self.center_latitude,
                'longitude': self.center_longitude
            },
            'radius_km': self.radius_km,
            'surge_multiplier': round(self.surge_multiplier, 2),
            'surge_level': self.surge_level.value,
            'reason': self.reason,
            'effective_period': {
                'from': self.effective_from.strftime('%Y-%m-%d %H:%M:%S'),
                'until': self.effective_until.strftime('%Y-%m-%d %H:%M:%S') if self.effective_until else None
            },
            'is_active': self.is_active(),
            'demand_metrics': {
                'demand_ratio': round(self.demand_ratio, 2),
                'total_orders': self.total_orders,
                'available_drivers': self.available_drivers
            }
        }


@dataclass
class PricingAdjustment:
    adjustment_id: str
    base_rate_multiplier: float = 1.0
    per_km_multiplier: float = 1.0
    per_min_multiplier: float = 1.0
    minimum_fare_multiplier: float = 1.0
    surge_zone_id: Optional[str] = None
    reason: str = ""
    effective_from: datetime = field(default_factory=datetime.now)
    effective_until: Optional[datetime] = None
    
    def get_adjusted_rate(
        self,
        base_rate: float,
        per_km_rate: float,
        per_min_rate: float
    ) -> Dict:
        return {
            'base_rate': base_rate * self.base_rate_multiplier,
            'per_km_rate': per_km_rate * self.per_km_multiplier,
            'per_min_rate': per_min_rate * self.per_min_multiplier
        }
    
    def is_active(self) -> bool:
        now = datetime.now()
        if self.effective_from > now:
            return False
        if self.effective_until and self.effective_until < now:
            return False
        return True
    
    def to_dict(self) -> Dict:
        return {
            'adjustment_id': self.adjustment_id,
            'multipliers': {
                'base_rate': round(self.base_rate_multiplier, 2),
                'per_km': round(self.per_km_multiplier, 2),
                'per_min': round(self.per_min_multiplier, 2),
                'minimum_fare': round(self.minimum_fare_multiplier, 2)
            },
            'surge_zone_id': self.surge_zone_id,
            'reason': self.reason,
            'effective_period': {
                'from': self.effective_from.strftime('%Y-%m-%d %H:%M:%S'),
                'until': self.effective_until.strftime('%Y-%m-%d %H:%M:%S') if self.effective_until else None
            },
            'is_active': self.is_active()
        }


@dataclass
class DemandMetrics:
    region_id: str
    timestamp: datetime = field(default_factory=datetime.now)
    pending_orders: int = 0
    available_drivers: int = 0
    completed_orders_last_hour: int = 0
    avg_acceptance_time_seconds: float = 0.0
    avg_pickup_time_minutes: float = 0.0
    
    def get_demand_ratio(self) -> float:
        if self.available_drivers == 0:
            return float('inf') if self.pending_orders > 0 else 0
        return self.pending_orders / self.available_drivers
    
    def get_surge_level(self) -> SurgeLevel:
        ratio = self.get_demand_ratio()
        
        if ratio <= 0.5:
            return SurgeLevel.LOW
        elif ratio <= 1.0:
            return SurgeLevel.NORMAL
        elif ratio <= 2.0:
            return SurgeLevel.MEDIUM
        elif ratio <= 3.0:
            return SurgeLevel.HIGH
        elif ratio <= 5.0:
            return SurgeLevel.VERY_HIGH
        else:
            return SurgeLevel.EXTREME
    
    def get_recommended_multiplier(self) -> float:
        level = self.get_surge_level()
        
        multipliers = {
            SurgeLevel.LOW: 0.9,
            SurgeLevel.NORMAL: 1.0,
            SurgeLevel.MEDIUM: 1.3,
            SurgeLevel.HIGH: 1.6,
            SurgeLevel.VERY_HIGH: 2.0,
            SurgeLevel.EXTREME: 2.5
        }
        
        return multipliers.get(level, 1.0)
    
    def to_dict(self) -> Dict:
        return {
            'region_id': self.region_id,
            'timestamp': self.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            'metrics': {
                'pending_orders': self.pending_orders,
                'available_drivers': self.available_drivers,
                'completed_orders_last_hour': self.completed_orders_last_hour,
                'avg_acceptance_time_seconds': round(self.avg_acceptance_time_seconds, 1),
                'avg_pickup_time_minutes': round(self.avg_pickup_time_minutes, 1)
            },
            'analysis': {
                'demand_ratio': round(self.get_demand_ratio(), 2),
                'surge_level': self.get_surge_level().value,
                'recommended_multiplier': round(self.get_recommended_multiplier(), 2)
            }
        }
