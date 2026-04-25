from enum import Enum
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


class EmergencyType(Enum):
    ACCIDENT = "accident"
    MEDICAL = "medical"
    HARASSMENT = "harassment"
    SECURITY = "security"
    OTHER = "other"


class EmergencyStatus(Enum):
    ACTIVE = "active"
    RESPONDING = "responding"
    RESOLVED = "resolved"
    FALSE_ALARM = "false_alarm"


@dataclass
class EmergencyContact:
    contact_id: str
    name: str
    phone: str
    relation: str
    notify_on_emergency: bool = True
    
    def to_dict(self) -> Dict:
        return {
            'contact_id': self.contact_id,
            'name': self.name,
            'phone': self.phone,
            'relation': self.relation,
            'notify_on_emergency': self.notify_on_emergency
        }


@dataclass
class EmergencyAlert:
    alert_id: str
    driver_id: str
    latitude: float
    longitude: float
    emergency_type: EmergencyType
    created_at: datetime = field(default_factory=datetime.now)
    status: EmergencyStatus = EmergencyStatus.ACTIVE
    order_id: Optional[str] = None
    passenger_id: Optional[str] = None
    description: str = ""
    notified_platform: bool = False
    notified_contacts: List[str] = field(default_factory=list)
    first_response_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    resolution_notes: str = ""
    location_updates: List[Dict] = field(default_factory=list)
    
    def add_location_update(self, lat: float, lon: float) -> None:
        self.location_updates.append({
            'latitude': lat,
            'longitude': lon,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
    
    def start_response(self) -> None:
        self.status = EmergencyStatus.RESPONDING
        self.first_response_at = datetime.now()
    
    def resolve(self, notes: str = "") -> None:
        self.status = EmergencyStatus.RESOLVED
        self.resolved_at = datetime.now()
        self.resolution_notes = notes
    
    def mark_false_alarm(self, notes: str = "") -> None:
        self.status = EmergencyStatus.FALSE_ALARM
        self.resolved_at = datetime.now()
        self.resolution_notes = notes
    
    def to_dict(self) -> Dict:
        return {
            'alert_id': self.alert_id,
            'driver_id': self.driver_id,
            'location': {
                'latitude': self.latitude,
                'longitude': self.longitude
            },
            'emergency_type': self.emergency_type.value,
            'status': self.status.value,
            'order_id': self.order_id,
            'passenger_id': self.passenger_id,
            'description': self.description,
            'timestamps': {
                'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                'first_response_at': self.first_response_at.strftime('%Y-%m-%d %H:%M:%S') if self.first_response_at else None,
                'resolved_at': self.resolved_at.strftime('%Y-%m-%d %H:%M:%S') if self.resolved_at else None
            },
            'notifications': {
                'platform': self.notified_platform,
                'contacts_count': len(self.notified_contacts)
            },
            'location_updates_count': len(self.location_updates),
            'resolution_notes': self.resolution_notes
        }
