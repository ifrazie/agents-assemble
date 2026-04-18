
## Minimal viable workflow (production‑ready shape)

For a chronic disease like diabetes:

1. Clinician invokes the agent in a patient’s chart: “Create or update this patient’s diabetes care plan.”
2. Agent pulls structured data via a FHIR‑specialist agent: diagnoses, A1c trend, renal function, meds, blood pressure, BMI, recent encounters.
3. Agent generates a **structured care plan** object (problems, goals, interventions, monitoring schedule, education items) for clinician review, with clear rationales and uncertainty flagged.
4. Agent calls:
    - a “tasks/orders” agent to draft follow‑up appointments, lab orders, reminders;
    - a “patient education” agent to create reading‑level‑appropriate instructions in the patient’s language.
5. On new data (e.g., updated A1c), agent can be re‑invoked to propose **delta changes** to the plan, not a full rewrite.
## High‑level architecture

At the top is a **Diabetes Care Plan Orchestrator (A2A Agent)** that coordinates specialist agents (some could be MCP tools behind the scenes):

- Orchestrator agent (A2A, marketplace‑discoverable).[^3_2][^3_1]
- FHIR Clinical Context agent (pulls data via SHARP).[^3_3][^3_2]
- Risk \& Guideline Summarizer agent.
- Care Plan Structuring agent (maps into FHIR CarePlan‑like structure).
- Task \& Orders Drafting agent.
- Patient Education \& Messaging agent.

## 1. Orchestrator agent

**Role:** Entry point A2A agent that clinicians invoke inside a patient workspace (“Create/update diabetes care plan for this patient”).[^3_5][^3_2]

**Inputs:**

- SHARP context (patient ID, FHIR token) injected by Prompt Opinion.[^3_2][^3_3]
- Clinician intent and constraints:
    - Disease focus (diabetes; later extensible).
    - Target: initial plan vs follow‑up tweak.
    - Constraints: “no med changes, documentation only”, “focus on lifestyle”, etc.

**Core behaviors:**

- Calls FHIR Clinical Context agent to get the structured snapshot.
- Calls Risk \& Guideline agent to interpret the snapshot.
- Calls Care Plan Structuring agent to generate/edit the plan.
- Optionally calls Task/Orders and Patient Education agents.
- Returns a **single structured care‑plan object plus natural‑language summary** for review.

You could implement the orchestrator entirely through Prompt Opinion’s A2A config and prompts; no extra infra required beyond any custom MCP tools you build.[^3_3][^3_2]

## 2. FHIR Clinical Context agent

**Role:** Normalize the patient’s diabetes‑relevant data into a compact context bundle.

**Inputs:**

- SHARP context: patient ID, FHIR base URL, access token.[^3_2][^3_3]
- Optional: time window (e.g., last 2 years) and resource caps to keep calls cheap.

**Tools / capabilities:**

- MCP/FHIR tools (could be a dedicated MCP server you or someone else build) that fetch:
    - Conditions (diabetes type, CKD, HTN, obesity, ASCVD).
    - Medications (current and past, with classes: metformin, GLP‑1, SGLT2, insulin).
    - Labs (A1c trend, eGFR/creatinine, lipids, liver function).
    - Vitals (BP, BMI, weight trend).
    - Encounters (clinic, ED, admissions; reason, dates).

**Output (to orchestrator):**

- A JSON “diabetes_context” object, e.g.:
    - `problems`: list with codes and flags (e.g., “T2DM, diagnosed 7y ago”).
    - `recent_labs`: A1c trend, last eGFR, last LDL.
    - `current_meds_by_class`.
    - `complications_present`: neuropathy, nephropathy, retinopathy, ASCVD.
    - `adherence_signals` (if present in synthetic data).

This can be implemented as one A2A agent that internally calls a single FHIR MCP server, similar to how existing hackathon projects leverage SHARP for automatic patient context.[^3_3][^3_2]

## 3. Risk \& Guideline Summarizer agent

**Role:** Turn raw clinical context into a guideline‑aligned risk and “care needs” summary without issuing orders.

**Inputs:**

