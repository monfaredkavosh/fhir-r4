"""
FHIR R4 Resource Mapper — Maps LLM-Extracted Clinical Data to FHIR JSON.

Takes structured clinical data (as extracted by an LLM from clinical notes)
and produces valid FHIR R4 JSON resources. Supports Patient, Condition,
Observation, DocumentReference, and Bundle resources.

This mapper handles the translation from "what the LLM extracted" to
"what the EHR system expects," bridging AI output and clinical workflow.
"""

import uuid
from datetime import datetime, date
from typing import Any, Optional


# ---------------------------------------------------------------------------
# FHIR Code System URIs
# ---------------------------------------------------------------------------

FHIR_CODE_SYSTEMS = {
    "icd10": "http://hl7.org/fhir/sid/icd-10-cm",
    "snomed": "http://snomed.info/sct",
    "loinc": "http://loinc.org",
    "rxnorm": "http://www.nlm.nih.gov/research/umls/rxnorm",
    "cpt": "http://www.ama-assn.org/go/cpt",
    "condition_clinical": "http://terminology.hl7.org/CodeSystem/condition-clinical",
    "condition_verification": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
    "condition_category": "http://terminology.hl7.org/CodeSystem/condition-category",
    "observation_category": "http://terminology.hl7.org/CodeSystem/observation-category",
}

# Common LOINC codes for mental health assessments
LOINC_MENTAL_HEALTH = {
    "phq9": {"code": "44249-1", "display": "PHQ-9 total score [Reported]"},
    "phq2": {"code": "77564-3", "display": "PHQ-2 total score [Reported]"},
    "gad7": {"code": "69737-5", "display": "GAD-7 total score [Reported]"},
    "pcl5": {"code": "71354-5", "display": "PTSD Checklist - Civilian version"},
    "audit": {"code": "72109-2", "display": "AUDIT-C Total score"},
    "columbia_suicide": {"code": "73831-0", "display": "Columbia suicide severity rating"},
}


def generate_id() -> str:
    """Generate a UUID for FHIR resource identification.

    Returns:
        A UUID string suitable for FHIR resource IDs.
    """
    return str(uuid.uuid4())


def create_patient(
    family_name: str,
    given_name: str,
    birth_date: str,
    gender: str,
    mrn: Optional[str] = None,
    phone: Optional[str] = None,
    address_city: Optional[str] = None,
    address_state: Optional[str] = None,
    language: Optional[str] = None,
) -> dict[str, Any]:
    """Create a FHIR R4 Patient resource.

    Args:
        family_name: Patient's last name.
        given_name: Patient's first name.
        birth_date: Birth date in ISO format (YYYY-MM-DD).
        gender: Patient's gender (male, female, other, unknown).
        mrn: Medical record number.
        phone: Contact phone number.
        address_city: City of residence.
        address_state: State of residence.
        language: Preferred language code (e.g., "en").

    Returns:
        FHIR R4 Patient resource as a dictionary.
    """
    patient: dict[str, Any] = {
        "resourceType": "Patient",
        "id": generate_id(),
        "meta": {
            "profile": [
                "http://hl7.org/fhir/us/core/StructureDefinition/us-core-patient"
            ]
        },
        "name": [
            {
                "use": "official",
                "family": family_name,
                "given": [given_name],
            }
        ],
        "gender": gender,
        "birthDate": birth_date,
    }

    if mrn:
        patient["identifier"] = [
            {
                "use": "usual",
                "type": {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/v2-0203",
                            "code": "MR",
                            "display": "Medical Record Number",
                        }
                    ]
                },
                "system": "http://hospital.example.org/mrn",
                "value": mrn,
            }
        ]

    if phone:
        patient["telecom"] = [
            {"system": "phone", "value": phone, "use": "home"}
        ]

    if address_city or address_state:
        patient["address"] = [
            {
                "use": "home",
                "city": address_city or "",
                "state": address_state or "",
                "country": "US",
            }
        ]

    if language:
        patient["communication"] = [
            {
                "language": {
                    "coding": [
                        {
                            "system": "urn:ietf:bcp:47",
                            "code": language,
                        }
                    ]
                },
                "preferred": True,
            }
        ]

    return patient


