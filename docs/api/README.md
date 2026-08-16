# CogniCall API Reference

Base URL: `http://localhost:8000/api/v1`

Interactive docs: `http://localhost:8000/docs`

## Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/register` | Register new account |
| POST | `/auth/login` | Login, receive JWT tokens |
| POST | `/auth/refresh` | Refresh access token |
| GET | `/auth/oauth/{provider}/authorize` | Start OAuth flow |
| POST | `/auth/logout` | Revoke refresh token |

## Agents

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/agents/` | List agents |
| POST | `/agents/` | Create agent |
| GET | `/agents/{id}` | Get agent |
| PUT | `/agents/{id}` | Update agent |
| DELETE | `/agents/{id}` | Delete agent |
| POST | `/agents/{id}/deploy` | Deploy agent |

## Calls

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/calls/` | List calls |
| POST | `/calls/outbound` | Initiate outbound call |
| GET | `/calls/{id}` | Get call details |
| GET | `/calls/{id}/transcript` | Get transcript |
| GET | `/calls/{id}/recording` | Get recording URL |

## Billing

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/billing/plans` | List plans |
| POST | `/billing/checkout` | Create checkout session |
| GET | `/billing/subscription` | Current subscription |
| POST | `/billing/webhooks/{provider}` | Payment webhooks |

## WebSocket

| Endpoint | Description |
|----------|-------------|
| `/ws/calls/{tenant_id}` | Live call events |
| `/ws/dashboard/{tenant_id}` | Real-time metrics |

## AI Services (Internal)

Base URL: `http://localhost:8001/api/v1`

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/transcribe` | Speech-to-text |
| POST | `/synthesize` | Text-to-speech |
| POST | `/chat` | LLM completion |
| POST | `/agent/execute` | Agent turn execution |
| POST | `/voice-agent/session` | Start voice session |
| GET | `/providers/status` | Provider configuration status |
