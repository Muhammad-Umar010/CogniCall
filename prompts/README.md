# CogniCall AI Prompts

Prompt templates for AI voice agents. Loaded at runtime by the AI services pipeline.

## Structure

```
prompts/
├── system/              # Base system prompts
├── agents/
│   ├── inbound/         # Inbound call agent prompts
│   └── outbound/        # Outbound call agent prompts
└── templates/           # Reusable prompt fragments
```

## Usage

Prompts are referenced by agent configuration and loaded by the voice agent pipeline.
Use Jinja2-style variable substitution for dynamic content.

Variables:
- `{{ company_name }}` — Tenant organization name
- `{{ agent_name }}` — Agent display name
- `{{ caller_name }}` — Current caller name (if known)
- `{{ custom_instructions }}` — Agent-specific instructions
