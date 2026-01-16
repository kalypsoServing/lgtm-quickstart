FROM python:3.12-slim

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install dependencies
RUN uv sync --no-dev

# Copy application code
COPY *.py ./

# Expose port
EXPOSE 8080

# Run the application with uvicorn
# Use .venv python to access uv-installed packages
# This allows OpenTelemetry auto-instrumentation to work properly
CMD [".venv/bin/uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
