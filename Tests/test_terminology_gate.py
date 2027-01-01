#
# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT
#

import copy
import hashlib
import importlib.util
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "Scripts/check-terminology.py"

spec = importlib.util.spec_from_file_location(
    "ucum_expression", ROOT / "Scripts/ucum_expression.py"
)
ucum_expression = importlib.util.module_from_spec(spec)
sys.modules["ucum_expression"] = ucum_expression
spec.loader.exec_module(ucum_expression)
UcumTable = ucum_expression.UcumTable
UcumError = ucum_expression.UcumError

PINNED = json.loads(
    (ROOT / "catalog/terminology/ucum-units.json").read_text(encoding="utf-8")
)


class UcumExpressionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.table = UcumTable(PINNED)

    def test_pin_records_its_source_and_version(self) -> None:
        self.assertEqual(PINNED["ucumVersion"], "2.2")
        self.assertEqual(len(PINNED["source"]["sha256"]), 64)
        self.assertEqual(
            PINNED["baseUnits"], ["C", "K", "cd", "g", "m", "rad", "s"]
        )
        self.assertGreater(len(PINNED["units"]), 300)

    def test_dimensions_of_the_grove_unit_inventory(self) -> None:
        cases = {
            "/min": {"s": -1},
            "mm[Hg]": {"g": 1, "m": -1, "s": -2},
            "kg": {"g": 1},
            "%": {},
            "km/h": {"m": 1, "s": -1},
            "10*3/uL": {"m": -3},
            "kg/m2": {"g": 1, "m": -2},
            "mL/min/{1.73_m2}": {"m": 3, "s": -1},
            "kcal": {"g": 1, "m": 2, "s": -2},
            "h": {"s": 1},
            "cm": {"m": 1},
        }
        for code, dimension in cases.items():
            self.assertEqual(
                dict(sorted(self.table.parse(code).dimension.items())),
                dict(sorted(dimension.items())),
                code,
            )

    def test_special_units_are_whole_expression_only(self) -> None:
        self.assertEqual(self.table.parse("Cel").dimension, {"K": 1})
        self.assertEqual(self.table.parse("Cel").special_atom, "Cel")
        self.assertEqual(
            self.table.parse("dB[SPL]").dimension, {"g": 1, "m": -1, "s": -2}
        )
        for bad in ("Cel/s", "Cel2", "s.Cel"):
            with self.assertRaises(UcumError, msg=bad):
                self.table.parse(bad)

    def test_prefixes_attach_only_to_metric_atoms(self) -> None:
        self.assertEqual(self.table.parse("mm[Hg]").dimension["m"], -1)
        with self.assertRaises(UcumError):
            self.table.parse("m[in_i]")

    def test_annotations_are_captured_and_dimensionless(self) -> None:
        parsed = self.table.parse("{steps}")
        self.assertEqual(parsed.dimension, {})
        self.assertEqual(parsed.annotations, ["steps"])

    def test_malformed_codes_are_rejected(self) -> None:
        for bad in (
            "", " kg", "kg ", "k g", "m. s", "kg//s", "xyz", "k{ann}", "(kg", "kg)", "mg(dL)", "/", "()", ".mg", "mg.",
            "(/min)", "m.(/s)", "//min", "(m)2", "0", "00", "m/0", "+5", "10-3", "2m", "\u0661", "m\u0662",
            "10{count}", "10{count}/min", "{count}2", "m{total}2", "m.{x}2", "{a}{b}", "m{a}{b}", "{a}m",
            "{a{b}}", "{a b}", "{st\u00e9ps}", "{steps", "steps}", "[degF", "m+", "m2+", "kkg", "k%",
        ):
            with self.subTest(bad), self.assertRaises(UcumError):
                self.table.parse(bad)

    @unittest.skipUnless(sys.get_int_max_str_digits(), "Python converts numbers of any length")
    def test_an_exponent_python_does_not_convert_is_rejected(self) -> None:
        with self.assertRaises(UcumError):
            self.table.parse("m" + "1" * (sys.get_int_max_str_digits() + 1))

    def test_the_forms_of_the_grammar_are_admitted(self) -> None:
        cases = {
            "1": {}, "100/min": {"s": -1}, "10*-3": {}, "10^6/L": {"m": -3}, "s-1": {"s": -1}, "m+2": {"m": 2}, "m0": {},
            "kg/(m.s2)": {"g": 1, "m": -1, "s": -2}, "/(10*3.uL)": {"m": -3}, "kg/(m/s)": {"g": 1, "m": -1, "s": 1},
            "((m))": {"m": 1}, "mg{total}/d": {"g": 1, "s": -1}, "{a.b/c(}": {}, "[in_i'H2O]": {"g": 1, "m": -1, "s": -2},
            "Cel{oral}": {"K": 1}, "(Cel)": {"K": 1},
        }
        for code, dimension in cases.items():
            with self.subTest(code):
                self.assertEqual(self.table.parse(code).dimension, dimension)
        self.assertEqual(self.table.parse("mg{total}/{x}").annotations, ["total", "x"])
        self.assertEqual(self.table.parse("(" * 5000 + "m" + ")" * 5000).dimension, {"m": 1})


