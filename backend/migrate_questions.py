import json
import os
from datetime import datetime, timezone
from database import create_tables, SessionLocal, Question, Card

def migrate_questions():
    """Import questions from JSON file into database and create FSRS cards"""

    # Get question file from environment variable, default to all questions
    question_file = os.getenv("QUESTION_FILE", "data/exam.questions.json")

    # Ensure path includes data directory
    if not question_file.startswith("data/"):
        question_file = f"data/{question_file}"

    # Track which file was used for the current database
    tracker_file = ".question_file_tracker"
    db_file = "fsrs_study.db"

    # Check if we need to rebuild the database
    rebuild_needed = False

    if os.path.exists(tracker_file):
        with open(tracker_file, "r") as f:
            last_question_file = f.read().strip()

        if last_question_file != question_file:
            print(f"Question file changed from '{last_question_file}' to '{question_file}'")
            rebuild_needed = True
    else:
        print("No previous question file tracked")
        rebuild_needed = True

    # If question file changed or no database exists, rebuild
    if rebuild_needed or not os.path.exists(db_file):
        if os.path.exists(db_file):
            print(f"Deleting existing database: {db_file}")
            os.remove(db_file)
            print("Database deleted successfully")

        # Create tables
        create_tables()

        # Check if file exists
        if not os.path.exists(question_file):
            print(f"Warning: Question file '{question_file}' not found. Skipping migration.")
            print("Available question files in data directory:")
            data_dir = "data"
            if os.path.exists(data_dir):
                for f in os.listdir(data_dir):
                    if f.startswith("exam.questions") and f.endswith(".json"):
                        print(f"  - {f}")
            return

        # Load questions from JSON
        print(f"Loading questions from: {question_file}")
        with open(question_file, "r") as f:
            questions_data = json.load(f)

        db = SessionLocal()

        try:
            print(f"Importing {len(questions_data)} questions...")

            # Create a unique identifier combining page and question number
            for idx, q_data in enumerate(questions_data):
                # Create question with unique identifier as the number
                question = Question(
                    number=idx + 1,  # Use index + 1 as unique number
                    page_number=q_data.get("page_number"),
                    page_url=q_data.get("page_url"),
                    question=q_data["question"],
                    choice_a=q_data["choice_a"],
                    choice_b=q_data["choice_b"],
                    choice_c=q_data["choice_c"],
                    choice_d=q_data["choice_d"],
                    answer=q_data["answer"],
                    explanation=q_data.get("explanation", ""),
                    has_image=q_data.get("has_image", False)
                )

                db.add(question)
                db.flush()  # Get the question ID

                # Create initial FSRS card for this question
                card = Card(
                    question_id=question.id,
                    due=datetime.now(timezone.utc),  # Available immediately
                    stability=0.0,
                    difficulty=0.0,
                    elapsed_days=0,
                    scheduled_days=0,
                    reps=0,
                    lapses=0,
                    state=0,  # New card
                    last_review=None
                )

                db.add(card)

            db.commit()
            print(f"Successfully imported {len(questions_data)} questions and created FSRS cards.")

            # Save the tracker file to remember which question file was used
            with open(tracker_file, "w") as f:
                f.write(question_file)
            print(f"Saved question file tracker: {question_file}")

        except Exception as e:
            db.rollback()
            print(f"Error during migration: {e}")
            raise
        finally:
            db.close()
    else:
        print(f"Database exists and question file unchanged ({question_file})")
        print("Skipping migration - preserving study history")

if __name__ == "__main__":
    migrate_questions()