def create_condition(
    patient_reference: str,
    code: str,
    code_system: str,
    display: str,
    clinical_status: str = "active",
    verification_status: str = "confirmed",
    category: str = "encounter-diagnosis",
    onset_date: Optional[str] = None,
    recorder_reference: Optional[str] = None,
    note: Optional[str] = None,
) -> dict[str, Any]:
    """Create a FHIR R4 Condition resource.

    Args:
        patient_reference: Reference to the Patient (e.g., "Patient/12345").
        code: The diagnosis code (e.g., "F33.1" for ICD-10).
        code_system: Code system key ("icd10", "snomed") or full URI.
        display: Human-readable display text for the code.
        clinical_status: Clinical status (active, recurrence, relapse, inactive, etc.).
        verification_status: Verification status (confirmed, provisional, differential, etc.).
        category: Condition category (encounter-diagnosis, problem-list-item).
        onset_date: Date the condition began (ISO format).
        recorder_reference: Reference to the documenting practitioner.
        note: Free-text clinical note about the condition.

    Returns:
        FHIR R4 Condition resource as a dictionary.
    """
    system_uri = FHIR_CODE_SYSTEMS.get(code_system, code_system)

    condition: dict[str, Any] = {
        "resourceType": "Condition",
        "id": generate_id(),
        "clinicalStatus": {
            "coding": [
                {
                    "system": FHIR_CODE_SYSTEMS["condition_clinical"],
                    "code": clinical_status,
                }
            ]
        },
        "verificationStatus": {
            "coding": [
                {
                    "system": FHIR_CODE_SYSTEMS["condition_verification"],
                    "code": verification_status,
                }
            ]
        },
        "category": [
            {
                "coding": [
                    {
                        "system": FHIR_CODE_SYSTEMS["condition_category"],
                        "code": category,
                        "display": category.replace("-", " ").title(),
                    }
                ]
            }
        ],
        "code": {
            "coding": [
                {
                    "system": system_uri,
                    "code": code,
                    "display": display,
                }
            ],
            "text": display,
        },
        "subject": {
            "reference": patient_reference,
        },
    }

    if onset_date:
        condition["onsetDateTime"] = onset_date

    if recorder_reference:
        condition["recorder"] = {"reference": recorder_reference}

    if note:
        condition["note"] = [{"text": note}]

    return condition


def create_observation(
    patient_reference: str,
    loinc_code: str,
    loinc_display: str,
    value: Any,
    value_type: str = "quantity",
    unit: str = "score",
    status: str = "final",
    category: str = "survey",
    effective_date: Optional[str] = None,
    interpretation_code: Optional[str] = None,
    interpretation_display: Optional[str] = None,
    note: Optional[str] = None,
) -> dict[str, Any]:
    """Create a FHIR R4 Observation resource.

    Args:
        patient_reference: Reference to the Patient.
        loinc_code: LOINC code for the observation.
        loinc_display: Display text for the LOINC code.
        value: The observation value (numeric, string, or code).
        value_type: Type of value ("quantity", "string", "codeableconcept").
        unit: Unit of measurement (for quantity values).
        status: Observation status (final, preliminary, amended, etc.).
        category: Observation category (survey, vital-signs, laboratory, etc.).
        effective_date: When the observation was made (ISO format).
        interpretation_code: Interpretation code (H, L, A, etc.).
        interpretation_display: Interpretation display text.
        note: Free-text note about the observation.

    Returns:
        FHIR R4 Observation resource as a dictionary.
    """
    observation: dict[str, Any] = {
        "resourceType": "Observation",
        "id": generate_id(),
        "status": status,
        "category": [
            {
                "coding": [
                    {
                        "system": FHIR_CODE_SYSTEMS["observation_category"],
                        "code": category,
                        "display": category.replace("-", " ").title(),
                    }
                ]
            }
        ],
        "code": {
            "coding": [
                {
                    "system": FHIR_CODE_SYSTEMS["loinc"],
                    "code": loinc_code,
                    "display": loinc_display,
                }
            ],
            "text": loinc_display,
        },
        "subject": {
            "reference": patient_reference,
        },
    }

    # Set effective date
    if effective_date:
        observation["effectiveDateTime"] = effective_date
    else:
        observation["effectiveDateTime"] = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    # Set value based on type
    if value_type == "quantity":
        observation["valueQuantity"] = {
            "value": value,
            "unit": unit,
            "system": "http://unitsofmeasure.org",
            "code": "{" + unit + "}",
        }
    elif value_type == "string":
        observation["valueString"] = str(value)
    elif value_type == "codeableconcept":
        observation["valueCodeableConcept"] = value

    # Set interpretation if provided
    if interpretation_code:
        observation["interpretation"] = [
            {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation",
                        "code": interpretation_code,
                        "display": interpretation_display or interpretation_code,
                    }
                ]
            }
        ]

    if note:
        observation["note"] = [{"text": note}]

    return observation


