from enum import Enum
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import math
import uuid

from ..models import Driver, Order, OrderStatus


class SettlementPeriod(Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class DriverDailyStats:
    def __init__(self, driver_id: str, date: datetime):
        self.driver_id = driver_id
        self.date = date.date()
        self.online_time: timedelta = timedelta()
        self.orders_completed: int = 0
        self.orders_cancelled: int = 0
        self.total_revenue: float = 0.0
        self.total_platform_fees: float = 0.0
        self.driver_earnings: float = 0.0
        self.total_distance: float = 0.0
        self.total_duration: float = 0.0
        self.average_rating: float = 5.0
        self.order_ids: List[str] = []
    
    def add_order(self, order: Order) -> None:
        if order.status == OrderStatus.COMPLETED:
            self.orders_completed += 1
            self.total_revenue += order.total_fare
            self.total_platform_fees += order.platform_fee
            self.driver_earnings += order.driver_earnings
            self.total_distance += order.distance
            self.total_duration += order.duration
            self.order_ids.append(order.order_id)
        elif order.status == OrderStatus.CANCELLED:
            self.orders_cancelled += 1
    
    def to_dict(self) -> Dict:
        return {
            'driver_id': self.driver_id,
            'date': self.date.strftime('%Y-%m-%d'),
            'online_time': str(self.online_time).split('.')[0],
            'online_hours': round(self.online_time.total_seconds() / 3600, 2),
            'orders_completed': self.orders_completed,
            'orders_cancelled': self.orders_cancelled,
            'total_revenue': round(self.total_revenue, 2),
            'total_platform_fees': round(self.total_platform_fees, 2),
            'driver_earnings': round(self.driver_earnings, 2),
            'total_distance': round(self.total_distance, 2),
            'total_duration': round(self.total_duration, 2),
            'average_rating': round(self.average_rating, 2),
            'order_count': len(self.order_ids)
        }


class Settlement:
    def __init__(
        self,
        settlement_id: str,
        driver_id: str,
        period: SettlementPeriod,
        start_date: datetime,
        end_date: datetime
    ):
        self.settlement_id = settlement_id
        self.driver_id = driver_id
        self.period = period
        self.start_date = start_date.date()
        self.end_date = end_date.date()
        self.created_at = datetime.now()
        self.status: str = "pending"
        self.total_online_hours: float = 0.0
        self.total_orders: int = 0
        self.total_revenue: float = 0.0
        self.total_platform_fees: float = 0.0
        self.driver_earnings: float = 0.0
        self.paid_amount: float = 0.0
        self.paid_at: Optional[datetime] = None
        self.daily_stats: List[DriverDailyStats] = []
    
    def mark_paid(self, amount: float) -> None:
        self.status = "paid"
        self.paid_amount = amount
        self.paid_at = datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'settlement_id': self.settlement_id,
            'driver_id': self.driver_id,
            'period': self.period.value,
            'start_date': self.start_date.strftime('%Y-%m-%d'),
            'end_date': self.end_date.strftime('%Y-%m-%d'),
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'status': self.status,
            'total_online_hours': round(self.total_online_hours, 2),
            'total_orders': self.total_orders,
            'total_revenue': round(self.total_revenue, 2),
            'total_platform_fees': round(self.total_platform_fees, 2),
            'driver_earnings': round(self.driver_earnings, 2),
            'paid_amount': round(self.paid_amount, 2) if self.paid_amount else 0.0,
            'paid_at': self.paid_at.strftime('%Y-%m-%d %H:%M:%S') if self.paid_at else None,
            'daily_stats_count': len(self.daily_stats)
        }


