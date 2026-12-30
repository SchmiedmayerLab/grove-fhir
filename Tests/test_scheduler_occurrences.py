"""Check the reference calculation of occurrences against every shared case."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import unittest
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "calculate_occurrences", ROOT / "Scripts/calculate-occurrences.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
CASES = MODULE.parse_json((ROOT / "scheduler/fixtures/occurrences/cases.json").read_text(encoding="utf-8"))["cases"]


class SchedulerOccurrenceTests(unittest.TestCase):
    def test_every_case_has_its_own_name(self) -> None:
        names = [case["name"] for case in CASES]
        self.assertEqual(len(names), len(set(names)))

    def test_the_reference_implementation_agrees_with_every_case(self) -> None:
        for case in CASES:
            with self.subTest(case=case["name"]):
                result = MODULE.calculate(case["resources"], case["from"], case["to"])
                self.assertEqual(
                    [stated(actual, expected) for actual, expected in zip(result["occurrences"], case["occurrences"])],
                    case["occurrences"],
                )
                self.assertEqual(len(result["occurrences"]), len(case["occurrences"]))
                self.assertEqual(sorted(result["reported"]), sorted(case["reported"]))

    def test_a_number_out_of_range_only_affects_its_own_version(self) -> None:
        resources = next(case for case in CASES if case["name"] == "every-day-of-the-week")["resources"]
        expected = MODULE.calculate(resources, "2027-01-01", "2027-03-01")["occurrences"]
        self.assertTrue(expected)
        other = {"id": "broken", "identifier": [{"system": "https://example.org/other", "value": "x"}]}
        text = json.dumps([*resources, {**resources[0], **other}])
        numbers = (
            "1e1000000", "1e-1000000", "1e1000000000000000000", "1e-1000000000000000000", "1" + "0" * 309,
            "1" + "0" * 5000, "0." + "0" * 5000 + "1", "-1", "0", "Infinity", "NaN", "null", '"1"',
        )
        start = text.rindex('"period": ') + len('"period": ')
        end = min(text.index(mark, start) for mark in ",}")
        for number in numbers:
            with self.subTest(number=number[:30]):
                broken = MODULE.parse_json(text[:start] + number + text[end:])
                self.assertEqual(
                    MODULE.calculate(broken, "2027-01-01", "2027-03-01"),
                    {"occurrences": expected, "reported": ["ServiceRequest/broken"]},
                )

    def test_a_number_is_never_read_as_a_text(self) -> None:
        resources = next(case for case in CASES if case["name"] == "every-day-of-the-week")["resources"]
        text = json.dumps(resources)
        title = json.dumps(resources[0]["code"]["text"])
        for number in ("5", "2.5", "1e309", "1" + "0" * 309, "Infinity"):
            with self.subTest(number=number[:30]):
                broken = MODULE.parse_json(text.replace(f'"text": {title}', f'"text": {number}', 1))
                self.assertEqual(MODULE.calculate(broken, "2027-01-01", "2027-03-01")["occurrences"], [])

    def test_a_version_without_a_valid_id_has_none(self) -> None:
        for identifier in (None, 5, "two words", ["a"]):
            with self.subTest(identifier=identifier):
                self.assertEqual(MODULE.read_version({"resourceType": "ServiceRequest", "id": identifier}).id, "")

    def test_the_ids_of_the_example_versions_are_calculated(self) -> None:
        source = (ROOT / "scheduler/input/fsh/examples.fsh").read_text(encoding="utf-8")
        versions = [
            block for block in re.split(r"(?=^Instance: )", source, flags=re.MULTILINE)
            if "InstanceOf: GroveSchedulerTaskVersion" in block
        ]
        self.assertTrue(versions)
        for block in versions:
            values = [
                value(block, name) for name in (
                    r"subject\.reference", r"identifier\.system", r"identifier\.value",
                    r"extension\[registration\]\.extension\[run\]\.valuePositiveInt",
                    r"extension\[registration\]\.extension\[revision\]\.valueUnsignedInt",
                )
            ]
            digest = hashlib.sha256("\n".join(values).encode()).hexdigest()[:32]
            with self.subTest(version=values[2]):
                self.assertEqual(value(block, "id"), digest)
                self.assertEqual(
                    value(block, r"extension\[registration\]\.extension\[version\]\.valueId"), digest
                )


def stated(actual: dict[str, Any], expected: dict[str, Any]) -> dict[str, Any]:
    """The parts of an occurrence that a case is about. Whether it has a time or a version always matters."""
    parts = {*expected, *({"time", "version"} & set(actual))}
    return {part: actual[part] for part in parts if part in actual}


def value(block: str, element: str) -> str:
    match = re.search(rf'^\* {element} = "?([^"\n]+)"?$', block, re.MULTILINE)
    if match is None:
        raise AssertionError(f"{element} is missing")
    return match.group(1)


if __name__ == "__main__":
    unittest.main()
