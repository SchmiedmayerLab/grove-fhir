"""Validate the typed HealthKit source-metadata extension."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
# SPDX-License-Identifier: MIT

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import functools
import math
from typing import Any
from urllib.parse import urlsplit
import zoneinfo

from .context import CATALOG_ROOT, HEALTHKIT_CLINICAL_RECORD_PROFILE
from .diagnostics import ProducerValidationError
from .io import read_json
from .payloads import parse_fhir_instant, round_mobile_epoch_milliseconds
from .references import extensions_with_url

# The runtime key that HKMetadataKeyTimeZone holds, as the mapping's runtime key table records it.
TIME_ZONE_KEY = "HKTimeZone"
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def validate_healthkit_metadata(resource: dict[str, Any], label: str) -> None:
    """Keep source values typed without admitting arbitrary nested FHIR content."""
    contract = read_json(CATALOG_ROOT / "healthkit-adapter.json")["metadataExtension"]
    url = contract["url"]
    extensions = extensions_with_url(resource, url)
    if not extensions:
        return

    def fail(reason: str) -> None:
        raise ProducerValidationError(f"{label} HealthKit metadata {reason}")

    if len(extensions) != 1:
        fail("must have exactly one container")
    profiles = resource.get("meta", {}).get("profile", [])
    if resource.get("resourceType") not in contract["resourceTypes"] or not any(
        isinstance(profile, str)
        and profile.startswith("https://grovealliance.org/fhir/healthkit/StructureDefinition/")
        for profile in profiles
    ):
        fail("requires a HealthKit output profile")
    container = extensions[0]
    if set(container) != {"url", "extension"}:
        fail("container must contain only typed entries")
    entries = container["extension"]
    if not isinstance(entries, list) or not entries:
        fail("container must not be empty")
    seen: set[str] = set()
    previous: bytes | None = None
    for item in entries:
        if not isinstance(item, dict) or set(item) != {"url", "extension"} or item["url"] != "entry":
            fail("entry must have defined key and value children")
        children = item["extension"]
        if not isinstance(children, list) or len(children) != 2 or not all(isinstance(child, dict) for child in children):
            fail("entry must have exactly a key and a value")
        key_child, entry = children
        if set(key_child) != {"url", "valueString"} or key_child["url"] != "key":
            fail("entry key must be a valueString")
        key = key_child["valueString"]
        if not isinstance(key, str) or not key or key in seen:
            fail("keys must be nonempty and unique")
        if key in contract["excludedKeys"]:
            fail(f"must not carry {key}, which the writer-record identity represents")
        try:
            ordered_key = key.encode("utf-8", errors="strict")
        except UnicodeError:
            fail("key must be valid Unicode")
        if previous is not None and ordered_key <= previous:
            fail("keys must follow the unsigned byte order of their UTF-8 encoding")
        previous = ordered_key
        seen.add(key)
        if len(entry) != 2 or entry.get("url") != "value":
            fail("entry must contain exactly one typed value")
        value_names = set(entry) - {"url"}
        if len(value_names) != 1 or not value_names <= set(contract["valueElements"]):
            fail("entry has an unsupported value type")
        name = next(iter(value_names))
        value = entry[name]
        if name == "valueString":
            if not isinstance(value, str) or not value:
                fail("string must be nonempty")
        elif name == "valueBoolean":
            if not isinstance(value, bool):
                fail("Boolean must be true or false")
        elif name == "valueDecimal":
            if not _finite_number(value):
                fail("decimal must be finite")
        elif name == "valueDateTime":
            parse_fhir_instant(value, f"{label} metadata date")
        elif name == "valueCoding":
            if not isinstance(value, dict) or not set(value) <= {"system", "code", "display"}:
                fail("coding has unsupported fields")
            if not _absolute_uri(value.get("system")) or not _nonempty(value.get("code")):
                fail("coding requires a system and code")
            if "display" in value and not _nonempty(value["display"]):
                fail("coding display must be nonempty")
        elif name == "valueQuantity":
            if not isinstance(value, dict) or not set(value) <= {"value", "system", "code", "unit"}:
                fail("quantity has unsupported fields")
            if not _finite_number(value.get("value")) or value.get("system") != "http://unitsofmeasure.org" or not _nonempty(value.get("code")):
                fail("quantity requires a finite value and UCUM code")
            if "unit" in value and not _nonempty(value["unit"]):
                fail("quantity unit must be nonempty")


def validate_healthkit_clinical_time_zones(
    resources: list[dict[str, Any]],
    resources_by_full_url: dict[str, dict[str, Any]],
    label: str,
) -> None:
    """Hold a clinical record's time zone to its source document time, or to metadata where that cannot state it.

    The record's conversion Provenance carries the time, so only a Bundle can be judged. A record without a source
    document time no longer shows its dates; that no Period could state them stays the producer's assertion.
    """
    catalog = read_json(CATALOG_ROOT / "healthkit-adapter.json")
    for provenance in resources:
        if catalog["conversionProvenanceProfile"] not in _profiles(provenance):
            continue
        period = _source_document_period(provenance, catalog["sourceDocumentTimeExtension"]["url"])
        if period is None:
            continue
        for target in provenance["target"]:
            document = resources_by_full_url.get(target.get("reference"))
            if document is None or HEALTHKIT_CLINICAL_RECORD_PROFILE not in _profiles(document):
                continue
            for endpoint in ("_start", "_end"):
                for extension in (period.get(endpoint) or {}).get("extension", []):
                    if extension["valueCode"] not in _known_zones():
                        raise ProducerValidationError(
                            f"{label} HealthKit source document time must name a known IANA time zone"
                        )
            stated = _metadata_value(document, catalog["metadataExtension"]["url"], TIME_ZONE_KEY)
            if stated is None:
                continue
            if period.get("_start") or period.get("_end"):
                reason = "must not repeat the time zone that its source document time states"
            elif _can_state_zone(stated, period):
                reason = "must not carry a time zone that its source document time can state"
            elif any(not period[endpoint].endswith(("Z", "+00:00")) for endpoint in ("start", "end")):
                reason = "keeps the time zone only beside a source document time in UTC"
            else:
                continue
            raise ProducerValidationError(f"{label} HealthKit clinical record metadata {TIME_ZONE_KEY} {reason}")


@functools.cache  # Listing the names reads the whole time zone database.
def _known_zones() -> set[str]:
    known = zoneinfo.available_timezones()
    if not known:
        raise ProducerValidationError("no IANA time zone database is available to check a time zone")
    return known


def _can_state_zone(entry: dict[str, Any], period: dict[str, Any]) -> bool:
    """Whether the zone is a known IANA name that gives both endpoints a FHIR date-time."""
    name = entry.get("valueString")
    if name not in _known_zones():
        return False
    zone = zoneinfo.ZoneInfo(name)
    for endpoint in ("start", "end"):
        milliseconds = round_mobile_epoch_milliseconds(
            parse_fhir_instant(period[endpoint], f"source document time {endpoint}")
        )
        try:
            offset = (_EPOCH + timedelta(seconds=math.floor(milliseconds / 1000))).astimezone(zone).utcoffset()
        except OverflowError:
            return False
        if offset % timedelta(minutes=1) or abs(offset) > timedelta(hours=14):
            return False
    return True


def _source_document_period(provenance: dict[str, Any], url: str) -> dict[str, Any] | None:
    for entity in provenance["entity"]:
        for extension in extensions_with_url(entity, url):
            return next(member["valuePeriod"] for member in extension["extension"] if member["url"] == "period")
    return None


def _metadata_value(resource: dict[str, Any], url: str, key: str) -> dict[str, Any] | None:
    for container in extensions_with_url(resource, url):
        for entry in container["extension"]:
            key_child, value = entry["extension"]
            if key_child["valueString"] == key:
                return value
    return None


def _profiles(resource: dict[str, Any]) -> list[Any]:
    profiles = resource.get("meta", {}).get("profile", [])
    return profiles if isinstance(profiles, list) else []


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _absolute_uri(value: Any) -> bool:
    if not _nonempty(value) or any(c.isspace() for c in value):
        return False
    try:
        return bool(urlsplit(value).scheme)
    except ValueError:
        return False


def _finite_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return False
    try:
        return Decimal(str(value)).is_finite()
    except InvalidOperation:
        return False
