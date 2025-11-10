from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from database import get_db, create_tables, Question, Card, StudySession
from fsrs_service import FSRSService

app = FastAPI()

# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models for API
class QuestionResponse(BaseModel):
    id: int
    number: int
    question: str
    choice_a: str
    choice_b: str
    choice_c: str
    choice_d: str

class AnswerRequest(BaseModel):
    card_id: int
    session_id: int
    selected_answer: str
    duration_ms: Optional[int] = 0
    fsrs_rating: Optional[int] = None  # 2=Hard, 3=Good, 4=Easy (1=Again is auto-assigned for wrong answers)

class AnswerResponse(BaseModel):
    correct: bool
    correct_answer: str
    explanation: str
    card_id: int
    next_due: datetime
    needs_difficulty_rating: bool = False  # True if this was a correct answer without difficulty rating

class SessionRequest(BaseModel):
    session_size: Optional[int] = 10

class SessionResponse(BaseModel):
    session_id: int
    cards: List[QuestionResponse]

class SessionStatsResponse(BaseModel):
    session_id: int
    started_at: datetime
    ended_at: Optional[datetime]
    total_questions: int
    correct_answers: int
    accuracy: float
    average_duration_ms: float

# Initialize FSRS service
fsrs_service = FSRSService()

@app.on_event("startup")
async def startup():
    create_tables()

@app.get("/")
async def root():
    return {"message": "FSRS Study App API"}

@app.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    total_questions = db.query(Question).count()
    total_cards = db.query(Card).count()
    due_cards = len(fsrs_service.get_due_cards(db, limit=1000))
    new_cards = len(fsrs_service.get_new_cards(db, limit=1000))
    
    return {
        "total_questions": total_questions,
        "total_cards": total_cards,
        "due_cards": due_cards,
        "new_cards": new_cards
    }

@app.post("/session/start", response_model=SessionResponse)
async def start_session(request: SessionRequest, db: Session = Depends(get_db)):
    # Start the session
    session = fsrs_service.start_study_session(db, request.session_size)
    
    # Get cards for the session
    cards = fsrs_service.get_study_session(db, request.session_size)
    
    if not cards:
        raise HTTPException(status_code=404, detail="No cards available for study")
    
    # Convert to response format
    questions = []
    for card in cards:
        question = db.query(Question).filter(Question.id == card.question_id).first()
        questions.append(QuestionResponse(
            id=card.id,  # This is the card ID, not question ID
            number=question.number,
            question=question.question,
            choice_a=question.choice_a,
            choice_b=question.choice_b,
            choice_c=question.choice_c,
            choice_d=question.choice_d
        ))
    
    return SessionResponse(
        session_id=session.id,
        cards=questions
    )

@app.post("/session/{session_id}/answer", response_model=AnswerResponse)
async def submit_answer(session_id: int, answer_request: AnswerRequest, db: Session = Depends(get_db)):
    # Get the card and question
    card = db.query(Card).filter(Card.id == answer_request.card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    
    question = db.query(Question).filter(Question.id == card.question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    
    # Check if answer is correct
    correct = answer_request.selected_answer.upper() == question.answer.upper()
    
    # For correct answers without rating, just return response without processing FSRS
    if correct and answer_request.fsrs_rating is None:
        # Get the card for basic info but don't process review yet
        card = db.query(Card).filter(Card.id == answer_request.card_id).first()
        if not card:
            raise HTTPException(status_code=404, detail="Card not found")
        
        return AnswerResponse(
            correct=correct,
            correct_answer=question.answer,
            explanation=question.explanation or "",
            card_id=card.id,
            next_due=card.due,
            needs_difficulty_rating=True
        )
    
    # Convert correctness to FSRS rating
    # 1=Again (wrong), 2=Hard (correct but difficult), 3=Good (correct), 4=Easy (correct and easy)
    if correct:
        # Use provided rating (should be available for correct answers at this point)
        rating = answer_request.fsrs_rating
        # Validate rating for correct answers (must be 2, 3, or 4)
        if rating not in [2, 3, 4]:
            rating = 3  # Default to Good
    else:
        rating = 1  # Again (always 1 for wrong answers)
    
    # Process the review with FSRS
    updated_card = fsrs_service.process_review(
        db=db,
        card_id=answer_request.card_id,
        rating=rating,
        session_id=session_id,
        selected_answer=answer_request.selected_answer,
        correct=correct,
        duration_ms=answer_request.duration_ms or 0
    )
    
    return AnswerResponse(
        correct=correct,
        correct_answer=question.answer,
        explanation=question.explanation or "",
        card_id=updated_card.id,
        next_due=updated_card.due,
        needs_difficulty_rating=False
    )

@app.post("/session/{session_id}/end")
async def end_session(session_id: int, db: Session = Depends(get_db)):
    session = fsrs_service.end_study_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"message": "Session ended", "session_id": session_id}

@app.get("/session/{session_id}/stats", response_model=SessionStatsResponse)
async def get_session_stats(session_id: int, db: Session = Depends(get_db)):
    stats = fsrs_service.get_session_stats(db, session_id)
    if not stats:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return SessionStatsResponse(**stats)

# Legacy endpoints for compatibility (optional)
@app.get("/questions/count")
async def get_question_count(db: Session = Depends(get_db)):
    count = db.query(Question).count()
    return {"count": count}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)