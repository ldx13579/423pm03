from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional, List
import uuid


class DriverStatus(Enum):
    OFFLINE = "offline"
    ONLINE = "online"
    AVAILABLE = "available"
    ON_RIDE = "on_ride"


class OrderStatus(Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class DispatchMode(Enum):
    NEAREST = "nearest"
    QUEUE = "queue"
    GRAB = "grab"


@dataclass
class Location:
    latitude: float
    longitude: float
    timestamp: datetime = field(default_factory=datetime.now)

    def distance_to(self, other: "Location") -> float:
        import math
        lat1, lon1 = math.radians(self.latitude), math.radians(self.longitude)
        lat2, lon2 = math.radians(other.latitude), math.radians(other.longitude)
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        c = 2 * math.asin(math.sqrt(a))
        radius = 6371.0
        return c * radius


@dataclass
class Driver:
    driver_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    phone: str = ""
    license_plate: str = ""
    vehicle_model: str = ""
    status: DriverStatus = DriverStatus.OFFLINE
    current_location: Optional[Location] = None
    rating: float = 5.0
    total_rides: int = 0
    online_start_time: Optional[datetime] = None
    total_online_time: timedelta = field(default_factory=timedelta)

    def go_online(self, location: Location) -> None:
        self.status = DriverStatus.AVAILABLE
        self.current_location = location
        self.online_start_time = datetime.now()

    def go_offline(self) -> None:
        if self.online_start_time:
            self.total_online_time += datetime.now() - self.online_start_time
            self.online_start_time = None
        self.status = DriverStatus.OFFLINE

    def start_ride(self) -> None:
        self.status = DriverStatus.ON_RIDE

    def end_ride(self, rating: float) -> None:
        self.status = DriverStatus.AVAILABLE
        self.total_rides += 1
        self.rating = ((self.rating * (self.total_rides - 1)) + rating) / self.total_rides


@dataclass
class Passenger:
    passenger_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    phone: str = ""


@dataclass
class GPSPoint:
    location: Location
    order_id: str
    sequence: int


@dataclass
class Surcharge:
    name: str
    amount: float
    description: str = ""


@dataclass
class Order:
    order_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    passenger_id: str = ""
    driver_id: Optional[str] = None
    pickup_location: Optional[Location] = None
    dropoff_location: Optional[Location] = None
    status: OrderStatus = OrderStatus.PENDING
    create_time: datetime = field(default_factory=datetime.now)
    accept_time: Optional[datetime] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    gps_trajectory: List[GPSPoint] = field(default_factory=list)
    distance: float = 0.0
    duration: float = 0.0
    base_fare: float = 0.0
    distance_fare: float = 0.0
    time_fare: float = 0.0
    surcharges: List[Surcharge] = field(default_factory=list)
    total_fare: float = 0.0
    platform_fee: float = 0.0
    rating: Optional[int] = None
    review: str = ""
    complaint: str = ""
    has_complaint: bool = False
    complaint_verified: bool = False


@dataclass
class DriverStatistics:
    driver_id: str
    period: str
    start_date: datetime
    end_date: datetime
    online_time: timedelta
    total_rides: int
    total_revenue: float
    platform_fees: float
    driver_earnings: float
    average_rating: float


@dataclass
class ComplaintReview:
    complaint_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    order_id: str = ""
    driver_id: str = ""
    passenger_id: str = ""
    complaint_text: str = ""
    rating: int = 0
    review_time: datetime = field(default_factory=datetime.now)
    status: str = "pending"
    reviewer: Optional[str] = None
    resolution: str = ""
