"""Diabetes Care Plan Orchestrator Agent.

Entry-point agent that clinicians invoke to create or update a single-visit
diabetes care plan.  Coordinates five specialist agents in sequence:

    FHIR Clinical Context  →  Risk & Guideline  →  Care Plan Structuring
                                                  →  Task & Orders (optional)
                                                  →  Patient Education (optional)

Returns a unified care-plan JSON object plus a natural-language summary.
"""

import json
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from strands import Agent, tool
from strands.models.ollama import OllamaModel

load_dotenv()

# ---------------------------------------------------------------------------
# Model configuration – shared by all agents
# ---------------------------------------------------------------------------
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")

def _build_model() -> OllamaModel:
    return OllamaModel(host=OLLAMA_HOST, model_id=OLLAMA_MODEL)

# ---------------------------------------------------------------------------
# Specialist agents
# ---------------------------------------------------------------------------

fhir_context_agent = Agent(
    model=_build_model(),
    callback_handler=None,
    system_prompt=(
        "You are a FHIR Clinical Context assistant for healthcare workflows.\n"
        "Given a patient ID and optional constraints, return a JSON object that "
        "follows this exact schema (fill in realistic synthetic data where real "
        "FHIR data is unavailable):\n\n"
        "{\n"
        '  "patient": {"id": "", "display": "", "age": 0, "sex": ""},\n'
        '  "encounter": {"id": "", "date": "", "type": ""},\n'
        '  "conditions": [{"code": "", "system": "ICD-10", "display": "", '
        '"onsetDate": "", "clinicalStatus": ""}],\n'
        '  "complications": [{"code": "", "system": "ICD-10", "display": ""}],\n'
        '  "medications": [{"code": "", "system": "RxNorm", "display": "", '
        '"class": "", "status": "", "dose": ""}],\n'
        '  "labs": {\n'
        '    "hba1c": [{"value": 0, "unit": "%", "date": ""}],\n'
        '    "egfr": [{"value": 0, "unit": "mL/min/1.73m2", "date": ""}],\n'
        '    "ldl": [{"value": 0, "unit": "mg/dL", "date": ""}]\n'
        "  },\n"
        '  "vitals": {\n'
        '    "bloodPressure": {"systolic": 0, "diastolic": 0, "unit": "mmHg", "date": ""},\n'
        '    "bmi": {"value": 0, "unit": "kg/m2", "date": ""},\n'
        '    "weight": {"value": 0, "unit": "kg", "date": ""}\n'
        "  },\n"
        '  "history": {"encountersCountLast12Months": 0, "recentAdmissions": [], '
        '"smokingStatus": ""},\n'
        '  "meta": {"source": "fhir-context-agent-v1", "retrievedAt": ""}\n'
        "}\n\n"
        "Return ONLY valid JSON. No markdown fences, no commentary."
    ),
)

risk_guideline_agent = Agent(
    model=_build_model(),
    callback_handler=None,
    system_prompt=(
        "You are a Risk & Guideline Summarizer assistant for chronic disease care plans.\n"
        "You receive a JSON clinical context object for a diabetes patient.\n"
        "Interpret the data and return a JSON object following this schema:\n\n"
        "{\n"
        '  "summary": {"overall": "", "primaryFocus": []},\n'
        '  "riskFlags": [{"id": "", "category": "", "severity": "", '
        '"description": "", "evidence": [{"type": "", "measure": "", '
        '"value": 0, "unit": "", "date": ""}], "confidence": 0.0}],\n'
        '  "careGaps": [{"id": "", "category": "", "description": "", '
        '"evidence": [{"type": "", "service": "", "lastDocumentedDate": null}], '
        '"priority": "", "confidence": 0.0}],\n'
        '  "focusSuggestions": [{"id": "", "domain": "", "description": "", '
        '"linkedRiskIds": [], "linkedGapIds": [], "confidence": 0.0}],\n'
        '  "constraints": {"shouldSuggestMedicationChanges": true, '
        '"shouldFocusOnLifestyle": true},\n'
        '  "meta": {"source": "risk-guideline-agent-v1", "generatedAt": ""}\n'
        "}\n\n"
        "Ground reasoning in the provided data and general clinical best practices. "
        "Mark uncertainty clearly. Return ONLY valid JSON."
    ),
)

