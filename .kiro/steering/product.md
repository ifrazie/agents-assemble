# Product Overview

Diabetes Care Plan Orchestrator — a multi-agent system that helps clinicians create and update structured, single-visit diabetes care plans.

## What It Does

A clinician invokes the orchestrator for a patient. The system:

1. Pulls structured clinical data via FHIR
2. Interprets risk factors and care gaps against clinical guidelines
3. Generates a structured care plan (problems, goals, interventions, monitoring, follow-up)
4. Drafts follow-up tasks and lab orders for clinician approval
5. Produces patient-friendly education materials at the appropriate reading level

All outputs are **drafts for clinician review** — the system never places orders or makes final treatment decisions.

## Key Principles

- Clinician-in-the-loop: every output requires human approval before action
- Delta mode: re-invocation proposes changes to an existing plan, not a full rewrite
- FHIR-aligned: data and outputs follow FHIR-inspired JSON schemas (CarePlan, Goal, etc.)
- Structured over free-text: agents communicate via well-defined JSON contracts
- Uncertainty is explicit: confidence scores and rationale accompany all suggestions
