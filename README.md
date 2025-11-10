# FSRS Study App

A spaced repetition study application using the FSRS algorithm. Built with FastAPI (backend) and React (frontend), fully containerized with Docker.

## What is this?

This app helps you study questions using spaced repetition - a learning technique that shows you questions at optimal intervals to maximize retention. It uses the FSRS (Free Spaced Repetition Scheduler) algorithm to determine when you should review each question.

## How to run it

### Prerequisites
- Docker Desktop installed and running

### Quick Start

1. Clone this repository
2. Run the app:
   ```bash
   docker compose up
   ```

That's it! The app will:
- Build the backend and frontend containers
- Import questions into the database
- Start both services

Access the application:
- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

### Stop the app

```bash
docker compose down
```

## Configuration

To use a different set of questions, create a `.env` file:

```bash
cp .env.example .env
```

Then edit `QUESTION_FILE` to choose which question set to load (files are in `backend/data/`).
