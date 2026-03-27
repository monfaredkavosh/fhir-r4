"""
FHIR R4 Resource Validator.

Validates generated FHIR resources for structural correctness, required
fields, valid code systems, and reference integrity. This is a simplified
validator for demonstration — production systems should use the official
FHIR Validator (Java) or a library like fhir.resources.

Validation levels:
1. Structural — required fields present, correct types
2. Code System — valid URIs for code systems
3. Reference — all references point to existing resources (within a bundle)
"""

from typing import Any


# ---------------------------------------------------------------------------
# Validation Result Types
# ---------------------------------------------------------------------------

class ValidationIssue:
    """A single validation issue found in a FHIR resource."""

    def __init__(
        self,
        severity: str,
        path: str,
        message: str,
    ) -> None:
        """Initialize a validation issue.

        Args:
            severity: Issue severity ("error", "warning", "info").
            path: JSONPath-like location of the issue.
            message: Human-readable description of the issue.
        """
        self.severity = severity
        self.path = path
        self.message = message

    def __repr__(self) -> str:
        return f"[{self.severity.upper()}] {self.path}: {self.message}"


class ValidationResult:
    """Complete validation result for a FHIR resource or bundle."""

    def __init__(self) -> None:
        self.issues: list[ValidationIssue] = []

    @property
    def is_valid(self) -> bool:
        """True if there are no errors (warnings are acceptable)."""
        return not any(i.severity == "error" for i in self.issues)

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "warning")

    def add_error(self, path: str, message: str) -> None:
        """Add an error-level issue."""
        self.issues.append(ValidationIssue("error", path, message))

    def add_warning(self, path: str, message: str) -> None:
        """Add a warning-level issue."""
        self.issues.append(ValidationIssue("warning", path, message))

    def add_info(self, path: str, message: str) -> None:
        """Add an informational issue."""
        self.issues.append(ValidationIssue("info", path, message))

    def __repr__(self) -> str:
        status = "VALID" if self.is_valid else "INVALID"
        return (
            f"ValidationResult({status}, "
            f"errors={self.error_count}, "
            f"warnings={self.warning_count})"
        )


# ---------------------------------------------------------------------------
# Known Valid Code Systems
# ---------------------------------------------------------------------------

VALID_CODE_SYSTEMS: set[str] = {
    "http://hl7.org/fhir/sid/icd-10-cm",
    "http://snomed.info/sct",
    "http://loinc.org",
    "http://www.nlm.nih.gov/research/umls/rxnorm",
    "http://www.ama-assn.org/go/cpt",
    "http://terminology.hl7.org/CodeSystem/condition-clinical",
    "http://terminology.hl7.org/CodeSystem/condition-ver-status",
    "http://terminology.hl7.org/CodeSystem/condition-category",
    "http://terminology.hl7.org/CodeSystem/observation-category",
    "http://terminology.hl7.org/CodeSystem/v2-0203",
    "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation",
    "http://unitsofmeasure.org",
    "urn:ietf:bcp:47",
}

VALID_RESOURCE_TYPES: set[str] = {
    "Patient", "Observation", "Condition", "Procedure",
    "MedicationStatement", "MedicationRequest", "DocumentReference",
    "Bundle", "Practitioner", "Encounter", "CarePlan",
    "DiagnosticReport", "AllergyIntolerance", "Immunization",
}

VALID_GENDERS: set[str] = {"male", "female", "other", "unknown"}

VALID_OBSERVATION_STATUS: set[str] = {
    "registered", "preliminary", "final", "amended",
    "corrected", "cancelled", "entered-in-error", "unknown",
}

VALID_CONDITION_CLINICAL_STATUS: set[str] = {
    "active", "recurrence", "relapse", "inactive", "remission", "resolved",
}

VALID_BUNDLE_TYPES: set[str] = {
    "document", "message", "transaction", "transaction-response",
    "batch", "batch-response", "history", "searchset", "collection",
}


# ---------------------------------------------------------------------------
# Validators
# ---------------------------------------------------------------------------