def create_observation_from_assessment(
    patient_reference: str,
    assessment_type: str,
    score: int,
    effective_date: Optional[str] = None,
    note: Optional[str] = None,
) -> dict[str, Any]:
    """Create an Observation from a standard mental health assessment.

    Convenience function that maps common assessment types to their
    LOINC codes and appropriate interpretation.

    Args:
        patient_reference: Reference to the Patient.
        assessment_type: Assessment type key (phq9, gad7, pcl5, audit, phq2).
        score: The total score.
        effective_date: When the assessment was administered.
        note: Optional clinical note.

    Returns:
        FHIR R4 Observation resource.

    Raises:
        ValueError: If assessment_type is not recognized.
    """
    if assessment_type not in LOINC_MENTAL_HEALTH:
        raise ValueError(
            f"Unknown assessment type: {assessment_type}. "
            f"Supported: {list(LOINC_MENTAL_HEALTH.keys())}"
        )

    loinc = LOINC_MENTAL_HEALTH[assessment_type]

    # Determine interpretation based on assessment type and score
    interpretation = _interpret_assessment_score(assessment_type, score)

    return create_observation(
        patient_reference=patient_reference,
        loinc_code=loinc["code"],
        loinc_display=loinc["display"],
        value=score,
        value_type="quantity",
        unit="score",
        category="survey",
        effective_date=effective_date,
        interpretation_code=interpretation.get("code"),
        interpretation_display=interpretation.get("display"),
        note=note,
    )


def create_document_reference(
    patient_reference: str,
    document_type: str,
    content_text: str,
    author_reference: Optional[str] = None,
    document_date: Optional[str] = None,
) -> dict[str, Any]:
    """Create a FHIR R4 DocumentReference resource.

    Used to reference the original clinical document that was processed
    by the LLM pipeline.

    Args:
        patient_reference: Reference to the Patient.
        document_type: Type of document (e.g., "therapy-note", "progress-note").
        content_text: The document text content (or URL to the document).
        author_reference: Reference to the authoring Practitioner.
        document_date: Date the document was created.

    Returns:
        FHIR R4 DocumentReference resource.
    """
    doc_ref: dict[str, Any] = {
        "resourceType": "DocumentReference",
        "id": generate_id(),
        "status": "current",
        "type": {
            "coding": [
                {
                    "system": FHIR_CODE_SYSTEMS["loinc"],
                    "code": "11488-4",
                    "display": "Consult note",
                }
            ],
            "text": document_type,
        },
        "subject": {
            "reference": patient_reference,
        },
        "date": document_date or datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "content": [
            {
                "attachment": {
                    "contentType": "text/plain",
                    "data": content_text[:1000],  # Truncate for demo
                }
            }
        ],
    }

    if author_reference:
        doc_ref["author"] = [{"reference": author_reference}]

    return doc_ref


