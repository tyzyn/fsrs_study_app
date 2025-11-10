from datetime import datetime, timezone, timedelta
from typing import List, Optional
from sqlalchemy.orm import Session
from fsrs import Scheduler, Card as FSRSCard, ReviewLog, Rating, State
from database import Card, Question, StudySession, Review, get_db

class FSRSService:
    def __init__(self):
        self.fsrs = Scheduler()
    
    def get_due_cards(self, db: Session, limit: int = 10) -> List[Card]:
        """Get cards that are due for review"""
        now = datetime.now(timezone.utc)
        
        # Get cards due for review, prioritizing by due date
        due_cards = db.query(Card).filter(
            Card.due <= now
        ).order_by(Card.due.asc()).limit(limit).all()
        
        return due_cards
    
    def get_new_cards(self, db: Session, limit: int = 5) -> List[Card]:
        """Get new cards that haven't been studied yet"""
        print("Get new cards.")

        new_cards = db.query(Card).filter(
            Card.state == 0,  # New cards
            Card.reps == 0
        ).limit(limit).all()
        
        return new_cards
    
    def get_study_session(self, db: Session, session_size: int = 10) -> List[Card]:
        """Get cards for a study session, mixing due cards and new cards"""
        # Get due cards first (priority)
        due_cards = self.get_due_cards(db, limit=session_size)
        
        # If we need more cards, add new cards
        if len(due_cards) < session_size:
            remaining = session_size - len(due_cards)
            new_cards = self.get_new_cards(db, limit=remaining)
            due_cards.extend(new_cards)
        
        return due_cards[:session_size]
    
    def _card_to_fsrs_card(self, card: Card) -> FSRSCard:
        """Convert database Card to FSRS Card"""
        # For new cards (state=0, reps=0), create a fresh FSRS card
        if card.state == 0 and card.reps == 0:
            return FSRSCard()
        
        # For existing cards, use stored values
        # Map database state to FSRS State enum
        # Database: 0=New, 1=Learning, 2=Review, 3=Relearning  
        # FSRS: Learning=1, Review=2, Relearning=3
        if card.state == 0:  # Fallback for cards marked as new but have reps
            fsrs_state = State.Learning
        else:
            fsrs_state = State(card.state)
            
        # Ensure timezone-aware datetimes
        due_tz = card.due
        if due_tz and due_tz.tzinfo is None:
            due_tz = due_tz.replace(tzinfo=timezone.utc)
            
        last_review_tz = card.last_review
        if last_review_tz and last_review_tz.tzinfo is None:
            last_review_tz = last_review_tz.replace(tzinfo=timezone.utc)
        
        return FSRSCard(
            card_id=card.id,
            state=fsrs_state,
            stability=card.stability,
            difficulty=card.difficulty,
            due=due_tz,
            last_review=last_review_tz
        )
    
    def _fsrs_card_to_card(self, fsrs_card: FSRSCard, db_card: Card) -> Card:
        """Update database Card with FSRS Card data"""
        db_card.due = fsrs_card.due
        db_card.stability = fsrs_card.stability
        db_card.difficulty = fsrs_card.difficulty
        db_card.state = fsrs_card.state.value
        db_card.last_review = fsrs_card.last_review
        
        # Update reps (increment by 1 for each review)
        db_card.reps += 1
        
        # Calculate elapsed and scheduled days from the due date
        if fsrs_card.last_review and fsrs_card.due:
            time_diff = fsrs_card.due - fsrs_card.last_review
            db_card.scheduled_days = time_diff.days
        else:
            db_card.scheduled_days = 0
            
        # For elapsed days, calculate from last review to now
        if fsrs_card.last_review:
            time_diff = datetime.now(timezone.utc) - fsrs_card.last_review
            db_card.elapsed_days = time_diff.days
        else:
            db_card.elapsed_days = 0
            
        return db_card
    
    def process_review(self, db: Session, card_id: int, rating: int, 
                      session_id: int, selected_answer: str, correct: bool,
                      duration_ms: int = 0) -> Card:
        """Process a review and update the card using FSRS"""
        
        # Get the card
        card = db.query(Card).filter(Card.id == card_id).first()
        if not card:
            raise ValueError(f"Card {card_id} not found")
        
        # Convert to FSRS card
        fsrs_card = self._card_to_fsrs_card(card)
        
        # Convert rating (1-4) to FSRS Rating enum
        fsrs_rating = Rating(rating)
        
        # Process the review with FSRS
        now = datetime.now(timezone.utc)
        fsrs_card, review_log = self.fsrs.review_card(fsrs_card, fsrs_rating, now)
        print(f"Card rated {review_log.rating} at {review_log.review_datetime}")
        print(f"Card due in {(fsrs_card.due - datetime.now(timezone.utc)).seconds} seconds")
        
        # Update the database card
        card = self._fsrs_card_to_card(fsrs_card, card)
        
        # Create review record for our database
        review = Review(
            card_id=card_id,
            session_id=session_id,
            reviewed_at=now,
            selected_answer=selected_answer,
            correct=correct,
            rating=rating,
            duration_ms=duration_ms
        )
        
        db.add(review)
        db.commit()
        
        return card
    
    def start_study_session(self, db: Session, session_size: int = 10) -> StudySession:
        """Start a new study session"""
        session = StudySession(
            started_at=datetime.now(timezone.utc),
            questions_studied=0
        )
        db.add(session)
        db.commit()
        return session
    
    def end_study_session(self, db: Session, session_id: int) -> StudySession:
        """End a study session"""
        session = db.query(StudySession).filter(StudySession.id == session_id).first()
        if session:
            session.ended_at = datetime.now(timezone.utc)
            # Count reviews in this session
            review_count = db.query(Review).filter(Review.session_id == session_id).count()
            session.questions_studied = review_count
            db.commit()
        return session
    
    def get_session_stats(self, db: Session, session_id: int) -> dict:
        """Get statistics for a study session"""
        session = db.query(StudySession).filter(StudySession.id == session_id).first()
        if not session:
            return {}
        
        reviews = db.query(Review).filter(Review.session_id == session_id).all()
        
        total_reviews = len(reviews)
        correct_reviews = sum(1 for r in reviews if r.correct)
        accuracy = correct_reviews / total_reviews if total_reviews > 0 else 0
        
        avg_duration = sum(r.duration_ms for r in reviews if r.duration_ms) / total_reviews if total_reviews > 0 else 0
        
        return {
            "session_id": session_id,
            "started_at": session.started_at,
            "ended_at": session.ended_at,
            "total_questions": total_reviews,
            "correct_answers": correct_reviews,
            "accuracy": accuracy,
            "average_duration_ms": avg_duration
        }