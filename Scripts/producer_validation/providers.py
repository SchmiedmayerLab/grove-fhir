"""Connected-provider profile, issued, lineage, and identity validation."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

from typing import Any

from .context import CATALOG_ROOT, MEASUREMENT_BY_PROFILE
from .diagnostics import ProducerValidationError, contract_failure
from .identity import typed_resource_identifiers
from .io import read_json


PROVIDER_IDENTITY_PROFILES = {
    "https://grovealliance.org/fhir/providers/StructureDefinition/providers-observation",
    "https://grovealliance.org/fhir/providers/StructureDefinition/providers-recording-document",
    "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation",
    "https://grovealliance.org/fhir/oura/StructureDefinition/oura-observation",
    "https://grovealliance.org/fhir/google-health/StructureDefinition/google-health-observation",
}

WORKOUT_ACTIVITY_SYSTEM = "https://grovealliance.org/fhir/mobile/CodeSystem/grove-workout-activity"
# The canonical JSON keeps the order of an array, so the order is part of the record version.
EXTENSION_ORDER = (
    "https://grovealliance.org/fhir/mobile/StructureDefinition/grove-recording-method",
    "http://hl7.org/fhir/StructureDefinition/observation-gatewayDevice",
    "http://hl7.org/fhir/StructureDefinition/workflow-researchStudy",
    "https://grovealliance.org/fhir/providers/StructureDefinition/provider",
    "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type",
)
ADMITTED_OBSERVATION_STATUSES = frozenset({"supported", "platform-exclusive"})

def validate_provider_claim(resource: dict[str, Any], label: str) -> None:
    """Require the exact source-neutral plus adapter pair on connected raw data."""
    if resource.get("resourceType") != "DocumentReference":
        return
    profiles = resource.get("meta", {}).get("profile", [])
    if not isinstance(profiles, list):
        raise ProducerValidationError(f"{label} has invalid meta.profile")
    claim = read_json(CATALOG_ROOT / "profile-claims.json")[
        "providerRecordingDocumentClaim"
    ]
    if claim["profiles"][1] not in profiles:
        return
    if len(profiles) != claim["cardinality"] or set(profiles) != set(claim["profiles"]):
        raise ProducerValidationError(
            f"{label} Provider Recording Document must directly claim exactly "
            "the source-neutral and connected adapter profiles"
        )


def validate_workout_type(
    resource: dict[str, Any], label: str, catalog: dict[str, Any], provider: dict[str, Any], measurement_id: str
) -> None:
    """Require the provider's exact workout type beside the shared activity its table gives."""
    elements = [
        element
        for candidate in catalog["providers"]
        for source in candidate["sourceTypes"]
        for element in source["elements"]
        if "activityTypes" in element
    ]
    value = resource.get("valueCodeableConcept") or {}
    codings = value.get("coding", [])
    text = value.get("text") if isinstance(value.get("text"), str) else None
    systems = {element["activityCodeSystem"] for element in elements}
    # The order is part of the record version, so the complete list is compared.
    stated = [(coding.get("system"), coding.get("code")) for coding in codings]
    exact = [coding for coding in codings if coding.get("system") in systems]
    element = next(
        (element for source in provider["sourceTypes"] for element in source["elements"] if "activityPath" in element),
        None,
    )
    if measurement_id != "workout" or element is None:
        if exact:
            raise ProducerValidationError(f"{label} carries a workout type its source does not state")
        return
    if "activityTypes" not in element:
        # The provider documents no list of activities, so its text stands for the exact type.
        if stated != [(WORKOUT_ACTIVITY_SYSTEM, "other")] or not text:
            raise ProducerValidationError(
                f"{label} workout must carry the shared activity other as its only coding and "
                f"the exact {provider['title']} activity as text"
            )
        return
    if exact:
        code = exact[0].get("code")
        admitted = code in element["activityTypes"]
        expected = [
            (WORKOUT_ACTIVITY_SYSTEM, element["activityMapping"].get(code, "other")),
            (element["activityCodeSystem"], code),
        ]
    else:
        admitted = bool(text) and text not in {*element["activityTypes"], *element["activityExclusions"]}
        expected = [(WORKOUT_ACTIVITY_SYSTEM, "other")]
    if not admitted or stated != expected:
        raise ProducerValidationError(
            f"{label} workout must carry the shared activity the adapter catalog gives, then the exact "
            f"{provider['title']} type, or only the shared activity other and an unlisted type as text"
        )


