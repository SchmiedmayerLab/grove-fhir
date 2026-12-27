"""Validate the typed HealthKit source-metadata extension."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
# SPDX-License-Identifier: MIT

from __future__ import annotations

from datetime import datetime, timedelta, timezone, tzinfo
from decimal import Decimal, InvalidOperation
import functools
import math
import re
from typing import Any
from urllib.parse import urlsplit
import zoneinfo

from .context import (
    CATALOG_ROOT,
    HEALTHKIT_CLINICAL_RECORD_PROFILE,
    HEALTHKIT_ECG_AVERAGE_HEART_RATE_PROFILE,
    HEALTHKIT_ECG_PROFILE,
)
from .diagnostics import ProducerValidationError
from .io import read_json
from .payloads import parse_fhir_instant, round_mobile_epoch_milliseconds
from .references import extensions_with_url

# The runtime key that HKMetadataKeyTimeZone holds, as the mapping's runtime key table records it.
TIME_ZONE_KEY = "HKTimeZone"
TIMEZONE_EXTENSION = "http://hl7.org/fhir/StructureDefinition/timezone"
HEALTHKIT_PROFILES = "https://grovealliance.org/fhir/healthkit/StructureDefinition/"
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_FIRST_SECOND = (datetime(1, 1, 1, tzinfo=timezone.utc) - _EPOCH) // timedelta(seconds=1)
_LAST_SECOND = (datetime(9999, 12, 31, 23, 59, 59, tzinfo=timezone.utc) - _EPOCH) // timedelta(seconds=1)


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
        and profile.startswith(HEALTHKIT_PROFILES)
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
            _validate_time_zone(document, _endpoints(period), f"{label} HealthKit clinical record", "source document time")


def validate_healthkit_own_time_zone(resource: dict[str, Any], label: str) -> None:
    """Hold the time zone of an Observation or recording to its own time, or to metadata where that cannot state it."""
    catalog = read_json(CATALOG_ROOT / "healthkit-adapter.json")
    if not any(str(profile).startswith(HEALTHKIT_PROFILES) for profile in _profiles(resource)):
        return
    if resource.get("resourceType") == "Observation":
        time = resource.get("effectivePeriod")
        endpoints = _endpoints(time) if isinstance(time, dict) else []
        if "effectiveDateTime" in resource:
            endpoints = [(resource["effectiveDateTime"], resource.get("_effectiveDateTime"))]
        name = "effective time"
    elif resource.get("resourceType") == "DocumentReference" and any(
        extension.get("valueCode") in catalog["recordingPeriod"]["sourceTypes"]
        for extension in extensions_with_url(resource, catalog["sourceTypeExtension"]["url"])
    ):
        context = resource.get("context")
        time = context.get("period") if isinstance(context, dict) else None
        endpoints, name = _endpoints(time) if isinstance(time, dict) else [], "recording period"
    else:
        return
    _validate_time_zone(resource, endpoints, f"{label} HealthKit", name)


def _validate_time_zone(
    resource: dict[str, Any], endpoints: list[tuple[Any, Any]], label: str, time: str
) -> None:
    """Hold a `time` to the zone it names, or to the offset that an HKTimeZone kept in the metadata gives."""
    named = [
        [
            extension.get("valueCode")
            for extension in extensions_with_url(element if isinstance(element, dict) else {}, TIMEZONE_EXTENSION)
        ]
        for _, element in endpoints
    ]
    names = [name for endpoint in named for name in endpoint]
    if any(not isinstance(name, str) or name not in _known_zones() for name in names):
        raise ProducerValidationError(f"{label} {time} must name a known IANA time zone")
    if names and (len(named[0]) != 1 or any(endpoint != named[0] for endpoint in named)):
        raise ProducerValidationError(f"{label} {time} must name its time zone on every endpoint with the same name")
    catalog = read_json(CATALOG_ROOT / "healthkit-adapter.json")
    kept = _metadata_value(resource, catalog["metadataExtension"]["url"], TIME_ZONE_KEY)
    if kept is None or not endpoints:
        return
    instants = [parse_fhir_instant(instant, f"{label} {time}") for instant, _ in endpoints]
    rounded = instants
    # An ECG waveform states exact instants, and its average heart rate the same period.
    ecg = (HEALTHKIT_ECG_PROFILE, HEALTHKIT_ECG_AVERAGE_HEART_RATE_PROFILE)
    if not any(profile in ecg for profile in _profiles(resource)):
        rounded = [round_mobile_epoch_milliseconds(instant) for instant in instants]
    name = kept.get("valueString")
    rules = catalog["timeZoneNames"]
    offsets = _offsets(name, rounded, rules)
    written = [_written_offset(instant, f"{label} {time}") for instant, _ in endpoints]
    if names:
        reason = f"must not repeat the time zone that its {time} states"
    elif offsets is not None and name in _known_zones():
        reason = f"must not carry a time zone that its {time} can state"
    elif offsets is None and any(written):
        reason = f"gives no local time, so its {time} must be in UTC"
    elif offsets is not None and not written == offsets == _offsets(name, instants, rules):
        reason = f"gives another offset than its {time}"
    else:
        return
    raise ProducerValidationError(f"{label} metadata {TIME_ZONE_KEY} {reason}")


def _endpoints(period: dict[str, Any]) -> list[tuple[Any, Any]]:
    return [(period[name], period.get(f"_{name}")) for name in ("start", "end") if name in period]


@functools.cache  # Listing the names reads the whole time zone database.
def _known_zones() -> set[str]:
    known = zoneinfo.available_timezones()
    if not known:
        raise ProducerValidationError("no IANA time zone database is available to check a time zone")
    return known


def _offsets(name: Any, instants: list[Decimal], rules: dict[str, Any]) -> list[timedelta] | None:
    """The offset that the name gives at every instant, in epoch milliseconds, or None where a FHIR date-time cannot."""
    if not isinstance(name, str):
        return None
    if name in _known_zones() or name in rules["abbreviations"]:
        identifier = rules["abbreviations"].get(name, name)
        if identifier not in _known_zones():
            raise ProducerValidationError(f"the IANA time zone database has no {identifier}")
        zone: tzinfo = zoneinfo.ZoneInfo(identifier)
    elif re.fullmatch(rules["offsetPattern"], name):
        digits = name[4:].replace(":", "")
        hours, minutes = (digits[:-2], digits[-2:]) if len(digits) > 2 else (digits, "0")
        zone = timezone((-1 if name[3] == "-" else 1) * timedelta(hours=int(hours), minutes=int(minutes)))
    else:
        return None
    offsets = []
    for instant in instants:
        seconds = math.floor(instant) // 1000
        # A local date can lie in a year whose UTC date Python cannot hold; the offset is the same a day further in.
        inside = min(max(seconds, _FIRST_SECOND + 86400), _LAST_SECOND - 86400)
        offset = (_EPOCH + timedelta(seconds=inside)).astimezone(zone).utcoffset()
        if offset % timedelta(minutes=1) or abs(offset) > timedelta(hours=14):
            return None
        if not _FIRST_SECOND <= seconds + offset // timedelta(seconds=1) <= _LAST_SECOND:
            return None
        offsets.append(offset)
    return offsets


def _written_offset(instant: str, label: str) -> timedelta:
    if instant.endswith("Z"):
        return timedelta()
    sign, hours, minutes = instant[-6], int(instant[-5:-3]), int(instant[-2:])
    if minutes > 59 or hours * 60 + minutes > 14 * 60:
        raise ProducerValidationError(f"{label} must write its offset as a FHIR date-time does")
    return (-1 if sign == "-" else 1) * timedelta(hours=hours, minutes=minutes)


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
