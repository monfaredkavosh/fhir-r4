# FHIR R4 for Clinical AI/LLM Development

FHIR (Fast Healthcare Interoperability Resources) R4 is the dominant standard for healthcare data exchange. When your LLM extracts diagnoses, medications, and assessment scores from clinical notes, downstream EHR systems (Epic, Cerner) expect FHIR-formatted JSON. This module covers the full pipeline: mapping LLM-extracted clinical data to valid FHIR R4 resources, validating them against structural and coding requirements, and packaging them as atomic transaction bundles.

![FHIR Mapping Pipeline](docs/images/fhir_mapping_pipeline.png)

---

## The LLM-to-FHIR Pipeline

The core workflow transforms unstructured clinical text into structured, standards-compliant FHIR resources:

```
Clinical Note (free text)
    |
    v
LLM Extraction (structured JSON with diagnoses, scores, medications)
    |
    v
FHIR Mapper (Python: maps each extracted element to the correct FHIR resource)
    |
    v
Validator (checks required fields, code systems, reference integrity)
    |
    v
Transaction Bundle (atomic FHIR bundle ready for EHR API submission)
```

### Input: Raw Clinical Note

```
THERAPY SESSION NOTE
Client: Maria Gonzalez | Client ID: CLT-7890 | DOB: 1992-03-14
Date: 2025-02-20 | Session #: 4 | Duration: 50 minutes

SUBJECTIVE:
Client reports her mood has been "about a 4 out of 10" this week.
PHQ-9 today: 16 (moderately severe depression)
GAD-7 today: 15 (severe anxiety)
AUDIT-C score: 5 (positive screen, indicating at-risk drinking)

ASSESSMENT:
1. Major depressive disorder, recurrent, moderate (F33.1)
2. Generalized anxiety disorder (F41.1)
3. Alcohol use, at-risk pattern
```

### LLM Extraction Output

The LLM converts free text into structured JSON (see `inputs/sample_llm_extraction.json`):

```json
{
  "diagnoses": [
    {
      "description": "Major depressive disorder, recurrent, moderate",
      "icd10_code": "F33.1",
      "clinical_status": "active",
      "verification_status": "confirmed"
    }
  ],
  "assessment_scores": [
    { "instrument": "PHQ-9", "loinc_code": "44249-1", "score": 16 },
    { "instrument": "GAD-7", "loinc_code": "69737-5", "score": 15 },
    { "instrument": "AUDIT-C", "loinc_code": "72109-2", "score": 5 }
  ]
}
```

### FHIR Output: Transaction Bundle

The mapper produces a complete transaction bundle with 7 resources:

| Resource | Purpose | Code System |
|----------|---------|-------------|
| Patient | Maria Gonzalez demographics | MRN identifier |
| Condition | MDD, recurrent, moderate | ICD-10: F33.1 |
| Condition | Generalized anxiety disorder | ICD-10: F41.1 |
| Observation | PHQ-9 score = 16 | LOINC: 44249-1 |
| Observation | GAD-7 score = 15 | LOINC: 69737-5 |
| Observation | AUDIT-C score = 5 | LOINC: 72109-2 |
| DocumentReference | Source therapy note | LOINC: 11488-4 |

---

## FHIR Resource Relationships

![Resource Relationships](docs/images/resource_relationships.png)

Every clinical resource (Condition, Observation, DocumentReference) references a Patient through the `subject` field. The transaction Bundle wraps all resources for atomic submission -- either all succeed or all fail.

## Validation

![Validation Results](docs/images/validation_results.png)

The validator checks structural requirements (required fields, valid status values), code system URIs (ICD-10, LOINC, SNOMED), and reference integrity within bundles. All generated resources pass validation with zero errors.

---

## Repository Structure

```
07-fhir-r4/
  inputs/
    sample_clinical_note.txt        # Raw therapy session note
    sample_llm_extraction.json      # What the LLM extracted (structured JSON)
  outputs/
    fhir_patient.json               # Generated FHIR Patient resource
    fhir_condition_depression.json  # Generated FHIR Condition (MDD)
    fhir_observation_phq9.json      # Generated FHIR Observation (PHQ-9)
    fhir_transaction_bundle.json    # Complete transaction bundle (7 resources)
  examples/
    sample_patient.json             # Reference FHIR Patient resource
    sample_condition.json           # Reference FHIR Condition resource
    sample_observation.json         # Reference FHIR Observation resource
    sample_bundle.json              # Reference FHIR Bundle resource
    llm_to_fhir.py                  # End-to-end pipeline: note -> LLM -> FHIR
  src/
    fhir_mapper.py                  # Maps LLM-extracted data to FHIR R4 resources
    fhir_validator.py               # Validates FHIR structure and code systems
  scripts/
    generate_figures.py             # Generate all figures in docs/images/
  docs/images/                      # Generated PNG figures
  notes.md                          # Detailed study notes
  requirements.txt                  # Python dependencies
```

## Code Systems Used

| System | URI | Purpose | Example |
|--------|-----|---------|---------|
| ICD-10-CM | `http://hl7.org/fhir/sid/icd-10-cm` | Diagnoses | F33.1 (MDD, recurrent, moderate) |
| SNOMED CT | `http://snomed.info/sct` | Clinical terms | 35489007 (Depressive disorder) |
| LOINC | `http://loinc.org` | Assessments, labs | 44249-1 (PHQ-9 total score) |
| RxNorm | `http://www.nlm.nih.gov/research/umls/rxnorm` | Medications | 312938 (sertraline 100mg) |

## Key FHIR R4 Resources for Mental Health AI

### Patient
Central resource -- every clinical resource references a Patient. Contains demographics, identifiers (MRN), contact information.

### Condition
Maps diagnoses to ICD-10/SNOMED codes. Includes clinical status (active, remission, resolved) and verification status (confirmed, provisional).

### Observation
The most versatile resource. Used for PHQ-9 scores (LOINC 44249-1), GAD-7 scores (LOINC 69737-5), AUDIT-C scores (LOINC 72109-2), vitals, and lab results.

### Bundle
Container that wraps multiple resources into an atomic transaction. Essential for clinical data integrity -- all extracted resources succeed or fail together.

## Key Takeaways

1. **FHIR is the bridge between LLM output and clinical workflow.** Your AI extracts meaning; FHIR encodes it in a format that flows into Epic, Cerner, or any FHIR-compliant system.

2. **Always use standard code systems.** An ICD-10 code is universally understood; "depression" as free text is ambiguous.

3. **Validate before sending.** Invalid FHIR is rejected at the EHR boundary. The validator catches missing required fields, invalid code system URIs, and broken references.

4. **LLMs generate plausible but invalid codes.** Always validate ICD-10 and LOINC codes against the official code sets -- do not trust the model's output without verification.

5. **Transaction bundles ensure atomicity.** A Condition without its associated Patient should never exist in the EHR.

## Setup

```bash
pip install -r requirements.txt
python scripts/generate_figures.py   # Regenerate figures
python examples/llm_to_fhir.py      # Run the full pipeline demo
```

## License

MIT -- see [LICENSE](LICENSE).