def validate_displays(resource: dict[str, Any], label: str, measurement: dict[str, Any]) -> None:
    """Require the displays that make two conversions of one provider record equal."""
    def displays(element: str) -> list[Any]:
        return [coding.get("display") for coding in (resource.get(element) or {}).get("coding", [])]

    stated = {
        (row["system"], row["code"]): row.get("display")
        for row in (measurement["code"], *(measurement.get("requiredCodings") or []), *(measurement.get("components") or []))
    }
    codes = [resource.get("code"), *(component.get("code") for component in resource.get("component") or [])]
    for coding in (coding for concept in codes for coding in (concept or {}).get("coding", [])):
        key = (coding.get("system"), coding.get("code"))
        if key in stated and coding.get("display") != stated[key]:
            raise ProducerValidationError(
                f"{label} {measurement['id']} must state exactly the catalog's display on its measurement code"
            )
    category = measurement.get("category")
    categories = [concept.get("coding") for concept in resource.get("category") or []]
    if categories != ([[category]] if category else []):
        raise ProducerValidationError(
            f"{label} {measurement['id']} must state exactly the catalog's category with its display, or none"
        )
    if any(display is not None for display in displays("valueCodeableConcept")):
        raise ProducerValidationError(f"{label} {measurement['id']} must state no display on a result coding")
    expected = (measurement.get("method") or {}).get("display")
    if any(display != expected for display in displays("method")):
        raise ProducerValidationError(
            f"{label} {measurement['id']} must state the catalog's display on a fixed method and none on a selected one"
        )


def validate_recording_method(
    resource: dict[str, Any], label: str, provider: dict[str, Any], source_type: str
) -> None:
    """Admit only a capture mode the provider documents, before the other shared extensions."""
    extensions = [item for item in resource.get("extension") or [] if item.get("url") in EXTENSION_ORDER]
    positions = [EXTENSION_ORDER.index(item["url"]) for item in extensions]
    if positions != sorted(positions):
        raise ProducerValidationError(
            f"{label} must order its extensions as recording method, gateway Device, studies, provider, source type"
        )
    service = source_type.partition("/")[2].partition(":")[0]
    admitted = [
        mode["recordingMethod"]
        for mode in provider["captureModes"]
        if service in mode.get("appliesTo", [service])
    ]
    stated = [item.get("valueCoding") for item in extensions if item["url"] == EXTENSION_ORDER[0]]
    if len(stated) > 1 or any(coding not in admitted for coding in stated):
        raise ProducerValidationError(
            f"{label} states a recording method that its source type does not document, or without the exact display"
        )


