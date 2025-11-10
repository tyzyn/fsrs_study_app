from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, Float, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime, timezone

Base = declarative_base()

class Question(Base):
    __tablename__ = "questions"
    
    id = Column(Integer, primary_key=True, index=True)
    number = Column(Integer, unique=True, index=True)
    page_number = Column(Integer)
    page_url = Column(String)
    question = Column(Text, nullable=False)
    choice_a = Column(Text, nullable=False)
    choice_b = Column(Text, nullable=False)
    choice_c = Column(Text, nullable=False)
    choice_d = Column(Text, nullable=False)
    answer = Column(String(1), nullable=False)
    explanation = Column(Text)
    has_image = Column(Boolean, default=False)
    
    # Relationship to Card
    card = relationship("Card", back_populates="question", uselist=False)

class Card(Base):
    __tablename__ = "cards"
    
    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), unique=True)
    
    # FSRS card state
    due = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    stability = Column(Float, default=0.0)
    difficulty = Column(Float, default=0.0)
    elapsed_days = Column(Integer, default=0)
    scheduled_days = Column(Integer, default=0)
    reps = Column(Integer, default=0)
    lapses = Column(Integer, default=0)
    state = Column(Integer, default=0)  # 0=New, 1=Learning, 2=Review, 3=Relearning
    last_review = Column(DateTime)
    
    # Relationships
    question = relationship("Question", back_populates="card")
    reviews = relationship("Review", back_populates="card")

class StudySession(Base):
    __tablename__ = "study_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    ended_at = Column(DateTime)
    questions_studied = Column(Integer, default=0)
    
    # Relationships
    reviews = relationship("Review", back_populates="session")

class Review(Base):
    __tablename__ = "reviews"
    
    id = Column(Integer, primary_key=True, index=True)
    card_id = Column(Integer, ForeignKey("cards.id"))
    session_id = Column(Integer, ForeignKey("study_sessions.id"))
    
    reviewed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    selected_answer = Column(String(1))
    correct = Column(Boolean)
    rating = Column(Integer)  # FSRS rating: 1=Again, 2=Hard, 3=Good, 4=Easy
    duration_ms = Column(Integer)  # Time spent on question
    
    # Relationships
    card = relationship("Card", back_populates="reviews")
    session = relationship("StudySession", back_populates="reviews")

# Database setup
DATABASE_URL = "sqlite:///./fsrs_study.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def create_tables():
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()