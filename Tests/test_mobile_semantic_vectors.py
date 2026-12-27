"""Bind the implementation-neutral Mobile semantic vectors to the exact catalog."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import re
import unittest
from decimal import Decimal
from pathlib import Path

from Scripts.producer_validation import mobile_semantics, payloads


ROOT = Path(__file__).parents[1]
class MobileSemanticVectorTests(unittest.TestCase):
    @staticmethod
    def result_codings(measurement: dict) -> set[tuple[str, str]]:
        bindings = [{
            "system": measurement["resultCodeSystem"],
            "allowedValues": measurement["allowedValues"],
        }, *measurement.get("additionalResultBindings", [])]
        return {
            (binding["system"], code)
            for binding in bindings
            for code in binding["allowedValues"]
        }

    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = json.loads(
            (ROOT / "catalog/measurement-catalog.json").read_text(encoding="utf-8")
        )
        cls.corpus = json.loads(
            (ROOT / "Conformance/corpora/mobile-semantics/corpus.json").read_text(
                encoding="utf-8"
            ),
            parse_float=Decimal,
        )

    def test_corpus_is_closed_versioned_and_one_vector_per_measurement(self) -> None:
        self.assertEqual(
            set(self.corpus),
            {
                "schemaVersion",
                "fhirVersion",
                "version",
                "catalog",
                "purpose",
                "comparisonRule",
                "effectiveCanonicalization",
                "sourceContextRules",
                "vectors",
            },
        )
        self.assertEqual(self.corpus["schemaVersion"], 0)
        self.assertEqual(self.corpus["fhirVersion"], "4.0.1")
        self.assertEqual(self.corpus["version"], self.catalog["version"])
        self.assertIn("execute no producer implementation", self.corpus["purpose"])
        expected = [
            measurement["id"]
            for measurement in self.catalog["measurements"]
            if measurement.get("owner", "mobile") == "mobile"
        ]
        actual = [vector["id"] for vector in self.corpus["vectors"]]
        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), len(set(actual)))

    def test_effective_canonicalization_is_exact_and_crosses_the_epoch(self) -> None:
        contract = self.corpus["effectiveCanonicalization"]
        self.assertEqual(
            {key: contract[key] for key in ("precision", "rounding", "epoch", "offsetPolicy")},
            {
                "precision": "millisecond",
                "rounding": "half-even",
                "epoch": "1970-01-01T00:00:00Z",
                "offsetPolicy": "preserve-source-offset",
            },
        )
        self.assertEqual(
            contract["excludedContracts"], ["Sensor SampledData", "ECG SampledData"]
        )
        overrides = self.catalog["effectiveCanonicalization"]["sourcePrecisionOverrides"]
        self.assertEqual(
            contract["sourcePrecisionOverrides"],
            {key: overrides[key] for key in ("adapters", "precision", "rounding")},
        )
        self.assertIn("effectiveCanonicalization.sourcePrecisionOverrides", self.corpus["comparisonRule"])
        ids = {vector["id"] for vector in contract["vectors"]}
        self.assertEqual(
            ids,
            {
                "positive-below-half",
                "positive-half-to-even",
                "positive-half-to-next-even",
                "negative-half-to-even",
                "negative-half-to-previous-even",
                "offset-preserved",
            },
        )
        for vector in contract["vectors"]:
            actual = payloads.round_mobile_epoch_milliseconds(
                payloads.parse_fhir_instant(vector["input"], vector["id"])
            )
            expected = payloads.parse_fhir_instant(vector["output"], vector["id"])
            self.assertEqual(actual, expected)
            self.assertEqual(
                expected, payloads.round_mobile_epoch_milliseconds(expected)
            )

        self.assertEqual(
            self.catalog["effectiveCanonicalization"],
            {
                "scope": "Default for Mobile scalar or aggregate effectiveDateTime and effectivePeriod endpoints. sourcePrecisionOverrides take precedence; Sensor and ECG SampledData timing is excluded.",
                "precision": "millisecond",
                "rounding": "half-even",
                "epoch": "1970-01-01T00:00:00Z",
                "offsetPolicy": "Preserve the caller/source numeric UTC offset when it is available; never invent an offset.",
                "sourcePrecisionOverrides": {
                    "adapters": ["google-health-api", "oura", "withings"],
                    "precision": "source",
                    "rounding": "none",
                    "rule": "Preserve each exact source instant and its supplied numeric UTC offset, including fractional seconds. Do not round provider effective times to milliseconds. Insignificant trailing zero digits may be normalized without changing the instant. Compare represented Period endpoints on the UTC timeline at their full written fractional precision; the end must not precede the start, and profiles requiring nonzero duration retain that requirement. Refuse a pair of full dateTime bounds if exact comparison cannot be established, including unsupported leap-second values.",
                },
            },
        )

    def test_every_projection_matches_exact_catalog_semantics(self) -> None:
        vectors = {vector["id"]: vector for vector in self.corpus["vectors"]}
        for measurement in self.catalog["measurements"]:
            if measurement.get("owner", "mobile") != "mobile":
                continue
            vector = vectors[measurement["id"]]
            self.assertEqual(
                set(vector) - {"sourceEffective"},
                {
                    "id",
                    "profile",
                    "code",
                    "effective",
                    "result",
                    "edgeRules",
                    "admittedSourceContext",
                },
            )
            # A source whose window differs states its own; it never changes the result or the effective type.
            for source, effective in vector.get("sourceEffective", {}).items():
                self.assertIn(source, vector["admittedSourceContext"])
                self.assertEqual(effective["type"], vector["effective"]["type"])
            self.assertEqual(
                vector["profile"],
                f"{self.catalog['canonicalRoot']}/{measurement['profile']}",
            )
            expected_code = {
                key: measurement["code"][key]
                for key in ("system", "code")
                if key in measurement["code"]
            }
            if measurement.get("requiredCodings"):
                expected_code["requiredCodings"] = [
                    {key: coding[key] for key in ("system", "code")}
                    for coding in measurement["requiredCodings"]
                ]
            self.assertEqual(vector["code"], expected_code)
            admitted_effective_types = {
                "dateTime-or-Period": {"dateTime", "Period"},
            }.get(measurement["effective"], {measurement["effective"]})
            self.assertIn(vector["effective"]["type"], admitted_effective_types)
            if vector["effective"]["type"] == "Period":
                self.assertLess(
                    vector["effective"]["start"], vector["effective"]["end"]
                )
            else:
                self.assertEqual(set(vector["effective"]), {"type", "value"})
            result = vector["result"]
            if measurement.get("quantity") is not None:
                self.assertEqual(result["type"], "Quantity")
                self.assertEqual(
                    {key: result[key] for key in ("system", "code", "unit")},
                    {
                        key: measurement["quantity"][key]
                        for key in ("system", "code", "unit")
                    },
                )
            elif measurement["id"] == "blood-pressure":
                self.assertEqual(result["type"], "components")
                self.assertEqual(
                    [component["id"] for component in result["components"]],
                    [component["id"] for component in measurement["components"]],
                )
                for actual, expected in zip(
                    result["components"], measurement["components"], strict=True
                ):
                    self.assertEqual(actual["system"], expected["system"])
                    self.assertEqual(actual["code"], expected["code"])
                    self.assertEqual(actual["quantitySystem"], expected["quantity"]["system"])
                    self.assertEqual(actual["quantityCode"], expected["quantity"]["code"])
                    self.assertEqual(actual["unit"], expected["quantity"]["unit"])
            else:
                self.assertEqual(result["type"], "CodeableConcept")
                self.assertIn((result["system"], result["code"]), self.result_codings(measurement))
            self.assertTrue(vector["edgeRules"])
            self.assertTrue(all(isinstance(rule, str) and rule for rule in vector["edgeRules"]))

    def test_workout_segments_admit_structural_and_activity_codings(self) -> None:
        measurements = {entry["id"]: entry for entry in self.catalog["measurements"]}
        segment = measurements["workout-segment"]
        workout = measurements["workout"]
        self.assertEqual(segment["additionalResultBindings"], [{
            "system": workout["resultCodeSystem"],
            "allowedValues": workout["allowedValues"],
        }])
        terminology = (ROOT / "mobile/input/fsh/terminology.fsh").read_text(encoding="utf-8")
        activities = terminology.split("CodeSystem: GroveWorkoutActivityCS\n", 1)[1].split("\nValueSet:", 1)[0]
        self.assertEqual(workout["allowedValues"], re.findall(r"^\* #(\S+)", activities, re.MULTILINE))
        admitted = self.result_codings(segment)
        self.assertNotIn((segment["resultCodeSystem"], "running"), admitted)
        self.assertNotIn((workout["resultCodeSystem"], "lap"), admitted)
        base_vector = next(vector for vector in self.corpus["vectors"] if vector["id"] == "workout-segment")
        for system, code in ((segment["resultCodeSystem"], "lap"), (workout["resultCodeSystem"], "running")):
            with self.subTest(system=system, code=code):
                self.assertIn((system, code), admitted)
                vector = {**base_vector, "result": {"type": "CodeableConcept", "system": system, "code": code}}
                observation = {
                    "resourceType": "Observation",
                    "meta": {"profile": [vector["profile"]]},
                    "code": {"coding": [vector["code"]]},
                    "effectivePeriod": {key: vector["effective"][key] for key in ("start", "end")},
                    "valueCodeableConcept": {"coding": [{"system": system, "code": code}]},
                }
                self.assertEqual(
                    mobile_semantics.mobile_semantic_projection(observation, vector, "workout-segment"),
                    {key: vector[key] for key in ("profile", "code", "effective", "result")},
                )

    def test_source_context_is_exactly_the_supported_adapter_surface(self) -> None:
        rules = self.corpus["sourceContextRules"]
        for rule_id, rule in rules.items():
            self.assertTrue(rule_id)
            self.assertTrue(set(rule) <= {"inherits", "required", "allowedAdditions"})
            if "inherits" in rule:
                self.assertIn(rule["inherits"], rules)
            self.assertIsInstance(rule.get("required", []), list)
            self.assertIsInstance(rule.get("allowedAdditions", []), list)

        mobile_measurements = [
            measurement
            for measurement in self.catalog["measurements"]
            if measurement.get("owner", "mobile") == "mobile"
        ]
        for measurement, vector in zip(
            mobile_measurements, self.corpus["vectors"], strict=True
        ):
            expected_sources = {
                source
                for source, status in measurement["coverage"].items()
                if status == "supported"
            }
            actual_sources = set(vector["admittedSourceContext"])
            self.assertEqual(actual_sources, expected_sources)
            for rule_id in vector["admittedSourceContext"].values():
                self.assertIn(rule_id, rules)


class SourceEffectiveTests(unittest.TestCase):
    def test_a_source_with_its_own_window_is_compared_with_it(self) -> None:
        from Scripts.producer_validation import mobile_semantics

        corpus = json.loads(
            (ROOT / "Conformance/corpora/mobile-semantics/corpus.json").read_text(encoding="utf-8")
        )
        vector = next(v for v in corpus["vectors"] if v["id"] == "respiratory-rate-average")
        google = {"resourceType": "Observation", "meta": {"profile": [
            vector["profile"], "https://grovealliance.org/fhir/google-health/StructureDefinition/google-health-observation",
        ]}}
        oura = {"resourceType": "Observation", "meta": {"profile": [
            vector["profile"], "https://grovealliance.org/fhir/oura/StructureDefinition/oura-observation",
        ]}}
        self.assertEqual(mobile_semantics.projection_source(google), "google-health-api")
        self.assertEqual(
            mobile_semantics.vector_for_source(vector, google)["effective"],
            vector["sourceEffective"]["google-health-api"],
        )
        self.assertEqual(mobile_semantics.vector_for_source(vector, oura)["effective"], vector["effective"])
        self.assertNotEqual(vector["sourceEffective"]["google-health-api"], vector["effective"])

if __name__ == "__main__":
    unittest.main()