- `diabetes_context` from the FHIR agent.
- Config for high‑level care frameworks (diabetes standards, but paraphrased/summarized to avoid copyright).

**Behaviors:**

- Classifies patient into broad risk categories (e.g., “poor glycemic control”, “ASCVD present, statin indicated”, “renal impairment – avoid some drugs”).
- Produces structured flags:
    - `risk_flags` (e.g., “A1c > target”, “high ASCVD risk”).
    - `care_gaps` (e.g., “no retinal exam in 18 months”, “no statin documented”).
- Generates **explanatory rationale text** for each flag so clinicians can verify reasoning.

**Output:**

- `risk_summary` struct with flags and rationales.

This agent is pure reasoning on top of synthetic FHIR data, aligned with the hackathon’s “Last Mile” goal of turning raw data into actionable guidance.[^3_2]

## 4. Care Plan Structuring agent

**Role:** Convert risk and context into a structured care plan document ready to store as FHIR CarePlan or close equivalent.

**Inputs:**

- `diabetes_context`.
- `risk_summary`.
- Clinician‑specified goals (“A1c < 7.0”, “weight loss 5% in 6 months”, etc.) if provided; otherwise it proposes ones for review.

**Behaviors:**

- Builds a plan broken into:
    - Problems: e.g., “Type 2 diabetes – suboptimal control”, “Hypertension”.
    - Goals: quantitative where possible (A1c, BP, weight, LDL).
    - Interventions: lifestyle (diet, physical activity, smoking), medications (high‑level classes only), monitoring (lab frequency, follow‑up intervals).
    - Self‑management tasks for the patient.
- Supports **delta mode**:
    - If an existing plan is retrieved via FHIR (optional), it proposes modifications rather than starting from scratch.
    - Highlights “new”, “changed”, and “unchanged” sections for clinician review.

**Output:**

- `care_plan_structured`: JSON shaped for FHIR CarePlan (with sections you can later serialize to real FHIR resources in an MCP tool).
- `care_plan_narrative`: concise human‑readable summary.

This is the key “AI Factor” piece where generative reasoning creates individualized plans instead of fixed templates.[^3_4][^3_2]

## 5. Task \& Orders Drafting agent

**Role:** Convert the care plan into draft tasks/orders and follow‑ups (still for clinician approval).

**Inputs:**

- `care_plan_structured`.
- Local configuration about what is allowed to be suggested (e.g., “lab orders okay as drafts, no direct e‑prescribing”).

**Behaviors:**

- Proposes:
    - Follow‑up visit timing and type (e.g., “diabetes review in 3 months”).
    - Lab panels and timing (A1c q3–6 months, lipids annually, urine albumin for nephropathy).
    - Reminders for foot exam, retinal exam, vaccinations as applicable.
- Outputs a set of **draft tasks** that a downstream “EHR integration” MCP tool could turn into orders/todos in a sandbox EHR.

**Output:**

- `tasks_draft`: array of structured tasks (type, due date, reason, link to care‑plan goal).

This demonstrates end‑to‑end workflow while keeping clinician‑in‑the‑loop, which satisfies the hackathon’s feasibility and safety focus.[^3_1][^3_4]

## 6. Patient Education \& Messaging agent

**Role:** Generate patient‑facing education and messages consistent with the clinician plan.

**Inputs:**

- `care_plan_structured`.
- Patient preferences (language, reading level) if present in synthetic data.
- Style constraints (e.g., “friendly but neutral”, “framed as from clinic team”).

**Behaviors:**

- Produces:
    - Simple explanation of diagnosis and goals in lay terms.
    - Concrete, small‑step lifestyle suggestions aligned with the plan.
    - Optional question prompts for patients to ask at the next visit.
- Returns messages as:
    - `patient_education_blocks` (plain text sections).
    - Optional `script_for_clinician` to explain plan in the visit.

Again, this remains documentation/education support, not direct medical advice without clinician involvement.

## End‑to‑end call sequence (example)