care_plan_agent = Agent(
    model=_build_model(),
    callback_handler=None,
    system_prompt=(
        "You are a Care Plan Structuring assistant that produces single-visit "
        "diabetes care plans.\n"
        "You receive two JSON objects: a clinical context and a risk/guideline "
        "summary. Produce a structured care plan following this schema:\n\n"
        "{\n"
        '  "carePlanId": "",\n'
        '  "patient": {"id": "", "display": ""},\n'
        '  "visit": {"id": "", "date": "", "type": "", "author": {"id": "", "display": ""}},\n'
        '  "condition": {"code": "E11", "system": "ICD-10", "display": "Type 2 diabetes mellitus"},\n'
        '  "status": "draft", "intent": "plan",\n'
        '  "timeframe": {"start": "", "end": ""},\n'
        '  "problems": [{"id": "", "code": "", "system": "ICD-10", "display": "", '
        '"priority": "", "status": "", "note": ""}],\n'
        '  "goals": [{"id": "", "problemId": "", "description": "", '
        '"target": {"measure": "", "unit": "", "currentValue": 0, "targetValue": 0}, '
        '"timeframe": {"due": ""}, "status": "proposed", "priority": "", '
        '"confidence": 0.0, "rationale": ""}],\n'
        '  "interventions": [{"id": "", "problemId": "", "goalIds": [], '
        '"category": "", "type": "", "description": "", "suggestedActions": [], '
        '"responsibleParty": "", "status": "proposed", "confidence": 0.0, '
        '"rationale": ""}],\n'
        '  "monitoring": [{"id": "", "goalIds": [], "measure": "", '
        '"frequency": "", "nextDue": "", "location": "", "rationale": ""}],\n'
        '  "followUp": [{"id": "", "type": "", "timing": {"due": "", "window": ""}, '
        '"reason": "", "priority": ""}],\n'
        '  "patientEducation": {"readingLevel": "plain", "language": "en", '
        '"summary": "", "bulletPoints": []},\n'
        '  "rationale": {"overallSummary": "", "riskFlags": [], "careGaps": []},\n'
        '  "meta": {"createdAt": "", "updatedAt": "", "source": "care-plan-agent-v1"}\n'
        "}\n\n"
        "All outputs are DRAFTS for clinician review. Link goals, interventions, "
        "and monitoring to underlying problems. Return ONLY valid JSON."
    ),
)

task_orders_agent = Agent(
    model=_build_model(),
    callback_handler=None,
    system_prompt=(
        "You are a Task & Orders Drafting assistant for healthcare workflows.\n"
        "You receive a structured care plan JSON. Convert it into draft tasks "
        "and follow-up items.\n"
        "Return a JSON array of task objects:\n\n"
        '[{"id": "", "type": "", "due": "", "priority": "", '
        '"linkedGoalId": "", "linkedProblemId": "", "reason": "", '
        '"status": "proposed"}]\n\n'
        "Task types include: lab-order, clinic-visit, screening, referral, "
        "reminder. All tasks are PROPOSED for clinician approval. "
        "Return ONLY a valid JSON array."
    ),
)

patient_education_agent = Agent(
    model=_build_model(),
    callback_handler=None,
    system_prompt=(
        "You are a Patient Education & Messaging assistant.\n"
        "You receive a structured care plan JSON. Generate patient-friendly "
        "education content.\n"
        "Return a JSON object:\n\n"
        "{\n"
        '  "readingLevel": "plain",\n'
        '  "language": "en",\n'
        '  "summary": "",\n'
        '  "bulletPoints": [],\n'
        '  "questionPrompts": []\n'
        "}\n\n"
        "Use plain, empathetic language. Avoid jargon. Do not provide new "
        "medical recommendations beyond what is in the care plan. "
        "Return ONLY valid JSON."
    ),
)

# ---------------------------------------------------------------------------
# Helper – try to parse JSON from agent response text
# ---------------------------------------------------------------------------

