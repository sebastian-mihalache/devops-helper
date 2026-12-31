FROM python:3.12-slim

# Set environmental variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install system dependencies (including DejaVu fonts for Romanian diacritics in PDF exports)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application (excluding virtualenv and data via .dockerignore)
COPY . .

# Create the data directories if they don't exist
RUN mkdir -p documente invatare

# Expose Streamlit's default port
EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD /bin/sh -c 'BASE="${STREAMLIT_SERVER_BASE_URL_PATH#/}"; curl -fsS "http://localhost:8501${BASE:+/$BASE}/_stcore/health" || exit 1'

# Run the application
ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
