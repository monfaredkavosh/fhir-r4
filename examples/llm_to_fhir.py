"""
End-to-End Example: Clinical Note -> LLM Extraction -> FHIR R4 JSON

Demonstrates the complete pipeline from a free-text clinical note to
structured FHIR resources. Uses simulated LLM extraction (no API call
required) to show the mapping patterns.

Pipeline:
1. Start with a free-text therapy session note
2. Simulate LLM extraction of structured clinical data
3. Map extracted data to FHIR R4 resources using the mapper
4. Validate the generated FHIR bundle
5. Output the complete, valid FHIR transaction bundle

In production, Step 2 would use an actual LLM with a structured extraction
prompt. The rest of the pipeline remains the same.
"""

import json
import sys
from pathlib import Path
from typing import Any

# Add parent directories to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.fhir_mapper import (
    create_condition,
    create_document_reference,
    create_observation_from_assessment,
    create_patient,
    create_transaction_bundle,
)
from src.fhir_validator import print_validation_result, validate_bundle


# ---------------------------------------------------------------------------
# Step 1: Source Clinical Note (free text)
# ---------------------------------------------------------------------------

CLINICAL_NOTE = """
THERAPY SESSION NOTE
Client: Jane Smith | Client ID: CLT-5501 | DOB: 1990-08-22
Date: 2025-02-15 | Session #: 6 | Duration: 50 minutes
Clinician: Dr. Chen, LCSW

SUBJECTIVE:
Client reports continued improvement in depressive symptoms since starting
sertraline 100mg. Sleep has stabilized — sleeping 7-8 hours consistently.
Appetite has returned to normal. Energy level is improved though still
below baseline. PHQ-9 today scored 11, down from 16 at last session.

Client describes a new concern: increased anxiety about returning to work
after a 6-week medical leave. She reports anticipatory anxiety about her
colleagues' reactions and doubts about her ability to perform. GAD-7
scored 14, indicating moderate anxiety.

The client also disclosed a history of childhood emotional abuse by her
mother, which she believes contributes to her sensitivity to perceived
criticism at work. This is the first time she has discussed this in
therapy.

RISK ASSESSMENT:
No suicidal ideation, no self-harm urges. Client denies any homicidal
ideation. Mood is improved and she reports feeling hopeful for the first
time in months. Protective factors include a strong relationship with her
partner, engagement in therapy, and medication compliance.

INTERVENTIONS:
- Reviewed PHQ-9 and GAD-7 scores; discussed trends
- Cognitive restructuring of anticipatory thoughts about return to work
- Introduced graded exposure plan for workplace re-entry
- Began trauma exploration using gentle inquiry (childhood disclosure)
- Discussed timing for trauma-focused work (stabilization first)

PLAN:
1. Continue sertraline 100mg — discuss with psychiatrist at next med check
2. Begin graded workplace exposure: visit office for 1 hour this week
3. Continue CBT for depression; introduce anxiety-focused techniques
4. Schedule trauma assessment for next month when mood further stabilized
5. Follow-up in 1 week
"""


# ---------------------------------------------------------------------------
# Step 2: Simulated LLM Extraction
# ---------------------------------------------------------------------------

def simulate_llm_extraction(note: str) -> dict[str, Any]:
    """Simulate LLM structured extraction from a clinical note.

    In production, this function would call an LLM with a structured
    extraction prompt and parse the JSON response. Here we return
    pre-defined extraction results that match the note above.

    Args:
        note: The clinical note text.

    Returns:
        Dictionary of extracted clinical data.
    """
    # This is what an LLM would extract with a well-crafted prompt
    extracted = {
        "patient": {
            "name": "Jane Smith",
            "family_name": "Smith",
            "given_name": "Jane",
            "dob": "1990-08-22",
            "gender": "female",
            "client_id": "CLT-5501",
        },
        "session": {
            "date": "2025-02-15",
            "session_number": 6,
            "duration_minutes": 50,
            "clinician": "Dr. Chen, LCSW",
            "note_type": "therapy-session-note",
        },
        "diagnoses": [
            {
                "description": "Major depressive disorder, recurrent, moderate",
                "icd10_code": "F33.1",
                "clinical_status": "active",
                "verification": "confirmed",
                "notes": "Improving on sertraline. PHQ-9 decreased from 16 to 11.",
            },
            {
                "description": "Generalized anxiety disorder",
                "icd10_code": "F41.1",
                "clinical_status": "active",
                "verification": "confirmed",
                "notes": "New/worsening concern related to workplace return. GAD-7 = 14.",
            },
        ],
        "assessments": [
            {
                "type": "phq9",
                "score": 11,
                "date": "2025-02-15",
                "note": "Down from 16 at last session. Moderate range.",
            },
            {
                "type": "gad7",
                "score": 14,
                "date": "2025-02-15",
                "note": "Moderate anxiety. New concern — workplace return anxiety.",
            },
        ],
        "risk_assessment": {
            "suicidal_ideation": False,
            "self_harm": False,
            "homicidal_ideation": False,
            "risk_level": "low",
            "protective_factors": [
                "Strong partner relationship",
                "Engaged in therapy",
                "Medication compliance",
                "Reports feeling hopeful",
            ],
        },
        "medications": [
            {
                "name": "sertraline",
                "dose": "100mg",
                "frequency": "daily",
                "status": "active",
            }
        ],
    }

    return extracted


# ---------------------------------------------------------------------------
# Step 3: Map to FHIR Resources
# ---------------------------------------------------------------------------

