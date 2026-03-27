# Study Notes: FHIR R4 for Clinical AI

## What Is FHIR?

FHIR (Fast Healthcare Interoperability Resources, pronounced "fire") is an HL7 standard for
electronic exchange of healthcare information. R4 is the current normative release (since
2019) and is the version mandated by US regulation.

**Core concept:** Healthcare data is modeled as discrete "resources" (Patient, Observation,
Condition, etc.) that reference each other. It's RESTful — resources have URLs, you
GET/POST/PUT/DELETE them, and they're represented as JSON or XML.

## FHIR Resource Model

Every FHIR resource has:
- **resourceType** — what kind of resource (e.g., "Patient", "Observation")
- **id** — server-assigned unique identifier
- **meta** — version, last updated, profile URLs
- **text** — human-readable narrative (for display)

Resources reference each other by URL or relative reference:
```json
{
  "subject": {
    "reference": "Patient/12345",
    "display": "John Doe"
  }
}
```

## Mapping LLM Output to FHIR

### The LLM Extraction → FHIR Mapping Pipeline

```
Clinical Note (free text)
    │
    ▼
LLM Extraction (structured JSON)
    │  {
    │    "diagnosis": "Major Depressive Disorder, recurrent, moderate",
    │    "icd10_code": "F33.1",
    │    "phq9_score": 18,
    │    "medications": ["sertraline 50mg daily"]
    │  }
    │
    ▼
FHIR Mapper (Python)
    │  - Maps diagnosis → Condition resource
    │  - Maps PHQ-9 score → Observation resource
    │  - Maps medications → MedicationStatement resource
    │  - Wraps all → Bundle resource
    │
    ▼
FHIR Validator
    │  - Checks required fields
    │  - Validates code systems
    │  - Ensures references are valid
    │
    ▼
Valid FHIR Bundle (JSON) → EHR API
```

### Key Mapping Patterns

**Diagnosis → Condition:**
```python
# LLM output: "Major Depressive Disorder, recurrent, moderate"
# ICD-10: F33.1
condition = {
    "resourceType": "Condition",
    "clinicalStatus": {"coding": [{"code": "active"}]},
    "code": {
        "coding": [{
            "system": "http://hl7.org/fhir/sid/icd-10-cm",
            "code": "F33.1",
            "display": "Major depressive disorder, recurrent, moderate"
        }]
    },
    "subject": {"reference": "Patient/12345"}
}
```

**Assessment Score → Observation:**
```python
# LLM output: PHQ-9 = 18
observation = {
    "resourceType": "Observation",
    "status": "final",
    "category": [{"coding": [{"code": "survey"}]}],
    "code": {
        "coding": [{
            "system": "http://loinc.org",
            "code": "44249-1",
            "display": "PHQ-9 total score"
        }]
    },
    "valueQuantity": {"value": 18, "unit": "score"}
}
```

## FHIR Code Systems — Deep Dive

### ICD-10-CM (Diagnoses)

- System URI: `http://hl7.org/fhir/sid/icd-10-cm`
- Used in Condition.code
- Hierarchical: F33 → F33.1 → F33.10
- LLM challenge: Models often generate plausible but invalid codes. ALWAYS validate against
  the official code set.

### LOINC (Observations)

- System URI: `http://loinc.org`
- Used in Observation.code
- Covers labs, vitals, surveys, clinical findings
- Key codes for mental health:
  - `44249-1` — PHQ-9 total score
  - `69737-5` — GAD-7 total score
  - `77564-3` — PHQ-2 total score
  - `71354-5` — PCL-5 total score
  - `72109-2` — AUDIT-C total score

### SNOMED CT (Clinical Terms)

- System URI: `http://snomed.info/sct`
- More granular than ICD-10
- Used for clinical findings, procedures, body sites
- Key codes for mental health:
  - `35489007` — Depressive disorder
  - `197480006` — Anxiety disorder
  - `47505003` — Post-traumatic stress disorder
  - `191736004` — Obsessive-compulsive disorder

## FHIR Bundle Types

| Type | Purpose | Use Case |
|------|---------|----------|
| `transaction` | Atomic batch operation | Creating multiple resources at once |
| `batch` | Non-atomic batch operation | Bulk import where partial failure is ok |
| `collection` | Group of resources | Returning search results |
| `document` | Clinical document | Discharge summary as FHIR |

For AI pipelines, `transaction` is most common — you want all extracted resources to
succeed or fail together.

### Transaction Bundle Structure

```json
{
  "resourceType": "Bundle",
  "type": "transaction",
  "entry": [
    {
      "resource": { /* Patient resource */ },
      "request": {
        "method": "POST",
        "url": "Patient"
      }
    },
    {
      "resource": { /* Condition resource */ },
      "request": {
        "method": "POST",
        "url": "Condition"
      }
    }
  ]
}
```

## Validation Rules

### Required Fields by Resource

**Patient:**
- At least one `name` (with at least `family`)
- `gender` (required by US Core)

**Observation:**
- `status` (final, preliminary, amended, etc.)
- `code` (what was observed — LOINC preferred)
- `subject` (who it's about)

**Condition:**
- `code` (the diagnosis — ICD-10 or SNOMED)
- `subject` (who has it)

### Common Validation Errors in LLM-Generated FHIR

1. **Missing required fields** — LLM omits `status` or `subject`
2. **Invalid code system URIs** — typos in the system URL
3. **Wrong value types** — string where a CodeableConcept is expected
4. **Invalid codes** — ICD-10 code that doesn't exist
5. **Missing references** — Condition references a Patient that wasn't created

## FHIR and the RAG Pipeline

The therapy session RAG project (2-3) produces structured summaries. These can be mapped
to FHIR:

| Summary Field | FHIR Resource | Code System |
|---------------|---------------|-------------|
| presenting_problem | Condition | ICD-10 / SNOMED |
| mood_indicators (PHQ-9, GAD-7) | Observation | LOINC |
| risk_assessment | RiskAssessment (or Observation) | Custom |
| therapeutic_interventions | Procedure | CPT |
| recommended_followup | CarePlan | SNOMED |

This creates a complete loop: clinical note → RAG summary → FHIR resources → EHR.

## Key Takeaways

1. **FHIR is JSON-based REST** — familiar to any web developer. The learning curve is in
   healthcare semantics, not technology.

2. **Code systems are the hard part.** Mapping free-text clinical language to ICD-10, LOINC,
   and SNOMED codes requires clinical knowledge or a specialized LLM.

3. **Validate early and often.** Invalid FHIR is rejected at the EHR boundary. Validate
   your generated resources before they leave your system.

4. **References create a graph.** FHIR resources aren't isolated — they form a connected
   graph (Patient ← Condition ← Observation ← Procedure). Understanding these connections
   is essential for building useful clinical AI.

5. **US Core profiles add constraints.** The base FHIR spec is flexible; US Core profiles
   (mandated by regulation) add required fields and code system requirements. Always target
   US Core when building for the US market.