def create_transaction_bundle(
    resources: list[dict[str, Any]],
) -> dict[str, Any]:
    """Wrap multiple FHIR resources into a transaction Bundle.

    A transaction bundle ensures all resources are created atomically —
    either all succeed or all fail. Essential for clinical data integrity.

    Args:
        resources: List of FHIR resource dictionaries.

    Returns:
        FHIR R4 Bundle resource of type "transaction".
    """
    entries: list[dict[str, Any]] = []

    for resource in resources:
        resource_type = resource.get("resourceType", "Unknown")
        entries.append({
            "fullUrl": f"urn:uuid:{resource.get('id', generate_id())}",
            "resource": resource,
            "request": {
                "method": "POST",
                "url": resource_type,
            },
        })

    return {
        "resourceType": "Bundle",
        "id": generate_id(),
        "type": "transaction",
        "timestamp": datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "entry": entries,
    }


def _interpret_assessment_score(
    assessment_type: str,
    score: int,
) -> dict[str, str]:
    """Determine clinical interpretation of an assessment score.

    Args:
        assessment_type: The assessment type key.
        score: The total score.

    Returns:
        Dictionary with 'code' and 'display' for the interpretation.
    """
    interpretations: dict[str, list[tuple[int, str, str]]] = {
        "phq9": [
            (4, "N", "Normal"),
            (9, "L", "Mild depression"),
            (14, "A", "Moderate depression"),
            (19, "H", "Moderately severe depression"),
            (27, "HH", "Severe depression"),
        ],
        "gad7": [
            (4, "N", "Minimal anxiety"),
            (9, "L", "Mild anxiety"),
            (14, "A", "Moderate anxiety"),
            (21, "H", "Severe anxiety"),
        ],
        "phq2": [
            (2, "N", "Negative screen"),
            (6, "A", "Positive screen — further evaluation recommended"),
        ],
        "pcl5": [
            (30, "N", "Below clinical threshold"),
            (80, "H", "Above clinical threshold for PTSD"),
        ],
        "audit": [
            (3, "N", "Low risk"),
            (7, "A", "Moderate risk"),
            (12, "H", "High risk / harmful drinking"),
        ],
    }

    thresholds = interpretations.get(assessment_type, [])
    for threshold, code, display in thresholds:
        if score <= threshold:
            return {"code": code, "display": display}

    # If score exceeds all thresholds, return the highest
    if thresholds:
        return {"code": thresholds[-1][1], "display": thresholds[-1][2]}

    return {"code": "N", "display": "Normal"}


if __name__ == "__main__":
    import json

    # Demo: Create resources from LLM-extracted data
    print("FHIR R4 Resource Mapper — Demo")
    print("=" * 50)

    # Create a patient
    patient = create_patient(
        family_name="Doe",
        given_name="Jane",
        birth_date="1985-03-14",
        gender="female",
        mrn="MRN-12345",
    )
    patient_ref = f"Patient/{patient['id']}"
    print(f"\nPatient: {json.dumps(patient, indent=2)[:200]}...")

    # Create a condition (depression)
    condition = create_condition(
        patient_reference=patient_ref,
        code="F33.1",
        code_system="icd10",
        display="Major depressive disorder, recurrent, moderate",
        onset_date="2025-01-06",
    )
    print(f"\nCondition: {json.dumps(condition, indent=2)[:200]}...")

    # Create an observation (PHQ-9)
    observation = create_observation_from_assessment(
        patient_reference=patient_ref,
        assessment_type="phq9",
        score=19,
        effective_date="2025-01-06",
        note="Administered during intake assessment",
    )
    print(f"\nObservation: {json.dumps(observation, indent=2)[:200]}...")

    # Create a bundle
    bundle = create_transaction_bundle([patient, condition, observation])
    print(f"\nBundle: {len(bundle['entry'])} entries")
    print(f"Bundle type: {bundle['type']}")
