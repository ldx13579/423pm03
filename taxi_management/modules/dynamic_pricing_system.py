from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import math
import threading
import uuid

from ..models import (
    SurgeZone, SurgeLevel,
    PricingAdjustment, DemandMetrics,
    Order, OrderStatus, Driver, DriverStatus
)


class DynamicPricingSystem:
    def __init__(self):
        self.surge_zones: Dict[str, SurgeZone] = {}
        self.active_adjustments: Dict[str, PricingAdjustment] = {}
        self.historical_adjustments: List[PricingAdjustment] = []
        self.demand_metrics_history: Dict[str, List[DemandMetrics]] = {}
        
        self.base_rate: float = 10.0
        self.per_km_rate: float = 2.5
        self.per_min_rate: float = 0.5
        
        self.min_multiplier: float = 0.8
        self.max_multiplier: float = 3.0
        self.surge_cooldown_minutes: int = 15
        
        self._lock = threading.RLock()
        self._init_default_surge_levels()
    
    def _init_default_surge_levels(self) -> None:
        self.surge_level_multipliers = {
            SurgeLevel.LOW: 0.9,
            SurgeLevel.NORMAL: 1.0,
            SurgeLevel.MEDIUM: 1.3,
            SurgeLevel.HIGH: 1.6,
            SurgeLevel.VERY_HIGH: 2.0,
            SurgeLevel.EXTREME: 2.5
        }
        
        self.surge_level_names = {
            SurgeLevel.LOW: "低谷",
            SurgeLevel.NORMAL: "正常",
            SurgeLevel.MEDIUM: "中高峰",
            SurgeLevel.HIGH: "高峰",
            SurgeLevel.VERY_HIGH: "特高峰",
            SurgeLevel.EXTREME: "极高峰"
        }
    
    def calculate_demand_metrics(
        self,
        region_id: str,
        pending_orders: int,
        available_drivers: int,
        completed_orders_last_hour: int = 0,
        avg_acceptance_time_seconds: float = 0.0,
        avg_pickup_time_minutes: float = 0.0
    ) -> DemandMetrics:
        with self._lock:
            metrics = DemandMetrics(
                region_id=region_id,
                pending_orders=pending_orders,
                available_drivers=available_drivers,
                completed_orders_last_hour=completed_orders_last_hour,
                avg_acceptance_time_seconds=avg_acceptance_time_seconds,
                avg_pickup_time_minutes=avg_pickup_time_minutes
            )
            
            if region_id not in self.demand_metrics_history:
                self.demand_metrics_history[region_id] = []
            
            self.demand_metrics_history[region_id].append(metrics)
            
            if len(self.demand_metrics_history[region_id]) > 100:
                self.demand_metrics_history[region_id] = self.demand_metrics_history[region_id][-100:]
            
            return metrics
    
    def get_surge_multiplier_for_region(
        self,
        region_id: str,
        pending_orders: int,
        available_drivers: int
    ) -> Tuple[float, SurgeLevel, str]:
        with self._lock:
            for zone in self.surge_zones.values():
                if zone.contains_point(0, 0):
                    continue
            
            demand_ratio = 0.0
            if available_drivers > 0:
                demand_ratio = pending_orders / available_drivers
            elif pending_orders > 0:
                demand_ratio = float('inf')
            
            surge_level = self._calculate_surge_level(demand_ratio)
            multiplier = self.surge_level_multipliers[surge_level]
            level_name = self.surge_level_names[surge_level]
            
            multiplier = max(self.min_multiplier, min(self.max_multiplier, multiplier))
            
            return multiplier, surge_level, level_name
    
    def _calculate_surge_level(self, demand_ratio: float) -> SurgeLevel:
        if demand_ratio <= 0.5:
            return SurgeLevel.LOW
        elif demand_ratio <= 1.0:
            return SurgeLevel.NORMAL
        elif demand_ratio <= 2.0:
            return SurgeLevel.MEDIUM
        elif demand_ratio <= 3.0:
            return SurgeLevel.HIGH
        elif demand_ratio <= 5.0:
            return SurgeLevel.VERY_HIGH
        else:
            return SurgeLevel.EXTREME
    
    def create_surge_zone(
        self,
        center_lat: float,
        center_lon: float,
        radius_km: float,
        surge_multiplier: float,
        reason: str = "",
        duration_minutes: int = 60
    ) -> SurgeZone:
        with self._lock:
            zone_id = f"SZ_{uuid.uuid4().hex[:8]}"
            
            effective_from = datetime.now()
            effective_until = effective_from + timedelta(minutes=duration_minutes)
            
            surge_level = SurgeLevel.NORMAL
            for level, multiplier in self.surge_level_multipliers.items():
                if abs(surge_multiplier - multiplier) < 0.1:
                    surge_level = level
                    break
            
            zone = SurgeZone(
                zone_id=zone_id,
                center_latitude=center_lat,
                center_longitude=center_lon,
                radius_km=radius_km,
                surge_multiplier=surge_multiplier,
                surge_level=surge_level,
                reason=reason,
                effective_from=effective_from,
                effective_until=effective_until
            )
            
            self.surge_zones[zone_id] = zone
            return zone
    
    def get_surge_zone_for_location(
        self,
        lat: float,
        lon: float
    ) -> Optional[SurgeZone]:
        with self._lock:
            active_zones = [
                z for z in self.surge_zones.values()
                if z.is_active()
            ]
            
            for zone in active_zones:
                if zone.contains_point(lat, lon):
                    return zone
            
            return None
    
    def get_pricing_adjustment_for_location(
        self,
        lat: float,
        lon: float,
        pending_orders: int = 0,
        available_drivers: int = 0
    ) -> PricingAdjustment:
        with self._lock:
            adjustment_id = f"PA_{uuid.uuid4().hex[:8]}"
            
            base_multiplier = 1.0
            surge_zone = None
            reason = "基于供需关系动态调整"
            
            zone = self.get_surge_zone_for_location(lat, lon)
            if zone:
                base_multiplier = zone.surge_multiplier
                surge_zone = zone.zone_id
                reason = f"高峰区域加价: {zone.reason}"
            else:
                if available_drivers > 0 or pending_orders > 0:
                    demand_multiplier, surge_level, level_name = self.get_surge_multiplier_for_region(
                        "default", pending_orders, available_drivers
                    )
                    base_multiplier = demand_multiplier
                    
                    if surge_level != SurgeLevel.NORMAL:
                        reason = f"{level_name}动态调价"
            
            adjustment = PricingAdjustment(
                adjustment_id=adjustment_id,
                base_rate_multiplier=base_multiplier,
                per_km_multiplier=base_multiplier,
                per_min_multiplier=base_multiplier,
                minimum_fare_multiplier=base_multiplier,
                surge_zone_id=surge_zone,
                reason=reason
            )
            
            self.active_adjustments[adjustment_id] = adjustment
            
            return adjustment
    
    def calculate_fare_with_surge(
        self,
        distance_km: float,
        duration_minutes: float,
        pickup_lat: float = 0.0,
        pickup_lon: float = 0.0,
        pending_orders: int = 0,
        available_drivers: int = 0,
        additional_surcharges: float = 0.0
    ) -> Dict:
        with self._lock:
            adjustment = self.get_pricing_adjustment_for_location(
                pickup_lat, pickup_lon, pending_orders, available_drivers
            )
            
            adjusted_base = self.base_rate * adjustment.base_rate_multiplier
            adjusted_per_km = self.per_km_rate * adjustment.per_km_multiplier
            adjusted_per_min = self.per_min_rate * adjustment.per_min_multiplier
            
            base_fare = adjusted_base
            distance_fare = distance_km * adjusted_per_km
            time_fare = duration_minutes * adjusted_per_min
            
            subtotal = base_fare + distance_fare + time_fare
            total_fare = subtotal + additional_surcharges
            
            original_base = self.base_rate
            original_distance = distance_km * self.per_km_rate
            original_time = duration_minutes * self.per_min_rate
            original_total = original_base + original_distance + original_time + additional_surcharges
            
            surge_amount = total_fare - original_total
            
            return {
                'pricing_adjustment': adjustment.to_dict(),
                'original_fare': {
                    'base': round(original_base, 2),
                    'distance': round(original_distance, 2),
                    'time': round(original_time, 2),
                    'total': round(original_total, 2)
                },
                'adjusted_fare': {
                    'base': round(base_fare, 2),
                    'distance': round(distance_fare, 2),
                    'time': round(time_fare, 2),
                    'surcharges': round(additional_surcharges, 2),
                    'subtotal': round(subtotal, 2),
                    'total': round(total_fare, 2)
                },
                'surge_breakdown': {
                    'amount': round(surge_amount, 2),
                    'multiplier': round(adjustment.base_rate_multiplier, 2),
                    'reason': adjustment.reason
                },
                'is_surge_pricing': adjustment.base_rate_multiplier != 1.0
            }
    
    def deactivate_surge_zone(self, zone_id: str) -> bool:
        with self._lock:
            if zone_id not in self.surge_zones:
                return False
            
            zone = self.surge_zones[zone_id]
            zone.effective_until = datetime.now()
            return True
    
    def get_active_surge_zones(self) -> List[SurgeZone]:
        with self._lock:
            return [
                z for z in self.surge_zones.values()
                if z.is_active()
            ]
    
    def get_recent_demand_metrics(
        self,
        region_id: str,
        hours: int = 1
    ) -> List[DemandMetrics]:
        with self._lock:
            if region_id not in self.demand_metrics_history:
                return []
            
            cutoff_time = datetime.now() - timedelta(hours=hours)
            
            return [
                m for m in self.demand_metrics_history[region_id]
                if m.timestamp >= cutoff_time
            ]
    
    def update_base_pricing(
        self,
        base_rate: Optional[float] = None,
        per_km_rate: Optional[float] = None,
        per_min_rate: Optional[float] = None
    ) -> None:
        with self._lock:
            if base_rate is not None:
                self.base_rate = base_rate
            if per_km_rate is not None:
                self.per_km_rate = per_km_rate
            if per_min_rate is not None:
                self.per_min_rate = per_min_rate
    
    def get_surge_level_name(self, level: SurgeLevel) -> str:
        return self.surge_level_names.get(level, "未知")
    
    def get_stats(self) -> Dict:
        with self._lock:
            active_zones = self.get_active_surge_zones()
            
            surge_counts = {}
            for zone in self.surge_zones.values():
                level = zone.surge_level.value
                surge_counts[level] = surge_counts.get(level, 0) + 1
            
            return {
                'base_pricing': {
                    'base_rate': self.base_rate,
                    'per_km_rate': self.per_km_rate,
                    'per_min_rate': self.per_min_rate
                },
                'active_surge_zones': len(active_zones),
                'total_surge_zones': len(self.surge_zones),
                'surge_zones_by_level': surge_counts,
                'multiplier_range': {
                    'min': self.min_multiplier,
                    'max': self.max_multiplier
                },
                'regions_tracked': len(self.demand_metrics_history)
            }
    
    def check_and_trigger_surge(
        self,
        lat: float,
        lon: float,
        pending_orders: int,
        available_drivers: int,
        radius_km: float = 2.0
    ) -> Optional[SurgeZone]:
        with self._lock:
            demand_ratio = 0.0
            if available_drivers > 0:
                demand_ratio = pending_orders / available_drivers
            elif pending_orders > 0:
                demand_ratio = float('inf')
            
            surge_level = self._calculate_surge_level(demand_ratio)
            
            existing_zone = None
            for zone in self.surge_zones.values():
                if zone.is_active() and zone.contains_point(lat, lon):
                    existing_zone = zone
                    break
            
            if surge_level == SurgeLevel.NORMAL:
                if existing_zone:
                    print(f"\n📊 区域供需恢复正常，取消加价区域: {existing_zone.zone_id}")
                    existing_zone.effective_until = datetime.now()
                return None
            
            if existing_zone:
                if existing_zone.surge_level == surge_level:
                    remaining_time = (existing_zone.effective_until - datetime.now()).total_seconds() / 60 if existing_zone.effective_until else 0
                    if remaining_time < 5:
                        existing_zone.effective_until = datetime.now() + timedelta(minutes=30)
                        print(f"\n📊 延长加价区域: {existing_zone.zone_id}, 当前等级: {self.surge_level_names[surge_level]}")
                    return existing_zone
                else:
                    print(f"\n📊 更新加价等级: {self.surge_level_names[existing_zone.surge_level]} -> {self.surge_level_names[surge_level]}")
                    existing_zone.surge_level = surge_level
                    existing_zone.surge_multiplier = self.surge_level_multipliers[surge_level]
                    existing_zone.demand_ratio = demand_ratio
                    existing_zone.total_orders = pending_orders
                    existing_zone.available_drivers = available_drivers
                    if existing_zone.effective_until:
                        existing_zone.effective_until = datetime.now() + timedelta(minutes=30)
                    return existing_zone
            
            zone_id = f"AUTO_{uuid.uuid4().hex[:8]}"
            multiplier = self.surge_level_multipliers[surge_level]
            
            reason = f"自动触发: 供需比 {demand_ratio:.1f}"
            if surge_level == SurgeLevel.EXTREME:
                reason = f"极高峰自动触发: 供需严重失衡 ({pending_orders}订单/{available_drivers}司机)"
            elif surge_level == SurgeLevel.VERY_HIGH:
                reason = f"特高峰自动触发: 高需求区域"
            elif surge_level == SurgeLevel.HIGH:
                reason = f"高峰自动触发: 需求大于供给"
            elif surge_level == SurgeLevel.MEDIUM:
                reason = f"中高峰自动触发: 需求开始增加"
            elif surge_level == SurgeLevel.LOW:
                reason = f"低谷自动触发: 供给大于需求"
            
            effective_from = datetime.now()
            effective_until = effective_from + timedelta(minutes=30)
            
            zone = SurgeZone(
                zone_id=zone_id,
                center_latitude=lat,
                center_longitude=lon,
                radius_km=radius_km,
                surge_multiplier=multiplier,
                surge_level=surge_level,
                reason=reason,
                effective_from=effective_from,
                effective_until=effective_until
            )
            zone.demand_ratio = demand_ratio
            zone.total_orders = pending_orders
            zone.available_drivers = available_drivers
            
            self.surge_zones[zone_id] = zone
            
            level_name = self.surge_level_names[surge_level]
            print(f"\n{'='*60}")
            print(f"📊 自动触发动态调价 - {level_name}")
            print(f"{'='*60}")
            print(f"区域ID: {zone_id}")
            print(f"中心位置: 纬度 {lat:.4f}, 经度 {lon:.4f}")
            print(f"覆盖半径: {radius_km}公里")
            print(f"加价倍数: {multiplier}x")
            print(f"供需比: {demand_ratio:.1f}订单/司机")
            print(f"订单数: {pending_orders}, 空闲司机: {available_drivers}")
            print(f"有效期: {effective_from.strftime('%H:%M:%S')} - {effective_until.strftime('%H:%M:%S')}")
            print(f"原因: {reason}")
            print(f"{'='*60}\n")
            
            return zone
    
    def check_all_regions_for_surge(
        self,
        heatmap_grids: List,
        drivers: Dict[str, Driver],
        orders: Dict[str, Order]
    ) -> List[SurgeZone]:
        with self._lock:
            triggered_zones = []
            
            for grid in heatmap_grids:
                pending_orders = grid.order_count if hasattr(grid, 'order_count') else 0
                available_drivers = grid.driver_count if hasattr(grid, 'driver_count') else 0
                
                if pending_orders == 0 and available_drivers == 0:
                    continue
                
                if pending_orders < 3 and available_drivers >= 2:
                    continue
                
                demand_ratio = 0.0
                if available_drivers > 0:
                    demand_ratio = pending_orders / available_drivers
                elif pending_orders > 0:
                    demand_ratio = float('inf')
                
                if demand_ratio <= 1.0 and demand_ratio >= 0.5:
                    continue
                
                zone = self.check_and_trigger_surge(
                    lat=grid.center_latitude if hasattr(grid, 'center_latitude') else 0,
                    lon=grid.center_longitude if hasattr(grid, 'center_longitude') else 0,
                    pending_orders=pending_orders,
                    available_drivers=available_drivers
                )
                
                if zone:
                    triggered_zones.append(zone)
            
            return triggered_zones
    
    def deactivate_expired_zones(self) -> int:
        with self._lock:
            deactivated = 0
            now = datetime.now()
            
            for zone_id, zone in list(self.surge_zones.items()):
                if zone.is_active():
                    continue
                
                if zone.effective_until and (now - zone.effective_until).total_seconds() > 3600:
                    continue
                
                deactivated += 1
            
            return deactivated
    
    def get_surge_multiplier_for_point(
        self,
        lat: float,
        lon: float
    ) -> Tuple[float, SurgeLevel, str, Optional[SurgeZone]]:
        with self._lock:
            zone = self.get_surge_zone_for_location(lat, lon)
            
            if zone:
                return (
                    zone.surge_multiplier,
                    zone.surge_level,
                    self.surge_level_names[zone.surge_level],
                    zone
                )
            
            return 1.0, SurgeLevel.NORMAL, "正常", None
