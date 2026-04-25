from typing import Dict, List, Optional
from datetime import datetime, timedelta
import threading
import uuid

from ..models import (
    EmergencyAlert, EmergencyContact,
    EmergencyType, EmergencyStatus,
    Driver, Order
)


class EmergencySystem:
    def __init__(self):
        self.alerts: Dict[str, EmergencyAlert] = {}
        self.driver_contacts: Dict[str, List[EmergencyContact]] = {}
        self.notification_callbacks: List = []
        self._lock = threading.RLock()
    
    def add_emergency_contact(
        self,
        driver_id: str,
        name: str,
        phone: str,
        relation: str,
        notify_on_emergency: bool = True
    ) -> EmergencyContact:
        with self._lock:
            contact_id = f"EC_{uuid.uuid4().hex[:8]}"
            
            contact = EmergencyContact(
                contact_id=contact_id,
                name=name,
                phone=phone,
                relation=relation,
                notify_on_emergency=notify_on_emergency
            )
            
            if driver_id not in self.driver_contacts:
                self.driver_contacts[driver_id] = []
            
            self.driver_contacts[driver_id].append(contact)
            
            return contact
    
    def remove_emergency_contact(self, driver_id: str, contact_id: str) -> bool:
        with self._lock:
            if driver_id not in self.driver_contacts:
                return False
            
            contacts = self.driver_contacts[driver_id]
            for i, contact in enumerate(contacts):
                if contact.contact_id == contact_id:
                    contacts.pop(i)
                    return True
            
            return False
    
    def get_driver_contacts(self, driver_id: str) -> List[EmergencyContact]:
        with self._lock:
            return self.driver_contacts.get(driver_id, []).copy()
    
    def trigger_emergency(
        self,
        driver_id: str,
        latitude: float,
        longitude: float,
        emergency_type: EmergencyType = EmergencyType.OTHER,
        order_id: Optional[str] = None,
        passenger_id: Optional[str] = None,
        description: str = ""
    ) -> EmergencyAlert:
        with self._lock:
            active_alerts = [
                a for a in self.alerts.values()
                if a.driver_id == driver_id and a.status == EmergencyStatus.ACTIVE
            ]
            
            if active_alerts:
                existing_alert = active_alerts[0]
                existing_alert.add_location_update(latitude, longitude)
                if description and not existing_alert.description:
                    existing_alert.description = description
                return existing_alert
            
            alert_id = f"EM_{uuid.uuid4().hex[:10]}"
            
            alert = EmergencyAlert(
                alert_id=alert_id,
                driver_id=driver_id,
                latitude=latitude,
                longitude=longitude,
                emergency_type=emergency_type,
                order_id=order_id,
                passenger_id=passenger_id,
                description=description
            )
            
            self.alerts[alert_id] = alert
            
            self._send_platform_notification(alert)
            
            self._notify_emergency_contacts(alert)
            
            return alert
    
    def _send_platform_notification(self, alert: EmergencyAlert) -> None:
        alert.notified_platform = True
        
        for callback in self.notification_callbacks:
            try:
                callback('platform', alert)
            except Exception:
                pass
    
    def _notify_emergency_contacts(self, alert: EmergencyAlert) -> None:
        contacts = self.driver_contacts.get(alert.driver_id, [])
        
        for contact in contacts:
            if contact.notify_on_emergency:
                alert.notified_contacts.append(contact.contact_id)
                
                for callback in self.notification_callbacks:
                    try:
                        callback('contact', alert, contact)
                    except Exception:
                        pass
    
    def update_alert_location(
        self,
        alert_id: str,
        latitude: float,
        longitude: float
    ) -> bool:
        with self._lock:
            if alert_id not in self.alerts:
                return False
            
            alert = self.alerts[alert_id]
            
            if alert.status != EmergencyStatus.ACTIVE:
                return False
            
            alert.add_location_update(latitude, longitude)
            alert.latitude = latitude
            alert.longitude = longitude
            
            return True
    
    def start_response(self, alert_id: str) -> bool:
        with self._lock:
            if alert_id not in self.alerts:
                return False
            
            alert = self.alerts[alert_id]
            
            if alert.status != EmergencyStatus.ACTIVE:
                return False
            
            alert.start_response()
            return True
    
    def resolve_alert(self, alert_id: str, notes: str = "") -> bool:
        with self._lock:
            if alert_id not in self.alerts:
                return False
            
            alert = self.alerts[alert_id]
            
            if alert.status not in [EmergencyStatus.ACTIVE, EmergencyStatus.RESPONDING]:
                return False
            
            alert.resolve(notes)
            return True
    
    def mark_false_alarm(self, alert_id: str, notes: str = "") -> bool:
        with self._lock:
            if alert_id not in self.alerts:
                return False
            
            alert = self.alerts[alert_id]
            
            if alert.status not in [EmergencyStatus.ACTIVE, EmergencyStatus.RESPONDING]:
                return False
            
            alert.mark_false_alarm(notes)
            return True
    
    def get_alert(self, alert_id: str) -> Optional[EmergencyAlert]:
        with self._lock:
            return self.alerts.get(alert_id)
    
    def get_active_alerts(self) -> List[EmergencyAlert]:
        with self._lock:
            return [
                a for a in self.alerts.values()
                if a.status in [EmergencyStatus.ACTIVE, EmergencyStatus.RESPONDING]
            ]
    
    def get_driver_active_alert(self, driver_id: str) -> Optional[EmergencyAlert]:
        with self._lock:
            for alert in self.alerts.values():
                if (alert.driver_id == driver_id and 
                    alert.status in [EmergencyStatus.ACTIVE, EmergencyStatus.RESPONDING]):
                    return alert
            return None
    
    def get_recent_alerts(
        self,
        hours: int = 24,
        driver_id: Optional[str] = None
    ) -> List[EmergencyAlert]:
        with self._lock:
            cutoff_time = datetime.now() - timedelta(hours=hours)
            
            alerts = [
                a for a in self.alerts.values()
                if a.created_at >= cutoff_time
            ]
            
            if driver_id:
                alerts = [a for a in alerts if a.driver_id == driver_id]
            
            alerts.sort(key=lambda a: a.created_at, reverse=True)
            return alerts
    
    def register_notification_callback(self, callback) -> None:
        with self._lock:
            self.notification_callbacks.append(callback)
    
    def get_emergency_type_display(self, emergency_type: EmergencyType) -> str:
        displays = {
            EmergencyType.ACCIDENT: "交通事故",
            EmergencyType.MEDICAL: "医疗紧急情况",
            EmergencyType.HARASSMENT: "骚扰事件",
            EmergencyType.SECURITY: "安全威胁",
            EmergencyType.OTHER: "其他紧急情况"
        }
        return displays.get(emergency_type, "未知类型")
    
    def get_stats(self) -> Dict:
        with self._lock:
            active_count = len(self.get_active_alerts())
            total_alerts = len(self.alerts)
            
            type_counts = {}
            for alert in self.alerts.values():
                type_key = alert.emergency_type.value
                type_counts[type_key] = type_counts.get(type_key, 0) + 1
            
            status_counts = {}
            for alert in self.alerts.values():
                status_key = alert.status.value
                status_counts[status_key] = status_counts.get(status_key, 0) + 1
            
            drivers_with_contacts = len([
                did for did, contacts in self.driver_contacts.items()
                if contacts
            ])
            
            return {
                'active_alerts': active_count,
                'total_alerts': total_alerts,
                'alerts_by_type': type_counts,
                'alerts_by_status': status_counts,
                'drivers_with_emergency_contacts': drivers_with_contacts
            }
