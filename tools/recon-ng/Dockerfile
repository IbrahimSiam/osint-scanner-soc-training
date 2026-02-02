# OSINT Unified Scanner - Recon-ng Tool Container
# Full-featured reconnaissance framework for domain/IP OSINT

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

# Clone recon-ng
RUN git clone --depth 1 https://github.com/lanmaster53/recon-ng.git .

# Install Python dependencies
RUN pip install --no-cache-dir -r REQUIREMENTS

# Copy entrypoint script
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Create directories for output and workspace
RUN mkdir -p /output /root/.recon-ng/workspaces

ENTRYPOINT ["/entrypoint.sh"]
