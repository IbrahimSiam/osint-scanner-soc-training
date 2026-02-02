# GHunt - Gmail/Google Account OSINT Tool
# Extracts: name, profile photo, YouTube, Maps reviews, Calendar, etc.
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install GHunt via pip (the modern way)
RUN pip install --no-cache-dir ghunt

# Copy entrypoint script
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

# Create output and config directories
RUN mkdir -p /output /config

ENTRYPOINT ["/app/entrypoint.sh"]