def validate_provider_identity(resource: dict[str, Any], label: str) -> None:
    """Validate provider lineage and deterministic source/output business identity."""
    if resource.get("resourceType") not in {"Observation", "DocumentReference"}:
        return
    profiles = resource.get("meta", {}).get("profile", [])
    if not isinstance(profiles, list):
        return
    if not set(profiles) & PROVIDER_IDENTITY_PROFILES:
        return
    catalog = read_json(CATALOG_ROOT / "providers-adapter.json")
    typed = typed_resource_identifiers(resource, label)
    if "source-record" not in typed or "source-output" not in typed:
        raise ProducerValidationError(
            f"{label} must carry typed source-record and source-output identifiers"
        )
    business_values = {typed["source-record"][1], typed["source-output"][1]}
    if resource.get("id") in business_values:
        raise ProducerValidationError(
            f"{label} must not copy a Provider business identifier into Resource.id"
        )
    provider_url = (
        "https://grovealliance.org/fhir/providers/StructureDefinition/"
        "provider"
    )
    extensions = resource.get("extension", [])
    providers = [
        item.get("valueCode") for item in extensions
        if isinstance(item, dict) and item.get("url") == provider_url
    ] if isinstance(extensions, list) else []
    admitted_providers = {item["id"] for item in catalog["providers"]}
    if len(providers) != 1 or providers[0] not in admitted_providers:
        raise ProducerValidationError(
            f"{label} must carry exactly one admitted Provider provider"
        )
    source_type_url = catalog["sourceTypeExtension"]["url"]
    source_types = [
        item.get("valueCode") for item in extensions
        if isinstance(item, dict) and item.get("url") == source_type_url
    ] if isinstance(extensions, list) else []
    if len(source_types) != 1 or not isinstance(source_types[0], str):
        raise contract_failure(
            "mobile-output.adapter-source-marker",
            "Observation.extension",
            f"{label} must carry exactly one coded Provider source type",
        )
    provider = next(item for item in catalog["providers"] if item["id"] == providers[0])
    ordinary = {
        f"{provider['id']}/{item['token']}": item
        for item in provider["sourceTypes"]
    }
    grouped = {
        f"{provider['id']}/{item['token']}": item
        for item in provider.get("groupedMappings", [])
    }
    source_row = ordinary.get(source_types[0])
    grouped_row = grouped.get(source_types[0])
    if source_row is None and grouped_row is None:
        raise ProducerValidationError(
            f"{label} uses an unknown or cross-provider Provider source type"
        )
    if resource["resourceType"] == "DocumentReference":
        if source_row is None or "raw" not in source_row:
            raise ProducerValidationError(
                f"{label} source type does not admit a Recording Document"
            )
    else:
        if "issued" in resource:
            raise ProducerValidationError(
                f"{label} Provider Observation must omit issued because the Grove FHIR "
                "contracts declare no authoritative provider availability field"
            )
        claimed = [
            (profile, MEASUREMENT_BY_PROFILE[profile])
            for profile in profiles
            if profile in MEASUREMENT_BY_PROFILE
        ]
        if len(claimed) != 1:
            raise ProducerValidationError(
                f"{label} Provider Observation must claim exactly one catalog semantic "
                "profile (shared or provider-owned)"
            )
        semantic_profile, measurement = claimed[0]
        expected_profiles = {semantic_profile, provider["observationProfile"]}
        if len(profiles) != 2 or set(profiles) != expected_profiles:
            raise ProducerValidationError(
                f"{label} Provider Observation must directly claim exactly its semantic "
                f"profile and {provider['observationProfile']}"
            )
        if measurement.get("owner", "mobile") not in {
            "mobile",
            provider["measurementOwner"],
        }:
            raise ProducerValidationError(
                f"{label} Provider Observation claims a semantic profile owned by "
                "another source"
            )
        if grouped_row is not None:
            admitted_measurements = {
                measurement_id: grouped_row["status"]
                for measurement_id in grouped_row["measurementIds"]
            }
        else:
            admitted_measurements = {
                measurement_id: element["status"]
                for element in source_row["elements"]
                # A grouped member is admitted only under the token of its group.
                if element["status"] in ADMITTED_OBSERVATION_STATUSES and "groupedMapping" not in element
                for measurement_id in element.get("measurementIds", [])
            }
        status = admitted_measurements.get(measurement["id"])
        if status is None:
            raise contract_failure(
                "mobile-output.source-type-profile",
                "Observation.extension",
                f"{label} Provider source type does not admit its claimed measurement",
            )
        if status == "platform-exclusive" and (
            source_row is None
            or semantic_profile not in source_row.get("profiles", [])
        ):
            raise ProducerValidationError(
                f"{label} Provider platform-exclusive source type does not list its "
                "claimed provider-owned profile"
            )
        validate_workout_type(resource, label, catalog, provider, measurement["id"])
        validate_displays(resource, label, measurement)
        validate_recording_method(resource, label, provider, source_types[0])