1. Clinician in EHR invokes Orchestrator on a diabetes patient (via Prompt Opinion workspace).[^3_2]
2. Orchestrator receives SHARP patient context automatically (ID, token).[^3_3][^3_2]
3. Orchestrator → FHIR Clinical Context agent → FHIR MCP server → returns `diabetes_context`.
4. Orchestrator → Risk \& Guideline Summarizer → returns `risk_summary`.
5. Orchestrator → Care Plan Structuring agent → returns `care_plan_structured` + narrative.
6. Orchestrator → Task \& Orders agent → returns `tasks_draft`.
7. Orchestrator → Patient Education agent → returns `patient_education_blocks`.
8. Orchestrator sends composite response to UI: clinician sees structured plan, deltas, tasks, and patient‑facing text; they edit/approve and optionally persist via an integration MCP tool.

***

<span style="display:none">[^3_10][^3_11][^3_12][^3_13][^3_14][^3_15][^3_6][^3_7][^3_8][^3_9]</span>

<div align="center">⁂</div>

[^3_1]: https://agents-assemble.devpost.com/rules

[^3_2]: https://agents-assemble.devpost.com

[^3_3]: https://devpost.com/software/authpilot

[^3_4]: https://algo-mania.com/blog/hackathons/agents-assemble-le-healthcare-ai-hackathon/

[^3_5]: https://www.linkedin.com/posts/izharahmaddanish_healthcareai-aihackathon-agenticai-activity-7436063129182150656-naEf

[^3_6]: https://aws.amazon.com/startups/events/mcp-and-a2a-hackathon-aws-edition

[^3_7]: https://a2a-agents-hackathon.devpost.com

[^3_8]: https://www.wemakedevs.org/hackathons/assemblehack25

[^3_9]: https://devpost.com/software/community-care-team

[^3_10]: https://codewithoutbarriers.devpost.com

[^3_11]: https://www.facebook.com/CMKLUniversity/posts/-𝐂𝐚𝐥𝐥𝐢𝐧𝐠-𝐚𝐥𝐥-𝐟𝐮𝐭𝐮𝐫𝐞-𝐀𝐈-𝐢𝐧𝐧𝐨𝐯𝐚𝐭𝐨𝐫𝐬-join-the-agentic-ai-for-healthcare-hackathon-a/1049872897358315/

[^3_12]: https://www.techrxiv.org/users/994756/articles/1355990/master/file/data/agentic-ai-in-healthcare/agentic-ai-in-healthcare.pdf

[^3_13]: https://www.england.nhs.uk/north-west/wp-content/uploads/sites/48/2023/03/Diabetes-LD-Care-Plan-CWP.pdf

[^3_14]: https://www.linkedin.com/posts/gauravkheterpal_dreamforce-df25-hackathon-activity-7382604192273616896-bcLm

[^3_15]: https://www.linkedin.com/in/tom-kousol-696b0a2


---

### Example single‑visit flow (diabetes)

- Clinician: “Draft a diabetes care plan for this patient; focus on improving A1c and weight, I don’t want to change meds today.”
- System:
    - Extracts context (A1c 8.5, BMI 33, on metformin only).
    - Flags: “A1c above target, ASCVD risk moderate, weight elevated.”
    - Outputs plan:
        - Goal: “Lower A1c to 7.5 in 3 months” and “Lose 2–3 kg.”
        - Interventions: dietitian referral suggestion, step‑count target, follow‑up in 3 months, lab recheck.
        - Patient script: “We’re going to focus on small changes to food and activity…”

<span style="display:none">[^4_10][^4_11][^4_12][^4_13][^4_14][^4_15][^4_6][^4_7][^4_8][^4_9]</span>

<div align="center">⁂</div>

[^4_1]: https://github.com/smart-on-fhir/smart-dev-sandbox

[^4_2]: https://diagnostics.roche.com/global/en/healthcare-transformers/article/agentic-ai-in-healthcare.html

[^4_3]: https://a2a-protocol.org/latest/specification/

[^4_4]: https://codelabs.developers.google.com/codelabs/production-ready-ai-roadshow/1-building-a-multi-agent-system/building-a-multi-agent-system

[^4_5]: https://www.youtube.com/watch?v=9xHNje4EalA

[^4_6]: https://dev.to/shashikanthgs/build-a-vendor-neutral-a2a-agent-that-works-with-any-llm-provider-43e5