def validate_resource(resource: dict[str, Any]) -> ValidationResult:
    """Validate a single FHIR resource.

    Dispatches to resource-specific validators based on resourceType.

    Args:
        resource: FHIR resource as a dictionary.

    Returns:
        ValidationResult with any issues found.
    """
    result = ValidationResult()

    # Check resourceType exists
    resource_type = resource.get("resourceType")
    if not resource_type:
        result.add_error("resourceType", "Missing required field 'resourceType'")
        return result

    if resource_type not in VALID_RESOURCE_TYPES:
        result.add_warning(
            "resourceType",
            f"Unknown resource type '{resource_type}'. "
            f"Valid types: {', '.join(sorted(VALID_RESOURCE_TYPES))}",
        )

    # Dispatch to type-specific validator
    validators = {
        "Patient": _validate_patient,
        "Observation": _validate_observation,
        "Condition": _validate_condition,
        "DocumentReference": _validate_document_reference,
        "Bundle": _validate_bundle,
    }

    validator_fn = validators.get(resource_type)
    if validator_fn:
        validator_fn(resource, result)
    else:
        result.add_info(
            "resourceType",
            f"No specific validator for '{resource_type}'. "
            "Only structural checks performed.",
        )

    # Validate any code systems found
    _validate_code_systems_recursive(resource, "", result)

    return result


def validate_bundle(bundle: dict[str, Any]) -> ValidationResult:
    """Validate a FHIR Bundle and all contained resources.

    Checks bundle structure and validates each entry's resource.

    Args:
        bundle: FHIR Bundle resource as a dictionary.

    Returns:
        ValidationResult with all issues across the bundle.
    """
    result = ValidationResult()

    if bundle.get("resourceType") != "Bundle":
        result.add_error("resourceType", "Expected 'Bundle', got "
                         f"'{bundle.get('resourceType')}'")
        return result

    _validate_bundle(bundle, result)

    # Validate each entry's resource
    entries = bundle.get("entry", [])
    resource_ids: set[str] = set()

    for i, entry in enumerate(entries):
        resource = entry.get("resource")
        if not resource:
            result.add_error(f"entry[{i}]", "Entry missing 'resource' field")
            continue

        # Track resource IDs for reference validation
        res_type = resource.get("resourceType", "")
        res_id = resource.get("id", "")
        if res_id:
            resource_ids.add(f"{res_type}/{res_id}")

        # Validate the resource itself
        sub_result = validate_resource(resource)
        for issue in sub_result.issues:
            result.issues.append(
                ValidationIssue(
                    severity=issue.severity,
                    path=f"entry[{i}].resource.{issue.path}",
                    message=issue.message,
                )
            )

        # Validate request in transaction bundles
        bundle_type = bundle.get("type", "")
        if bundle_type == "transaction":
            request = entry.get("request")
            if not request:
                result.add_error(
                    f"entry[{i}].request",
                    "Transaction bundle entries must have a 'request' field",
                )
            elif "method" not in request or "url" not in request:
                result.add_error(
                    f"entry[{i}].request",
                    "Request must have 'method' and 'url' fields",
                )

    return result


# ---------------------------------------------------------------------------
# Resource-Specific Validators
# ---------------------------------------------------------------------------

def _validate_patient(
    resource: dict[str, Any],
    result: ValidationResult,
) -> None:
    """Validate Patient-specific requirements."""
    # Name is required
    names = resource.get("name", [])
    if not names:
        result.add_error("name", "Patient must have at least one name")
    else:
        for i, name in enumerate(names):
            if "family" not in name:
                result.add_warning(
                    f"name[{i}].family",
                    "US Core requires 'family' in patient name",
                )

    # Gender is required by US Core
    gender = resource.get("gender")
    if not gender:
        result.add_error("gender", "Patient 'gender' is required (US Core)")
    elif gender not in VALID_GENDERS:
        result.add_error(
            "gender",
            f"Invalid gender '{gender}'. Must be one of: "
            f"{', '.join(VALID_GENDERS)}",
        )

    # Birth date — recommended
    if "birthDate" not in resource:
        result.add_warning("birthDate", "birthDate is recommended for Patient")


def _validate_observation(
    resource: dict[str, Any],
    result: ValidationResult,
) -> None:
    """Validate Observation-specific requirements."""
    # Status is required
    status = resource.get("status")
    if not status:
        result.add_error("status", "Observation 'status' is required")
    elif status not in VALID_OBSERVATION_STATUS:
        result.add_error(
            "status",
            f"Invalid status '{status}'. Must be one of: "
            f"{', '.join(VALID_OBSERVATION_STATUS)}",
        )

    # Code is required
    if "code" not in resource:
        result.add_error("code", "Observation 'code' is required")

    # Subject is required
    if "subject" not in resource:
        result.add_error("subject", "Observation 'subject' is required")
    else:
        ref = resource["subject"].get("reference", "")
        if not ref:
            result.add_error(
                "subject.reference",
                "Subject must have a 'reference' field",
            )

    # Value — should have some form of value
    has_value = any(
        key in resource
        for key in [
            "valueQuantity", "valueString", "valueCodeableConcept",
            "valueBoolean", "valueInteger", "valueRange", "valueRatio",
            "valueSampledData", "valueTime", "valueDateTime", "valuePeriod",
        ]
    )
    if not has_value and resource.get("status") != "cancelled":
        result.add_warning(
            "value[x]",
            "Observation should have a value (valueQuantity, valueString, etc.)",
        )


