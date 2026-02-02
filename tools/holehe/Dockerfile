# OSINT Unified Scanner - Holehe Tool Container
# Check if email is registered on various websites

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install holehe
RUN pip install --no-cache-dir holehe

# Copy entrypoint script
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Create output directory
RUN mkdir -p /output

ENTRYPOINT ["/entrypoint.sh"]