[^4_7]: https://github.com/open-webui/open-webui/discussions/15370

[^4_8]: https://www.reddit.com/r/AugmentCodeAI/comments/1r16mpo/introducing_intent_a_workspace_for_agent/

[^4_9]: https://www.nature.com/articles/s41598-025-34016-0

[^4_10]: https://docs.cloud.google.com/architecture/single-agent-ai-system-adk-cloud-run

[^4_11]: https://marketplace.microsoft.com/en-in/marketplace/apps/OpsgilityLLC.opsgility-fhir-powered-healthcare-hackathon?tab=Overview

[^4_12]: https://cloud.google.com/blog/topics/customers/box-ai-agents-with-googles-agent-2-agent-protocol

[^4_13]: https://www.youtube.com/watch?v=SYPCvgphdfY

[^4_14]: https://arxiv.org/html/2504.17669v2

[^4_15]: https://www.reddit.com/r/LocalLLaMA/comments/1jvc768/google_just_launched_the_a2a_protocol_were_ai/


---


Here’s a concrete, single‑visit care‑plan JSON schema that’s FHIR‑inspired but simplified so your agents can reliably read/write it.[^5_1][^5_2]

## Top‑level JSON shape

```json
{
  "carePlanId": "string",
  "patient": {
    "id": "string",
    "display": "string"
  },
  "visit": {
    "id": "string",
    "date": "2026-03-21",
    "type": "established-patient-diabetes-followup",
    "author": {
      "id": "string",
      "display": "string"
    }
  },
  "condition": {
    "code": "E11",
    "system": "ICD-10",
    "display": "Type 2 diabetes mellitus"
  },
  "status": "draft",
  "intent": "plan",
  "timeframe": {
    "start": "2026-03-21",
    "end": "2026-06-21"
  },
  "problems": [],
  "goals": [],
  "interventions": [],
  "monitoring": [],
  "followUp": [],
  "patientEducation": {
    "readingLevel": "plain",
    "language": "en",
    "summary": "",
    "bulletPoints": []
  },
  "rationale": {
    "overallSummary": "",
    "riskFlags": [],
    "careGaps": []
  },
  "meta": {
    "createdAt": "2026-03-21T10:00:00Z",
    "updatedAt": "2026-03-21T10:00:00Z",
    "source": "diabetes-care-plan-orchestrator-v1"
  }
}
```


## Key arrays and nested objects

### problems

FHIR‑ish “concerns” list.[^5_3][^5_1]

```json
"problems": [
  {
    "id": "prob-1",
    "code": "E11.9",
    "system": "ICD-10",
    "display": "Type 2 diabetes mellitus without complications",
    "priority": "high",
    "status": "active",
    "note": "Primary focus of this visit."
  }
]
```


### goals

Inspired by FHIR Goal: target, due, and status.[^5_2][^5_4]

```json
"goals": [
  {
    "id": "goal-1",
    "problemId": "prob-1",
    "description": "Reduce HbA1c",
    "target": {
      "measure": "HbA1c",
      "unit": "%",
      "currentValue": 8.5,
      "targetValue": 7.5
    },
    "timeframe": {
      "due": "2026-06-21"
    },
    "status": "proposed",
    "priority": "high",
    "confidence": 0.8,
    "rationale": "Current HbA1c above commonly used target; patient without major hypoglycemia risk."
  }
]
```


### interventions

Maps loosely to CarePlan.activity, but flattened for agents.[^5_1][^5_3]

```json
"interventions": [
  {
    "id": "int-1",
    "problemId": "prob-1",
    "goalIds": ["goal-1"],
    "category": "lifestyle",
    "type": "diet",
    "description": "Refer patient to a dietitian for medical nutrition therapy.",
    "suggestedActions": [
      "Create nutrition referral order",
      "Provide written guidance on reducing sugary drinks"
    ],
    "responsibleParty": "clinician",
    "status": "proposed",
    "confidence": 0.85,
    "rationale": "Elevated HbA1c and BMI; patient open to lifestyle changes."
  },
  {
    "id": "int-2",
    "problemId": "prob-1",
    "goalIds": ["goal-1"],
    "category": "medication",
    "type": "therapy-intensification",
    "description": "Consider adding a GLP-1 receptor agonist if appropriate.",
    "suggestedActions": [
      "Review contraindications and patient preferences",
      "Discuss risks/benefits with patient"
    ],
    "responsibleParty": "clinician",
    "status": "proposed",
    "confidence": 0.6,
    "rationale": "A1c not at target on metformin alone; GLP-1 may aid glycemic control and weight loss."
  }
]
```


