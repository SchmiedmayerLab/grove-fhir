"""Domain regressions for Grove producer conformance."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import base64
import hashlib
import json
import re

from Scripts.producer_validation import (
    context,
    diagnostics,
    payloads,
    profiles,
    sensorkit,
)
from Tests.producer_validation_test_support import (
    Decimal,
    ProducerValidationTestCase,
    ROOT,
    copy,
)

class ProducerPayloadsTests(ProducerValidationTestCase):
    def test_source_period_order_uses_all_written_fraction_digits(self) -> None:
        base = "https://grovealliance.org/fhir/mobile/StructureDefinition/"
        earlier = "2026-08-19T17:30:00.251123456789012Z"
        later = "2026-08-19T17:30:00.251123456789013Z"
        earlier_offset = "2026-08-19T10:30:00.251123456789012-07:00"
        later_offset = "2026-08-19T10:30:00.251123456789013-07:00"
        for profile in ("grove-mobile-heart-rate", "grove-mobile-step-count", "grove-mobile-wheelchair-push-count"):
            for start, end, positive_or_equal in (
                (earlier, later, True), (earlier_offset, later, True),
                (later, earlier, False), (later_offset, earlier, False),
                (earlier, earlier_offset, profile == "grove-mobile-heart-rate"),
                (earlier, earlier[:-1] + "0Z",
                 profile == "grove-mobile-heart-rate"),
            ):
                with self.subTest(profile=profile, start=start, end=end):
                    resource = {
                        "resourceType": "Observation", "meta": {"profile": [base + profile]},
                        "effectivePeriod": {"start": start, "end": end},
                    }
                    original = copy.deepcopy(resource)
                    if positive_or_equal:
                        payloads.validate_source_periods(resource, "Observation")
                    else:
                        with self.assertRaisesRegex(diagnostics.ProducerValidationError, "full source precision"):
                            payloads.validate_source_periods(resource, "Observation")
                    self.assertEqual(resource, original)

    def test_source_period_order_at_calendar_boundaries(self) -> None:
        for same_instant, other_offset in (
            ("0001-01-01T00:00:00.123456789+01:00", "0001-01-01T01:00:00.123456789+02:00"),
            ("9999-12-31T23:59:59.123456789-08:00", "9999-12-31T22:59:59.123456789-09:00"),
        ):
            later = same_instant.replace("123456789", "123456790")
            later_offset = other_offset.replace("123456789", "123456790")
            for start, end in ((same_instant, later), (same_instant, later_offset)):
                with self.subTest(start=start, end=end):
                    payloads.validate_period_order({"start": start, "end": end}, "Period", strict=True)
                    with self.assertRaisesRegex(diagnostics.ProducerValidationError, "must not precede"):
                        payloads.validate_period_order({"start": end, "end": start}, "Period")
            with self.subTest(equal=same_instant):
                equal = {"start": same_instant, "end": other_offset}
                payloads.validate_period_order(equal, "Period")
                with self.assertRaisesRegex(diagnostics.ProducerValidationError, "positive duration"):
                    payloads.validate_period_order(equal, "Period", strict=True)

    def test_source_period_order_refuses_uncomparable_full_bounds(self) -> None:
        earlier = "2016-12-31T23:59:60.123456789Z"
        later = "2016-12-31T23:59:60.123456790Z"
        for start, end in (
            (later, earlier), (earlier, later), (earlier, earlier),
            ("0000-01-01T00:00:00Z", "0001-01-01T00:00:00Z"),
            ("2026-02-30T00:00:00Z", "2026-03-01T00:00:00Z"),
            ("2026-08-19T10:30:00", "2026-08-19T10:30:01Z"),
            ("2026-08-19T10:30:01Z", "2026-08-19T10:30:00"),
            ("2026-08-19T10:30:00+00:60", "2026-08-19T10:31:00Z"),
            ("2026-08-19T10:30:00Z", "2026-08-19T10:30:00-14:01"),
        ):
            with self.subTest(start=start, end=end), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, r"Period\.(start|end)"
            ):
                payloads.validate_period_order({"start": start, "end": end}, "Period")

    def test_source_period_order_is_scoped_and_leaves_other_fhir_obligations_to_validator(self) -> None:
        prefix = "https://grovealliance.org/fhir/"
        reversed_period = {
            "start": "2026-08-19T17:30:00.251123Z",
            "end": "2026-08-19T10:30:00.251122-07:00",
        }
        for resource_type, profile, fields, path in (
            ("DocumentReference", "sensor/StructureDefinition/grove-sensor-recording-document",
             {"context": {"period": reversed_period}}, "context.period"),
            ("Provenance", "mobile/StructureDefinition/grove-mobile-conversion-provenance",
             {"occurredPeriod": reversed_period}, "occurredPeriod"),
            ("MedicationAdministration", "healthkit/StructureDefinition/healthkit-medication-dose-event",
             {"effectivePeriod": reversed_period}, "effectivePeriod"),
            ("MedicationStatement", "healthkit/StructureDefinition/healthkit-user-annotated-medication",
             {"effectivePeriod": reversed_period}, "effectivePeriod"),
            ("Specimen", "health-connect/StructureDefinition/health-connect-specimen",
             {"collection": {"collectedPeriod": reversed_period}}, "collection.collectedPeriod"),
            ("Observation", "sensorkit/StructureDefinition/sensorkit-visit-observation",
             {"component": [{"valuePeriod": reversed_period}]}, "component[0].valuePeriod"),
        ):
            resource = {"resourceType": resource_type, "meta": {"profile": [prefix + profile]}, **fields}
            with self.subTest(path=path), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, re.escape(path)
            ):
                payloads.validate_source_periods(resource, resource_type)

        observation = {"resourceType": "Observation", "meta": {
            "profile": [prefix + "mobile/StructureDefinition/grove-mobile-heart-rate"],
        }}
        # Partial, open and extension-only bounds retain their ordinary FHIR validation.
        for period in (
            {"start": "2026-08", "end": "2026-07"}, {"start": reversed_period["start"]},
            {"_start": {"extension": [{"url": "https://example.org/extension", "valueString": "unknown"}]},
             "end": reversed_period["end"]},
        ):
            payloads.validate_source_periods({**observation, "effectivePeriod": period}, "observation")
        payloads.validate_source_periods({"resourceType": "Observation", "effectivePeriod": reversed_period}, "unclaimed")
        payloads.validate_source_periods({
            **observation, "extension": [{"url": "https://example.org/extension", "valuePeriod": reversed_period}],
        }, "unrelated extension")
        payloads.validate_source_periods({
            "resourceType": "Task", "meta": {
                "profile": [prefix + "study/StructureDefinition/grove-study-task"],
            }, "executionPeriod": reversed_period,
        }, "unrelated context")

    @staticmethod
    def inline(payload: bytes) -> dict[str, str]:
        return {"data": base64.b64encode(payload).decode("ascii")}

    @staticmethod
    def recording_attachment(payload: bytes) -> dict[str, str | int]:
        return {
            "data": base64.b64encode(payload).decode("ascii"),
            "size": len(payload),
            "hash": base64.b64encode(hashlib.sha1(payload).digest()).decode("ascii"),
        }

    def test_inline_sampled_data_reads_exactly_as_the_published_invariant(self) -> None:
        """The kit promises that structural success predicts the official Validator's verdict.

        `sensor-inline-data-1` is what the Validator applies. A kit that folded runs of
        whitespace would pass data the published invariant rejects, inverting that promise,
        so the two are compared on the strings that separate them.
        """
        source = (ROOT / "sensor/input/fsh/profiles.fsh").read_text(encoding="utf-8")
        expression = re.search(
            r"Invariant: sensor-inline-data-1.*?"
            r"Expression: \"data\.exists\(\) and data\.matches\('(.+?)'\)\"",
            source,
            re.DOTALL,
        )
        self.assertIsNotNone(expression, "sensor-inline-data-1 no longer states a data pattern")
        published = re.compile(expression.group(1))
        for data in (
            "1 2 3", "1", "-0.5 1", "0 0.25",
            "1  2 3", "1\t2", " 1 2", "1 2 ", "1\n2", "01 2", "1 2 E", "1,2", "",
        ):
            with self.subTest(data=data):
                self.assertEqual(
                    context.SAMPLED_DATA_SEQUENCE.fullmatch(data) is not None,
                    published.fullmatch(data) is not None,
                )

    def test_sampled_data_timing_and_numeric_frames_fail_closed(self) -> None:
        sampled = {
            "origin": {"value": 0, "system": "http://unitsofmeasure.org", "code": "1"},
            "period": 10,
            "dimensions": 3,
            "data": "1 2 3 4 5 6 7 8 9",
        }
        effective = {
            "start": "2026-08-20T10:30:00Z",
            "end": "2026-08-20T10:30:00.020Z",
        }
        payloads.validate_sampled_data(sampled, effective, "SampledData")

        precise = copy.deepcopy(sampled)
        precise.update({
            "period": Decimal("0.000001"),
            "dimensions": 1,
            "data": "1 2",
        })
        payloads.validate_sampled_data(
            precise,
            {
                "start": "2026-08-20T10:30:00.123456789Z",
                "end": "2026-08-20T10:30:00.123456790Z",
            },
            "HighPrecisionSampledData",
        )

        mutations = [
            ({"period": 0}, "greater than zero"),
            ({"dimensions": 0}, "positive integer"),
            ({"data": "1 2 E"}, "decimal values"),
            # sensor-inline-data-1 admits exactly one space between values, so folding a
            # run of whitespace here would pass output the official Validator rejects.
            ({"data": "1  2 3 4 5 6 7 8 9"}, "single-space-separated"),
            ({"data": "1\t2 3 4 5 6 7 8 9"}, "single-space-separated"),
            ({"data": "1 2 3 4"}, "divisible by dimensions"),
            ({"data": "1 2 3"}, "at least two complete"),
        ]
        for replacement, reason in mutations:
            invalid = copy.deepcopy(sampled)
            invalid.update(replacement)
            with self.subTest(replacement=replacement), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, reason
            ):
                payloads.validate_sampled_data(invalid, effective, "SampledData")

        wrong_end = copy.deepcopy(effective)
        wrong_end["end"] = "2026-08-20T10:30:00.030Z"
        with self.assertRaisesRegex(
            diagnostics.ProducerValidationError, "effectivePeriod.end"
        ):
            payloads.validate_sampled_data(sampled, wrong_end, "SampledData")

        scaled = copy.deepcopy(sampled)
        scaled["factor"] = 0.5
        with self.assertRaisesRegex(diagnostics.ProducerValidationError, "factor"):
            payloads.validate_sampled_data(scaled, effective, "SampledData")

    def test_ecg_channel_identity_is_complete_and_unique(self) -> None:
        def component(code: str, display: str) -> dict:
            return {
                "code": {"coding": [{
                    "system": "https://example.org/fhir/CodeSystem/ecg-channel",
                    "code": code,
                    "display": display,
                }]},
                "valueSampledData": {
                    "origin": {
                        "value": 0,
                        "system": "http://unitsofmeasure.org",
                        "code": "mV",
                    },
                    "period": 10,
                    "dimensions": 1,
                    "data": "0.1 0.2",
                },
            }

        observation = {
            "resourceType": "Observation",
            "meta": {"profile": [context.SENSOR_ECG_PROFILE]},
            "effectivePeriod": {
                "start": "2026-08-20T10:30:00Z",
                "end": "2026-08-20T10:30:00.010Z",
            },
            "component": [component("lead-i", "Lead I"), component("lead-ii", "Lead II")],
        }
        sensorkit.validate_sensor_contract(observation, "ECG")

        display_only = copy.deepcopy(observation)
        display_only["component"][1]["code"]["coding"][0]["code"] = "lead-i"
        display_only["component"][1]["code"]["coding"][0]["display"] = "Different label"
        with self.assertRaisesRegex(
            diagnostics.ProducerValidationError, "duplicates another ECG channel identity"
        ):
            sensorkit.validate_sensor_contract(display_only, "ECG")

        incomplete = copy.deepcopy(observation)
        del incomplete["component"][0]["code"]["coding"][0]["system"]
        with self.assertRaisesRegex(
            diagnostics.ProducerValidationError, "non-empty system and code"
        ):
            sensorkit.validate_sensor_contract(incomplete, "ECG")

    def test_recording_attachment_requires_exact_size_and_sha1(self) -> None:
        attachment = {
            "data": "AQID",
            "size": 3,
            "hash": "cDeAcZjCKn0rCAc3HXY3eahP388=",
        }
        payloads.validate_recording_attachment(attachment, "Attachment")

        for field in ("size", "hash"):
            invalid = copy.deepcopy(attachment)
            del invalid[field]
            with self.subTest(field=field), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, field
            ):
                payloads.validate_recording_attachment(invalid, "Attachment")

        changed = copy.deepcopy(attachment)
        changed["data"] = "AQIE"
        with self.assertRaisesRegex(diagnostics.ProducerValidationError, "hash does not match"):
            payloads.validate_recording_attachment(changed, "Attachment")

        url_only = {
            "url": "https://recordings.example.org/version/one.bin",
            # The preflight validates URL metadata shape but does not fetch these bytes.
            "size": 999,
            "hash": "cDeAcZjCKn0rCAc3HXY3eahP388=",
        }
        payloads.validate_recording_attachment(url_only, "Attachment")
        del url_only["hash"]
        with self.assertRaisesRegex(diagnostics.ProducerValidationError, "hash is required"):
            payloads.validate_recording_attachment(url_only, "Attachment")

    def test_inline_native_json_validation_is_only_a_container_check(self) -> None:
        entry = {"contentType": "application/json"}
        for value in (b"{}", b"[]"):
            with self.subTest(value=value):
                payloads.validate_inline_recording_payload(
                    self.inline(value), "native-recording-json", entry, "Attachment"
                )

        invalid = (
            (b"null", "object or array"),
            (b'"scalar"', "object or array"),
            (b"{", "well-formed UTF-8 JSON"),
            (b"\xef\xbb\xbf{}", "byte-order mark"),
            (b"\xff", "well-formed UTF-8 JSON"),
            (b'{"value":1,"value":2}', "strict well-formed UTF-8 JSON"),
            (b'{"value":NaN}', "strict well-formed UTF-8 JSON"),
        )
        for value, message in invalid:
            with self.subTest(value=value), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, message
            ):
                payloads.validate_inline_recording_payload(
                    self.inline(value), "native-recording-json", entry, "Attachment"
                )

    def test_inline_fhir_collection_validation_enforces_its_real_envelope(self) -> None:
        entry = {"contentType": "application/fhir+json"}
        bundle = {
            "resourceType": "Bundle",
            "type": "collection",
            "timestamp": "2026-08-20T10:30:00Z",
            "entry": [{
                "fullUrl": "urn:uuid:1b37bce0-b40a-46d9-89cc-79bc54963bf6",
                "resource": {"resourceType": "Observation", "status": "final"},
            }],
        }

        def validate(value: bytes) -> None:
            payloads.validate_inline_recording_payload(
                self.inline(value),
                "sensor-sample-collection-bundle",
                entry,
                "Attachment",
            )

        validate(json.dumps(bundle, separators=(",", ":")).encode())
        mutations = (
            ({"type": "batch"}, "resourceType Bundle and type collection"),
            ({"timestamp": None}, "offset-bearing dateTime"),
            ({"entry": []}, "at least one source resource"),
            ({"entry": [{
                "fullUrl": "relative",
                "resource": {"resourceType": "Observation"},
            }]}, "absolute non-fragment URI"),
            ({"entry": [{
                "fullUrl": "urn:uuid:1b37bce0-b40a-46d9-89cc-79bc54963bf6",
                "resource": {},
            }]}, "resourceType"),
            ({"entry": [{
                "fullUrl": "urn:uuid:1b37bce0-b40a-46d9-89cc-79bc54963bf6",
                "resource": {"resourceType": "Observation"},
                "request": {},
            }]}, "cannot contain request"),
        )
        for replacement, message in mutations:
            invalid = copy.deepcopy(bundle)
            invalid.update(replacement)
            with self.subTest(message=message), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, message
            ):
                validate(json.dumps(invalid, separators=(",", ":")).encode())

        duplicate_url = copy.deepcopy(bundle)
        duplicate_url["entry"].append(copy.deepcopy(duplicate_url["entry"][0]))
        with self.assertRaisesRegex(
            diagnostics.ProducerValidationError, "duplicates another collection entry"
        ):
            validate(json.dumps(duplicate_url, separators=(",", ":")).encode())

        for raw in (
            b'{"resourceType":"Bundle","resourceType":"Bundle","type":"collection",'
            b'"timestamp":"2026-08-20T10:30:00Z","entry":[]}',
            b'{"resourceType":"Bundle","type":"collection","timestamp":NaN,"entry":[]}',
        ):
            with self.subTest(raw=raw), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, "strict well-formed UTF-8 JSON"
            ):
                validate(raw)

    def test_inline_fhir_and_provider_json_claim_only_checked_shapes(self) -> None:
        fhir_entry = {"contentType": "application/fhir+json"}
        payloads.validate_inline_recording_payload(
            self.inline(b'{"resourceType":"Observation"}'),
            "provider-issued-fhir-json",
            fhir_entry,
            "FHIR attachment",
        )
        with self.assertRaisesRegex(
            diagnostics.ProducerValidationError, "resourceType"
        ):
            payloads.validate_inline_recording_payload(
                self.inline(b'{}'),
                "provider-issued-fhir-json",
                fhir_entry,
                "FHIR attachment",
            )

        provider_entry = {"contentType": "application/json"}
        payloads.validate_inline_recording_payload(
            self.inline(b'[{"provider":true}]'),
            "provider-response-json",
            provider_entry,
            "Provider attachment",
        )

    def test_inline_registered_csv_validation_enforces_lexemes_and_nullability(self) -> None:
        registry = json.loads(
            (context.CATALOG_ROOT / "format-registry.json").read_text(encoding="utf-8")
        )
        acceleration = registry["formats"]["triaxial-acceleration-samples"]
        header = "timestamp,identifier,x,y,z,device\n"
        valid = (header + "1787209200,0,1.0,-0.5,0.0,iPhone16\n").encode()
        payloads.validate_inline_recording_payload(
            self.inline(valid),
            "triaxial-acceleration-samples",
            acceleration,
            "Attachment",
        )

        invalid_rows = (
            ("1787209200,-0,1.0,-0.5,0.0,iPhone16\n", "integer"),
            ("1787209200,00,1.0,-0.5,0.0,iPhone16\n", "integer"),
            ("1787209200,01,1.0,-0.5,0.0,iPhone16\n", "integer"),
            ("1787209200,0,-0,-0.5,0.0,iPhone16\n", "number"),
            ("1787209200,0,1.20,-0.5,0.0,iPhone16\n", "number"),
            ("1787209200,0,,-0.5,0.0,iPhone16\n", "non-nullable x"),
            (
                "1787209200,0," + ("9" * 400) + ",-0.5,0.0,iPhone16\n",
                "number",
            ),
        )
        for row, message in invalid_rows:
            with self.subTest(row=row), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, message
            ):
                payloads.validate_inline_recording_payload(
                    self.inline((header + row).encode()),
                    "triaxial-acceleration-samples",
                    acceleration,
                    "Attachment",
                )

        invalid_structures = (
            (b"wrong,header\n", "header"),
            (
                header.encode() + b'1787209200,"0",1.0,-0.5,0.0,iPhone16\n',
                "canonically quoted",
            ),
            (
                header.encode() + b"1787209200,0,1.0,-0.5,0.0,iPhone16\r\n",
                "LF after every row and no CR",
            ),
            (
                header.encode() + b'1787209200,0,1.0,-0.5,0.0,"iPhone\r16"\n',
                "LF after every row and no CR",
            ),
        )
        for value, message in invalid_structures:
            with self.subTest(message=message), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, message
            ):
                payloads.validate_inline_recording_payload(
                    self.inline(value),
                    "triaxial-acceleration-samples",
                    acceleration,
                    "Attachment",
                )

        wrist = registry["formats"]["wrist-temperature-samples"]
        payloads.validate_inline_recording_payload(
            self.inline(
                b"timestamp,value,errorEstimate,condition\n1787209200,36.5,0.1,\n"
            ),
            "wrist-temperature-samples",
            wrist,
            "Attachment",
        )

    def test_location_track_keeps_a_fix_whose_horizontal_position_is_invalid(self) -> None:
        registry = json.loads(
            (context.CATALOG_ROOT / "format-registry.json").read_text(encoding="utf-8")
        )
        track = registry["formats"]["location-track-samples"]
        header = (
            "timestamp,latitude,longitude,altitude,horizontalAccuracy,verticalAccuracy,"
            "speed,speedAccuracy,course,courseAccuracy\n"
        )
        # The second fix is one whose source marks its horizontal position and its altitude
        # invalid: both accuracy cells are empty, and the row still states its coordinate.
        valid = (
            header
            + "1787005800,37.4275,-122.1697,30.5,5,3,2.25,0.5,91.5,10\n"
            + "1787005801,37.4276,-122.1698,0,,,,,,\n"
        )
        payloads.validate_inline_recording_payload(
            self.inline(valid.encode()),
            "location-track-samples",
            track,
            "Attachment",
        )

        for row, message in (
            ("1787005801,,-122.1698,0,,,,,,\n", "non-nullable latitude"),
            ("1787005801,37.4276,,0,,,,,,\n", "non-nullable longitude"),
        ):
            with self.subTest(row=row), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, message
            ):
                payloads.validate_inline_recording_payload(
                    self.inline((header + row).encode()),
                    "location-track-samples",
                    track,
                    "Attachment",
                )

    def test_optional_column_groups_are_filled_or_empty_together(self) -> None:
        registry = json.loads((context.CATALOG_ROOT / "format-registry.json").read_text(encoding="utf-8"))
        settings = registry["formats"]["headphone-settings-samples"]
        header = ",".join(column["name"] for column in settings["columns"]) + "\n"

        def row(filled: set[str]) -> str:
            """One row whose hearing-assistance columns are empty unless named."""
            return ",".join(
                "" if "nullableGroup" in column and column["name"] not in filled else "1"
                for column in settings["columns"]
            ) + "\n"

        def validate(*rows: str) -> None:
            payloads.validate_inline_recording_payload(
                self.inline((header + "".join(rows)).encode()), "headphone-settings-samples", settings, "Attachment"
            )

        group = {column["name"] for column in settings["columns"] if "nullableGroup" in column}
        validate(row(set()), row(group))
        for filled in ({"hearingAidEnabled"}, group - {"ambientNoiseReduction"}):
            with self.subTest(filled=sorted(filled)), self.assertRaisesRegex(
                diagnostics.ProducerValidationError, "only part of the optional hearingAssistance group"
            ):
                validate(row(group), row(filled))

    def test_recording_format_validation_checks_inline_payload_syntax(self) -> None:
        resource = {
            "resourceType": "DocumentReference",
            "meta": {"profile": [
                "https://grovealliance.org/fhir/sensor/StructureDefinition/"
                "grove-sensor-recording-document"
            ]},
            "content": [{
                "attachment": {
                    "contentType": "application/json",
                    **self.recording_attachment(b"null"),
                },
                "format": {
                    "system": (
                        "https://grovealliance.org/fhir/mobile/CodeSystem/"
                        "grove-payload-format"
                    ),
                    "code": "native-recording-json",
                },
            }],
        }
        with self.assertRaisesRegex(
            diagnostics.ProducerValidationError, "object or array"
        ):
            profiles.validate_recording_format(resource, "DocumentReference")

        release_coupled = copy.deepcopy(resource)
        release_coupled["content"][0]["attachment"] = {
            "contentType": "application/json",
            **self.recording_attachment(b"{}"),
        }
        release_coupled["content"][0]["format"]["version"] = context.RELEASE_VERSION
        with self.assertRaisesRegex(
            diagnostics.ProducerValidationError,
            "must omit release-coupled Coding.version",
        ):
            profiles.validate_recording_format(release_coupled, "DocumentReference")
