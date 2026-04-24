from typing import Dict, List, Optional
from datetime import datetime
import uuid

from ..models import Review, Complaint, Driver, Order, OrderStatus


class ReviewSystem:
    def __init__(self):
        self.reviews: Dict[str, Review] = {}
        self.complaints: Dict[str, Complaint] = {}
        self.reviews_by_driver: Dict[str, List[str]] = {}
        self.reviews_by_order: Dict[str, str] = {}
        self.complaints_by_driver: Dict[str, List[str]] = {}
        self.negative_review_threshold: int = 2
        self.auto_review_trigger: int = 3
    
    def create_review(
        self,
        order: Order,
        passenger_id: str,
        driver: Driver,
        rating: int,
        comment: str = ""
    ) -> Optional[Review]:
        if order.status != OrderStatus.COMPLETED:
            return None
        
        if order.has_review:
            return None
        
        review_id = str(uuid.uuid4())[:8]
        
        try:
            review = Review(
                review_id=review_id,
                order_id=order.order_id,
                passenger_id=passenger_id,
                driver_id=driver.driver_id,
                rating=rating,
                comment=comment
            )
        except ValueError:
            return None
        
        self.reviews[review_id] = review
        
        if driver.driver_id not in self.reviews_by_driver:
            self.reviews_by_driver[driver.driver_id] = []
        self.reviews_by_driver[driver.driver_id].append(review_id)
        
        self.reviews_by_order[order.order_id] = review_id
        
        order.has_review = True
        order.review_id = review_id
        
        driver.update_rating(rating)
        
        if review.is_negative():
            self._handle_negative_review(review, driver)
        
        return review
    
    def _handle_negative_review(self, review: Review, driver: Driver) -> None:
        recent_negative = self._get_recent_negative_reviews(driver.driver_id)
        
        if len(recent_negative) >= self.auto_review_trigger:
            driver.under_review = True
            driver.review_reason = f"连续{self.auto_review_trigger}条差评，自动进入审核流程"
    
    def _get_recent_negative_reviews(self, driver_id: str, days: int = 7) -> List[Review]:
        if driver_id not in self.reviews_by_driver:
            return []
        
        review_ids = self.reviews_by_driver[driver_id]
        reviews = [self.reviews[rid] for rid in review_ids if rid in self.reviews]
        
        cutoff_time = datetime.now()
        reviews.sort(key=lambda r: r.created_at, reverse=True)
        
        negative_reviews = [
            r for r in reviews
            if r.is_negative()
        ]
        
        return negative_reviews[:self.auto_review_trigger]
    
    def create_complaint(
        self,
        order: Order,
        passenger_id: str,
        driver_id: str,
        reason: str,
        details: str = ""
    ) -> Optional[Complaint]:
        if order.status != OrderStatus.COMPLETED:
            return None
        
        complaint_id = str(uuid.uuid4())[:8]
        
        complaint = Complaint(
            complaint_id=complaint_id,
            order_id=order.order_id,
            passenger_id=passenger_id,
            driver_id=driver_id,
            reason=reason,
            details=details
        )
        
        self.complaints[complaint_id] = complaint
        
        if driver_id not in self.complaints_by_driver:
            self.complaints_by_driver[driver_id] = []
        self.complaints_by_driver[driver_id].append(complaint_id)
        
        return complaint
    
    def get_review(self, review_id: str) -> Optional[Review]:
        return self.reviews.get(review_id)
    
    def get_reviews_by_driver(self, driver_id: str) -> List[Review]:
        if driver_id not in self.reviews_by_driver:
            return []
        
        review_ids = self.reviews_by_driver[driver_id]
        return [
            self.reviews[rid] for rid in review_ids
            if rid in self.reviews
        ]
    
    def get_review_by_order(self, order_id: str) -> Optional[Review]:
        if order_id not in self.reviews_by_order:
            return None
        return self.reviews.get(self.reviews_by_order[order_id])
    
    def get_complaint(self, complaint_id: str) -> Optional[Complaint]:
        return self.complaints.get(complaint_id)
    
    def get_complaints_by_driver(self, driver_id: str) -> List[Complaint]:
        if driver_id not in self.complaints_by_driver:
            return []
        
        complaint_ids = self.complaints_by_driver[driver_id]
        return [
            self.complaints[cid] for cid in complaint_ids
            if cid in self.complaints
        ]
    
    def get_pending_complaints(self) -> List[Complaint]:
        return [
            c for c in self.complaints.values()
            if c.status == "pending"
        ]
    
    def resolve_complaint(
        self,
        complaint_id: str,
        reviewer_note: str,
        action_taken: str
    ) -> bool:
        if complaint_id not in self.complaints:
            return False
        
        complaint = self.complaints[complaint_id]
        complaint.resolve(reviewer_note, action_taken)
        return True
    
    def dismiss_complaint(
        self,
        complaint_id: str,
        reviewer_note: str
    ) -> bool:
        if complaint_id not in self.complaints:
            return False
        
        complaint = self.complaints[complaint_id]
        complaint.dismiss(reviewer_note)
        return True
    
    def get_driver_average_rating(self, driver_id: str) -> float:
        reviews = self.get_reviews_by_driver(driver_id)
        if not reviews:
            return 5.0
        
        total_rating = sum(r.rating for r in reviews)
        return total_rating / len(reviews)
    
    def get_driver_rating_distribution(self, driver_id: str) -> Dict[int, int]:
        reviews = self.get_reviews_by_driver(driver_id)
        distribution = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        
        for review in reviews:
            if 1 <= review.rating <= 5:
                distribution[review.rating] += 1
        
        return distribution
    
    def clear_driver_review_flag(self, driver_id: str) -> bool:
        return True
    
    def get_all_reviews(self) -> List[Dict]:
        return [r.to_dict() for r in self.reviews.values()]
    
    def get_all_complaints(self) -> List[Dict]:
        return [c.to_dict() for c in self.complaints.values()]