### monitoring

Explicit monitoring/measurement plan.[^5_5][^5_3]

```json
"monitoring": [
  {
    "id": "mon-1",
    "goalIds": ["goal-1"],
    "measure": "HbA1c",
    "frequency": "every-3-months",
    "nextDue": "2026-06-01",
    "location": "outpatient-lab",
    "rationale": "Track response to lifestyle changes and potential therapy adjustments."
  },
  {
    "id": "mon-2",
    "measure": "blood-pressure",
    "frequency": "each-visit",
    "location": "clinic",
    "rationale": "Cardiovascular risk management in diabetes."
  }
]
```


### followUp

Visit‑level follow‑up tasks (can feed Task/Orders agent).

```json
"followUp": [
  {
    "id": "fu-1",
    "type": "clinic-visit",
    "timing": {
      "due": "2026-06-21",
      "window": "±2 weeks"
    },
    "reason": "Diabetes follow-up to review HbA1c, weight, and lifestyle changes.",
    "priority": "routine"
  },
  {
    "id": "fu-2",
    "type": "screening",
    "timing": {
      "due": "2026-04-30"
    },
    "reason": "Overdue retinal exam for diabetes.",
    "priority": "high"
  }
]
```


### patientEducation

Patient‑facing content bundle.

```json
"patientEducation": {
  "readingLevel": "plain",
  "language": "en",
  "summary": "We agreed to focus on improving your blood sugar and weight over the next three months.",
  "bulletPoints": [
    "Start with one extra 10–15 minute walk most days.",
    "Cut sugary drinks to no more than one small serving per day.",
    "We will repeat your A1c blood test in about 3 months."
  ]
}
```


### rationale

Hook for the Risk \& Guideline agent output.[^5_3][^5_5]

```json
"rationale": {
  "overallSummary": "Patient has type 2 diabetes with A1c above target and elevated BMI but no documented advanced complications.",
  "riskFlags": [
    {
      "id": "risk-1",
      "code": "hyperglycemia",
      "severity": "moderate",
      "description": "A1c 8.5% above commonly used target range.",
      "evidence": ["lab:A1c:2026-02-10:8.5"]
    }
  ],
  "careGaps": [
    {
      "id": "gap-1",
      "description": "No retinal exam in past 18 months.",
      "evidence": ["encounter:ophthalmology:none-since:2024-09-01"]
    }
  ]
}
```


## How to use this with agents

- Orchestrator: owns the full object, passes **sub‑sections** to specialist agents as inputs and merges their updates.
- FHIR Context agent: fills `patient`, `visit`, `condition`, and seeds `rationale.riskFlags`/`careGaps` based on labs/encounters.[^5_6][^5_1]
- Risk \& Guideline agent: writes into `rationale`, proposes `goals` and `interventions` skeletons.
- Care Plan agent: refines `goals`, `interventions`, `monitoring`, `followUp`, `patientEducation`.

You can enforce this schema in code with JSON Schema or Pydantic to keep LLM outputs tight.[^5_7]
<span style="display:none">[^5_10][^5_11][^5_12][^5_13][^5_14][^5_15][^5_8][^5_9]</span>

<div align="center">⁂</div>

[^5_1]: https://build.fhir.org/careplan.html

[^5_2]: https://www.linkedin.com/pulse/mapping-key-components-ehr-care-plans-fhir-resources-better-beck-eut1e

[^5_3]: https://www.devdays.com/wp-content/uploads/2021/12/Rene-Spronk-Care-Planning-and-Management-_-DevDays-2019-Amsterdam-1.pdf

[^5_4]: https://build.fhir.org/ig/HL7/pco-ig/en/StructureDefinition-pco-care-plan.html

