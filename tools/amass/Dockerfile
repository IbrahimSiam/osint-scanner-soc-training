# OSINT Unified Scanner - Amass Tool Container
# Advanced subdomain enumeration using OWASP Amass
# https://github.com/owasp-amass/amass

FROM caffix/amass:latest

# Install bash for entrypoint script (Alpine-based image)
USER root
RUN apk add --no-cache bash jq

# Copy entrypoint script
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Create output directory
RUN mkdir -p /output

ENTRYPOINT ["/entrypoint.sh"]
