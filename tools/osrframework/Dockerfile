# OSINT Unified Scanner - OSRFramework Tool Container
# Multi-target OSINT (email, username, domain)
# Tools: usufy (username), mailfy (email), domainfy (domain)

FROM python:3.9-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Pin dependencies to versions compatible with OSRFramework
RUN pip install --no-cache-dir \
    urllib3==1.26.15 \
    requests==2.28.2 \
    cfscrape==2.1.1

# Install OSRFramework
RUN pip install --no-cache-dir osrframework

# Create OSRFramework config directory
RUN mkdir -p /root/.config/OSRFramework/default

# Create ALL required config files
RUN echo '[OSRFramework]\ndebug = False\nlog_folder = /tmp/osrf_logs' > /root/.config/OSRFramework/default/general.cfg && \
    echo '# Empty accounts config\n[Accounts]' > /root/.config/OSRFramework/default/accounts.cfg && \
    echo '# Empty API keys\n[APIKeys]' > /root/.config/OSRFramework/default/api_keys.cfg && \
    echo '# Browser config\n[Browser]\nuser_agent = Mozilla/5.0' > /root/.config/OSRFramework/default/browser.cfg

# Also create usufy-specific config
RUN mkdir -p /root/.config/OSRFramework/default && \
    echo '[usufy]\nplatforms = all' > /root/.config/OSRFramework/default/usufy.cfg && \
    echo '[mailfy]\nproviders = all' > /root/.config/OSRFramework/default/mailfy.cfg && \
    echo '[domainfy]\ntlds = generic' > /root/.config/OSRFramework/default/domainfy.cfg

# Copy entrypoint script
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Create output and log directories
RUN mkdir -p /output /tmp/osrf_logs

ENTRYPOINT ["/entrypoint.sh"]
