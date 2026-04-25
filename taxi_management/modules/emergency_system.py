from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
import threading
import uuid
import json

from ..models import (
    EmergencyAlert, EmergencyContact,
    EmergencyType, EmergencyStatus,
    Driver, Order
)


class NotificationChannel:
    SMS = "sms"
    VOICE = "voice"
    APP_PUSH = "app_push"
    EMAIL = "email"
    PLATFORM_ALERT = "platform_alert"


@dataclass
class NotificationLog:
    log_id: str
    alert_id: str
    channel: str
    recipient_type: str
    recipient_name: str
    recipient_contact: str
    sent_at: datetime
    status: str
    message: str
    error_message: Optional[str] = None


class EmergencySystem:
    def __init__(self):
        self.alerts: Dict[str, EmergencyAlert] = {}
        self.driver_contacts: Dict[str, List[EmergencyContact]] = {}
        self.notification_callbacks: List[Callable] = []
        self.notification_logs: List[NotificationLog] = []
        self._lock = threading.RLock()
        
        self.sms_gateway_config: Dict = {
            'enabled': True,
            'provider': 'simulated',
            'api_key': None
        }
        self.voice_call_config: Dict = {
            'enabled': True,
            'provider': 'simulated'
        }
        self.app_push_config: Dict = {
            'enabled': True
        }
        self.platform_alert_config: Dict = {
            'enabled': True,
            'alert_duration_minutes': 30
        }
    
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
        
        emergency_type_names = {
            EmergencyType.ACCIDENT: "交通事故",
            EmergencyType.MEDICAL: "医疗紧急情况",
            EmergencyType.HARASSMENT: "乘客骚扰事件",
            EmergencyType.SECURITY: "安全威胁",
            EmergencyType.OTHER: "其他紧急情况"
        }
        type_name = emergency_type_names.get(alert.emergency_type, "紧急情况")
        
        message = (
            f"【平台紧急告警】\n"
            f"告警ID: {alert.alert_id}\n"
            f"司机ID: {alert.driver_id}\n"
            f"紧急类型: {type_name}\n"
            f"当前位置: 纬度 {alert.latitude:.4f}, 经度 {alert.longitude:.4f}\n"
            f"触发时间: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"{'订单ID: ' + alert.order_id if alert.order_id else ''}\n"
            f"{'乘客ID: ' + alert.passenger_id if alert.passenger_id else ''}\n"
            f"{'描述: ' + alert.description if alert.description else ''}"
        ).strip()
        
        print("\n" + "="*60)
        print("🚨 平台紧急告警 - 已发送至平台监控系统")
        print("="*60)
        print(message)
        print("="*60 + "\n")
        
        self._log_notification(
            alert_id=alert.alert_id,
            channel=NotificationChannel.PLATFORM_ALERT,
            recipient_type="platform",
            recipient_name="平台监控中心",
            recipient_contact="platform@taxi-management.com",
            message=message,
            status="sent"
        )
        
        for callback in self.notification_callbacks:
            try:
                callback('platform', alert)
            except Exception:
                pass
    
    def _notify_emergency_contacts(self, alert: EmergencyAlert) -> None:
        contacts = self.driver_contacts.get(alert.driver_id, [])
        
        if not contacts:
            print(f"\n⚠  司机 {alert.driver_id} 未设置紧急联系人")
            return
        
        emergency_type_names = {
            EmergencyType.ACCIDENT: "交通事故",
            EmergencyType.MEDICAL: "医疗紧急情况",
            EmergencyType.HARASSMENT: "乘客骚扰事件",
            EmergencyType.SECURITY: "安全威胁",
            EmergencyType.OTHER: "其他紧急情况"
        }
        type_name = emergency_type_names.get(alert.emergency_type, "紧急情况")
        
        for contact in contacts:
            if contact.notify_on_emergency:
                alert.notified_contacts.append(contact.contact_id)
                
                sms_message = (
                    f"【出租车管理系统紧急通知】\n"
                    f"您好，{contact.name}（{contact.relation}）：\n"
                    f"您的亲友正在遭遇紧急情况：\n"
                    f"紧急类型: {type_name}\n"
                    f"当前位置: 纬度 {alert.latitude:.4f}, 经度 {alert.longitude:.4f}\n"
                    f"请立即拨打报警电话或联系平台客服。\n"
                    f"平台客服电话: 400-888-8888\n"
                    f"告警ID: {alert.alert_id}"
                )
                
                print(f"\n📱 发送短信至 {contact.name} ({contact.phone}):")
                print("-"*50)
                print(sms_message)
                print("-"*50)
                
                self._log_notification(
                    alert_id=alert.alert_id,
                    channel=NotificationChannel.SMS,
                    recipient_type="emergency_contact",
                    recipient_name=contact.name,
                    recipient_contact=contact.phone,
                    message=sms_message,
                    status="sent"
                )
                
                voice_message = (
                    f"您好，{contact.name}，这里是出租车管理系统紧急呼叫。"
                    f"您的亲友正在遭遇{type_name}，"
                    f"当前位置是纬度{alert.latitude:.4f}，经度{alert.longitude:.4f}。"
                    f"请立即采取行动或联系平台客服。告警ID是{alert.alert_id}。"
                )
                
                print(f"\n📞 发起语音呼叫至 {contact.name} ({contact.phone}):")
                print(f"   语音内容: {voice_message[:100]}...")
                
                self._log_notification(
                    alert_id=alert.alert_id,
                    channel=NotificationChannel.VOICE,
                    recipient_type="emergency_contact",
                    recipient_name=contact.name,
                    recipient_contact=contact.phone,
                    message=voice_message,
                    status="sent"
                )
                
                for callback in self.notification_callbacks:
                    try:
                        callback('contact', alert, contact)
                    except Exception:
                        pass
    
    def _log_notification(
        self,
        alert_id: str,
        channel: str,
        recipient_type: str,
        recipient_name: str,
        recipient_contact: str,
        message: str,
        status: str,
        error_message: Optional[str] = None
    ) -> None:
        log_id = f"NL_{uuid.uuid4().hex[:12]}"
        log = NotificationLog(
            log_id=log_id,
            alert_id=alert_id,
            channel=channel,
            recipient_type=recipient_type,
            recipient_name=recipient_name,
            recipient_contact=recipient_contact,
            sent_at=datetime.now(),
            message=message[:500] if len(message) > 500 else message,
            status=status,
            error_message=error_message
        )
        self.notification_logs.append(log)
    
    def get_notification_logs(
        self,
        alert_id: Optional[str] = None,
        hours: int = 24
    ) -> List[NotificationLog]:
        with self._lock:
            cutoff_time = datetime.now() - timedelta(hours=hours)
            logs = [
                log for log in self.notification_logs
                if log.sent_at >= cutoff_time
            ]
            
            if alert_id:
                logs = [log for log in logs if log.alert_id == alert_id]
            
            logs.sort(key=lambda x: x.sent_at, reverse=True)
            return logs
    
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