class DeviceVersionTests(unittest.TestCase):
    def test_reviewed_device_version_contract(self) -> None:
        raw = (ROOT / "catalog/terminology/iso-11073-10101-concepts.json").read_bytes()
        # Replay both published expansions with --mdc-stdin before updating the pin.
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "2ddb572d993061833442dbab75e61cc5ea9ef71555768429c71f6dd8265e493a")
        catalog = json.loads(raw)
        profiles = catalog["deviceVersion"]["profiles"]
        self.assertEqual(len(profiles), 3)
        fsh = (ROOT / "mobile/input/fsh/profiles.fsh").read_text()
        for profile in profiles.values():
            for name, code in profile["slices"].items():
                self.assertIn(f"* version[{name}].type = $mdc#{code}\n", fsh)

    def test_expansion_replay_requires_both_complete_and_unambiguous_sources(self) -> None:
        check = runpy.run_path(str(GATE))["check_device_versions"]
        catalog = json.loads((ROOT / "catalog/terminology/iso-11073-10101-concepts.json").read_text())
        source = catalog["deviceVersion"]["source"]
        system = catalog["system"]
        members = [{"system": system, "code": code, "display": catalog["concepts"][code]["display"]}
                   for code in ("531974", "531975", "531976")]
        entries = [{"resource": {
            "resourceType": "ValueSet", "status": "active", "version": "2.0.1", "url": source["valueSet"],
            "expansion": {
                "identifier": identifier, "offset": 0, "total": len(members), "contains": copy.deepcopy(members),
                "parameter": [
                    {"name": "used-codesystem", "valueUri": system + "|2024-12-05"},
                    {"name": "displayLanguage", "valueCode": "en"},
                ],
            },
        }} for identifier in source["expansionIdentifiers"]]

        def replay(items):
            raw = json.dumps({"resourceType": "Bundle", "type": "collection", "entry": items}).encode()
            source["sha256"] = hashlib.sha256(raw).hexdigest()
            check(catalog, raw)

        with self.assertRaisesRegex(ValueError, "digest"):
            check(catalog, b"{}")
        replay(entries)
        for invalid in (entries[:1], [entries[0]] * 2, entries + entries[:1]):
            with self.assertRaisesRegex(ValueError, "identifier"):
                replay(invalid)
        for change in (
            lambda e: e["parameter"].append(e["parameter"][0]),
            lambda e: e["parameter"][0].update(valueUri=system + "|20250520"),
            lambda e: e["parameter"][1].update(valueCode="de"),
            lambda e: e["contains"][0].update(display="different"),
            lambda e: e["contains"][0].update(code="531975"),
            lambda e: e["contains"][0].update(version="other"),
        ):
            invalid = copy.deepcopy(entries)
            change(invalid[1]["resource"]["expansion"])
            with self.assertRaises(ValueError):
                replay(invalid)
        catalog["concepts"]["531974"]["display"] = "different"
        with self.assertRaisesRegex(ValueError, "projection"):
            check(catalog)


