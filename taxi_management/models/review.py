from typing import Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Review:
    review_id: str
    order_id: str
    passenger_id: str
    driver_id: str
    rating: int
    comment: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        if not (1 <= self.rating <= 5):
            raise ValueError("Rating must be between 1 and 5")
    
    def is_negative(self) -> bool:
        return self.rating <= 2
    
    def to_dict(self) -> Dict:
        return {
            'review_id': self.review_id,
            'order_id': self.order_id,
            'passenger_id': self.passenger_id,
            'driver_id': self.driver_id,
            'rating': self.rating,
            'comment': self.comment,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'is_negative': self.is_negative()
        }


@dataclass
class Complaint:
    complaint_id: str
    order_id: str
    passenger_id: str
    driver_id: str
    reason: str
    details: str = ""
    status: str = "pending"
    created_at: datetime = field(default_factory=datetime.now)
    reviewed_at: Optional[datetime] = None
    reviewer_note: str = ""
    action_taken: str = ""
    
    def resolve(self, reviewer_note: str, action_taken: str) -> None:
        self.status = "resolved"
        self.reviewed_at = datetime.now()
        self.reviewer_note = reviewer_note
        self.action_taken = action_taken
    
    def dismiss(self, reviewer_note: str) -> None:
        self.status = "dismissed"
        self.reviewed_at = datetime.now()
        self.reviewer_note = reviewer_note
    
    def to_dict(self) -> Dict:
        return {
            'complaint_id': self.complaint_id,
            'order_id': self.order_id,
            'passenger_id': self.passenger_id,
            'driver_id': self.driver_id,
            'reason': self.reason,
            'details': self.details,
            'status': self.status,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'reviewed_at': self.reviewed_at.strftime('%Y-%m-%d %H:%M:%S') if self.reviewed_at else None,
            'reviewer_note': self.reviewer_note,
            'action_taken': self.action_taken
        }
