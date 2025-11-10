FROM python:3.12-slim

WORKDIR /app

# Install uv for fast dependency management
RUN pip install uv

# Copy dependency files
COPY pyproject.toml uv.lock* ./

# Install dependencies using uv
RUN uv pip install --system -r pyproject.toml

# Copy entrypoint script first and make it executable
COPY entrypoint.sh ./
RUN chmod +x entrypoint.sh

# Copy application code
COPY . .

# Expose the port the app runs on
EXPOSE 8000

# Use entrypoint script to run migrations before starting the app
ENTRYPOINT ["/bin/bash", "./entrypoint.sh"]

# Command to run the application
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