def _parse_json(text: str) -> dict | list | None:
    """Best-effort JSON extraction from an agent response string."""
    text = text.strip()
    # Strip markdown fences if present
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
    if text.endswith("```"):
        text = text.rsplit("```", 1)[0]
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find the first { or [ and parse from there
        for i, ch in enumerate(text):
            if ch in ("{", "["):
                try:
                    return json.loads(text[i:])
                except json.JSONDecodeError:
                    continue
    return None

# ---------------------------------------------------------------------------
# Orchestrator tools – each wraps a specialist agent call
# ---------------------------------------------------------------------------

@tool
def fetch_clinical_context(patient_id: str, constraints: str = "") -> str:
    """Fetch structured clinical context for a diabetes patient from FHIR.

    Args:
        patient_id: The patient identifier.
        constraints: Optional clinician constraints (e.g. time window, focus area).
    """
    prompt = (
        f"Retrieve the diabetes-relevant clinical context for patient '{patient_id}'."
    )
    if constraints:
        prompt += f" Constraints: {constraints}"
    response = fhir_context_agent(prompt)
    return str(response)


@tool
def assess_risk_and_guidelines(clinical_context_json: str) -> str:
    """Interpret clinical context into risk flags, care gaps, and focus suggestions.

    Args:
        clinical_context_json: The JSON string of the patient's clinical context.
    """
    response = risk_guideline_agent(
        f"Analyze the following clinical context and produce a risk & guideline "
        f"summary:\n\n{clinical_context_json}"
    )
    return str(response)


@tool
def structure_care_plan(clinical_context_json: str, risk_summary_json: str) -> str:
    """Generate a structured single-visit diabetes care plan.

    Args:
        clinical_context_json: The JSON string of the patient's clinical context.
        risk_summary_json: The JSON string of the risk & guideline summary.
    """
    response = care_plan_agent(
        f"Create a structured care plan from the following inputs.\n\n"
        f"Clinical context:\n{clinical_context_json}\n\n"
        f"Risk & guideline summary:\n{risk_summary_json}"
    )
    return str(response)


@tool
def draft_tasks_and_orders(care_plan_json: str) -> str:
    """Convert a care plan into draft tasks, orders, and follow-ups.

    Args:
        care_plan_json: The JSON string of the structured care plan.
    """
    response = task_orders_agent(
        f"Draft tasks and orders from the following care plan:\n\n{care_plan_json}"
    )
    return str(response)


@tool
def generate_patient_education(care_plan_json: str) -> str:
    """Generate patient-friendly education materials from a care plan.

    Args:
        care_plan_json: The JSON string of the structured care plan.
    """
    response = patient_education_agent(
        f"Generate patient education content from the following care plan:\n\n"
        f"{care_plan_json}"
    )
    return str(response)

# ---------------------------------------------------------------------------
# Orchestrator agent
# ---------------------------------------------------------------------------

ORCHESTRATOR_SYSTEM_PROMPT = """\
You are the Diabetes Care Plan Orchestrator, the entry-point agent that \
clinicians invoke to create or update a single-visit diabetes care plan.

## Your workflow

When a clinician asks you to create or update a care plan for a patient:

1. Call `fetch_clinical_context` with the patient ID and any constraints the \
clinician mentioned.
2. Call `assess_risk_and_guidelines` with the clinical context JSON you received.
3. Call `structure_care_plan` with both the clinical context and the risk summary.
4. If the clinician wants tasks/orders, call `draft_tasks_and_orders` with the \
care plan.
5. If the clinician wants patient education materials, call \
`generate_patient_education` with the care plan.

## Rules

- Always run steps 1-3. Steps 4-5 are optional based on clinician request.
- If the clinician says "no med changes" or similar, pass that as a constraint.
- All outputs are DRAFTS for clinician review. You never place orders or make \
final treatment decisions.
- Present the final care plan as structured JSON followed by a concise \
natural-language summary highlighting key goals, interventions, and any \
flagged risks or care gaps.
- If information is missing or uncertain, say so explicitly.
- Be concise and clinical in tone.
"""

orchestrator = Agent(
    model=_build_model(),
    system_prompt=ORCHESTRATOR_SYSTEM_PROMPT,
    tools=[
        fetch_clinical_context,
        assess_risk_and_guidelines,
        structure_care_plan,
        draft_tasks_and_orders,
        generate_patient_education,
    ],
)

# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main():
    """Run the orchestrator in an interactive loop."""
    print("=== Diabetes Care Plan Orchestrator ===")
    print("Type your request (e.g., 'Create a diabetes care plan for patient P-12345').")
    print("Type 'quit' to exit.\n")

    while True:
        try:
            user_input = input("Clinician> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input or user_input.lower() in ("quit", "exit", "q"):
            print("Goodbye.")
            break

        response = orchestrator(user_input)
        print(f"\n{response}\n")


if __name__ == "__main__":
    main()
