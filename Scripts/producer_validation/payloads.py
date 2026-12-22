"""Exact temporal, SampledData, and Attachment payload validation."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import base64
import binascii
import csv
import hashlib
import io
import json
import math
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext
from typing import Any

from .context import (
    CATALOG_ROOT, FHIR_INSTANT, SAMPLED_DATA_SEPARATOR, SAMPLED_DATA_SEQUENCE,
)
from .diagnostics import ProducerValidationError, contract_failure


CSV_ENCODING = json.loads(
    (CATALOG_ROOT / "format-registry.json").read_text(encoding="utf-8")
)["encodings"]["csv"]
CSV_NUMBER = re.compile(CSV_ENCODING["numberPattern"])
CSV_INTEGER = re.compile(CSV_ENCODING["integerPattern"])


def parse_fhir_instant(value: Any, label: str) -> Decimal:
    """Return exact epoch milliseconds without truncating fractional seconds."""
    if not isinstance(value, str):
        raise ProducerValidationError(f"{label} must be an offset-bearing dateTime")
    match = FHIR_INSTANT.fullmatch(value)
    if match is None:
        raise ProducerValidationError(f"{label} is not an exact offset-bearing dateTime")
    offset = "+00:00" if match.group("offset") == "Z" else match.group("offset")
    try:
        parsed = datetime.fromisoformat(
            f"{match.group('date')}T{match.group('time')}{offset}"
        )
    except ValueError as error:
        raise ProducerValidationError(f"{label} is not a valid dateTime") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ProducerValidationError(f"{label} must carry a UTC offset")
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    whole = parsed - epoch
    seconds = whole.days * 86_400 + whole.seconds
    fraction_text = match.group("fraction") or "0"
    with localcontext() as context:
        context.prec = len(str(abs(seconds))) + len(fraction_text) + 3
        return (Decimal(seconds) + Decimal(f"0.{fraction_text}")) * 1000

def round_mobile_epoch_milliseconds(value: Decimal) -> Decimal:
    """Round an exact epoch-millisecond value to a millisecond, ties to even."""
    return value.quantize(Decimal(1), rounding=ROUND_HALF_EVEN)

def validate_sampled_data(
    sampled: Any,
    effective: Any,
    label: str,
    *,
    minimum_frames: int = 2,
    period_name: str = "effectivePeriod",
) -> None:
    """Enforce the exact registered uniform-frame and interval semantics."""
    if not isinstance(sampled, dict):
        raise ProducerValidationError(f"{label} must be SampledData")
    for forbidden in ("factor", "lowerLimit", "upperLimit"):
        if forbidden in sampled:
            raise ProducerValidationError(f"{label}.{forbidden} is not admitted")
    period_value = sampled.get("period")
    if isinstance(period_value, bool) or not isinstance(
        period_value, (int, float, Decimal)
    ):
        raise ProducerValidationError(f"{label}.period must be a positive number")
    try:
        period = Decimal(str(period_value))
    except InvalidOperation as error:
        raise ProducerValidationError(f"{label}.period must be a positive number") from error
    if not period.is_finite() or period <= 0:
        raise ProducerValidationError(f"{label}.period must be greater than zero")
    dimensions = sampled.get("dimensions")
    if isinstance(dimensions, bool) or not isinstance(dimensions, int) or dimensions <= 0:
        raise ProducerValidationError(f"{label}.dimensions must be a positive integer")
    data = sampled.get("data")
    if not isinstance(data, str) or not data or data != data.strip():
        raise ProducerValidationError(f"{label}.data must be a non-empty decimal sequence")
    if SAMPLED_DATA_SEQUENCE.fullmatch(data) is None:
        raise ProducerValidationError(
            f"{label}.data admits only single-space-separated complete decimal values; "
            "E, U, L, and missing tokens fail closed"
        )
    tokens = data.split(SAMPLED_DATA_SEPARATOR)
    if len(tokens) % dimensions != 0:
        raise ProducerValidationError(
            f"{label}.data token count must be divisible by dimensions"
        )
    frame_count = len(tokens) // dimensions
    if frame_count < minimum_frames:
        raise ProducerValidationError(
            f"{label} must contain at least two complete sampled-data frames"
        )
    if not isinstance(effective, dict):
        raise ProducerValidationError(f"{label} requires {period_name}")
    start = parse_fhir_instant(effective.get("start"), f"{label} {period_name}.start")
    end = parse_fhir_instant(effective.get("end"), f"{label} {period_name}.end")
    actual_milliseconds = end - start
    expected_milliseconds = Decimal(frame_count - 1) * period
    if actual_milliseconds != expected_milliseconds:
        raise ProducerValidationError(
            f"{label} {period_name}.end must equal first frame plus "
            "(frameCount - 1) * period milliseconds"
        )

def validate_recording_attachment(
    attachment: Any, label: str, location: str = "Attachment"
) -> None:
    """Require verifiable exact bytes for every admitted recording payload."""
    if not isinstance(attachment, dict):
        raise ProducerValidationError(f"{label} must be an Attachment")
    has_data = isinstance(attachment.get("data"), str)
    has_url = isinstance(attachment.get("url"), str) and bool(attachment.get("url"))
    if has_data == has_url:
        raise ProducerValidationError(f"{label} must contain exactly one of data or url")
    size = attachment.get("size")
    if isinstance(size, bool) or not isinstance(size, int) or size < 0:
        raise ProducerValidationError(f"{label}.size is required and must be a byte count")
    encoded_hash = attachment.get("hash")
    if not isinstance(encoded_hash, str):
        raise ProducerValidationError(f"{label}.hash is required")
    try:
        digest = base64.b64decode(encoded_hash, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ProducerValidationError(f"{label}.hash must be base64 SHA-1") from error
    if len(digest) != 20:
        raise ProducerValidationError(f"{label}.hash must encode exactly one SHA-1 digest")
    if has_data:
        try:
            payload = base64.b64decode(attachment["data"], validate=True)
        except (binascii.Error, ValueError) as error:
            raise ProducerValidationError(f"{label}.data must be valid base64") from error
        if len(payload) != size:
            raise contract_failure(
                "sensor-recording-document.embedded-integrity",
                f"{location}.size",
                f"{label}.size does not match embedded bytes",
            )
        if hashlib.sha1(payload).digest() != digest:  # noqa: S324 -- mandated by FHIR R4 Attachment.hash
            raise contract_failure(
                "sensor-recording-document.embedded-integrity",
                f"{location}.hash",
                f"{label}.hash does not match embedded bytes",
            )


def validate_inline_recording_payload(
    attachment: Any,
    format_code: str,
    format_entry: dict[str, Any],
    label: str,
) -> None:
    """Validate the syntax Grove can prove without fetching or interpreting payloads."""
    if not isinstance(attachment, dict) or not isinstance(attachment.get("data"), str):
        return
    try:
        payload = base64.b64decode(attachment["data"], validate=True)
    except (binascii.Error, ValueError) as error:
        raise ProducerValidationError(f"{label}.data must be valid base64") from error

    if format_code == "native-recording-json":
        _validate_native_json(payload, label)
    elif format_code == "provider-response-json":
        _validate_json_container(payload, label, "provider response")
    elif format_code == "provider-issued-fhir-json":
        _validate_fhir_resource(payload, label)
    elif format_code == "sensor-sample-collection-bundle":
        _validate_fhir_collection_bundle(payload, label)
    elif format_entry.get("encoding") == "csv":
        _validate_registered_csv(payload, format_entry, label)


def _decode_strict_json(payload: bytes, label: str, payload_kind: str) -> Any:
    if payload.startswith(b"\xef\xbb\xbf"):
        raise ProducerValidationError(
            f"{label} {payload_kind} must not carry a byte-order mark"
        )
    try:
        text = payload.decode("utf-8", errors="strict")

        def reject_constant(value: str) -> Any:
            raise ValueError(f"non-finite JSON number {value}")

        def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            value: dict[str, Any] = {}
            for key, item in pairs:
                if key in value:
                    raise ValueError(f"duplicate JSON object key {key!r}")
                value[key] = item
            return value

        return json.loads(
            text,
            object_pairs_hook=reject_duplicate_keys,
            parse_float=Decimal,
            parse_constant=reject_constant,
        )
    except (UnicodeDecodeError, ValueError) as error:
        raise ProducerValidationError(
            f"{label} {payload_kind} must be strict well-formed UTF-8 JSON"
        ) from error


def _validate_json_container(payload: bytes, label: str, payload_kind: str) -> Any:
    value = _decode_strict_json(payload, label, payload_kind)
    if not isinstance(value, (dict, list)):
        raise ProducerValidationError(
            f"{label} {payload_kind} top-level value must be an object or array"
        )
    return value


def _validate_native_json(payload: bytes, label: str) -> None:
    _validate_json_container(payload, label, "native recording")


def _validate_fhir_resource_shape(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProducerValidationError(f"{label} must be one FHIR JSON resource object")
    resource_type = value.get("resourceType")
    if (
        not isinstance(resource_type, str)
        or re.fullmatch(r"[A-Z][A-Za-z0-9]*", resource_type) is None
    ):
        raise ProducerValidationError(
            f"{label}.resourceType must be a non-empty FHIR resource type code"
        )
    return value


def _validate_fhir_resource(payload: bytes, label: str) -> None:
    value = _decode_strict_json(payload, label, "FHIR resource")
    _validate_fhir_resource_shape(value, label)


def _validate_fhir_collection_bundle(payload: bytes, label: str) -> None:
    value = _decode_strict_json(payload, label, "FHIR collection Bundle")
    bundle = _validate_fhir_resource_shape(value, label)
    if bundle.get("resourceType") != "Bundle" or bundle.get("type") != "collection":
        raise ProducerValidationError(
            f"{label} must have resourceType Bundle and type collection"
        )
    parse_fhir_instant(bundle.get("timestamp"), f"{label}.timestamp")
    entries = bundle.get("entry")
    if not isinstance(entries, list) or not entries:
        raise ProducerValidationError(
            f"{label}.entry must contain at least one source resource"
        )
    full_urls: set[str] = set()
    for index, entry in enumerate(entries):
        entry_label = f"{label}.entry[{index}]"
        if not isinstance(entry, dict):
            raise ProducerValidationError(f"{entry_label} must be an object")
        forbidden = {name for name in ("request", "response", "search") if name in entry}
        if forbidden:
            raise ProducerValidationError(
                f"{entry_label} collection entry cannot contain {', '.join(sorted(forbidden))}"
            )
        full_url = entry.get("fullUrl")
        if (
            not isinstance(full_url, str)
            or re.fullmatch(r"[A-Za-z][A-Za-z0-9+.-]*:[^\s#]+", full_url) is None
        ):
            raise ProducerValidationError(
                f"{entry_label}.fullUrl must be one absolute non-fragment URI"
            )
        if full_url in full_urls:
            raise ProducerValidationError(
                f"{entry_label}.fullUrl duplicates another collection entry"
            )
        full_urls.add(full_url)
        _validate_fhir_resource_shape(entry.get("resource"), f"{entry_label}.resource")


def _validate_registered_csv(
    payload: bytes,
    format_entry: dict[str, Any],
    label: str,
) -> None:
    if payload.startswith(b"\xef\xbb\xbf"):
        raise ProducerValidationError(f"{label} registered CSV must not carry a byte-order mark")
    try:
        text = payload.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise ProducerValidationError(f"{label} registered CSV must be UTF-8") from error
    if not text.endswith("\n") or "\r" in text:
        raise ProducerValidationError(
            f"{label} registered CSV must use LF after every row and no CR"
        )
    try:
        parsed = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error as error:
        raise ProducerValidationError(f"{label} registered CSV is malformed") from error

    columns = format_entry["columns"]
    names = [column["name"] for column in columns]
    if not parsed or parsed[0] != names:
        raise ProducerValidationError(
            f"{label} registered CSV header does not match its format"
        )
    if any(len(row) != len(columns) for row in parsed[1:]):
        raise ProducerValidationError(
            f"{label} registered CSV row has the wrong number of columns"
        )

    canonical = io.StringIO(newline="")
    csv.writer(canonical, lineterminator="\n").writerows(parsed)
    if canonical.getvalue() != text:
        raise ProducerValidationError(f"{label} registered CSV is not canonically quoted")

    groups: dict[str, list[int]] = {}
    for index, column in enumerate(columns):
        if "nullableGroup" in column:
            groups.setdefault(column["nullableGroup"], []).append(index)

    for row in parsed[1:]:
        for group, members in groups.items():
            if len({row[index] == "" for index in members}) > 1:
                raise ProducerValidationError(
                    f"{label} registered CSV row fills only part of the optional {group} group"
                )
        for field, column in zip(row, columns, strict=True):
            if field == "":
                if not column["nullable"]:
                    raise ProducerValidationError(
                        f"{label} registered CSV has an empty non-nullable "
                        f"{column['name']} field"
                    )
                continue
            field_type = column["type"]
            if field_type == "integer":
                if CSV_INTEGER.fullmatch(field) is None:
                    raise ProducerValidationError(
                        f"{label} registered CSV has an invalid integer field"
                    )
            elif field_type in {"number", "timestamp"}:
                try:
                    number = float(field)
                except (OverflowError, ValueError) as error:
                    raise ProducerValidationError(
                        f"{label} registered CSV has an invalid {field_type} field"
                    ) from error
                if (
                    CSV_NUMBER.fullmatch(field) is None
                    or not math.isfinite(number)
                ):
                    raise ProducerValidationError(
                        f"{label} registered CSV has an invalid {field_type} field"
                    )