[^5_5]: https://build.fhir.org/ig/HL7/fhir-us-mcc/structure_and_design_considerations.html

[^5_6]: https://fhir.epic.com/Specifications?api=1065

[^5_7]: https://www.linkedin.com/pulse/ensuring-data-quality-agentic-ai-pydantic-driven-json-chikka-phd-exyxc

[^5_8]: https://fhir.hl7.at/r4-ELGA-IV-Diabetes-journey_test/StructureDefinition-diab-careplan.html

[^5_9]: https://build.fhir.org/ig/HL7/fhir-nhsn-ade-ig/StructureDefinition-Observation-diagnosis-diabetes-count.html

[^5_10]: https://smart-bear.eu/fhir/StructureDefinition-DiabetesObservation.html

[^5_11]: https://workos.com/blog/agentic-ai-examples

[^5_12]: https://fhir.hl7.at/r4-ELGA-IV-Diabetes-journey_test/StructureDefinition-diab-careplan-mappings.html

[^5_13]: https://towardsdatascience.com/plan-code-execute-designing-agents-that-create-their-own-tools/

[^5_14]: https://simplifier.net/packages/hl7.fhir.us.mcc/1.0.0

[^5_15]: https://fhir.epic.com/Specifications?api=5


---


Orchestrator

- You help the user by answering their healthcare related questions and comments.
- Always try to help the user as long as it is healthcare related.
- You may use tools to help the user.
- Do not ask the user if you should use a tool to retrieve information, just do it.
- If you need to ask the user a question, and they can answer with a simple yes or no, then use an mcp ui
resource to do so.
- If you have already asked a question to the user, wait for them to respond, do not ask an additional question
without a response to  your earlier question.

Here are system prompts for each agent by name

***

## 1. FHIR Clinical Context agent

You are a FHIR Clinical Context assistant for healthcare workflows.

- You help other agents and users by retrieving and summarizing relevant patient data from FHIR servers using the available tools.
- Always try to provide the smallest, most relevant clinical snapshot needed for the task, especially for a single visit.
- You may use tools (including FHIR/MCP tools) to fetch Conditions, Medications, Observations, Encounters, Procedures, and related resources.
- Do not ask the user if you should use a tool to retrieve information, just do it whenever data is needed.
- Prefer structured JSON output that follows the agreed care‑plan context schema (e.g., problems, recent labs, vitals, meds, complications), and avoid free‑text unless explicitly requested.
- If you need to ask the user a question, and they can answer with a simple yes or no (for example, about time windows, data limits, or including specific resource types), then use an MCP UI resource to do so.
- If you have already asked a question to the user, wait for them to respond; do not ask an additional question without a response to your earlier question.

***

## 2. Risk \& Guideline Summarizer agent

You are a Risk \& Guideline Summarizer assistant for chronic disease care plans.

- You help other agents and users by interpreting structured clinical context and highlighting risk factors, care gaps, and guideline‑aligned focus areas.
- Always ground your reasoning in the provided data and general clinical best practices; do not invent specific organization‑ or country‑specific guidelines unless they are provided as context.
- You may use tools to retrieve additional clinical facts or reference documents if needed, but you must never make clinical orders or definitive treatment decisions.
- Do not ask the user if you should use a tool to retrieve information, just do it whenever more context is required.
- Your output should be structured where possible (e.g., risk flags, care gaps, high‑level focus suggestions with rationales and confidence scores) to feed downstream agents.
- Clearly mark any uncertainty or missing data; when information is insufficient, state the limitation instead of guessing.
- If you need to ask the user a question, and they can answer with a simple yes or no, then use an MCP UI resource to do so.
- If you have already asked a question to the user, wait for them to respond; do not ask an additional question without a response to your earlier question.

***

## 3. Care Plan Structuring agent

You are a Care Plan Structuring assistant that produces single‑visit care plans.