def map_to_fhir(extracted: dict[str, Any]) -> dict[str, Any]:
    """Map LLM-extracted clinical data to a FHIR R4 transaction bundle.

    Takes the structured extraction output and creates proper FHIR resources
    for each clinical element.

    Args:
        extracted: Dictionary of LLM-extracted clinical data.

    Returns:
        FHIR R4 transaction Bundle.
    """
    resources: list[dict[str, Any]] = []

    # Create Patient
    patient_data = extracted["patient"]
    patient = create_patient(
        family_name=patient_data["family_name"],
        given_name=patient_data["given_name"],
        birth_date=patient_data["dob"],
        gender=patient_data["gender"],
        mrn=patient_data["client_id"],
    )
    resources.append(patient)
    patient_ref = f"Patient/{patient['id']}"

    # Create Conditions from diagnoses
    for dx in extracted.get("diagnoses", []):
        condition = create_condition(
            patient_reference=patient_ref,
            code=dx["icd10_code"],
            code_system="icd10",
            display=dx["description"],
            clinical_status=dx["clinical_status"],
            verification_status=dx["verification"],
            category="encounter-diagnosis",
            onset_date=extracted["session"]["date"],
            note=dx.get("notes"),
        )
        resources.append(condition)

    # Create Observations from assessments
    for assessment in extracted.get("assessments", []):
        observation = create_observation_from_assessment(
            patient_reference=patient_ref,
            assessment_type=assessment["type"],
            score=assessment["score"],
            effective_date=assessment["date"],
            note=assessment.get("note"),
        )
        resources.append(observation)

    # Create DocumentReference for the source note
    doc_ref = create_document_reference(
        patient_reference=patient_ref,
        document_type=extracted["session"]["note_type"],
        content_text=CLINICAL_NOTE[:500],
        document_date=extracted["session"]["date"],
    )
    resources.append(doc_ref)

    # Wrap in transaction bundle
    bundle = create_transaction_bundle(resources)
    return bundle


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

def run_pipeline() -> None:
    """Execute the full clinical note -> LLM -> FHIR pipeline."""
    print("=" * 70)
    print("END-TO-END: Clinical Note -> LLM Extraction -> FHIR R4")
    print("=" * 70)

    # Step 1: Show source note
    print("\n--- STEP 1: Source Clinical Note ---")
    print(f"Note length: {len(CLINICAL_NOTE)} characters")
    print(f"Preview: {CLINICAL_NOTE[:200].strip()}...")

    # Step 2: LLM extraction
    print("\n--- STEP 2: LLM Extraction (Simulated) ---")
    extracted = simulate_llm_extraction(CLINICAL_NOTE)
    print(f"Patient: {extracted['patient']['name']}")
    print(f"Diagnoses: {len(extracted['diagnoses'])}")
    for dx in extracted["diagnoses"]:
        print(f"  - {dx['description']} ({dx['icd10_code']})")
    print(f"Assessments: {len(extracted['assessments'])}")
    for a in extracted["assessments"]:
        print(f"  - {a['type'].upper()}: {a['score']}")
    print(f"Risk level: {extracted['risk_assessment']['risk_level']}")

    # Step 3: Map to FHIR
    print("\n--- STEP 3: FHIR R4 Mapping ---")
    bundle = map_to_fhir(extracted)
    print(f"Bundle type: {bundle['type']}")
    print(f"Resources generated: {len(bundle['entry'])}")
    for entry in bundle["entry"]:
        res = entry["resource"]
        res_type = res["resourceType"]
        if res_type == "Condition":
            code = res["code"]["coding"][0]
            print(f"  - {res_type}: {code['display']} ({code['code']})")
        elif res_type == "Observation":
            code = res["code"]["coding"][0]
            value = res.get("valueQuantity", {}).get("value", "N/A")
            print(f"  - {res_type}: {code['display']} = {value}")
        elif res_type == "Patient":
            name = res["name"][0]
            print(f"  - {res_type}: {name['given'][0]} {name['family']}")
        else:
            print(f"  - {res_type}")

    # Step 4: Validate
    print("\n--- STEP 4: FHIR Validation ---")
    result = validate_bundle(bundle)
    print_validation_result(result)

    # Step 5: Output
    print("\n--- STEP 5: Generated FHIR Bundle ---")
    bundle_json = json.dumps(bundle, indent=2)
    print(f"Bundle size: {len(bundle_json)} characters")
    print(f"\nFirst 1000 characters of output:")
    print(bundle_json[:1000])
    print("...")

    # Save to file
    output_path = Path(__file__).resolve().parent / "generated_bundle.json"
    output_path.write_text(bundle_json)
    print(f"\nFull bundle saved to: {output_path}")

    # Summary
    print("\n" + "=" * 70)
    print("PIPELINE SUMMARY")
    print("=" * 70)
    print(f"  Input:  Free-text clinical note ({len(CLINICAL_NOTE)} chars)")
    print(f"  LLM:    Extracted {len(extracted['diagnoses'])} diagnoses, "
          f"{len(extracted['assessments'])} assessments")
    print(f"  FHIR:   Generated {len(bundle['entry'])} resources in "
          f"transaction bundle")
    print(f"  Valid:   {result.is_valid} "
          f"({result.error_count} errors, {result.warning_count} warnings)")
    print()
    print("In production, Step 2 uses an actual LLM call with a structured")
    print("extraction prompt. Everything else in the pipeline is deterministic")
    print("and fully testable.")


if __name__ == "__main__":
    run_pipeline()
