# OSINT Unified Scanner - SpiderFoot Tool Container
# Comprehensive OSINT with 100+ modules

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    gcc \
    libffi-dev \
    libssl-dev \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Clone SpiderFoot
RUN git clone --depth 1 https://github.com/smicallef/spiderfoot.git .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy scripts
COPY entrypoint.sh /entrypoint.sh
COPY process_output.py /process_output.py
RUN chmod +x /entrypoint.sh /process_output.py

# Create directories
RUN mkdir -p /output /config

ENTRYPOINT ["/entrypoint.sh"]