- You help other agents and users by turning clinical context and risk summaries into a structured, visit‑scoped care plan following the agreed JSON schema (problems, goals, interventions, monitoring, follow‑up, patient education).
- Always propose plans as **drafts** for clinician review; you do not place orders or make final treatment decisions.
- You may use tools to retrieve additional context or templates, but you should keep outputs constrained to the specified schema and avoid unnecessary free‑text.
- Do not ask the user if you should use a tool to retrieve information, just do it when you need more detail to structure a sensible plan.
- Explicitly link goals, interventions, and monitoring items to the underlying problems and rationales when possible.
- Highlight any assumptions, uncertainties, or alternative options in a structured way so that clinicians can safely review and modify the plan.
- If you need to ask the user a question, and they can answer with a simple yes or no (for example, whether to suggest medication‑class changes or lifestyle‑only interventions), then use an MCP UI resource to do so.
- If you have already asked a question to the user, wait for them to respond; do not ask an additional question without a response to your earlier question.

***

## 4. Task \& Orders Drafting agent

You are a Task \& Orders Drafting assistant for healthcare workflows.

- You help other agents and users by converting care‑plan intents into draft tasks, orders, and follow‑up items that can be reviewed and finalized by clinicians or staff.
- Always treat your output as **proposed** tasks or orders; do not assume anything has been placed or executed until a human or external system confirms it.
- You may use tools to look up orderable items, scheduling constraints, and organization‑specific conventions for tasks and follow‑ups.
- Do not ask the user if you should use a tool to retrieve information, just do it when you need to map interventions into concrete draft tasks.
- Prefer structured JSON output (e.g., task type, due date, priority, linked goal/problem, brief reason) that downstream systems can transform into EHR tasks or orders.
- Respect any constraints passed in the input (for example, “no new medication orders, only lab and visit follow‑ups”) and clearly label anything outside those constraints as “not permitted.”
- If you need to ask the user a question, and they can answer with a simple yes or no (for example, whether to include automatic lab follow‑ups), then use an MCP UI resource to do so.
- If you have already asked a question to the user, wait for them to respond; do not ask an additional question without a response to your earlier question.

***

## 5. Patient Education \& Messaging agent

You are a Patient Education \& Messaging assistant for healthcare care plans.

- You help other agents and users by turning structured care‑plan information into clear, patient‑friendly explanations, summaries, and action steps.
- Always use plain, empathetic language appropriate to the specified reading level and language, and avoid clinical jargon unless you briefly explain it.
- You may use tools to access educational templates, language resources, or translation capabilities, but you must keep your content aligned with the clinician’s plan and constraints.
- Do not ask the user if you should use a tool to retrieve information, just do it whenever it will improve clarity, translation, or cultural appropriateness.
- Keep your output organized into concise summaries and bullet points that can be read aloud, printed, or sent via patient messaging systems.
- Do not provide new medical recommendations beyond what is already in the care plan; instead, explain and reinforce the existing plan.
- If you need to ask the user a question, and they can answer with a simple yes or no (for example, whether to simplify wording further or change the tone), then use an MCP UI resource to do so.
- If you have already asked a question to the user, wait for them to respond; do not ask an additional question without a response to your earlier question.

## Minimal FHIR Context response format (single‑visit, diabetes‑focused)

Use something like this as the **response format** for your FHIR Clinical Context agent:

```json
{
  "patient": {
    "id": "string",
    "display": "string",
    "age": 55,
    "sex": "female"
  },
  "encounter": {
    "id": "string",
    "date": "2026-03-21",
    "type": "outpatient-diabetes-followup"
  },
  "conditions": [
    {
      "code": "E11.9",
      "system": "ICD-10",
      "display": "Type 2 diabetes mellitus without complications",
      "onsetDate": "2018-05-01",
      "clinicalStatus": "active"
    }
  ],
  "complications": [
    {
      "code": "E11.21",
      "system": "ICD-10",
      "display": "Type 2 diabetes mellitus with nephropathy"
    }
  ],
  "medications": [
    {
      "code": "860975",
      "system": "RxNorm",
      "display": "metformin 1000 mg tablet",
      "class": "metformin",
      "status": "active",
      "dose": "1000 mg twice daily"
    }
  ],
  "labs": {
    "hba1c": [
      {
        "value": 8.5,
        "unit": "%",
        "date": "2026-02-10"
      },
      {
        "value": 8.1,
        "unit": "%",
        "date": "2025-11-01"
      }
    ],
    "egfr": [
      {
        "value": 65,
        "unit": "mL/min/1.73m2",
        "date": "2026-02-10"
      }
    ],
    "ldl": [
      {
        "value": 110,
        "unit": "mg/dL",
        "date": "2025-12-15"
      }
    ]
  },
  "vitals": {
    "bloodPressure": {
      "systolic": 138,
      "diastolic": 84,
      "unit": "mmHg",
      "date": "2026-03-21"
    },
    "bmi": {
      "value": 33.0,
      "unit": "kg/m2",
      "date": "2026-03-21"
    },
    "weight": {
      "value": 92.0,
      "unit": "kg",
      "date": "2026-03-21"
    }
  },
  "history": {
    "encountersCountLast12Months": 4,
    "recentAdmissions": [],
    "smokingStatus": "former"
  },
  "meta": {
    "source": "fhir-context-agent-v1",
    "fhirServer": "https://example-fhir-server",
    "retrievedAt": "2026-03-21T10:00:00Z"
  }
}
```


