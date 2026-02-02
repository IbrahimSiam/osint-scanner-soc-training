# OSINT Unified Scanner - Sherlock Tool Container
# Username enumeration across 300+ social media sites

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install git
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install Sherlock via pip (recommended method)
RUN pip install --no-cache-dir sherlock-project

# Copy entrypoint script
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Create output directory
RUN mkdir -p /output

ENTRYPOINT ["/entrypoint.sh"]
