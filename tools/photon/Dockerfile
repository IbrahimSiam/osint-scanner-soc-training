# OSINT Unified Scanner - Photon Tool Container
# Web crawler for OSINT - extracts URLs, emails, subdomains, secrets

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install git and dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Clone Photon from GitHub
RUN git clone --depth 1 https://github.com/s0md3v/Photon.git .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy entrypoint script
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Create output directory
RUN mkdir -p /output

ENTRYPOINT ["/entrypoint.sh"]
