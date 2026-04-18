# Project Structure

```
├── orchestrator-agent/          # Entry-point agent — coordinates all specialist agents
├── fhir-clinical-context-agent/ # Fetches and normalizes patient data from FHIR servers
├── risk-guideline-agent/        # Interprets clinical context into risk flags and care gaps
├── care-plan-agent/             # Structures goals, interventions, monitoring into a care plan
├── task-orders-agent/           # Converts care plan into draft tasks, orders, and follow-ups
├── patient-education-agent/     # Generates patient-friendly education and messaging
├── requirements.txt             # Python dependencies (shared across all agents)
├── .venv/                       # Python virtual environment (not committed)
├── .kiro/steering/              # Steering rules for AI assistant context
└── .snapshots/                  # Code snapshot tooling config
```

## Architecture

This is a multi-agent system with a hub-and-spoke topology:

- The **orchestrator-agent** is the single entry point. It calls each specialist agent in sequence and merges their outputs into a unified care plan response.
- Each specialist agent lives in its own top-level directory and is responsible for one domain.
- Agents communicate via structured JSON contracts (see the Agents-Assemble steering doc for schemas).

## Agent Call Sequence

```
Orchestrator
  ├─→ FHIR Clinical Context agent   → diabetes_context JSON
  ├─→ Risk & Guideline agent        → risk_summary JSON
  ├─→ Care Plan Structuring agent   → care_plan JSON + narrative
  ├─→ Task & Orders agent           → tasks_draft JSON
  └─→ Patient Education agent       → patient_education blocks
```

## Conventions

- One agent per directory — keep agent code, prompts, and config co-located
- Shared dependencies go in the root `requirements.txt`
- Agent-specific dependencies (if any) should be documented in the agent's own README
- JSON schemas for inter-agent contracts are defined in the Agents-Assemble steering doc
