# Tech Stack

## Language & Runtime

- Python 3.12
- Virtual environment managed via `python -m venv` (`.venv/`)

## Core Framework

- **Strands Agents** — the agent framework powering all agents
  - `strands-agents-tools` — tool integrations
  - `strands-agents-builder` — agent construction utilities
  - `strands-agents[ollama]` — Ollama LLM backend support

## Other Dependencies

- `python-dotenv` — environment variable management via `.env` files
- `requests` — HTTP client (used for FHIR API calls and inter-agent communication)

## Common Commands

```bash
# Activate virtual environment
source .venv/bin/activate        # Linux/macOS
.venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt

# Freeze current dependencies
pip freeze > requirements.txt
```

## Environment Configuration

- Use `.env` files for secrets and configuration (FHIR tokens, API keys, model endpoints)
- Never commit `.env` files to version control