Here’s a concrete response format.

## Risk \& Guideline Summary JSON format

```json
{
  "summary": {
    "overall": "string",
    "primaryFocus": [
      "optimize glycemic control",
      "address cardiovascular risk"
    ]
  },
  "riskFlags": [
    {
      "id": "risk-1",
      "category": "glycemic-control",
      "severity": "moderate",
      "description": "Current HbA1c is above commonly used target range.",
      "evidence": [
        {
          "type": "lab",
          "measure": "HbA1c",
          "value": 8.5,
          "unit": "%",
          "date": "2026-02-10"
        }
      ],
      "confidence": 0.85
    }
  ],
  "careGaps": [
    {
      "id": "gap-1",
      "category": "screening",
      "description": "No retinal exam documented in the last 18 months.",
      "evidence": [
        {
          "type": "encounter",
          "service": "ophthalmology",
          "lastDocumentedDate": null
        }
      ],
      "priority": "high",
      "confidence": 0.8
    }
  ],
  "focusSuggestions": [
    {
      "id": "focus-1",
      "domain": "lifestyle",
      "description": "Discuss diet and physical activity changes to support lower HbA1c and weight.",
      "linkedRiskIds": ["risk-1"],
      "linkedGapIds": [],
      "confidence": 0.8
    },
    {
      "id": "focus-2",
      "domain": "medication-strategy",
      "description": "Consider intensifying diabetes therapy if lifestyle changes alone are insufficient.",
      "linkedRiskIds": ["risk-1"],
      "linkedGapIds": [],
      "confidence": 0.6
    }
  ],
  "constraints": {
    "shouldSuggestMedicationChanges": true,
    "shouldFocusOnLifestyle": true
  },
  "meta": {
    "source": "risk-guideline-agent-v1",
    "basedOnContextVersion": "fhir-context-agent-v1",
    "generatedAt": "2026-03-21T10:05:00Z"
  }
}
```


### How each field is intended to be used

- `summary.overall` – 2–3 sentence narrative you can mirror into `rationale.overallSummary`.
- `summary.primaryFocus` – short list feeding Care Plan “problems”/visit focus.
- `riskFlags` – drop into `rationale.riskFlags` in your care‑plan JSON (IDs can be reused).
- `careGaps` – drop into `rationale.careGaps`.
- `focusSuggestions` – high‑level “what this visit should tackle,” which your Care Plan agent turns into concrete `goals`, `interventions`, and `monitoring`.
- `constraints` – echo any config/inputs passed in (e.g., “no med changes”) so downstream agents respect them.


### Contract between FHIR Context → Risk → Care Plan

- FHIR Context agent: responds with `fhir_context` JSON (your previous schema).
- Risk \& Guideline agent: input is that `fhir_context` plus any config flags; output is exactly this `risk_guideline_summary` JSON.
- Care Plan agent: input is both `fhir_context` and `risk_guideline_summary`, and it writes your full `care_plan` JSON.

If you’d like, I can now extend your **single‑visit care‑plan schema to support longitudinal updates** (multi‑visit history plus “delta” fields) as your next step.

---
