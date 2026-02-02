# OSINT Unified Scanner - theHarvester Tool Container
# Email/domain harvesting from public sources

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install git and dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Clone theHarvester
RUN git clone --depth 1 https://github.com/laramies/theHarvester.git .

# Install dependencies from pyproject.toml
RUN pip install --no-cache-dir .

# Copy entrypoint script
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Create output directory
RUN mkdir -p /output

ENTRYPOINT ["/entrypoint.sh"]
