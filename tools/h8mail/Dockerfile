# h8mail - Email OSINT & Breach Hunting Tool
# Checks data breaches, leaked credentials, and more
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    gcc \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install h8mail
RUN pip install --no-cache-dir h8mail

# Copy entrypoint script
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

# Create directories
RUN mkdir -p /output /config

ENTRYPOINT ["/app/entrypoint.sh"]