class TerminologyGateTests(unittest.TestCase):
    def run_gate(self, root: Path) -> tuple[int, str]:
        result = subprocess.run(
            [sys.executable, str(GATE), "--root", str(root)],
            capture_output=True,
            text=True,
        )
        return result.returncode, result.stdout

    def write_fixture(self, directory: Path, measurement: dict) -> Path:
        terminology = directory / "catalog/terminology"
        terminology.mkdir(parents=True)
        for name in ("ucum-units.json", "loinc-concepts.json", "ucum-annotations.json", "iso-11073-10101-concepts.json"):
            (terminology / name).write_text(
                (ROOT / "catalog/terminology" / name).read_text(encoding="utf-8")
            )
        (directory / "catalog/measurement-catalog.json").write_text(
            json.dumps({"measurements": [measurement]})
        )
        return directory

    def test_repository_passes(self) -> None:
        code, output = self.run_gate(ROOT)
        self.assertEqual(code, 0, output)
        self.assertIn("problems=0", output)

    def test_gate_rejects_each_defect_class(self) -> None:
        heart_rate = {
            "id": "heart-rate",
            "code": {"system": "http://loinc.org", "code": "8867-4"},
            "quantity": {"system": "http://unitsofmeasure.org", "code": "/min"},
        }
        defects = {
            "unpinned LOINC code": (
                {**heart_rate, "code": {"system": "http://loinc.org", "code": "0000-0"}},
                "LOINC 0000-0 is not pinned",
            ),
            "display drift": (
                {
                    **heart_rate,
                    "code": {
                        "system": "http://loinc.org",
                        "code": "8867-4",
                        "display": "Pulse",
                    },
                },
                "differs from the pinned",
            ),
            "unparseable unit": (
                {
                    **heart_rate,
                    "quantity": {
                        "system": "http://unitsofmeasure.org",
                        "code": "count/min",
                    },
                },
                "unknown UCUM atom 'count'",
            ),
            "unlisted annotation": (
                {
                    **heart_rate,
                    "quantity": {
                        "system": "http://unitsofmeasure.org",
                        "code": "{beats}/min",
                    },
                },
                "annotation {beats} is not allowlisted",
            ),
            "dimension contradiction": (
                {
                    **heart_rate,
                    "quantity": {"system": "http://unitsofmeasure.org", "code": "kg"},
                },
                "PROPERTY NRat requires",
            ),
        }
        for label, (measurement, expected) in defects.items():
            with self.subTest(label):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.write_fixture(Path(directory), measurement)
                    code, output = self.run_gate(root)
                    self.assertEqual(code, 1, output)
                    self.assertIn(expected, output)

    def test_green_fixture_passes(self) -> None:
        heart_rate = {
            "id": "heart-rate",
            "code": {"system": "http://loinc.org", "code": "8867-4"},
            "quantity": {"system": "http://unitsofmeasure.org", "code": "/min"},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = self.write_fixture(Path(directory), heart_rate)
            code, output = self.run_gate(root)
            self.assertEqual(code, 0, output)


class CompleteCodeSystemDefinitionTests(unittest.TestCase):
    """A `#complete` code system is the authority for its concepts, so each one owes a definition."""

    def test_every_concept_in_a_complete_system_states_a_definition(self) -> None:
        import re

        findings: list[str] = []
        for source in sorted(ROOT.glob("*/input/fsh/*.fsh")):
            system = complete = None
            for line in source.read_text(encoding="utf-8").splitlines():
                header = re.match(r"^CodeSystem:\s+(\S+)", line)
                if header:
                    system, complete = header.group(1), False
                elif re.match(r"^(ValueSet|Profile|Extension|Instance|Logical|Resource):", line):
                    system = None
                elif system and "^content = #complete" in line:
                    complete = True
                elif system and complete and re.match(r"^\* #\S+\s", line) and "^property" not in line:
                    # A concept line carries its display and then its definition.
                    quoted = re.findall(r'"((?:[^"\\]|\\.)*)"', line)
                    if len(quoted) < 2:
                        findings.append(f"{source.relative_to(ROOT)}: {system}: {line.strip()[:60]}")
                    elif quoted[0].strip() == quoted[1].strip():
                        # Repeating the display is not a definition.
                        findings.append(
                            f"{source.relative_to(ROOT)}: {system}: {quoted[0]} defines itself"
                        )
        self.assertEqual(findings, [], "concepts in a #complete CodeSystem state no definition")


class SnomedPinTests(unittest.TestCase):
    """SNOMED codings are validated against a reviewed pin, because the build has no tx server.

    Without this the Publisher reports every SNOMED coding as unvalidatable, the guides suppress
    the warning, and a retired concept or a wrong display reaches publication unchallenged.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.pin = json.loads(
            (ROOT / "catalog/terminology/snomed-concepts.json").read_text(encoding="utf-8")
        )["concepts"]

    def codings(self) -> list[tuple[str, str, str]]:
        import re

        found: list[tuple[str, str, str | None]] = []
        # Both the alias and the full URL, and a coding may state no display at all.
        coding = re.compile(r'(?:\$sct|http://snomed\.info/sct)#(\d+)(?:\s+"([^"]*)")?')
        for source in sorted(ROOT.glob("*/input/fsh/*.fsh")):
            for line in source.read_text(encoding="utf-8").splitlines():
                for match in coding.finditer(line):
                    found.append((str(source.relative_to(ROOT)), match.group(1), match.group(2)))
        for path in sorted((ROOT / "catalog").rglob("*.json")):
            name = str(path.relative_to(ROOT))
            catalog = json.loads(path.read_text(encoding="utf-8"))

            def walk(node: object) -> None:
                if isinstance(node, dict):
                    if node.get("system") == "http://snomed.info/sct" and node.get("code"):
                        found.append((name, str(node["code"]), node.get("display")))
                    for value in node.values():
                        walk(value)
                elif isinstance(node, list):
                    for value in node:
                        walk(value)

            walk(catalog)
        return found

    def test_every_snomed_coding_is_pinned_with_a_matching_display(self) -> None:
        codings = self.codings()
        self.assertTrue(codings, "found no SNOMED codings to check")
        displayed = {code for _, code, display in codings if display is not None}
        for where, code, display in codings:
            with self.subTest(code=code, where=where):
                self.assertIn(code, self.pin, f"{where} uses an unpinned SNOMED code")
                self.assertEqual(self.pin[code]["status"], "ACTIVE", where)
                # A translated response omits answer displays, so a bare code passes only where
                # the same code is also stated, and cross-checked, with its display.
                if display is None:
                    self.assertIn(code, displayed, f"{where} states a SNOMED code with no display")
                else:
                    self.assertEqual(self.pin[code]["display"], display, where)

    def test_the_pin_carries_no_concept_the_guides_stopped_using(self) -> None:
        used = {code for _, code, _ in self.codings()}
        self.assertEqual(
            sorted(set(self.pin) - used), [], "pinned SNOMED concepts no guide references"
        )


if __name__ == "__main__":
    unittest.main()