class SettlementSystem:
    def __init__(self):
        self.settlements: Dict[str, Settlement] = {}
        self.daily_stats_store: Dict[str, Dict[str, DriverDailyStats]] = {}
        self.order_history: Dict[str, List[str]] = {}
    
    def record_daily_stats(
        self,
        driver: Driver,
        orders: List[Order]
    ) -> DriverDailyStats:
        today = datetime.now()
        date_key = today.strftime('%Y-%m-%d')
        
        stats = DriverDailyStats(driver.driver_id, today)
        
        stats.online_time = driver.get_total_online_time()
        
        for order in orders:
            stats.add_order(order)
        
        if driver.driver_id not in self.daily_stats_store:
            self.daily_stats_store[driver.driver_id] = {}
        
        self.daily_stats_store[driver.driver_id][date_key] = stats
        
        return stats
    
    def get_daily_stats(
        self,
        driver_id: str,
        date: Optional[datetime] = None
    ) -> Optional[DriverDailyStats]:
        if date is None:
            date = datetime.now()
        
        date_key = date.strftime('%Y-%m-%d')
        
        if driver_id not in self.daily_stats_store:
            return None
        
        return self.daily_stats_store[driver_id].get(date_key)
    
    def create_settlement(
        self,
        driver_id: str,
        period: SettlementPeriod,
        orders: List[Order],
        drivers: Dict[str, Driver]
    ) -> Optional[Settlement]:
        today = datetime.now()
        
        if period == SettlementPeriod.DAILY:
            start_date = today - timedelta(days=1)
            end_date = today
        elif period == SettlementPeriod.WEEKLY:
            start_date = today - timedelta(weeks=1)
            end_date = today
        elif period == SettlementPeriod.MONTHLY:
            start_date = today - timedelta(days=30)
            end_date = today
        else:
            return None
        
        settlement_id = str(uuid.uuid4())[:8]
        settlement = Settlement(
            settlement_id=settlement_id,
            driver_id=driver_id,
            period=period,
            start_date=start_date,
            end_date=end_date
        )
        
        driver_orders = [
            o for o in orders
            if o.driver_id == driver_id and o.status == OrderStatus.COMPLETED
        ]
        
        for order in driver_orders:
            if order.dropped_off_at:
                order_date = order.dropped_off_at.date()
                if start_date.date() <= order_date <= end_date.date():
                    settlement.total_orders += 1
                    settlement.total_revenue += order.total_fare
                    settlement.total_platform_fees += order.platform_fee
                    settlement.driver_earnings += order.driver_earnings
        
        if driver_id in drivers:
            driver = drivers[driver_id]
            settlement.total_online_hours = driver.get_total_online_time().total_seconds() / 3600
        
        self.settlements[settlement_id] = settlement
        
        return settlement
    
    def get_settlement(self, settlement_id: str) -> Optional[Settlement]:
        return self.settlements.get(settlement_id)
    
    def get_settlements_by_driver(self, driver_id: str) -> List[Settlement]:
        return [
            s for s in self.settlements.values()
            if s.driver_id == driver_id
        ]
    
    def get_pending_settlements(self) -> List[Settlement]:
        return [
            s for s in self.settlements.values()
            if s.status == "pending"
        ]
    
    def mark_settlement_paid(self, settlement_id: str, amount: Optional[float] = None) -> bool:
        if settlement_id not in self.settlements:
            return False
        
        settlement = self.settlements[settlement_id]
        pay_amount = amount if amount is not None else settlement.driver_earnings
        settlement.mark_paid(pay_amount)
        return True
    
    def generate_driver_report(
        self,
        driver_id: str,
        drivers: Dict[str, Driver],
        orders: List[Order],
        period_days: int = 30
    ) -> Dict:
        driver_orders = [
            o for o in orders
            if o.driver_id == driver_id and o.status == OrderStatus.COMPLETED
        ]
        
        cutoff_date = datetime.now() - timedelta(days=period_days)
        recent_orders = [
            o for o in driver_orders
            if o.dropped_off_at and o.dropped_off_at >= cutoff_date
        ]
        
        total_revenue = sum(o.total_fare for o in recent_orders)
        total_platform_fees = sum(o.platform_fee for o in recent_orders)
        total_earnings = sum(o.driver_earnings for o in recent_orders)
        total_distance = sum(o.distance for o in recent_orders)
        total_duration = sum(o.duration for o in recent_orders)
        
        average_fare = total_revenue / len(recent_orders) if recent_orders else 0
        average_distance = total_distance / len(recent_orders) if recent_orders else 0
        average_duration = total_duration / len(recent_orders) if recent_orders else 0
        
        driver = drivers.get(driver_id)
        rating = driver.rating if driver else 5.0
        
        return {
            'driver_id': driver_id,
            'driver_name': driver.name if driver else 'Unknown',
            'report_period_days': period_days,
            'total_orders': len(recent_orders),
            'total_revenue': round(total_revenue, 2),
            'total_platform_fees': round(total_platform_fees, 2),
            'driver_earnings': round(total_earnings, 2),
            'total_distance': round(total_distance, 2),
            'total_duration': round(total_duration, 2),
            'average_fare': round(average_fare, 2),
            'average_distance': round(average_distance, 2),
            'average_duration': round(average_duration, 2),
            'current_rating': round(rating, 2),
            'completion_rate': 100.0
        }
    
    def get_all_settlements(self) -> List[Dict]:
        return [s.to_dict() for s in self.settlements.values()]