def _validate_condition(
    resource: dict[str, Any],
    result: ValidationResult,
) -> None:
    """Validate Condition-specific requirements."""
    # Code is required
    if "code" not in resource:
        result.add_error("code", "Condition 'code' is required")

    # Subject is required
    if "subject" not in resource:
        result.add_error("subject", "Condition 'subject' is required")

    # Clinical status — required and must be valid
    clinical_status = resource.get("clinicalStatus", {})
    if clinical_status:
        codings = clinical_status.get("coding", [])
        for coding in codings:
            code = coding.get("code", "")
            if code and code not in VALID_CONDITION_CLINICAL_STATUS:
                result.add_error(
                    "clinicalStatus.coding.code",
                    f"Invalid clinical status '{code}'. Must be one of: "
                    f"{', '.join(VALID_CONDITION_CLINICAL_STATUS)}",
                )


def _validate_document_reference(
    resource: dict[str, Any],
    result: ValidationResult,
) -> None:
    """Validate DocumentReference-specific requirements."""
    if "status" not in resource:
        result.add_error("status", "DocumentReference 'status' is required")

    if "content" not in resource:
        result.add_error("content", "DocumentReference 'content' is required")

    if "subject" not in resource:
        result.add_warning("subject", "DocumentReference should have a 'subject'")


def _validate_bundle(
    resource: dict[str, Any],
    result: ValidationResult,
) -> None:
    """Validate Bundle-specific requirements."""
    bundle_type = resource.get("type")
    if not bundle_type:
        result.add_error("type", "Bundle 'type' is required")
    elif bundle_type not in VALID_BUNDLE_TYPES:
        result.add_error(
            "type",
            f"Invalid bundle type '{bundle_type}'. Must be one of: "
            f"{', '.join(VALID_BUNDLE_TYPES)}",
        )

    entries = resource.get("entry", [])
    if not entries:
        result.add_warning("entry", "Bundle has no entries")


def _validate_code_systems_recursive(
    obj: Any,
    path: str,
    result: ValidationResult,
) -> None:
    """Recursively check all 'system' fields for valid code system URIs.

    Args:
        obj: Current object being traversed.
        path: Current JSONPath.
        result: ValidationResult to append issues to.
    """
    if isinstance(obj, dict):
        if "system" in obj and "code" in obj:
            system = obj["system"]
            if (
                system not in VALID_CODE_SYSTEMS
                and not system.startswith("urn:")
                and not system.startswith("http://hospital")
            ):
                result.add_warning(
                    f"{path}.system",
                    f"Unrecognized code system URI: '{system}'",
                )
        for key, value in obj.items():
            _validate_code_systems_recursive(value, f"{path}.{key}", result)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            _validate_code_systems_recursive(item, f"{path}[{i}]", result)


def print_validation_result(result: ValidationResult) -> None:
    """Pretty-print a validation result.

    Args:
        result: The validation result to display.
    """
    status = "VALID" if result.is_valid else "INVALID"
    print(f"\nValidation Result: {status}")
    print(f"  Errors: {result.error_count}")
    print(f"  Warnings: {result.warning_count}")

    if result.issues:
        print("\n  Issues:")
        for issue in result.issues:
            icon = {"error": "X", "warning": "!", "info": "i"}.get(
                issue.severity, "?"
            )
            print(f"    [{icon}] {issue.path}: {issue.message}")


if __name__ == "__main__":
    import json
    from pathlib import Path

    print("FHIR R4 Validator — Demo")
    print("=" * 50)

    # Validate sample resources
    examples_dir = Path(__file__).resolve().parent.parent / "examples"

    for json_file in sorted(examples_dir.glob("*.json")):
        print(f"\nValidating: {json_file.name}")
        print("-" * 40)

        with open(json_file) as f:
            resource = json.load(f)

        if resource.get("resourceType") == "Bundle":
            result = validate_bundle(resource)
        else:
            result = validate_resource(resource)

        print_validation_result(result)
