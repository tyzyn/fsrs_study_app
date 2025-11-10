#!/bin/bash
set -e

echo "========================================="
echo "Starting FSRS Study App Backend"
echo "========================================="

# Run database migration
echo "Running database migration..."
python migrate_questions.py

# Check migration status
if [ $? -eq 0 ]; then
    echo "Migration completed successfully"
else
    echo "Migration failed, but continuing to start the app..."
fi

echo "========================================="
echo "Starting FastAPI application..."
echo "========================================="

# Execute the main command (start the FastAPI server)
exec "$@"
