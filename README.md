# OSINT Unified Scanner

**SOC Team Training Platform for OSINT Reconnaissance**

A containerized web platform that orchestrates multiple OSINT tools for security training. Helps SOC analysts understand attacker reconnaissance techniques to improve defensive capabilities.

## Quick Start

```bash
# 1. Clone and setup
cd osint-unified-scanner
cp .env.example .env

# 2. Build and run
docker-compose build
docker-compose up -d frontend orchestrator

# 3. Build tool images (used on-demand)
docker-compose --profile tools build

# 4. Access the scanner
open http://localhost
```

## Features

- **Multi-tool Orchestration**: Run 5 OSINT tools in parallel
- **Real-time Progress**: WebSocket-based live updates
- **Result Aggregation**: Unified view of findings from all tools
- **Report Export**: PDF, HTML, CSV, JSON formats
- **No Database**: File-based storage, auto-cleanup after 24h

## Integrated Tools

| Tool | Purpose | Input |
|------|---------|-------|
| theHarvester | Email/subdomain harvesting | Domain |
| Sherlock | Username enumeration (300+ sites) | Username |
| Holehe | Email registration check | Email |
| SpiderFoot | Comprehensive OSINT (100+ modules) | Domain/Email/IP |
| Social Analyzer | Social media profiling | Username |

## Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  Frontend   │────▶│   Orchestrator   │────▶│ Tool Containers │
│  (Vue.js)   │     │    (FastAPI)     │     │   (On-demand)   │
│   Port 80   │     │    Port 8000     │     │                 │
└─────────────┘     └──────────────────┘     └─────────────────┘
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/scan | Start a new scan |
| GET | /api/scan/{id} | Get scan status |
| DELETE | /api/scan/{id} | Cancel scan |
| GET | /api/scans | List recent scans |
| GET | /api/scan/{id}/results | Get aggregated results |
| POST | /api/report/{id} | Generate report |
| GET | /api/report/{id}/{format} | Download report |

## Configuration

Edit `.env` to add optional API keys for enhanced results:

- `SHODAN_API_KEY` - Device/service discovery
- `HUNTER_API_KEY` - Email finding
- `VIRUSTOTAL_API_KEY` - Domain reputation
- `GITHUB_TOKEN` - Code/commit search

See [API Keys Reference](docs/API_KEYS.md) for full list.

## Security Notice

**TRAINING USE ONLY**

- Only scan targets you own or have authorization for
- Test with your own email/domain
- Results auto-delete after 24 hours
- All scans are logged for audit purposes

## Documentation

- [API Documentation](docs/API.md)
- [Setup Guide](docs/SETUP.md)
- [Security Guidelines](docs/SECURITY.md)

## License

Internal training tool - not for public distribution.

---

*OSINT Unified Scanner v1.0 | SOC Team Training Platform*
