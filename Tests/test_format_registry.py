#
# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT
#

import base64
import copy
import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = json.loads(
    (ROOT / "catalog/format-registry.json").read_text(encoding="utf-8")
)
RENDERER_SPEC = importlib.util.spec_from_file_location(
    "render_format_registry", ROOT / "Scripts/render-format-registry.py"
)
assert RENDERER_SPEC and RENDERER_SPEC.loader
RENDERER = importlib.util.module_from_spec(RENDERER_SPEC)
RENDERER_SPEC.loader.exec_module(RENDERER)


class FormatRegistryTests(unittest.TestCase):
    def test_registry_is_closed_and_complete(self) -> None:
        self.assertEqual(
            list(REGISTRY["formats"]),
            [
                "heart-rate-samples",
                "triaxial-acceleration-samples",
                "ambient-light-samples",
                "ambient-pressure-samples",
                "pedometer-samples",
                "wrist-temperature-samples",
                "triaxial-rotation-samples",
                "odometer-samples",
                "beat-interval-series",
                "location-track-samples",
                "sensor-sample-collection-bundle",
                "provider-issued-fhir-json",
                "cda-document",
                "source-file",
                "native-recording-json",
                "provider-response-json",
                "photoplethysmogram-samples",
                "device-motion-samples",
                "headphone-settings-samples",
            ],
        )
        for code, fmt in REGISTRY["formats"].items():
            self.assertEqual(fmt["status"], "active", code)
            self.assertTrue(fmt["title"], code)
            self.assertEqual(
                ("contentType" in fmt)
                + ("contentTypes" in fmt)
                + ("contentTypeRule" in fmt),
                1,
                code,
            )
            self.assertTrue(fmt.get("specification") or fmt.get("encoding"), code)
            if "encoding" in fmt:
                self.assertIn(fmt["encoding"], REGISTRY["encodings"], code)
                self.assertTrue(fmt["columns"], code)

    def test_optional_source_objects_have_complete_nullable_groups(self) -> None:
        columns = REGISTRY["formats"]["headphone-settings-samples"]["columns"]
        grouped = [column for column in columns if column.get("nullableGroup") == "hearingAssistance"]
        self.assertEqual(len(grouped), 10)
        self.assertTrue(all(column["nullable"] for column in grouped))
        self.assertIn("all members", (ROOT / "sensor/input/pagecontent/formats.md").read_text().lower())

    def test_format_content_types_are_admitted_mime_codes(self) -> None:
        terminology = (ROOT / "sensor/input/fsh/generated-recording-mime-types.fsh").read_text(
            encoding="utf-8"
        )
        expected = {
            content_type
            for fmt in REGISTRY["formats"].values()
            if "contentTypeRule" not in fmt and fmt["owner"] == "sensor"
            for content_type in fmt.get("contentTypes", [fmt.get("contentType")])
        }
        for content_type in expected:
            literal = (
                f'#"{content_type}"'
                if any(character.isspace() for character in content_type)
                else f"#{content_type}"
            )
            with self.subTest(content_type=content_type):
                self.assertIn(f"* urn:ietf:bcp:13{literal} ", terminology)
                self.assertIn(
                    f"* ^expansion.contains[=].code = {literal}", terminology
                )

    def test_csv_column_schemas_are_closed(self) -> None:
        schemas = {
            code: fmt
            for code, fmt in REGISTRY["formats"].items()
            if fmt.get("encoding") == "csv"
        }
        self.assertEqual(
            set(schemas),
            {
                "device-motion-samples",
                "headphone-settings-samples",
                "heart-rate-samples",
                "triaxial-acceleration-samples",
                "ambient-light-samples",
                "ambient-pressure-samples",
                "pedometer-samples",
                "wrist-temperature-samples",
                "triaxial-rotation-samples",
                "odometer-samples",
                "beat-interval-series",
                "location-track-samples",
            },
        )
        for stream, schema in schemas.items():
            names = [column["name"] for column in schema["columns"]]
            self.assertEqual(len(names), len(set(names)), stream)
            for column in schema["columns"]:
                self.assertIn(column["type"], {"timestamp", "number", "integer", "string"})
                self.assertIsInstance(column["nullable"], bool)
                self.assertTrue(column["meaning"], f"{stream}.{column['name']}")
                if column["nullable"]:
                    self.assertIn("empty", column["meaning"].lower())

    def test_motion_and_headphone_settings_preserve_source_facts(self) -> None:
        motion = {column["name"]: column for column in REGISTRY["formats"]["device-motion-samples"]["columns"]}
        self.assertEqual(len(motion), 37)
        self.assertEqual(motion["timestamp"]["type"], "timestamp")
        self.assertEqual(motion["storedTimestamp"]["type"], "timestamp")
        settings = {column["name"]: column for column in REGISTRY["formats"]["headphone-settings-samples"]["columns"]}
        self.assertEqual(next(iter(settings)), "storedTimestamp")
        self.assertIn("SRFetchResult.timestamp", settings["storedTimestamp"]["meaning"])
        self.assertNotIn("timestamp", settings)
        self.assertEqual(motion["gravityX"]["unit"], "[g]")
        self.assertEqual(motion["rotationRateX"]["unit"], "rad/s")
        self.assertEqual(motion["magneticFieldX"]["unit"], "uT")
        self.assertIn("quaternionW", motion)
        self.assertIn("m33", motion)
        self.assertIn("sensorLocation", motion)
        settings = REGISTRY["formats"]["headphone-settings-samples"]["columns"]
        self.assertEqual(len(settings), 18)
        self.assertEqual(sum(column["nullable"] for column in settings), 10)
        for column in settings:
            if column["nullable"]:
                self.assertIn("entire hearingAssistance object is absent", column["meaning"])
            if column["name"].endswith("Enabled"):
                self.assertIn("0 unsupported, 1 enabled, 2 disabled", column["meaning"])

    def test_csv_lexical_and_empty_field_rules_are_explicit(self) -> None:
        encoding = REGISTRY["encodings"]["csv"]
        number_pattern = re.compile(encoding["numberPattern"])
        integer_pattern = re.compile(encoding["integerPattern"])
        for value in ("0", "0.0", "0.1", "1", "1.0", "1.01", "-0.1", "-1.0"):
            with self.subTest(number=value):
                self.assertIsNotNone(number_pattern.fullmatch(value))
        for value in ("-0", "-0.0", "00", "01", "1.00", "1.20", "+1", "1e1"):
            with self.subTest(invalid_number=value):
                self.assertIsNone(number_pattern.fullmatch(value))
        for value in ("0", "1", "-1"):
            with self.subTest(integer=value):
                self.assertIsNotNone(integer_pattern.fullmatch(value))
        for value in ("-0", "00", "01", "1.0", "+1", "1e1"):
            with self.subTest(invalid_integer=value):
                self.assertIsNone(integer_pattern.fullmatch(value))
        self.assertIn("-0", encoding["integers"])
        self.assertIn("leading zero", encoding["integers"])
        self.assertIn("redundant fractional trailing zero", encoding["numbers"])
        self.assertIn("lone fractional .0", encoding["numbers"])
        self.assertEqual(encoding["numberValueDomain"], "finite-ieee754-binary64")
        self.assertIn("IEEE-754 binary64", encoding["numbers"])
        self.assertIn("IEEE-754 binary64", encoding["timestamps"])
        self.assertIn("CR (0x0D) is prohibited anywhere", encoding["rowTerminator"])
        self.assertIn("`Nullable` column controls empty fields", encoding["emptyFields"])
        self.assertIn("`no` requires a non-empty field", encoding["emptyFields"])
        self.assertIn("`yes` permits an empty field", encoding["emptyFields"])

    def test_ambient_light_uses_the_correct_chromaticity_spelling(self) -> None:
        columns = [
            column["name"]
            for column in REGISTRY["formats"]["ambient-light-samples"]["columns"]
        ]
        self.assertEqual(columns[3:5], ["chromaticityX", "chromaticityY"])

    def test_a_format_code_never_names_its_encoding(self) -> None:
        # The code identifies the payload's wire format; the media type carries its encoding.
        # JSON is the exception: the three JSON contracts (provider-issued FHIR JSON, a native
        # recording's JSON, and a provider's response JSON) are named for the grammar their bytes
        # follow, as the payload-format move to Mobile renamed them.
        for code in REGISTRY["formats"]:
            for encoding in ("csv", "binary", "octet"):
                self.assertNotIn(encoding, code.split("-"), code)

    def test_native_recording_is_a_generic_json_envelope_not_a_schema_gate(self) -> None:
        specification = REGISTRY["formats"]["native-recording-json"]["specification"]
        self.assertIn("strict UTF-8 JSON", specification["structure"])
        self.assertIn("object or array root", specification["structure"])
        self.assertIn("duplicate object member names", specification["structure"])
        self.assertIn("scalar roots", specification["structure"])
        self.assertIn("no per-stream field schema", specification["schema"])
        self.assertIn("source category and meaning", specification["schema"])
        self.assertIn("does not reinterpret, sanitize, rewrite, or reserialize", specification["scope"])

        adapter = json.loads(
            (ROOT / "catalog/sensorkit-adapter.json").read_text(encoding="utf-8")
        )
        native_rows = [
            entry["raw"]
            for entry in adapter["entries"]
            if "native-recording-json" in entry.get("raw", {}).get("formats", [])
        ]
        self.assertTrue(native_rows)
        self.assertTrue(all("jsonSchema" not in raw for raw in native_rows))

        page = (ROOT / "sensor/input/pagecontent/formats.md").read_text(encoding="utf-8")
        self.assertIn("carrying source type", page)
        self.assertIn("no per-stream field schema", page)

    def test_fhir_collection_generic_validation_scope_is_explicit(self) -> None:
        validation_scope = REGISTRY["formats"]["sensor-sample-collection-bundle"][
            "specification"
        ]["validationScope"]
        self.assertIn("Grove format validation verifies strict JSON syntax", validation_scope)
        self.assertIn("does not execute the official FHIR Validator", validation_scope)
        self.assertIn("Base FHIR R4 conformance", validation_scope)
        self.assertIn("adapter-declared resource profiles", validation_scope)
        self.assertIn("one-stream/one-source-batch boundary", validation_scope)
        self.assertIn("source ordering", validation_scope)
        self.assertIn("source meaning", validation_scope)
        self.assertIn("producer responsibilities", validation_scope)

        page = (ROOT / "sensor/input/pagecontent/formats.md").read_text(encoding="utf-8")
        self.assertIn(validation_scope, page)

    def test_registry_describes_only_validation_that_is_executed(self) -> None:
        description = REGISTRY["description"]
        self.assertIn("Grove format validation checks", description)
        self.assertIn("FHIR/profile", description)
        self.assertNotIn("receiver can validate the admitted wire format", description)
        fhir_resource_scope = REGISTRY["formats"]["provider-issued-fhir-json"][
            "specification"
        ]["scope"]
        self.assertIn("`resourceType`-bearing object only", fhir_resource_scope)
        self.assertIn("does not infer the FHIR release", fhir_resource_scope)
        fhir_resource = REGISTRY["formats"]["provider-issued-fhir-json"]["specification"]
        self.assertIn("of the FHIR release its producer declares", fhir_resource["structure"])
        self.assertNotIn("HealthKit", fhir_resource["fhirVersion"])
        self.assertNotIn("HKFHIRVersion", fhir_resource["fhirVersion"])
        self.assertIn("fhirVersion=1.0", fhir_resource["fhirVersion"])
        self.assertIn("fhirVersion=4.0", fhir_resource["fhirVersion"])
        self.assertIn("never converts, re-encodes", fhir_resource["provenance"])
        provider_scope = REGISTRY["formats"]["provider-response-json"][
            "specification"
        ]["scope"]
        self.assertIn("strict JSON syntax", provider_scope)
        self.assertIn("provider-domain schema", provider_scope)

    def test_source_file_admits_any_source_declared_media_type_and_nothing_else(self) -> None:
        source_file = REGISTRY["formats"]["source-file"]
        self.assertEqual(source_file["contentTypeRule"], "source-declared")
        self.assertEqual(source_file["defaultContentType"], "application/octet-stream")
        self.assertIn(source_file["defaultContentType"], REGISTRY["mediaTypes"])
        pattern = re.compile(source_file["contentTypePattern"])
        for admitted in (
            "application/pdf",
            "image/jpeg",
            "text/rtf",
            "application/octet-stream",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "text/plain; charset=utf-8",
            'text/plain; charset="utf-8"',
        ):
            with self.subTest(admitted=admitted):
                self.assertIsNotNone(pattern.fullmatch(admitted))
        for rejected in (
            "",
            "pdf",
            "Application/PDF",
            "application/pdf;charset=utf-8",
            "application/pdf; Charset=utf-8",
            "application/ pdf",
            "application/pdf ",
            "*/*",
        ):
            with self.subTest(rejected=rejected):
                self.assertIsNone(pattern.fullmatch(rejected))
        specification = source_file["specification"]
        self.assertIn("never opens", specification["validationScope"])
        self.assertIn("enumerates no media type", specification["mediaType"])
        self.assertIn("exactly one file", specification["scope"])

        page = (ROOT / "mobile/input/pagecontent/formats.md").read_text(encoding="utf-8")
        self.assertIn("### `source-file` — Source File", page)
        terminology = (ROOT / "sensor/input/fsh/generated-recording-mime-types.fsh").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("application/pdf", terminology)

    def test_ppg_integer_signedness_is_explicit(self) -> None:
        specification = REGISTRY["formats"]["photoplethysmogram-samples"]["specification"]
        optical_fields = {
            field["field"]: field["encoding"] for field in specification["opticalSample"]
        }
        self.assertEqual(optical_fields["emitter"], "varint(int64)")
        self.assertEqual(optical_fields["signalIdentifier"], "varint(int64)")
        self.assertEqual(
            optical_fields["activePhotodiodeIndexes"],
            "set(varint(uint64))",
        )

    def test_ppg_noise_terms_define_their_dimensions(self) -> None:
        specification = REGISTRY["formats"]["photoplethysmogram-samples"]["specification"]
        noise_fields = {
            field["field"]: field for field in specification["noiseTerms"]
        }
        self.assertEqual(noise_fields["whiteNoise"]["unit"], "Normalized Units²/Hz")
        self.assertIn("per hertz", noise_fields["whiteNoise"]["meaning"])
        self.assertEqual(noise_fields["pinkNoise"]["unit"], "Normalized Units²")
        self.assertEqual(noise_fields["backgroundNoise"]["unit"], "Normalized Units")
        self.assertEqual(
            noise_fields["backgroundNoiseOffset"]["unit"],
            "Normalized Units²/Hz",
        )
        self.assertIn(
            "per hertz",
            noise_fields["backgroundNoiseOffset"]["meaning"],
        )

    def test_heartbeat_timestamps_are_unix_epoch_instants(self) -> None:
        timestamp = REGISTRY["formats"]["beat-interval-series"]["columns"][0]
        self.assertEqual(timestamp["name"], "timestamp")
        self.assertIn("Unix epoch", timestamp["meaning"])
        self.assertNotIn("series start", timestamp["meaning"])

        examples = (ROOT / "healthkit/input/fsh/examples.fsh").read_text(
            encoding="utf-8"
        )
        block = examples.split(
            "Instance: HealthKitHeartbeatSeriesRecordingExample", 1
        )[1].split("Instance:", 1)[0]
        encoded = re.search(
            r'^\* content\.attachment\.data = "([^"]+)"$',
            block,
            re.MULTILINE,
        )
        self.assertIsNotNone(encoded)
        assert encoded is not None
        rows = base64.b64decode(encoded.group(1), validate=True).decode("utf-8").splitlines()
        self.assertGreater(float(rows[1].split(",", 1)[0]), 1_000_000_000)

    def test_sensorkit_streams_reference_registered_formats(self) -> None:
        adapter = json.loads(
            (ROOT / "catalog/sensorkit-adapter.json").read_text(encoding="utf-8")
        )
        registered = set(REGISTRY["formats"])
        raw_rows = 0
        for entry in adapter["entries"]:
            raw = entry.get("raw")
            if not isinstance(raw, dict) or raw.get("status") != "mapped-standard":
                continue
            raw_rows += 1
            self.assertIn("formats", raw, entry["sourceTypeCode"])
            for code in raw["formats"]:
                self.assertIn(code, registered, entry["sourceTypeCode"])
            if not raw["formats"]:
                self.assertTrue(raw.get("formatsReason"), entry["sourceTypeCode"])
        self.assertGreaterEqual(raw_rows, 20)
        csv_codes = {
            code for code, fmt in REGISTRY["formats"].items() if fmt.get("encoding") == "csv"
        }
        cited = {
            code
            for entry in adapter["entries"]
            if isinstance(entry.get("raw"), dict)
            for code in entry["raw"].get("formats", [])
            if code in csv_codes
        }
        # Both are HealthKit recording schemas rather than SensorKit streams: a beat-to-beat
        # interval series and a workout route are HealthKit series, so no SensorKit row cites them.
        self.assertEqual(cited, csv_codes - {"beat-interval-series", "location-track-samples"})

    def test_previous_codings_name_only_codes_the_retired_system_had(self) -> None:
        codes = REGISTRY["previousCodings"]["codes"]
        # The retired Sensor system's codes: those of its last release plus `source-file`, which
        # it carried on main after that release and which producers built against that unreleased
        # state wrote.
        self.assertEqual(
            set(codes),
            {
                "heart-rate-samples",
                "triaxial-acceleration-samples",
                "ambient-light-samples",
                "ambient-pressure-samples",
                "pedometer-samples",
                "wrist-temperature-samples",
                "triaxial-rotation-samples",
                "odometer-samples",
                "beat-interval-series",
                "location-track-samples",
                "fhir-collection-bundle",
                "fhir-resource",
                "clinical-document",
                "source-file",
                "native-recording",
                "provider-recording",
                "photoplethysmogram-samples",
            },
        )
        # Formats added after the move have no retired coding to map.
        self.assertNotIn("device-motion-samples", codes.values())
        self.assertNotIn("headphone-settings-samples", codes.values())
        RENDERER.validate_previous_codings(REGISTRY)

    def test_previous_codings_map_onto_distinct_registered_formats(self) -> None:
        duplicate = copy.deepcopy(REGISTRY)
        duplicate["previousCodings"]["codes"]["fhir-resource"] = "cda-document"
        with self.assertRaisesRegex(SystemExit, "onto one current format"):
            RENDERER.validate_previous_codings(duplicate)
        unregistered = copy.deepcopy(REGISTRY)
        unregistered["previousCodings"]["codes"]["fhir-resource"] = "fhir-resource"
        with self.assertRaisesRegex(SystemExit, r"unregistered formats: \['fhir-resource'\]"):
            RENDERER.validate_previous_codings(unregistered)

    def test_rendered_outputs_are_current(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "Scripts/render-format-registry.py"), "--check"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()


class RegistryIsPlatformNeutralTests(unittest.TestCase):
    """The shared registry names payload schemas, never the platforms that produce them.

    A column's meaning may still name the platform enumeration that defines its values: that is
    what the value means, and dropping it would make the column unreadable. What may not appear
    is a claim about which platform the format itself belongs to.
    """

    def test_no_format_declares_a_producing_platform(self) -> None:
        for code, fmt in REGISTRY["formats"].items():
            self.assertNotIn("source", fmt, code)

    def test_no_concept_definition_names_a_platform_symbol(self) -> None:
        fsh = (ROOT / "sensor/input/fsh/generated-recording-formats.fsh").read_text(encoding="utf-8")
        for line in fsh.splitlines():
            if not line.startswith("* #"):
                continue
            for symbol in ("SRSensor.", "CMRecorded", "CMHighFrequency", "HKDataTypeIdentifier"):
                self.assertNotIn(symbol, line, f"{symbol} in {line[:60]}")

    def test_the_formats_page_states_no_format_level_provenance(self) -> None:
        page = (ROOT / "sensor/input/pagecontent/formats.md").read_text(encoding="utf-8")
        for lead in ("Source:", "First defined for:"):
            self.assertNotIn(lead, page, lead)
