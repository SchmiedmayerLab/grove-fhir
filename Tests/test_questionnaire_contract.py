"""Verify the Questionnaire package, fixture corpora, and paired validator."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Callable
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "questionnaire/output"
GENERATED = ROOT / "questionnaire/fsh-generated/resources"
VALIDATOR_FIXTURES = ROOT / "questionnaire/fixtures/validator"
PAIR_FIXTURES = ROOT / "questionnaire/fixtures/pairs"
RELEASE_VERSION = json.loads(
    (ROOT / "catalog/release-manifest.json").read_text(encoding="utf-8")
)["releaseVersion"]
QUESTIONNAIRE_CANONICAL = (
    "https://grovealliance.org/fhir/questionnaire/"
    "Questionnaire/GroveWeeklySymptomCheckInExample"
)

sys.path.insert(0, str(ROOT / "Scripts"))
from questionnaire_fixture_corpus import apply_mutation, load_json, write_json  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "validate_questionnaire", ROOT / "Scripts/validate-questionnaire.py"
)
if spec is None or spec.loader is None:
    raise RuntimeError("Cannot load Questionnaire validator")
validator = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = validator
spec.loader.exec_module(validator)

fhir_spec = importlib.util.spec_from_file_location(
    "validate_questionnaire_fhir", ROOT / "Scripts/validate-questionnaire-fhir.py"
)
if fhir_spec is None or fhir_spec.loader is None:
    raise RuntimeError("Cannot load Questionnaire FHIR validator")
fhir_validator = importlib.util.module_from_spec(fhir_spec)
sys.modules[fhir_spec.name] = fhir_validator
fhir_spec.loader.exec_module(fhir_validator)


def import_exchange_protocol():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "grove_exchange_protocol", ROOT / "Scripts/exchange_protocol.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_extraction(name: str) -> dict:
    """Read one committed artifact of the worked extraction example."""
    path = ROOT / "questionnaire/fixtures/extraction" / name
    return json.loads(path.read_text(encoding="utf-8"))


def load_generated(filename: str) -> dict:
    path = GENERATED / filename
    if not path.is_file():
        raise unittest.SkipTest("Questionnaire SUSHI output is not present")
    return json.loads(path.read_text(encoding="utf-8"))


def enabled_answers(answers: dict, item_type: str = "") -> Callable[[str], tuple[list, bool, object]]:
    """Return an enableWhen source that reads enabled questions of one type with the given answers."""
    types = validator.question_types({"type": item_type})
    return lambda question: (answers.get(question, []), True, types)


class QuestionnaireContractTests(unittest.TestCase):
    def test_official_validator_fails_closed_on_malformed_or_crashed_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            validator_path = root / "validator.jar"
            package_path = root / "package.tgz"
            resource_path = root / "questionnaire.json"
            outcome_path = root / "outcome.json"
            fhir_home = root / "fhir-home"
            validator_path.write_bytes(b"validator")
            package_path.write_bytes(b"package")
            resource_path.write_text(
                '{"resourceType":"Questionnaire"}\n', encoding="utf-8"
            )
            fhir_home.mkdir()

            def malformed(
                command: list[str], **_: object
            ) -> subprocess.CompletedProcess[str]:
                output = Path(command[command.index("-output") + 1])
                output.write_text("{}\n", encoding="utf-8")
                return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

            with mock.patch.object(
                fhir_validator.subprocess, "run", side_effect=malformed
            ) as run:
                with self.assertRaisesRegex(RuntimeError, "not an OperationOutcome"):
                    fhir_validator.validate_one(
                        validator_path,
                        package_path,
                        resource_path,
                        outcome_path,
                        False,
                        fhir_home,
                    )
                self.assertEqual(run.call_count, 2)

            def crashed(
                command: list[str], **_: object
            ) -> subprocess.CompletedProcess[str]:
                output = Path(command[command.index("-output") + 1])
                output.write_text(
                    json.dumps(
                        {
                            "resourceType": "OperationOutcome",
                            "issue": [
                                {
                                    "severity": "information",
                                    "code": "informational",
                                }
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(
                    command, 2, stdout="", stderr="validator crashed"
                )

            with mock.patch.object(
                fhir_validator.subprocess, "run", side_effect=crashed
            ) as run:
                with self.assertRaisesRegex(RuntimeError, "unexpected exit code"):
                    fhir_validator.validate_one(
                        validator_path,
                        package_path,
                        resource_path,
                        outcome_path,
                        False,
                        fhir_home,
                    )
                self.assertEqual(run.call_count, 2)

            with mock.patch.object(
                fhir_validator.subprocess,
                "run",
                side_effect=subprocess.TimeoutExpired(
                    cmd=["java"],
                    timeout=fhir_validator.VALIDATOR_TIMEOUT_SECONDS,
                    output=b"partial validator log",
                ),
            ) as run:
                with self.assertRaisesRegex(RuntimeError, "timed out after 180 seconds"):
                    fhir_validator.validate_one(
                        validator_path,
                        package_path,
                        resource_path,
                        outcome_path,
                        False,
                        fhir_home,
                    )
                self.assertEqual(run.call_count, 2)

    def test_official_validator_accepts_a_trustworthy_negative_outcome(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            resource_path = root / "questionnaire.json"
            outcome_path = root / "outcome.json"
            resource_path.write_text(
                '{"resourceType":"Questionnaire"}\n', encoding="utf-8"
            )

            def rejected(
                command: list[str], **_: object
            ) -> subprocess.CompletedProcess[str]:
                output = Path(command[command.index("-output") + 1])
                output.write_text(
                    json.dumps(
                        {
                            "resourceType": "OperationOutcome",
                            "issue": [
                                {
                                    "severity": "error",
                                    "code": "invariant",
                                    "diagnostics": "expected rejection",
                                }
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(command, 1, stdout="", stderr="")

            with mock.patch.object(
                fhir_validator.subprocess, "run", side_effect=rejected
            ) as run:
                errors, _ = fhir_validator.validate_one(
                    root / "validator.jar",
                    root / "package.tgz",
                    resource_path,
                    outcome_path,
                    False,
                    root / "fhir-home",
                )
            self.assertEqual([issue["diagnostics"] for issue in errors], ["expected rejection"])
            self.assertEqual(run.call_count, 1)

    def test_official_validator_batch_attributes_each_outcome_to_its_input(self) -> None:
        file_extension = "http://hl7.org/fhir/StructureDefinition/operationoutcome-file"
        profile = fhir_validator.PROFILES["Questionnaire"]

        def outcome(path: Path, severity: str) -> dict:
            return {
                "resourceType": "OperationOutcome",
                "extension": [{"url": file_extension, "valueString": str(path)}],
                "issue": [{"severity": severity, "code": "invariant", "diagnostics": path.name}],
            }

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            outcome_path = root / "outcome.json"
            # Given out of order, so the batch has to sort before it can match outputs to inputs.
            paths = [root / "b.json", root / "a.json", root / "c.json"]
            for path in paths:
                path.write_text('{"resourceType":"Questionnaire"}\n', encoding="utf-8")

            def batch(entries: list[dict], returncode: int):
                def run(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
                    output = Path(command[command.index("-output") + 1])
                    output.write_text(
                        json.dumps(
                            {
                                "resourceType": "Bundle",
                                "type": "collection",
                                "entry": [{"resource": entry} for entry in entries],
                            }
                        ),
                        encoding="utf-8",
                    )
                    return subprocess.CompletedProcess(command, returncode, stdout="", stderr="")

                return run

            def validate() -> dict:
                return fhir_validator.validate_batch(
                    root / "validator.jar",
                    root / "package.tgz",
                    paths,
                    outcome_path,
                    True,
                    root / "fhir-home",
                    profile,
                )

            a, b, c = sorted(paths)
            accepted = batch(
                [outcome(a, "information"), outcome(b, "error"), outcome(c, "information")], 1
            )
            with mock.patch.object(fhir_validator.subprocess, "run", side_effect=accepted) as run:
                results = validate()
            self.assertEqual(run.call_count, 1)
            command = run.call_args.args[0]
            self.assertEqual(command.count("-profile"), 1)
            self.assertEqual(command[command.index("-profile") + 1], profile)
            self.assertEqual(
                [argument for argument in command if argument.endswith(".json")][:3],
                [str(a), str(b), str(c)],
            )
            self.assertEqual(
                {
                    path.name: [issue["diagnostics"] for issue in issues]
                    for path, (issues, _) in results.items()
                },
                {"a.json": [], "b.json": ["b.json"], "c.json": []},
            )

            # Every way the output can fail to account for exactly these inputs is an
            # infrastructure failure: retried once, then reported, never read as a verdict.
            for name, entries in (
                ("short", [outcome(a, "error"), outcome(b, "error")]),
                ("misordered", [outcome(b, "error"), outcome(a, "error"), outcome(c, "error")]),
                ("misattributed", [outcome(a, "error"), outcome(b, "error"), outcome(b, "error")]),
            ):
                with self.subTest(name):
                    with mock.patch.object(
                        fhir_validator.subprocess, "run", side_effect=batch(entries, 1)
                    ) as run:
                        with self.assertRaisesRegex(RuntimeError, "untrustworthy"):
                            validate()
                    self.assertEqual(run.call_count, 2)

            # An error-free batch must still exit 0; any other exit is not a verdict.
            clean = [outcome(path, "information") for path in (a, b, c)]
            with mock.patch.object(
                fhir_validator.subprocess, "run", side_effect=batch(clean, 1)
            ) as run:
                with self.assertRaisesRegex(RuntimeError, "unexpected exit code"):
                    validate()
            self.assertEqual(run.call_count, 2)

    def test_official_validator_runs_an_input_naming_a_sibling_on_its_own(self) -> None:
        # The Validator loads every input of a run into one context, so an input that names a
        # sibling's canonical could resolve it there; it gets a process of its own instead.
        file_extension = "http://hl7.org/fhir/StructureDefinition/operationoutcome-file"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            base = root / "base.json"
            derived = root / "derived.json"
            other = root / "other.json"
            unrelated = root / "unrelated.json"
            base.write_text(
                json.dumps({"resourceType": "Questionnaire", "url": "https://example.org/Q/base"}),
                encoding="utf-8",
            )
            derived.write_text(
                json.dumps(
                    {
                        "resourceType": "Questionnaire",
                        "url": "https://example.org/Q/derived",
                        "derivedFrom": ["https://example.org/Q/base|1.0.0"],
                    }
                ),
                encoding="utf-8",
            )
            # Shares only its own url with nothing, and names no sibling.
            other.write_text(
                json.dumps({"resourceType": "Questionnaire", "url": "https://example.org/Q/other"}),
                encoding="utf-8",
            )
            unrelated.write_text(
                json.dumps(
                    {
                        "resourceType": "Questionnaire",
                        "url": "https://example.org/Q/unrelated",
                        "derivedFrom": ["https://example.org/Q/elsewhere"],
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                fhir_validator.sibling_references(
                    {path: json.loads(path.read_text()) for path in (base, derived, other, unrelated)}
                ),
                {derived},
            )

            runs: list[list[str]] = []

            def run(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
                inputs = [argument for argument in command if argument.endswith(".json")][:-1]
                runs.append(inputs)
                output = Path(command[command.index("-output") + 1])

                def outcome(path: str) -> dict:
                    return {
                        "resourceType": "OperationOutcome",
                        "extension": [{"url": file_extension, "valueString": path}],
                        "issue": [{"severity": "information", "code": "informational"}],
                    }

                value = (
                    outcome(inputs[0])
                    if len(inputs) == 1
                    else {
                        "resourceType": "Bundle",
                        "type": "collection",
                        "entry": [{"resource": outcome(path)} for path in inputs],
                    }
                )
                output.write_text(json.dumps(value), encoding="utf-8")
                return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

            with mock.patch.object(fhir_validator.subprocess, "run", side_effect=run):
                results = fhir_validator.validate_batch(
                    root / "validator.jar",
                    root / "package.tgz",
                    [base, derived, other, unrelated],
                    root / "outcome.json",
                    True,
                    root / "fhir-home",
                    fhir_validator.PROFILES["Questionnaire"],
                )
            self.assertEqual(
                runs, [[str(derived)], [str(base), str(other), str(unrelated)]]
            )
            self.assertEqual(set(results), {base, derived, other, unrelated})

    def test_fixture_writer_preserves_exact_decimal_values(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "source.json"
            destination = Path(temporary) / "destination.json"
            source.write_text('{"valueDecimal":1.20}\n', encoding="utf-8")

            write_json(destination, load_json(source))

            self.assertEqual(destination.read_bytes(), b'{"valueDecimal":1.20}\n')

    def test_official_corpus_paths_cannot_escape_or_traverse_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            corpus = root / "corpus"
            corpus.mkdir()
            valid = corpus / "valid.json"
            valid.write_text("{}\n", encoding="utf-8")
            outside = root / "outside.json"
            outside.write_text("{}\n", encoding="utf-8")
            (corpus / "linked.json").symlink_to(outside)

            self.assertEqual(
                fhir_validator.resolve_corpus_file(
                    corpus, "valid.json", "Questionnaire fixture"
                ),
                valid,
            )
            with self.assertRaisesRegex(ValueError, "safe relative POSIX path"):
                fhir_validator.resolve_corpus_file(
                    corpus, "../outside.json", "Questionnaire fixture"
                )
            with self.assertRaisesRegex(ValueError, "may not traverse a symlink"):
                fhir_validator.resolve_corpus_file(
                    corpus, "linked.json", "Questionnaire fixture"
                )

    def test_extraction_example_matches_the_measurement_catalog(self) -> None:
        """The worked example is only useful while it still agrees with the catalog.

        An instrument states the codes and units its answers carry; the measurement catalog
        states what the projected Observation must carry. Nothing else compares the two, so a
        catalog edit would otherwise leave the example quietly wrong.
        """
        instrument = load_extraction("questionnaire.json")
        response = load_extraction("questionnaire-response.json")
        catalog = json.loads(
            (ROOT / "catalog/measurement-catalog.json").read_text(encoding="utf-8")
        )
        measurements = {entry["id"]: entry for entry in catalog["measurements"]}
        extract = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-observationExtract"
        category = (
            "http://hl7.org/fhir/uv/sdc/StructureDefinition/"
            "sdc-questionnaire-observation-extract-category"
        )

        def extension(node: dict, url: str) -> dict | None:
            return next((e for e in node.get("extension", []) if e["url"] == url), None)

        def item(items: list, link_id: str) -> dict:
            found = next((i for i in items if i["linkId"] == link_id), None)
            self.assertIsNotNone(found, f"{link_id} is missing from the example")
            return found

        # Observation-based extraction has only the response's authored instant to offer, so a
        # measurement whose profile demands a Period can never be extracted conformantly.
        for measurement_id in ("body-weight", "blood-pressure"):
            with self.subTest(measurement=measurement_id):
                self.assertEqual(measurements[measurement_id]["effective"], "dateTime")
                self.assertEqual(
                    measurements[measurement_id]["coverage"]["questionnaire"], "supported"
                )

        # A scalar measurement extracts on its own, carrying the catalog's code and category.
        weight_item = item(instrument["item"], "body-weight")
        self.assertTrue(extension(weight_item, extract)["valueBoolean"])
        weight = measurements["body-weight"]
        self.assertEqual(
            weight_item["code"][0]["code"], weight["code"]["code"]
        )
        self.assertEqual(
            extension(weight_item, category)["valueCodeableConcept"]["coding"][0]["code"],
            weight["category"]["code"],
        )

        # A component measurement extracts as one panel: the parent carries the panel code and
        # each child names itself a component, so both readings land on one Observation.
        panel_item = item(instrument["item"], "blood-pressure")
        pressure = measurements["blood-pressure"]
        self.assertTrue(extension(panel_item, extract)["valueBoolean"])
        self.assertEqual(panel_item["code"][0]["code"], pressure["code"]["code"])
        components = {component["id"]: component for component in pressure["components"]}
        for link_id, component_id in (("systolic", "systolic"), ("diastolic", "diastolic")):
            child = item(panel_item["item"], link_id)
            self.assertEqual(extension(child, extract)["valueCode"], "component")
            self.assertEqual(child["code"][0]["code"], components[component_id]["code"])

        # The response answers every extracting item, in the unit its measurement fixes.
        answered = item(response["item"], "body-weight")["answer"][0]["valueQuantity"]
        self.assertEqual(answered["code"], weight["quantity"]["code"])
        self.assertEqual(answered["system"], weight["quantity"]["system"])
        panel_answers = item(response["item"], "blood-pressure")["item"]
        for link_id in ("systolic", "diastolic"):
            quantity = item(panel_answers, link_id)["answer"][0]["valueQuantity"]
            self.assertEqual(quantity["code"], components[link_id]["quantity"]["code"])
            self.assertEqual(quantity["system"], components[link_id]["quantity"]["system"])

        # A projection needs the capturing application, which the response states as plain facts.
        writer = extension(
            response,
            "https://grovealliance.org/fhir/questionnaire/StructureDefinition/"
            "grove-questionnaire-writer-context",
        )
        self.assertIsNotNone(writer, "the response carries no writer context")
        carried = {part["url"] for part in writer["extension"]}
        self.assertLessEqual(
            {"applicationIdentifier", "applicationName", "applicationVersion"}, carried
        )


    def test_committed_extraction_fixtures_match_the_built_guide(self) -> None:
        """The committed pair is what the chain is checked against, so it must be the real one.

        The chain tests read fixtures rather than SUSHI output, so they run wherever the suite
        runs. That only holds if the fixtures are the guide's own artifacts, which this compares
        whenever a build is present.
        """
        for fixture, generated in (
            ("questionnaire.json", "Questionnaire-GroveHomeVitalsExample.json"),
            ("questionnaire-response.json", "QuestionnaireResponse-GroveHomeVitalsResponseExample.json"),
        ):
            with self.subTest(fixture=fixture):
                self.assertEqual(
                    load_extraction(fixture),
                    load_generated(generated),
                    f"{fixture} has drifted from the built guide; copy it again",
                )

    def test_exchange_bundle_passes_the_producer_conformance_validator(self) -> None:
        """Hand-checking an envelope is not the same as passing the real validator.

        This runs the repository's own exchange-bundle validation over the worked example,
        so the entry keys, the reference closure, the lifecycle Provenance, and the
        one-source-record rule are enforced by the code that governs every other producer.
        """
        from Scripts.producer_validation.exchange_bundle import validate_exchange_bundle

        bundle = json.loads(
            (ROOT / "questionnaire/fixtures/extraction/exchange-bundle.json").read_text(
                encoding="utf-8"
            )
        )
        validate_exchange_bundle(bundle, "questionnaire extraction example")

    def test_observation_extraction_preserves_response_context(self) -> None:
        """The worked flow follows standard Observation-based extraction context rules."""
        response = load_extraction("questionnaire-response.json")
        authored = response["authored"]
        author = response["author"]["reference"]
        instrument = load_extraction("questionnaire.json")
        serialized = json.dumps(instrument, sort_keys=True)
        self.assertNotIn("sdc-questionnaire-definitionExtractValue", serialized)
        for fixture in ("body-weight.json", "blood-pressure.json"):
            with self.subTest(fixture=fixture):
                observation = load_extraction(fixture)
                self.assertEqual(observation["effectiveDateTime"], authored)
                self.assertEqual(observation["issued"], authored)
                self.assertEqual(observation["performer"], [{"reference": author}])

    def test_extraction_ships_a_conformant_exchange_bundle(self) -> None:
        """A projection ships a Bundle, so the worked example has to be one.

        The Bundle carries one record, its entry keys and its content-addressed shared nodes,
        and every literal reference has to land on an entry in the same Bundle. A loose
        Observation would satisfy neither, and would misrepresent what a receiving system
        actually gets.
        """
        path = ROOT / "questionnaire/fixtures/extraction/exchange-bundle.json"
        bundle = json.loads(path.read_text(encoding="utf-8"))
        module = import_exchange_protocol()

        self.assertEqual(bundle["type"], "collection")
        # No event identity: Bundle.identifier is at most an untyped transport id.
        if "identifier" in bundle:
            self.assertNotIn("type", bundle["identifier"])
        self.assertIn("timestamp", bundle)

        provenance = next(
            entry["resource"]
            for entry in bundle["entry"]
            if entry["resource"]["resourceType"] == "Provenance"
        )
        timestamp = datetime.fromisoformat(bundle["timestamp"].replace("Z", "+00:00"))
        recorded = datetime.fromisoformat(provenance["recorded"].replace("Z", "+00:00"))
        occurred = datetime.fromisoformat(provenance["occurredDateTime"])
        # Bundle.timestamp is the packing time, which follows the conversion.
        self.assertGreaterEqual(timestamp, recorded)
        self.assertGreaterEqual(recorded, occurred)

        entry_key = "https://grovealliance.org/fhir/mobile/StructureDefinition/grove-exchange-entry-key"
        urls = set()
        priority = ("source-output", "source-artifact", "source-record", "writer-record",
                    "device-snapshot", "context-snapshot", "recording-device")
        for entry in bundle["entry"]:
            self.assertFalse(any(e["url"].endswith("grove-exchange-entry-node-key") for e in entry["extension"]))
            key = next(e for e in entry["extension"] if e["url"] == entry_key)["valueIdentifier"]
            # An entry keys off its own highest-priority typed identity; a Provenance keys off its
            # record version and a QuestionnaireResponse off its context snapshot, which each
            # repeats in an extension, because neither has a free R4 identifier.
            resource = entry["resource"]
            raw = resource.get("identifier") or []
            carried = raw if isinstance(raw, list) else [raw]
            roles = {
                coding["code"]
                for identifier in carried
                if isinstance(identifier, dict)
                for coding in (identifier.get("type") or {}).get("coding") or []
                if coding.get("system", "").endswith("grove-identifier-role")
            }
            if resource["resourceType"] == "Provenance":
                expected, copy_url = "record-version", module.RECORD_VERSION_EXTENSION
            elif resource["resourceType"] == "QuestionnaireResponse":
                expected, copy_url = "context-snapshot", module.CONTEXT_SNAPSHOT_EXTENSION
            else:
                expected, copy_url = next(role for role in priority if role in roles), None
            self.assertEqual(key["type"]["coding"][0]["code"], expected)
            if copy_url is not None:
                copies = [e["valueIdentifier"] for e in resource.get("extension", []) if e["url"] == copy_url]
                self.assertEqual([(c["system"], c["value"]) for c in copies], [(key["system"], key["value"])])
            self.assertEqual(
                entry["fullUrl"],
                module.entry_full_url(key["system"], key["value"]),
                "fullUrl is derived from the entry key",
            )
            urls.add(entry["fullUrl"])
        self.assertEqual(len(urls), len(bundle["entry"]), "entry fullUrls are distinct")

        # Every content and record key recomputes from the final content under the test key.
        from Scripts.canonical_json import loads_lossless
        from Tests.producer_validation_test_support import rekey_records

        lossless = loads_lossless(path.read_bytes())
        self.assertEqual(rekey_records(copy.deepcopy(lossless)), lossless)

        present = [entry["resource"]["resourceType"] for entry in bundle["entry"]]
        for required in ("Patient", "QuestionnaireResponse", "Device", "Observation", "Provenance"):
            self.assertIn(required, present)
        self.assertEqual(present.count("Provenance"), 1, "one record, so one conversion Provenance")
        self.assertEqual(present.count("Observation"), 2)

        # Literal closure: a reference that leaves the Bundle cannot be resolved by a receiver.
        def references(node: object) -> list:
            if isinstance(node, dict):
                found = []
                for key, value in node.items():
                    if key == "reference" and isinstance(value, str):
                        found.append(value)
                    else:
                        found.extend(references(value))
                return found
            if isinstance(node, list):
                return [r for value in node for r in references(value)]
            return []

        for reference in references(bundle["entry"]):
            self.assertIn(reference, urls, f"{reference} does not resolve inside the Bundle")

        provenance = next(
            entry["resource"] for entry in bundle["entry"]
            if entry["resource"]["resourceType"] == "Provenance"
        )
        self.assertEqual(
            provenance["meta"]["profile"],
            ["https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-conversion-provenance"],
        )
        self.assertEqual(
            provenance["agent"][0]["type"]["coding"][0],
            {
                "code": "assembler",
                "system": "http://terminology.hl7.org/CodeSystem/provenance-participant-type",
                "display": "Assembler",
            },
        )
        targets = {t["reference"] for t in provenance["target"]}
        observations = {
            entry["fullUrl"] for entry in bundle["entry"]
            if entry["resource"]["resourceType"] == "Observation"
        }
        self.assertEqual(targets, observations, "the Provenance targets every projected output")

    def test_writer_context_reaches_the_projected_device_snapshots(self) -> None:
        """Carrying the capturing application only matters if it arrives somewhere.

        Every field the response states about the writer is checked into the Device snapshots
        the projection builds, and the Observations are checked to reference them, so the
        context cannot quietly stop at the response.
        """
        response = load_extraction("questionnaire-response.json")
        directory = ROOT / "questionnaire/fixtures/extraction"
        application = json.loads((directory / "application-device.json").read_text(encoding="utf-8"))
        host = json.loads((directory / "host-device.json").read_text(encoding="utf-8"))

        writer = next(
            e
            for e in response["extension"]
            if e["url"].endswith("grove-questionnaire-writer-context")
        )
        stated = {part["url"]: part for part in writer["extension"]}

        def version(device: dict, code: str) -> str:
            entry = next(
                v for v in device["version"] if v["type"]["coding"][0]["code"] == code
            )
            return entry["value"]

        # The application snapshot repeats what the response stated, and nothing else.
        self.assertEqual(
            application["deviceName"][0]["name"], stated["applicationName"]["valueString"]
        )
        self.assertEqual(version(application, "531975"), stated["applicationVersion"]["valueString"])
        self.assertEqual(version(application, "build"), stated["applicationBuild"]["valueString"])
        declared = stated["applicationIdentifier"]["valueIdentifier"]
        self.assertIn(
            {"system": declared["system"], "value": declared["value"]},
            [
                {"system": i.get("system"), "value": i.get("value")}
                for i in application["identifier"]
            ],
        )

        # The host snapshot hangs off the application snapshot and carries the host facts.
        self.assertEqual(application["parent"]["reference"], f"Device/{host['id']}")
        self.assertEqual(host["modelNumber"], stated["hostModel"]["valueString"])
        self.assertEqual(
            version(host, "os-version"), stated["hostOperatingSystemVersion"]["valueString"]
        )
        # Decision 4: the operating-system name and build travel too.
        self.assertEqual(version(host, "os-name"), stated["hostOperatingSystemName"]["valueString"])
        self.assertEqual(version(host, "os-build"), stated["hostOperatingSystemBuild"]["valueString"])

        # Both projected Observations point at the application snapshot as their gateway.
        gateway = "http://hl7.org/fhir/StructureDefinition/observation-gatewayDevice"
        for name in ("body-weight.json", "blood-pressure.json"):
            observation = json.loads((directory / name).read_text(encoding="utf-8"))
            reference = next(
                e for e in observation["extension"] if e["url"] == gateway
            )["valueReference"]["reference"]
            self.assertEqual(reference, f"Device/{application['id']}")

    def test_worked_example_pair_validates_against_its_own_instrument(self) -> None:
        """The response has to be a legal answer to this instrument, not merely a legal response.

        Profile validation checks the response in isolation. The paired validator is what
        catches an answer at a linkId the instrument never declared, or in a unit it never
        offered, which is exactly what a projection would then carry into an Observation.
        """
        fixtures = ROOT / "questionnaire/fixtures/extraction"
        instrument = fixtures / "questionnaire.json"
        response = fixtures / "questionnaire-response.json"
        completed = subprocess.run(
            [
                sys.executable,
                str(ROOT / "Scripts/validate-questionnaire.py"),
                "--questionnaire",
                str(instrument),
                "--response",
                str(response),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            completed.returncode, 0, f"the worked pair does not validate: {completed.stdout}"
        )

    def test_published_pairs_validate_against_their_own_instrument(self) -> None:
        """Adopters run the quick start against the built artifacts, not the fixtures.

        The Publisher stamps the guide version onto every canonical resource it builds, so a
        pair that agrees in FSH and in the fixtures can still ship a response naming an
        instrument version nobody can resolve. Only the built pair shows that.
        """
        pairs = (
            (
                "Questionnaire-GroveWeeklySymptomCheckInExample.json",
                "QuestionnaireResponse-GroveWeeklySymptomCheckInResponseExample.json",
            ),
            (
                "Questionnaire-GroveWeeklySymptomCheckInExample.json",
                "QuestionnaireResponse-GroveWeeklySymptomCheckInSpanishResponseExample.json",
            ),
            (
                "Questionnaire-GroveHomeVitalsExample.json",
                "QuestionnaireResponse-GroveHomeVitalsResponseExample.json",
            ),
        )
        for instrument, response in pairs:
            with self.subTest(instrument=instrument):
                if not (OUTPUT / instrument).is_file():
                    raise unittest.SkipTest("the Questionnaire guide has not been built")
                self.assertEqual(
                    json.loads((OUTPUT / instrument).read_text(encoding="utf-8"))["version"],
                    RELEASE_VERSION,
                )
                completed = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "Scripts/validate-questionnaire.py"),
                        "--questionnaire",
                        str(OUTPUT / instrument),
                        "--response",
                        str(OUTPUT / response),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(
                    completed.returncode,
                    0,
                    f"the published pair does not validate: {completed.stdout}",
                )

    def test_example_instrument_versions_track_the_release(self) -> None:
        """The built-pair check needs a build; a release bump needs catching without one."""
        source = (ROOT / "questionnaire/input/fsh/examples.fsh").read_text(encoding="utf-8")
        declared = re.findall(r'^\* version = "(.+)"$', source, re.MULTILINE)
        joined = re.findall(r'^\* questionnaire = ".+\|(.+)"$', source, re.MULTILINE)
        self.assertTrue(declared and joined)
        self.assertEqual(set(declared) | set(joined), {RELEASE_VERSION})

    def test_documentation_shows_the_example_it_claims_to_show(self) -> None:
        """The worked page renders its validated resources without copied payloads."""
        page = (ROOT / "questionnaire/input/pagecontent/measurements.md").read_text(
            encoding="utf-8"
        )
        renderings = {
            "questionnaire.json": "questionnaire-summary.liquid",
            "questionnaire-response.json": "questionnaire-response-summary.liquid",
            "exchange-bundle.json": "extraction-bundle.liquid",
        }
        for fixture, template in renderings.items():
            directive = (
                "{% json fixtures/extraction/"
                f"{fixture} liquid/{template} %}}"
            )
            self.assertIn(directive, page)
            template_path = ROOT / "questionnaire/liquid" / template
            self.assertTrue(template_path.is_file())
            self.assertIn("$this", template_path.read_text(encoding="utf-8"))

        self.assertNotIn("```json", page)
        self.assertFalse(
            any(line.startswith("* item[") for line in page.splitlines()),
            "the page must not copy FSH statements from the authoritative example",
        )

    def test_extraction_derives_the_documented_observations(self) -> None:
        """The chain has to close: instrument, then response, then Observation.

        Everything an extractor can know comes from the instrument and the response. Deriving
        the Observations here from those two alone, and holding the result against the
        published fixtures, is what keeps the worked example a system rather than three
        separately plausible documents.
        """
        instrument = load_extraction("questionnaire.json")
        response = load_extraction("questionnaire-response.json")
        directory = ROOT / "questionnaire/fixtures/extraction"
        extract = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-observationExtract"
        category = (
            "http://hl7.org/fhir/uv/sdc/StructureDefinition/"
            "sdc-questionnaire-observation-extract-category"
        )

        def extension(node: dict, url: str) -> dict | None:
            return next((e for e in node.get("extension", []) if e["url"] == url), None)

        def answers(items: list, link_id: str) -> dict:
            return next(item for item in items if item["linkId"] == link_id)

        # Observation-based extraction, from the two documents and nothing else.
        derived: list[dict] = []
        for question in instrument["item"]:
            marker = extension(question, extract)
            if not (marker and marker.get("valueBoolean")):
                continue
            answered = answers(response["item"], question["linkId"])
            declared = extension(question, category)
            observation = {
                "code": question["code"][0]["code"],
                "category": (
                    declared["valueCodeableConcept"]["coding"][0]["code"] if declared else None
                ),
                "subject": response["subject"]["reference"],
                "effectiveDateTime": response["authored"],
            }
            children = [
                child
                for child in question.get("item", [])
                if (extension(child, extract) or {}).get("valueCode") == "component"
            ]
            if children:
                observation["component"] = {
                    child["code"][0]["code"]: answers(answered["item"], child["linkId"])["answer"][0][
                        "valueQuantity"
                    ]
                    for child in children
                }
            else:
                answer = answered["answer"][0]
                # A quantity answer carries its own unit; an integer answer takes the unit the
                # instrument fixes with questionnaire-unit.
                if "valueQuantity" in answer:
                    observation["value"] = answer["valueQuantity"]
                else:
                    fixed = next(
                        e for e in question["extension"]
                        if e["url"].endswith("StructureDefinition/questionnaire-unit")
                    )["valueCoding"]
                    observation["value"] = {
                        "value": answer["valueInteger"],
                        "system": fixed["system"],
                        "code": fixed["code"],
                    }
            derived.append(observation)

        self.assertEqual(len(derived), 2, "the instrument extracts two Observations")

        published = {
            json.loads((directory / name).read_text(encoding="utf-8"))["code"]["coding"][0]["code"]:
                json.loads((directory / name).read_text(encoding="utf-8"))
            for name in ("body-weight.json", "blood-pressure.json")
        }
        self.assertEqual({item["code"] for item in derived}, set(published))

        for item in derived:
            with self.subTest(code=item["code"]):
                fixture = published[item["code"]]
                if item["category"] is not None:
                    self.assertEqual(fixture["category"][0]["coding"][0]["code"], item["category"])
                self.assertEqual(fixture["effectiveDateTime"], item["effectiveDateTime"])
                self.assertNotIn("effectivePeriod", fixture)
                self.assertEqual(fixture["subject"]["reference"], item["subject"])
                self.assertEqual(
                    fixture["derivedFrom"][0]["reference"],
                    f"QuestionnaireResponse/{response['id']}",
                )
                # The answer carries the unit option it selected, whose display must be a
                # valid UCUM display; the projection then normalizes that display to the one
                # the measurement catalog fixes. Value and coded unit survive untouched.
                if "component" in item:
                    emitted = {
                        c["code"]["coding"][0]["code"]: c["valueQuantity"]
                        for c in fixture["component"]
                    }
                    self.assertEqual(set(emitted), set(item["component"]))
                    for code, answered in item["component"].items():
                        for field in ("value", "code", "system"):
                            self.assertEqual(emitted[code][field], answered[field])
                    self.assertNotIn("valueQuantity", fixture)
                else:
                    emitted = fixture["valueQuantity"]
                    self.assertEqual(emitted["value"], item["value"]["value"])
                    self.assertEqual(emitted["code"], item["value"]["code"])
                    self.assertEqual(emitted["system"], item["value"]["system"])

        # What extraction cannot supply, the projecting system adds; it is not derivable here.
        for fixture in published.values():
            self.assertTrue(fixture["identifier"], "the projector mints the opaque identities")


    def test_extracted_observations_carry_the_mobile_output_envelope(self) -> None:
        """What extraction produces has to be checkable, not just described.

        These fixtures are the Observations the worked example extracts to. Holding them
        against the measurement catalog and the mobile output envelope keeps the documented
        result honest, and keeps the gap against an adapter-produced Observation visible.
        """
        catalog = json.loads(
            (ROOT / "catalog/measurement-catalog.json").read_text(encoding="utf-8")
        )
        measurements = {entry["id"]: entry for entry in catalog["measurements"]}
        directory = ROOT / "questionnaire/fixtures/extraction"

        def role(identifier: dict) -> str:
            return identifier["type"]["coding"][0]["code"]

        for measurement_id in ("body-weight", "blood-pressure"):
            with self.subTest(measurement=measurement_id):
                observation = json.loads(
                    (directory / f"{measurement_id}.json").read_text(encoding="utf-8")
                )
                measurement = measurements[measurement_id]

                self.assertEqual(
                    observation["meta"]["profile"],
                    [f"https://grovealliance.org/fhir/mobile/StructureDefinition/{measurement['profile']}"],
                )
                self.assertEqual(
                    observation["code"]["coding"][0]["code"], measurement["code"]["code"]
                )
                self.assertEqual(
                    observation["category"][0]["coding"][0]["code"],
                    measurement["category"]["code"],
                )

                # The mobile output envelope: both opaque identities, a subject, and a time.
                roles = {role(identifier) for identifier in observation["identifier"]}
                self.assertEqual(roles, {"source-record", "source-output"})
                for identifier in observation["identifier"]:
                    self.assertRegex(identifier["value"], r"^v0:[^:]+:[1-9][0-9]*:[A-Za-z0-9_-]{43}$")
                    self.assertTrue(identifier["system"].startswith("https://"))
                self.assertEqual(observation["status"], "final")
                self.assertIn("subject", observation)
                self.assertIn("effectiveDateTime", observation)

                # Self-report is always declared, and the answer it came from stays reachable.
                extensions = {e["url"]: e for e in observation["extension"]}
                recording = extensions[
                    "https://grovealliance.org/fhir/mobile/StructureDefinition/grove-recording-method"
                ]
                self.assertEqual(recording["valueCoding"]["code"], "manual-entry")
                self.assertTrue(
                    observation["derivedFrom"][0]["reference"].startswith("QuestionnaireResponse/")
                )

                # The value carries the unit its measurement fixes, scalar or component.
                if measurement["valueKind"] == "components":
                    components = {c["id"]: c for c in measurement["components"]}
                    emitted = {
                        c["code"]["coding"][0]["code"]: c["valueQuantity"]
                        for c in observation["component"]
                    }
                    self.assertEqual(
                        set(emitted), {c["code"] for c in components.values()}
                    )
                    for component in components.values():
                        quantity = emitted[component["code"]]
                        self.assertEqual(quantity["code"], component["quantity"]["code"])
                        self.assertEqual(quantity["system"], component["quantity"]["system"])
                        self.assertEqual(quantity["unit"], component["quantity"]["unit"])
                    self.assertNotIn("valueQuantity", observation)
                else:
                    quantity = observation["valueQuantity"]
                    self.assertEqual(quantity["code"], measurement["quantity"]["code"])
                    self.assertEqual(quantity["system"], measurement["quantity"]["system"])
                    self.assertEqual(quantity["unit"], measurement["quantity"]["unit"])


    def test_profiles_derive_from_sdc_and_publish_named_rules(self) -> None:
        questionnaire = load_generated("StructureDefinition-grove-questionnaire.json")
        response = load_generated("StructureDefinition-grove-questionnaire-response.json")

        self.assertEqual(
            questionnaire["baseDefinition"],
            "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire",
        )
        self.assertEqual(
            response["baseDefinition"],
            "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaireresponse",
        )
        questionnaire_rules = {
            constraint["key"]
            for element in questionnaire["differential"]["element"]
            for constraint in element.get("constraint", [])
        }
        self.assertEqual(
            questionnaire_rules,
            {
                "qg-canonical-1",
                "qg-version-1",
                "qg-version-algorithm-1",
                "qg-item-text-1",
                "qg-reference-1",
                "qg-enable-1",
                "qg-enable-condition-1",
                "qg-enable-condition-unit-1",
                "qg-enable-condition-type-1",
                "qg-expression-1",
                "qg-variable-name-1",
                "qg-initial-1",
                "qg-initial-type-1",
                "qg-initial-unit-1",
                "qg-initial-selected-1",
                "qg-option-type-1",
                "qg-option-limits-1",
                "qg-length-1",
                "qg-decimal-1",
                "qg-value-bounds-1",
                "qg-quantity-1",
                "qg-quantity-comparator-1",
                "qg-unit-1",
                "qg-attachment-1",
                "qg-occurrence-1",
                "qg-min-max-1",
                "qg-style-sensitive-1",
                "qg-translation-1",
                "qg-regex-1",
                "qg-presentation-1",
                "qg-weight-1",
                "qg-contained-value-set-1",
                "qg-hidden-required-1",
                "qg-ucum-display-1",
            },
        )
        response_rules = {
            constraint["key"]
            for element in response["differential"]["element"]
            for constraint in element.get("constraint", [])
        }
        self.assertEqual(
            response_rules,
            {
                "gqr-canonical-1",
                "gqr-identifier-1",
                "gqr-completion-mode-1",
            },
        )
        questionnaire_constraints = {
            constraint["key"]: constraint["expression"]
            for element in questionnaire["differential"]["element"]
            for constraint in element.get("constraint", [])
        }
        response_constraints = {
            constraint["key"]: constraint["expression"]
            for element in response["differential"]["element"]
            for constraint in element.get("constraint", [])
        }
        for profile in (questionnaire, response):
            language = next(
                element
                for element in profile["differential"]["element"]
                if element["path"].endswith(".language")
            )
            self.assertEqual(language["min"], 1)
            self.assertTrue(language["mustSupport"])
        self.assertIn(
            r"^https?://[^\\s/?#|]+[^\\s|#]*$",
            questionnaire_constraints["qg-canonical-1"],
        )
        self.assertIn(
            r"^https?://[^\\s/?#|]+[^\\s|#]*[|]",
            response_constraints["gqr-canonical-1"],
        )
        self.assertIn(
            "(0|[1-9][0-9]*)[.]",
            response_constraints["gqr-canonical-1"],
        )

    def test_profile_exposes_root_target_constraints_and_sdc_hidden_behavior(self) -> None:
        questionnaire = load_generated("StructureDefinition-grove-questionnaire.json")
        elements = {
            element["id"]: element
            for element in questionnaire["differential"]["element"]
        }
        profile_fsh = (ROOT / "questionnaire/input/fsh/profiles.fsh").read_text(
            encoding="utf-8"
        )
        self.assertIn("* url 1..1 MS", profile_fsh)
        self.assertIn("Questionnaire.extension:targetConstraint", elements)
        self.assertIn("Questionnaire.item.extension:targetConstraint", elements)
        self.assertEqual(
            elements["Questionnaire.extension:variable.value[x].name"]["min"],
            1,
        )
        self.assertEqual(
            elements["Questionnaire.item.extension:variable.value[x].name"]["min"],
            1,
        )

        published_path = OUTPUT / "StructureDefinition-grove-questionnaire.json"
        if published_path.is_file():
            published = json.loads(published_path.read_text(encoding="utf-8"))
            hidden = next(
                element
                for element in published["snapshot"]["element"]
                if element["id"] == "Questionnaire.item.extension:hidden"
            )
            self.assertTrue(hidden["mustSupport"])

        all_text = json.dumps(questionnaire["differential"], sort_keys=True)
        self.assertIn("rendering-styleSensitive", all_text)

    def test_completion_mode_fixes_system_and_code_but_not_display(self) -> None:
        response = load_generated("StructureDefinition-grove-questionnaire-response.json")
        elements = {
            element["id"]: element
            for element in response["differential"]["element"]
        }
        coding = elements[
            "QuestionnaireResponse.extension:completionMode.value[x].coding"
        ]
        self.assertEqual((coding["min"], coding["max"]), (1, "1"))
        self.assertEqual(
            elements[
                "QuestionnaireResponse.extension:completionMode.value[x].coding.system"
            ]["fixedUri"],
            "http://terminology.hl7.org/CodeSystem/v3-ParticipationMode",
        )
        self.assertEqual(
            elements[
                "QuestionnaireResponse.extension:completionMode.value[x].coding.code"
            ]["fixedCode"],
            "ELECTRONIC",
        )
        self.assertFalse(
            any("coding.display" in element["id"] for element in elements.values())
        )
        subject = elements["QuestionnaireResponse.subject"]
        self.assertEqual(
            subject["type"][0]["targetProfile"],
            ["http://hl7.org/fhir/StructureDefinition/Patient"],
        )

    def test_introductory_pair_uses_exact_identity_and_answer_nesting(self) -> None:
        questionnaire = load_generated(
            "Questionnaire-GroveWeeklySymptomCheckInExample.json"
        )
        response = load_generated(
            "QuestionnaireResponse-GroveWeeklySymptomCheckInResponseExample.json"
        )

        self.assertEqual(questionnaire["url"], QUESTIONNAIRE_CANONICAL)
        self.assertEqual(questionnaire["version"], RELEASE_VERSION)
        self.assertEqual(
            response["questionnaire"], f"{QUESTIONNAIRE_CANONICAL}|{RELEASE_VERSION}"
        )
        severity = response["item"][0]["item"][0]["answer"][0]["item"][0]
        self.assertEqual(severity["linkId"], "pain-severity")
        self.assertEqual(
            severity["answer"][0]["valueCoding"],
            {
                "system": "http://snomed.info/sct",
                "code": "6736007",
                "display": "Moderate severity",
            },
        )
        self.assertEqual(validator.validate_pair(questionnaire, response), [])

    def test_translatable_texts_match_the_shared_cases(self) -> None:
        cases = load_json(ROOT / "questionnaire/fixtures/translation/cases.json")["cases"]
        texts = {text["id"] for text in validator.TRANSLATABLE_TEXTS}
        covered = set()
        for case in cases:
            with self.subTest(case=case["name"]):
                questionnaire = case["questionnaire"]
                found = {
                    (path, holder[member])
                    for path, holder, member in validator.translatable_texts(questionnaire)
                }
                self.assertEqual(found, {(text["path"], text["source"]) for text in case["texts"]})
                self.assertEqual(
                    [language.lower() for language in validator.questionnaire_languages(questionnaire)],
                    [language.lower() for language in case["languages"]],
                )
                for language, paths in case["untranslated"].items():
                    self.assertEqual(
                        set(validator.untranslated_texts(questionnaire, language)), set(paths)
                    )
                covered |= {
                    text["id"]
                    for text in validator.TRANSLATABLE_TEXTS
                    if any(validator.translatable_texts(questionnaire, [text]))
                }
        self.assertEqual(covered, texts)

    def test_translated_example_offers_every_text_in_spanish(self) -> None:
        questionnaire = load_generated("Questionnaire-GroveWeeklySymptomCheckInExample.json")
        self.assertEqual(validator.questionnaire_languages(questionnaire), ["en-US", "es"])
        self.assertEqual(validator.untranslated_texts(questionnaire, "es"), [])
        self.assertEqual(validator.untranslated_texts(questionnaire, "ES"), [])

    def test_translated_example_is_answered_without_item_text(self) -> None:
        questionnaire = load_generated(
            "Questionnaire-GroveWeeklySymptomCheckInExample.json"
        )
        response = load_generated(
            "QuestionnaireResponse-GroveWeeklySymptomCheckInSpanishResponseExample.json"
        )
        self.assertEqual(questionnaire["language"], "en-US")
        self.assertEqual(validator.offered_languages(questionnaire), {"en-us", "es"})
        self.assertEqual(response["language"], "es")
        self.assertFalse(
            any("text" in item for item in validator.response_items(response["item"]))
        )
        codings = [
            answer["valueCoding"]
            for item in validator.response_items(response["item"])
            for answer in item.get("answer", [])
            if "valueCoding" in answer
        ]
        self.assertEqual(
            codings, [{"system": "http://snomed.info/sct", "code": "255604002"}]
        )
        self.assertEqual(validator.validate_pair(questionnaire, response), [])
        prompts = [
            item
            for item, _ in validator.iter_items(questionnaire["item"])
            if item["type"] != "group"
        ]
        for item in prompts:
            with self.subTest(linkId=item["linkId"]):
                self.assertEqual(
                    validator.translation_languages(item["_text"]), ["es"]
                )
                self.assertEqual(
                    validator.translation_languages(item["_prefix"]), ["es"]
                )
        self.assertEqual(validator.translation_languages(questionnaire["_title"]), ["es"])
        severity = next(
            item
            for item, _ in validator.iter_items(questionnaire["item"])
            if item["linkId"] == "pain-severity"
        )
        for option in severity["answerOption"]:
            self.assertEqual(
                validator.translation_languages(option["valueCoding"]["_display"]), ["es"]
            )

    def test_response_item_text_is_optional_but_never_differs_from_the_base(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        response = load_json(PAIR_FIXTURES / "valid/response.json")
        value_sets = [load_json(PAIR_FIXTURES / "valid/value-set.json")]

        without_text = copy.deepcopy(response)
        for item in validator.response_items(without_text.get("item", [])):
            item.pop("text", None)
        self.assertEqual(validator.validate_response(without_text), [])
        self.assertEqual(
            validator.validate_pair(questionnaire, without_text, value_sets),
            [],
        )

        translated = copy.deepcopy(without_text)
        translated["language"] = "es"
        self.assertEqual(
            validator.validate_pair(questionnaire, translated, value_sets), []
        )

        # The translation is what the participant read, but the response text may only repeat the base.
        localized = copy.deepcopy(translated)
        localized["item"][0]["text"] = "Identidad"
        localized["item"][0]["item"][0]["text"] = "Nombre"
        self.assertEqual(validator.validate_response(localized), [])
        self.assertEqual(
            [
                (issue.rule, issue.path)
                for issue in validator.validate_pair(questionnaire, localized, value_sets)
            ],
            [
                ("pair-item-text", "QuestionnaireResponse.item[0].item[0].text"),
                ("pair-item-text", "QuestionnaireResponse.item[0].text"),
            ],
        )

        unoffered = copy.deepcopy(without_text)
        unoffered["language"] = "de"
        self.assertEqual(
            [
                issue.rule
                for issue in validator.validate_pair(questionnaire, unoffered, value_sets)
            ],
            ["pair-response-language"],
        )
        self.assertEqual(
            validator.offered_languages(questionnaire), {"en-us", "es"}
        )

        questionnaire_without_prompt = copy.deepcopy(questionnaire)
        questionnaire_without_prompt["item"][0]["item"][0].pop("text")
        self.assertIn(
            "qg-item-text-1",
            {
                issue.rule
                for issue in validator.validate_questionnaire(
                    questionnaire_without_prompt
                )
            },
        )

    def test_questionnaire_canonical_and_item_text_reject_whitespace(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        for canonical in (
            f" {questionnaire['url']}",
            f"{questionnaire['url']} ",
            "https://example.org/fhir/Questionnaire/paired questionnaire",
        ):
            invalid = copy.deepcopy(questionnaire)
            invalid["url"] = canonical
            self.assertIn(
                "qg-canonical-1",
                {issue.rule for issue in validator.validate_questionnaire(invalid)},
            )

        blank_text = copy.deepcopy(questionnaire)
        blank_text["item"][0]["item"][0]["text"] = " \n "
        self.assertIn(
            "qg-item-text-1",
            {issue.rule for issue in validator.validate_questionnaire(blank_text)},
        )

    def test_static_validator_corpus_has_one_mutation_and_expected_rule(self) -> None:
        manifest = load_json(VALIDATOR_FIXTURES / "cases.json")
        official_case_ids = {
            case["id"]
            for case in manifest["invalid"]
            if case.get("fhirValidator") is not False
        }
        self.assertEqual(
            set(fhir_validator.load_expectations(official_case_ids)),
            official_case_ids,
        )
        for relative in manifest["valid"]:
            resource = load_json(VALIDATOR_FIXTURES / relative)
            issues = (
                validator.validate_questionnaire(resource)
                if resource["resourceType"] == "Questionnaire"
                else validator.validate_response(resource)
            )
            self.assertEqual(issues, [], relative)

        identifiers: set[str] = set()
        for case in manifest["invalid"]:
            with self.subTest(case=case["id"]):
                self.assertNotIn(case["id"], identifiers)
                identifiers.add(case["id"])
                self.assertEqual(set(case["mutation"]), set(case["mutation"]) & {"op", "path", "from", "value"})
                base = load_json(VALIDATOR_FIXTURES / case["base"])
                invalid = apply_mutation(base, case["mutation"])
                issues = (
                    validator.validate_questionnaire(invalid)
                    if invalid["resourceType"] == "Questionnaire"
                    else validator.validate_response(invalid)
                )
                self.assertEqual(
                    [(issue.rule, issue.severity) for issue in issues],
                    [(case["expectedRule"], "error")],
                )

    def test_warning_corpus_is_reported_without_refusing_the_questionnaire(self) -> None:
        manifest = load_json(VALIDATOR_FIXTURES / "cases.json")
        for case in manifest["warnings"]:
            with self.subTest(case=case["id"]):
                resource = apply_mutation(load_json(VALIDATOR_FIXTURES / case["base"]), case["mutation"])
                self.assertEqual(
                    [(issue.rule, issue.path, issue.severity) for issue in validator.validate_questionnaire(resource)],
                    [(case["expectedRule"], case["expectedPath"], "warning")],
                )

    def test_known_differences_name_the_verdict_of_the_guide(self) -> None:
        for case in load_json(VALIDATOR_FIXTURES / "cases.json")["knownDifferences"]:
            with self.subTest(case=case["id"]):
                issues = validator.validate_pair(*fhir_validator.known_difference_pair(case))
                self.assertEqual([issue.rule for issue in issues], case["expectedRules"])
                # A case on which both validators agree is no difference.
                self.assertNotEqual(bool(issues), bool(case["fhirValidatorErrors"]))

    def test_official_validator_expectations_reject_extra_or_overlapping_errors(self) -> None:
        def issue(message_id: str) -> dict:
            return {
                "severity": "error",
                "code": "invariant",
                "expression": ["Questionnaire"],
                "details": {"text": f"Constraint failed: {message_id}"},
                "extension": [
                    {
                        "url": fhir_validator.MESSAGE_ID_URL,
                        "valueString": message_id,
                    }
                ],
            }

        expected = [
            {
                "messageId": "intended-rule",
                "code": "invariant",
                "expression": "Questionnaire",
            }
        ]
        self.assertIsNone(
            fhir_validator.exact_error_failure([issue("intended-rule")], expected)
        )
        self.assertIsNotNone(
            fhir_validator.exact_error_failure(
                [issue("intended-rule"), issue("unrelated-rule")], expected
            )
        )
        self.assertIsNotNone(
            fhir_validator.exact_error_failure(
                [issue("intended-rule")], expected + [{"code": "invariant"}]
            )
        )

    def test_pair_corpus_covers_each_cross_resource_rule(self) -> None:
        manifest = load_json(PAIR_FIXTURES / "cases.json")
        questionnaire = load_json(PAIR_FIXTURES / manifest["questionnaire"])
        response = load_json(PAIR_FIXTURES / manifest["response"])
        in_progress = load_json(PAIR_FIXTURES / manifest["additionalValidResponses"][0])
        value_sets = [load_json(PAIR_FIXTURES / path) for path in manifest["valueSets"]]
        self.assertEqual(validator.validate_pair(questionnaire, response, value_sets), [])
        self.assertEqual(validator.validate_pair(questionnaire, in_progress, value_sets), [])
        for case in manifest["additionalValidSubjectCases"]:
            valid = response
            mutations = case.get("mutations", [case.get("mutation")])
            for mutation in mutations:
                valid = apply_mutation(valid, mutation)
            with self.subTest(case=case["id"]):
                self.assertEqual(
                    validator.validate_pair(questionnaire, valid, value_sets), []
                )
        for case in manifest["additionalValidResponseCases"]:
            with self.subTest(case=case["id"]):
                valid = response
                for mutation in case.get("mutations", [case.get("mutation")]):
                    valid = apply_mutation(valid, mutation)
                instrument = questionnaire
                for mutation in case.get("questionnaireMutations", []):
                    instrument = apply_mutation(instrument, mutation)
                self.assertEqual(
                    validator.validate_pair(instrument, valid, value_sets), []
                )

        expected_rules: set[str] = set()
        for case in manifest["invalid"]:
            with self.subTest(case=case["id"]):
                target = in_progress if case["target"] == "inProgressResponse" else response
                invalid = apply_mutation(target, case["mutation"])
                instrument = questionnaire
                for mutation in case.get("questionnaireMutations", []):
                    instrument = apply_mutation(instrument, mutation)
                issues = validator.validate_pair(instrument, invalid, value_sets)
                self.assertEqual(
                    [(issue.rule, issue.severity) for issue in issues],
                    [(case["expectedRule"], "error")],
                )
                expected_rules.add(case["expectedRule"])
        self.assertEqual(
            expected_rules,
            {
                "pair-questionnaire-canonical",
                "pair-subject-type",
                "pair-item-nesting",
                "pair-answer-type",
                "pair-inline-option",
                "pair-valueset-membership",
                "pair-repeats",
                "pair-answer-occurrence",
                "pair-required-item",
                "pair-item-unknown",
                "pair-item-duplicate",
                "pair-item-misplaced",
                "pair-item-disabled",
                "pair-response-entered-in-error",
                "pair-item-text",
                "pair-response-language",
                "pair-answer-quantity-bound",
                "pair-answer-value-bound",
                "gqr-subject-required",
                "gqr-authored-required",
                "gqr-completion-mode-1",
            },
        )

    def test_cli_emits_stable_machine_readable_report(self) -> None:
        command = [
            sys.executable,
            str(ROOT / "Scripts/validate-questionnaire.py"),
            "--questionnaire",
            str(PAIR_FIXTURES / "valid/questionnaire.json"),
            "--response",
            str(PAIR_FIXTURES / "valid/response.json"),
            "--value-set",
            str(PAIR_FIXTURES / "valid/value-set.json"),
            "--json",
        ]
        result = subprocess.run(command, check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(result.stdout), {"issues": [], "valid": True})

    def test_enable_when_temporal_comparison_corpus(self) -> None:
        manifest = load_json(PAIR_FIXTURES / "cases.json")
        identifiers: set[str] = set()
        for case in manifest["enableWhenComparisonCases"]:
            with self.subTest(case=case["id"]):
                self.assertNotIn(case["id"], identifiers)
                identifiers.add(case["id"])
                answers = (
                    case["sourceAnswers"]
                    if "sourceAnswers" in case
                    else [case["sourceAnswer"]]
                )
                response = {
                    "item": [
                        {
                            "linkId": "source",
                            "answer": answers,
                        }
                    ]
                }
                condition = {
                    "enableWhen": [
                        {
                            "question": "source",
                            "operator": case["operator"],
                            **case["conditionAnswer"],
                        }
                    ]
                }
                self.assertIs(
                    validator.evaluate_enable_when(
                        condition,
                        enabled_answers(
                            {"source": validator.answer_values(answers)}
                        ),
                    ),
                    case["expected"],
                )

    def test_refused_condition_corpus(self) -> None:
        identifiers: set[str] = set()
        for case in load_json(PAIR_FIXTURES / "cases.json")["refusedConditionCases"]:
            with self.subTest(case=case["id"]):
                self.assertNotIn(case["id"], identifiers)
                identifiers.add(case["id"])
                items = list(validator.iter_items(case["items"]))
                refused = validator.refused_conditions(items)
                self.assertEqual(
                    [
                        {"linkId": refusal.link_id, "question": refusal.question, "reasons": list(refusal.reasons)}
                        for refusal in refused
                    ],
                    case["refused"],
                )
                conditions = {
                    f"{path}.enableWhen[{index}]": (item["linkId"], condition["question"])
                    for item, path in items
                    for index, condition in enumerate(item.get("enableWhen", []))
                }
                for refusal in refused:
                    self.assertEqual(conditions[refusal.path], (refusal.link_id, refusal.question))
                questionnaire = {**load_json(PAIR_FIXTURES / "valid/questionnaire.json"), "item": case["items"]}
                issues = validator.validate_questionnaire(questionnaire)
                warned = [
                    {"linkId": conditions[issue.path][0], "question": conditions[issue.path][1], "rule": issue.rule}
                    for issue in issues
                    if issue.severity == "warning"
                ]
                self.assertEqual(warned, case.get("warned", []))
                errors = {issue.rule for issue in issues if issue.severity == "error"}
                self.assertEqual(errors, {"qg-enable-condition-1"} if case["refused"] else set())

    def test_item_rule_corpus(self) -> None:
        base = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        identifiers: set[str] = set()
        for case in load_json(PAIR_FIXTURES / "cases.json")["itemRuleCases"]:
            with self.subTest(case=case["id"]):
                self.assertNotIn(case["id"], identifiers)
                identifiers.add(case["id"])
                questionnaire = {**base, "contained": case.get("contained", []), "item": [case["item"]]}
                issues = validator.validate_questionnaire(questionnaire)
                self.assertEqual([issue.rule for issue in issues], case["rules"])
                self.assertTrue(all(issue.severity == "error" for issue in issues))

    def test_a_supplied_value_set_decides_what_the_contained_one_does_not_enumerate(self) -> None:
        url, system = "https://example.org/fhir/ValueSet/colors", "https://example.org/colors"
        contained = {"resourceType": "ValueSet", "id": "colors", "url": url, "compose": {"include": [{"system": system}]}}
        supplied = {**contained, "expansion": {"total": 1, "contains": [{"system": system, "code": "red"}]}}
        questionnaire = {"resourceType": "Questionnaire", "contained": [contained]}
        for value_sets, code, expected in (([], "red", None), ([supplied], "red", True), ([supplied], "blue", False)):
            with self.subTest(supplied=bool(value_sets), code=code):
                resolver = validator.ValueSetResolver(value_sets, questionnaire)
                self.assertIs(resolver.contains(url, {"system": system, "code": code}), expected)
        # An unversioned canonical does not say which of two contained versions it names.
        versions = {"contained": [{**supplied, "version": version} for version in ("1.0.0", "2.0.0")]}
        for value_sets, expected in (([], None), ([supplied], True)):
            resolver = validator.ValueSetResolver(value_sets, versions)
            self.assertIs(resolver.contains(url, {"system": system, "code": "red"}), expected)

    def test_an_incomplete_expansion_without_a_compose_does_not_decide(self) -> None:
        url, system = "https://example.org/fhir/ValueSet/colors", "https://example.org/colors"
        listed = {"contains": [{"system": system, "code": "red"}]}
        limited = {**listed, "parameter": [{"name": "limitedExpansion", "valueBoolean": True}]}
        supplied = {"resourceType": "ValueSet", "url": url, "expansion": {"contains": [{"system": system, "code": "blue"}]}}
        for expansion in ({**listed, "total": 2}, limited):
            contained = {"resourceType": "ValueSet", "id": "colors", "url": url, "expansion": expansion}
            for value_sets, code, expected in (([], "red", True), ([], "blue", None), ([supplied], "blue", True)):
                with self.subTest(expansion=expansion, supplied=bool(value_sets), code=code):
                    resolver = validator.ValueSetResolver(value_sets, {"contained": [contained]})
                    self.assertIs(resolver.contains(url, {"system": system, "code": code}), expected)

    def test_guide_warnings_are_read_from_the_validator_outcomes(self) -> None:
        profile = fhir_validator.PROFILES["Questionnaire"]
        paths = [Path("a.json"), Path("b.json")]

        def warning(message_id: str, severity: str = "warning") -> dict:
            return {
                "severity": severity,
                "code": "invariant",
                "extension": [{"url": fhir_validator.MESSAGE_ID_URL, "valueString": message_id}],
            }

        outcomes = [
            (paths[0], {"resourceType": "OperationOutcome", "issue": [warning(f"{profile}#qg-ucum-display-1"), warning("other#x")]}),
            (paths[1], {"resourceType": "OperationOutcome", "issue": [warning(f"{profile}#qg-unit-1", "error")]}),
        ]
        with (
            mock.patch.object(fhir_validator, "validator_outcomes", return_value=outcomes),
            mock.patch.object(
                fhir_validator, "run_validator", side_effect=lambda command, outcome, label, timeout, read: (read({}), "")
            ) as run,
        ):
            found = fhir_validator.guide_warnings(Path("v.jar"), Path("p.tgz"), paths, Path("o.json"), Path("home"))
        self.assertEqual(found, {paths[0]: {"qg-ucum-display-1"}, paths[1]: set()})
        command = run.call_args.args[0]
        self.assertEqual(command[command.index("-level") + 1], "warnings")

    def test_malformed_initial_values_and_options_do_not_stop_the_validator(self) -> None:
        base = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        for member in ({"initial": {"valueInteger": 1}}, {"initial": [1]}, {"answerOption": ["x"]}, {"answerOption": {"valueInteger": 1}}):
            with self.subTest(member=member):
                item = {"linkId": "q", "text": "Q", "type": "integer", **member}
                self.assertEqual(validator.validate_questionnaire({**base, "item": [item]}), [])

    def test_an_initial_code_is_checked_against_a_supplied_value_set(self) -> None:
        value_set = load_json(PAIR_FIXTURES / "cases.json")["choiceAnswerValueSet"]
        code = value_set["compose"]["include"][0]
        listed = {"system": code["system"], "code": code["concept"][0]["code"]}
        base = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        for coding, rules in ((listed, []), ({**listed, "code": "unlisted"}, ["qg-initial-value-set"])):
            item = {"linkId": "q", "text": "Q", "type": "choice", "answerValueSet": value_set["url"], "initial": [{"valueCoding": coding}]}
            questionnaire = {**base, "item": [item]}
            self.assertEqual([issue.rule for issue in validator.validate_questionnaire(questionnaire, [value_set])], rules)
            self.assertEqual(validator.validate_questionnaire(questionnaire), [])

    def test_choice_answer_corpus(self) -> None:
        manifest = load_json(PAIR_FIXTURES / "cases.json")
        identifiers: set[str] = set()
        for case in manifest["choiceAnswerCases"] + manifest["unitAnswerCases"] + manifest["textLengthCases"]:
            with self.subTest(case=case["id"]):
                self.assertNotIn(case["id"], identifiers)
                identifiers.add(case["id"])
                issues: list = []
                validator.validate_answer_constraints(
                    case["item"],
                    [case["answer"]],
                    "QuestionnaireResponse.item[0]",
                    validator.ValueSetResolver([manifest["choiceAnswerValueSet"]], {"contained": case.get("contained", [])}),
                    issues,
                    enforce_minimum_occurs=True,
                    enforce_maximum_occurs=True,
                )
                self.assertEqual(not issues, case["valid"], issues)

    def test_a_condition_is_refused_for_its_own_answer_also_without_a_question(self) -> None:
        cases = [
            ("=", {"answerQuantity": {"value": 1, "comparator": "<"}}, ("quantity-comparator",)),
            ("exists", {"answerString": "x"}, ("answer-type",)),
            ("=", {"answerBoolean": True}, ()),
            ("=", {"answerTime": "24:00:00"}, ("answer-unreadable",)),
            ("=", {"answerTime": "23:59:60"}, ()),
            (">", {"answerReference": {"reference": "Patient/1"}}, ()),
            ([">"], {"answerBoolean": True}, ()),
        ]
        group = {"linkId": "group", "text": "Group", "type": "group", "item": [{"linkId": "a", "text": "A", "type": "string"}]}
        for operator, answer, reasons in cases:
            for question in ("group", "unknown"):
                with self.subTest(operator=operator, answer=answer, question=question):
                    target = {"linkId": "target", "text": "Target", "type": "string"}
                    target["enableWhen"] = [{"question": question, "operator": operator, **answer}]
                    refused = validator.refused_conditions(list(validator.iter_items([group, target])))
                    self.assertEqual([refusal.reasons for refusal in refused], [reasons] if reasons else [])

    def test_enablement_corpus(self) -> None:
        manifest = load_json(PAIR_FIXTURES / "cases.json")
        identifiers: set[str] = set()
        for case in manifest["enablementCases"]:
            with self.subTest(case=case["id"]):
                self.assertNotIn(case["id"], identifiers)
                identifiers.add(case["id"])
                occurrences = validator.ResponseOccurrences(
                    {"item": case["items"]}, {"item": case["responseItems"]}
                )
                states = {}
                for index, definition in enumerate(occurrences.definitions):
                    self.assertNotIn(definition["linkId"], states, "every linkId has one occurrence")
                    states[definition["linkId"]] = occurrences.state(index)
                self.assertEqual(states, case["enabled"])

    def test_temporal_bound_corpus_is_precision_and_offset_aware(self) -> None:
        manifest = load_json(PAIR_FIXTURES / "cases.json")
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        identifiers: set[str] = set()
        for case in manifest["temporalBoundCases"]:
            with self.subTest(case=case["id"]):
                self.assertNotIn(case["id"], identifiers)
                identifiers.add(case["id"])
                minimum_key, minimum_value = next(iter(case["minimum"].items()))
                maximum_key, maximum_value = next(iter(case["maximum"].items()))
                candidate = copy.deepcopy(questionnaire)
                candidate["item"] = [
                    {
                        "linkId": "bounded",
                        "text": "Bounded temporal answer",
                        "type": case["itemType"],
                        "extension": [
                            {
                                "url": "http://hl7.org/fhir/StructureDefinition/minValue",
                                minimum_key: minimum_value,
                            },
                            {
                                "url": "http://hl7.org/fhir/StructureDefinition/maxValue",
                                maximum_key: maximum_value,
                            },
                        ],
                    }
                ]
                rules = {
                    issue.rule
                    for issue in validator.validate_questionnaire(candidate)
                }
                self.assertIs(
                    "qg-value-bounds-order" not in rules,
                    case["expectedValid"],
                )

    def test_quantity_equality_uses_coded_unit_not_display_text(self) -> None:
        quantity = {
            "value": 1,
            "unit": "kg",
            "system": "http://unitsofmeasure.org",
            "code": "kg",
        }
        self.assertTrue(validator.values_equal(quantity, copy.deepcopy(quantity)))
        presentation_variant = copy.deepcopy(quantity)
        presentation_variant["unit"] = "kilogram"
        self.assertTrue(validator.values_equal(quantity, presentation_variant))
        for field, replacement in (
            ("value", 2),
            ("system", "https://example.org/units"),
            ("code", "g"),
        ):
            different = copy.deepcopy(quantity)
            different[field] = replacement
            with self.subTest(field=field):
                self.assertFalse(validator.values_equal(quantity, different))

    def test_completed_pair_skips_constraints_for_absent_items(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        response = load_json(PAIR_FIXTURES / "valid/response.json")
        value_sets = [load_json(PAIR_FIXTURES / "valid/value-set.json")]
        constrained = {
            item["linkId"]
            for item, _ in validator.iter_items(questionnaire["item"])
            if validator.extensions(item, validator.TARGET_CONSTRAINT)
        }
        present = {
            item["linkId"]
            for item in validator.response_items(response.get("item", []))
        }
        self.assertEqual(constrained, {"note", "optional-review"})
        self.assertTrue(constrained.isdisjoint(present))
        self.assertEqual(
            validator.validate_pair(questionnaire, response, value_sets), []
        )

    def test_pair_requires_exact_patient_subject_type(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        response = load_json(PAIR_FIXTURES / "valid/response.json")
        value_sets = [load_json(PAIR_FIXTURES / "valid/value-set.json")]
        for subject_types in (None, [], ["Practitioner"]):
            invalid = copy.deepcopy(questionnaire)
            if subject_types is None:
                invalid.pop("subjectType")
            else:
                invalid["subjectType"] = subject_types
            rules = {
                issue.rule
                for issue in validator.validate_pair(invalid, response, value_sets)
            }
            self.assertTrue({"qg-subject-type", "pair-subject-type"} <= rules)

    def test_inline_temporal_options_preserve_value_type_and_precision(self) -> None:
        item = {"answerOption": [{"valueDate": "2026-08"}]}
        self.assertIsNotNone(
            validator.selected_inline_option(
                item, validator.TypedAnswerValue("valueDate", "2026-08")
            )
        )
        self.assertIsNone(
            validator.selected_inline_option(
                item, validator.TypedAnswerValue("valueDate", "2026-08-15")
            )
        )
        self.assertIsNone(
            validator.selected_inline_option(
                item, validator.TypedAnswerValue("valueDateTime", "2026-08")
            )
        )

    def test_integers_and_decimals_compare_by_value(self) -> None:
        cases = [
            ("=", {"answerDecimal": 80.0}, ("valueInteger", 80), "integer", True),
            ("!=", {"answerDecimal": 80.0}, ("valueInteger", 80), "integer", False),
            ("<", {"answerDecimal": 80.5}, ("valueInteger", 80), "integer", True),
            (">=", {"answerDecimal": 80.5}, ("valueInteger", 80), "integer", False),
            ("=", {"answerInteger": 80}, ("valueDecimal", 80.5), "decimal", False),
            ("!=", {"answerInteger": 80}, ("valueDecimal", 80.5), "decimal", True),
            (">", {"answerInteger": 80}, ("valueDecimal", 80.5), "decimal", True),
            ("<=", {"answerInteger": 80}, ("valueDecimal", 80.0), "decimal", True),
            # Every digit counts.
            ("=", {"answerDecimal": Decimal("80.00000000000000000001")}, ("valueInteger", 80), "integer", False),
            ("=", {"answerString": "80"}, ("valueInteger", 80), "integer", None),
        ]
        for operator, answer, value, item_type, expected in cases:
            with self.subTest(operator=operator, answer=answer, value=value):
                item = {"linkId": "note", "enableWhen": [{"question": "weight", "operator": operator, **answer}]}
                source = enabled_answers({"weight": [validator.TypedAnswerValue(*value)]}, item_type)
                self.assertIs(validator.evaluate_enable_when(item, source), expected)

    def test_a_condition_without_a_time_reads_the_day_of_a_date_time_answer(self) -> None:
        def issues(answer: str, operator: str = ">") -> set[tuple[str, str]]:
            return self.pair_issues(
                [
                    {"linkId": "onset", "text": "When did it start?", "type": "dateTime"},
                    {
                        "linkId": "note",
                        "text": "Note",
                        "type": "string",
                        "required": True,
                        "enableWhen": [{"question": "onset", "operator": operator, "answerDateTime": "2026-12-02"}],
                    },
                ],
                [
                    {"linkId": "onset", "answer": [{"valueDateTime": answer}]},
                    self.string_answer("note"),
                ],
            )

        self.assertEqual(issues("2026-12-03T00:30:00+01:00"), set())
        self.assertEqual({rule for rule, _ in issues("2026-12-01T23:30:00-08:00")}, {"pair-item-disabled"})
        # Any time on the day equals it.
        self.assertEqual({rule for rule, _ in issues("2026-12-02T09:00:00Z")}, {"pair-item-disabled"})
        for operator in (">=", "="):
            self.assertEqual(issues("2026-12-02T09:00:00Z", operator), set())

    def test_an_open_choice_answer_of_the_other_type_is_not_equal_to_the_condition(self) -> None:
        def typed(key: str, value: object) -> object:
            return validator.TypedAnswerValue(key, value)

        def code(value: str) -> dict:
            return {"system": "https://example.org/symptoms", "code": value}

        cough, fever, headache = typed("valueCoding", code("cough")), typed("valueCoding", code("fever")), typed("valueString", "headache")
        cases = [
            ("!=", {"answerCoding": code("fever")}, [cough, headache], "open-choice", True),
            ("=", {"answerCoding": code("fever")}, [cough, headache], "open-choice", False),
            ("!=", {"answerCoding": code("fever")}, [fever, headache], "open-choice", False),
            ("=", {"answerCoding": code("fever")}, [headache, fever], "open-choice", True),
            ("!=", {"answerString": "headache"}, [cough], "open-choice", True),
            ("!=", {"answerString": "headache"}, [headache, cough], "open-choice", False),
            # A condition of a type the question never takes cannot be evaluated.
            ("!=", {"answerCoding": code("fever")}, [headache], "string", None),
            ("!=", {"answerDate": "2026-08-19"}, [typed("valueDateTime", "2026-08-19T09:00:00Z")], "dateTime", None),
        ]
        for operator, answer, answers, item_type, expected in cases:
            with self.subTest(operator=operator, answer=answer, answers=answers, type=item_type):
                item = {"linkId": "note", "enableWhen": [{"question": "symptoms", "operator": operator, **answer}]}
                self.assertIs(
                    validator.evaluate_enable_when(item, enabled_answers({"symptoms": answers}, item_type)), expected
                )

    def test_enable_when_not_equal_requires_that_no_answer_is_equal(self) -> None:
        condition = {
            "enableWhen": [
                {
                    "question": "choice",
                    "operator": "!=",
                    "answerCoding": {
                        "system": "https://example.org/codes",
                        "code": "a",
                    },
                }
            ]
        }
        expected = {"system": "https://example.org/codes", "code": "a"}
        other = {"system": "https://example.org/codes", "code": "b"}

        self.assertTrue(validator.evaluate_enable_when(condition, enabled_answers({})))
        self.assertFalse(
            validator.evaluate_enable_when(
                condition,
                enabled_answers({"choice": [validator.TypedAnswerValue("valueCoding", expected)]}),
            )
        )
        self.assertFalse(
            validator.evaluate_enable_when(
                condition,
                enabled_answers(
                    {
                        "choice": [
                            validator.TypedAnswerValue("valueCoding", expected),
                            validator.TypedAnswerValue("valueCoding", other),
                        ]
                    }
                ),
            )
        )
        self.assertTrue(
            validator.evaluate_enable_when(
                condition,
                enabled_answers({"choice": [validator.TypedAnswerValue("valueCoding", other)]}),
            )
        )
        self.assertTrue(
            validator.evaluate_enable_when(
                condition,
                lambda question: ([validator.TypedAnswerValue("valueCoding", expected)], False, None),
            )
        )
        self.assertTrue(
            validator.evaluate_enable_when(
                condition,
                lambda question: ([validator.TypedAnswerValue("valueCoding", other)], None, None),
            )
        )
        self.assertIsNone(
            validator.evaluate_enable_when(
                condition,
                lambda question: ([validator.TypedAnswerValue("valueCoding", expected)], None, None),
            )
        )
        date_condition = {
            "enableWhen": [{"question": "date", "operator": "!=", "answerDate": "2026-08-15"}]
        }
        self.assertIsNone(
            validator.evaluate_enable_when(
                date_condition,
                enabled_answers({"date": [validator.TypedAnswerValue("valueDate", "2026-08")]}),
            )
        )

    def test_repeating_groups_evaluate_enablement_per_occurrence(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        response = load_json(PAIR_FIXTURES / "valid/response.json")
        value_sets = [load_json(PAIR_FIXTURES / "valid/value-set.json")]
        questionnaire["item"] = [{
            "linkId": "episode",
            "text": "Episode",
            "type": "group",
            "repeats": True,
            "item": [
                {
                    "linkId": "symptom-present",
                    "text": "Was a symptom present?",
                    "type": "boolean",
                    "required": True,
                },
                {
                    "linkId": "symptom-note",
                    "text": "Describe the symptom",
                    "type": "string",
                    "required": True,
                    "enableWhen": [{
                        "question": "symptom-present",
                        "operator": "=",
                        "answerBoolean": True,
                    }],
                },
            ],
        }]
        response["item"] = [
            {
                "linkId": "episode",
                "item": [
                    {"linkId": "symptom-present", "answer": [{"valueBoolean": True}]},
                    {"linkId": "symptom-note", "answer": [{"valueString": "Headache"}]},
                ],
            },
            {
                "linkId": "episode",
                "item": [
                    {"linkId": "symptom-present", "answer": [{"valueBoolean": False}]},
                ],
            },
        ]
        self.assertEqual(
            validator.validate_pair(questionnaire, response, value_sets), []
        )

        invalid = copy.deepcopy(response)
        invalid["item"][1]["item"].append({
            "linkId": "symptom-note",
            "answer": [{"valueString": "Must be absent"}],
        })
        self.assertEqual(
            {issue.rule for issue in validator.validate_pair(questionnaire, invalid, value_sets)},
            {"pair-item-disabled"},
        )

    def pair_issues(
        self, items: list[dict], response_items: list[dict]
    ) -> set[tuple[str, str]]:
        """Validate a completed response against the base pair with replaced items."""
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        response = load_json(PAIR_FIXTURES / "valid/response.json")
        value_sets = [load_json(PAIR_FIXTURES / "valid/value-set.json")]
        questionnaire["item"] = items
        response["item"] = response_items
        return {
            (issue.rule, issue.path)
            for issue in validator.validate_pair(questionnaire, response, value_sets)
        }

    @staticmethod
    def boolean_answer(link_id: str, value: bool) -> dict:
        return {"linkId": link_id, "answer": [{"valueBoolean": value}]}

    @staticmethod
    def string_answer(link_id: str, value: str = "Text") -> dict:
        return {"linkId": link_id, "answer": [{"valueString": value}]}

    @staticmethod
    def condition(question: str, value: bool = True) -> list[dict]:
        return [{"question": question, "operator": "=", "answerBoolean": value}]

    def test_enable_when_reads_a_later_question_from_the_previous_repetition(self) -> None:
        items = [{
            "linkId": "visit",
            "text": "Visit",
            "type": "group",
            "repeats": True,
            "item": [
                {
                    "linkId": "note",
                    "text": "Note",
                    "type": "string",
                    "required": True,
                    "enableWhen": self.condition("attended"),
                },
                {"linkId": "attended", "text": "Attended?", "type": "boolean"},
            ],
        }]
        # The first visit reads its own answer on the following axis; each later
        # visit reads the answer of the visit before it on the preceding axis.
        response = [
            {"linkId": "visit", "item": [self.string_answer("note"), self.boolean_answer("attended", True)]},
            {"linkId": "visit", "item": [self.string_answer("note"), self.boolean_answer("attended", False)]},
            {"linkId": "visit", "item": [self.boolean_answer("attended", True)]},
        ]
        self.assertEqual(self.pair_issues(items, response), set())

        invalid = copy.deepcopy(response)
        invalid[2]["item"].insert(0, self.string_answer("note"))
        self.assertEqual(
            self.pair_issues(items, invalid),
            {("pair-item-disabled", "QuestionnaireResponse.item[2].item[0]")},
        )

    def test_enable_when_after_a_repeating_group_reads_its_last_repetition(self) -> None:
        items = [
            {
                "linkId": "episode",
                "text": "Episode",
                "type": "group",
                "repeats": True,
                "item": [{"linkId": "symptom", "text": "Symptom?", "type": "boolean"}],
            },
            {
                "linkId": "summary",
                "text": "Summary",
                "type": "string",
                "required": True,
                "enableWhen": self.condition("symptom"),
            },
        ]

        def episodes(*values: bool) -> list[dict]:
            return [
                {"linkId": "episode", "item": [self.boolean_answer("symptom", value)]}
                for value in values
            ]

        self.assertEqual(
            self.pair_issues(items, episodes(True, False) + [self.string_answer("summary")]),
            {("pair-item-disabled", "QuestionnaireResponse.item[2]")},
        )
        self.assertEqual(self.pair_issues(items, episodes(True, False)), set())
        self.assertEqual(
            self.pair_issues(items, episodes(False, True)),
            {("pair-required-item", "QuestionnaireResponse.item")},
        )

    def test_enable_when_reads_a_question_in_a_subgroup_of_the_same_repetition(self) -> None:
        items = [{
            "linkId": "visit",
            "text": "Visit",
            "type": "group",
            "repeats": True,
            "item": [
                {
                    "linkId": "attendance",
                    "text": "Attendance",
                    "type": "group",
                    "item": [{"linkId": "attended", "text": "Attended?", "type": "boolean"}],
                },
                {
                    "linkId": "details",
                    "text": "Details",
                    "type": "group",
                    "item": [{
                        "linkId": "note",
                        "text": "Note",
                        "type": "string",
                        "enableWhen": self.condition("attended"),
                    }],
                },
            ],
        }]

        def visit(attended: bool, note: bool) -> dict:
            group = [{"linkId": "attendance", "item": [self.boolean_answer("attended", attended)]}]
            if note:
                group.append({"linkId": "details", "item": [self.string_answer("note")]})
            return {"linkId": "visit", "item": group}

        self.assertEqual(self.pair_issues(items, [visit(True, True), visit(False, False)]), set())
        self.assertEqual(
            self.pair_issues(items, [visit(True, True), visit(False, True)]),
            {("pair-item-disabled", "QuestionnaireResponse.item[1].item[1].item[0]")},
        )

    def test_enable_when_reads_an_omitted_question_in_its_own_repetition(self) -> None:
        # A question the response omits in a repetition is still an occurrence
        # there, without answers, so the condition does not read another repetition.
        items = [{
            "linkId": "round",
            "text": "Round",
            "type": "group",
            "repeats": True,
            "item": [
                {"linkId": "played", "text": "Played?", "type": "boolean"},
                {
                    "linkId": "score",
                    "text": "Score",
                    "type": "string",
                    "enableWhen": self.condition("played"),
                },
            ],
        }]
        response = [
            {"linkId": "round", "item": [self.boolean_answer("played", True), self.string_answer("score")]},
            {"linkId": "round", "item": [self.string_answer("score")]},
        ]
        self.assertEqual(
            self.pair_issues(items, response),
            {("pair-item-disabled", "QuestionnaireResponse.item[1].item[0]")},
        )

    def test_enable_when_in_nested_repeating_groups_reads_the_nearest_occurrence(self) -> None:
        items = [{
            "linkId": "outer",
            "text": "Outer",
            "type": "group",
            "repeats": True,
            "item": [
                {"linkId": "flag", "text": "Flag?", "type": "boolean"},
                {
                    "linkId": "inner",
                    "text": "Inner",
                    "type": "group",
                    "repeats": True,
                    "item": [
                        {
                            "linkId": "flag-note",
                            "text": "Flag note",
                            "type": "string",
                            "enableWhen": self.condition("flag"),
                        },
                        {
                            "linkId": "late-note",
                            "text": "Late note",
                            "type": "string",
                            "enableWhen": self.condition("late"),
                        },
                    ],
                },
                {"linkId": "late", "text": "Late?", "type": "boolean"},
            ],
        }]

        def inner(*link_ids: str) -> dict:
            return {"linkId": "inner", "item": [self.string_answer(link_id) for link_id in link_ids]}

        response = [
            {
                "linkId": "outer",
                "item": [
                    self.boolean_answer("flag", True),
                    inner("flag-note", "late-note"),
                    inner("flag-note", "late-note"),
                    self.boolean_answer("late", True),
                ],
            },
            {
                # `flag` precedes the inner groups in this repetition; `late`
                # follows them and is read from the first repetition.
                "linkId": "outer",
                "item": [
                    self.boolean_answer("flag", False),
                    inner("late-note"),
                    self.boolean_answer("late", False),
                ],
            },
        ]
        self.assertEqual(self.pair_issues(items, response), set())

        invalid = copy.deepcopy(response)
        invalid[1]["item"][1] = inner("flag-note", "late-note")
        self.assertEqual(
            self.pair_issues(items, invalid),
            {("pair-item-disabled", "QuestionnaireResponse.item[1].item[1].item[0]")},
        )

    def test_enable_when_does_not_skip_a_disabled_nearest_occurrence(self) -> None:
        items = [
            {
                "linkId": "round",
                "text": "Round",
                "type": "group",
                "repeats": True,
                "item": [
                    {"linkId": "played", "text": "Played?", "type": "boolean"},
                    {
                        "linkId": "score",
                        "text": "Score",
                        "type": "string",
                        "enableWhen": self.condition("played"),
                    },
                ],
            },
            {
                "linkId": "summary",
                "text": "Summary",
                "type": "string",
                "enableWhen": [{"question": "score", "operator": "exists", "answerBoolean": True}],
            },
        ]
        # The last score is disabled, so the summary does not read the first round's score.
        response = [
            {"linkId": "round", "item": [self.boolean_answer("played", True), self.string_answer("score")]},
            {"linkId": "round", "item": [self.boolean_answer("played", False)]},
            self.string_answer("summary"),
        ]
        self.assertEqual(
            self.pair_issues(items, response),
            {("pair-item-disabled", "QuestionnaireResponse.item[2]")},
        )

    def test_enable_when_follows_a_long_chain_of_later_questions(self) -> None:
        count = 2_000
        items = [
            {"linkId": f"q{index}", "text": f"Question {index}", "type": "boolean", "enableWhen": self.condition(f"q{index + 1}")}
            for index in range(count - 1)
        ]
        items.append({"linkId": f"q{count - 1}", "text": "Last question", "type": "boolean"})
        answered = [self.boolean_answer(f"q{index}", True) for index in range(count)]
        self.assertEqual(self.pair_issues(items, answered), set())
        answered[-1] = self.boolean_answer(f"q{count - 1}", False)
        # Every question before the last is disabled in turn, so the one before a disabled question is disabled too.
        self.assertEqual(
            self.pair_issues(items, answered),
            {("pair-item-disabled", f"QuestionnaireResponse.item[{index}]") for index in range(count - 1)},
        )

    def test_enable_when_beneath_an_answer_reads_every_answer_of_the_question(self) -> None:
        items = [{
            "linkId": "site",
            "text": "Site",
            "type": "string",
            "repeats": True,
            "item": [{
                "linkId": "knee-detail",
                "text": "Knee detail",
                "type": "string",
                "enableWhen": [{"question": "site", "operator": "=", "answerString": "Knee"}],
            }],
        }]
        response = [{
            "linkId": "site",
            "answer": [
                {"valueString": "Knee", "item": [self.string_answer("knee-detail")]},
                {"valueString": "Ankle", "item": [self.string_answer("knee-detail")]},
            ],
        }]
        self.assertEqual(self.pair_issues(items, response), set())

    def test_enable_when_ignores_the_answers_of_a_disabled_question(self) -> None:
        items = [
            {"linkId": "gate", "text": "Gate?", "type": "boolean"},
            {
                "linkId": "detail",
                "text": "Detail?",
                "type": "boolean",
                "enableWhen": self.condition("gate"),
            },
            {
                "linkId": "follow-up",
                "text": "Follow-up",
                "type": "string",
                "enableWhen": self.condition("detail"),
            },
        ]
        response = [
            self.boolean_answer("gate", False),
            self.boolean_answer("detail", True),
            self.string_answer("follow-up"),
        ]
        self.assertEqual(
            self.pair_issues(items, response),
            {
                ("pair-item-disabled", "QuestionnaireResponse.item[1]"),
                ("pair-item-disabled", "QuestionnaireResponse.item[2]"),
            },
        )

    def test_enable_when_on_a_dependency_cycle_cannot_be_evaluated(self) -> None:
        items = [
            {
                "linkId": "first",
                "text": "First?",
                "type": "boolean",
                "enableWhen": [{"question": "second", "operator": "exists", "answerBoolean": True}],
            },
            {
                "linkId": "second",
                "text": "Second?",
                "type": "boolean",
                "enableWhen": [{"question": "first", "operator": "exists", "answerBoolean": True}],
            },
        ]
        self.assertEqual(
            self.pair_issues(items, []),
            {
                ("pair-enable-evaluation", "QuestionnaireResponse.item"),
            },
        )

    def test_a_condition_without_an_outcome_closes_no_cycle(self) -> None:
        def items(answer: dict) -> list[dict]:
            return [
                {
                    "linkId": "first",
                    "text": "First?",
                    "type": "boolean",
                    "enableWhen": [{"question": "second", "operator": "=", **answer}],
                },
                {
                    "linkId": "second",
                    "text": "Second?",
                    "type": "boolean",
                    "enableWhen": [{"question": "first", "operator": "exists", "answerBoolean": False}],
                },
            ]

        def cyclic(answer: dict) -> set[str]:
            return validator.cyclic_link_ids(items(answer))

        self.assertEqual(cyclic({"answerBoolean": True}), {"first", "second"})
        # A boolean question never has a code as its answer.
        code = {"answerCoding": {"system": "https://example.org/codes", "code": "a"}}
        self.assertEqual(cyclic(code), set())
        self.assertEqual(cyclic({"answerBoolean": True, **code}), set())
        # The second question is decided: the first has no answer, whether or not it is enabled.
        response = [self.boolean_answer("second", True)]
        self.assertEqual(
            self.pair_issues(items(code), response),
            {
                ("qg-enable-condition-1", "Questionnaire.item[0].enableWhen[0]"),
                ("pair-enable-evaluation", "QuestionnaireResponse.item"),
            },
        )
        questionnaire = {"item": items(code)}
        occurrences = validator.ResponseOccurrences(questionnaire, {"item": response})
        self.assertIsNone(occurrences.condition_state('QuestionnaireResponse.item."first"'))
        self.assertIs(occurrences.condition_state("QuestionnaireResponse.item[0]"), True)

    def test_a_condition_of_a_type_the_question_never_takes_has_no_outcome(self) -> None:
        code = {"answerCoding": {"system": "https://example.org/codes", "code": "a"}}
        cases = [
            ("=", code, "date", None),
            ("!=", code, "date", None),
            (">", {"answerString": "a"}, "string", None),
            ("=", {"answerCoding": {"display": "No code"}}, "choice", None),
            ("=", {"answerDate": "2026-02-29"}, "date", None),
            ("=", code, "choice", False),
            ("!=", {"answerString": "Other"}, "open-choice", True),
            (">", {"answerDecimal": 1.5}, "integer", False),
            ("exists", {"answerBoolean": False}, "date", True),
        ]
        for operator, answer, item_type, expected in cases:
            with self.subTest(operator=operator, answer=answer, type=item_type):
                item = {"linkId": "note", "enableWhen": [{"question": "source", "operator": operator, **answer}]}
                self.assertIs(validator.evaluate_enable_when(item, enabled_answers({}, item_type)), expected)

    def test_omitted_items_are_told_apart_when_a_link_id_looks_like_a_path(self) -> None:
        def items(nested_first: bool) -> list[dict]:
            never = [{"question": "gate", "operator": "=", "answerBoolean": True}]
            group = {
                "linkId": "a",
                "text": "Group",
                "type": "group",
                "item": [{"linkId": "b", "text": "Nested", "type": "string", "required": True}],
            }
            lookalike = {"linkId": "a.item.b", "text": "Lookalike", "type": "string", "required": True, "enableWhen": never}
            gate = {"linkId": "gate", "text": "Gate?", "type": "boolean"}
            return [gate, group, lookalike] if nested_first else [gate, lookalike, group]

        for nested_first in (True, False):
            with self.subTest(nested_first=nested_first):
                self.assertEqual(
                    self.pair_issues(items(nested_first), [self.boolean_answer("gate", False)]),
                    {("pair-required-item", "QuestionnaireResponse.item.a.item")},
                )

    def test_occurrence_minima_apply_only_to_enabled_completed_items(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        completed = load_json(PAIR_FIXTURES / "valid/response.json")
        value_sets = [load_json(PAIR_FIXTURES / "valid/value-set.json")]
        questionnaire["item"] = [
            {
                "linkId": "gate",
                "text": "Include episodes?",
                "type": "boolean",
                "required": True,
            },
            {
                "extension": [
                    {"url": validator.MIN_OCCURS, "valueInteger": 2},
                    {"url": validator.MAX_OCCURS, "valueInteger": 2},
                ],
                "linkId": "episode",
                "text": "Episode",
                "type": "group",
                "required": True,
                "repeats": True,
                "enableWhen": [
                    {
                        "question": "gate",
                        "operator": "=",
                        "answerBoolean": True,
                    }
                ],
                "item": [
                    {
                        "extension": [
                            {"url": validator.MIN_OCCURS, "valueInteger": 2},
                            {"url": validator.MAX_OCCURS, "valueInteger": 2},
                        ],
                        "linkId": "tag",
                        "text": "Tags",
                        "type": "string",
                        "required": True,
                        "repeats": True,
                    }
                ],
            },
        ]

        disabled = copy.deepcopy(completed)
        disabled["item"] = [
            {"linkId": "gate", "answer": [{"valueBoolean": False}]}
        ]
        self.assertEqual(
            validator.validate_pair(questionnaire, disabled, value_sets), []
        )

        in_progress = copy.deepcopy(completed)
        in_progress["status"] = "in-progress"
        in_progress["item"] = [
            {"linkId": "gate", "answer": [{"valueBoolean": True}]},
            {
                "linkId": "episode",
                "item": [
                    {"linkId": "tag", "answer": [{"valueString": "first"}]}
                ],
            },
        ]
        self.assertNotIn(
            "pair-answer-occurrence",
            {
                issue.rule
                for issue in validator.validate_pair(
                    questionnaire, in_progress, value_sets
                )
            },
        )

        completed_with_minima_unmet = copy.deepcopy(in_progress)
        completed_with_minima_unmet["status"] = "completed"
        occurrence_issues = [
            issue
            for issue in validator.validate_pair(
                questionnaire, completed_with_minima_unmet, value_sets
            )
            if issue.rule == "pair-answer-occurrence"
        ]
        self.assertEqual(len(occurrence_issues), 2)

    def test_absent_repeating_question_minimum_is_deferred_until_completion(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        response = load_json(PAIR_FIXTURES / "valid/response.json")
        value_sets = [load_json(PAIR_FIXTURES / "valid/value-set.json")]
        questionnaire["item"] = [{
            "extension": [{"url": validator.MIN_OCCURS, "valueInteger": 2}],
            "linkId": "tags",
            "text": "Tags",
            "type": "string",
            "required": True,
            "repeats": True,
        }]
        response["item"] = []
        response["status"] = "in-progress"

        self.assertNotIn(
            "pair-answer-occurrence",
            {
                issue.rule
                for issue in validator.validate_pair(
                    questionnaire, response, value_sets
                )
            },
        )

        for status in ("completed", "amended"):
            completed = copy.deepcopy(response)
            completed["status"] = status
            self.assertIn(
                "pair-answer-occurrence",
                {
                    issue.rule
                    for issue in validator.validate_pair(
                        questionnaire, completed, value_sets
                    )
                },
            )

    def test_min_occurs_requires_required_item(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        questionnaire["item"] = [
            {
                "extension": [
                    {"url": validator.MIN_OCCURS, "valueInteger": 0}
                ],
                "linkId": "optional-repetition",
                "text": "Optional repetition",
                "type": "string",
                "repeats": True,
            }
        ]
        self.assertEqual(
            {issue.rule for issue in validator.validate_questionnaire(questionnaire)},
            {"qg-occurrence-1"},
        )

    def test_quantity_bounds_require_exact_ucum_identity(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        questionnaire["item"] = [
            {
                "extension": [
                    {
                        "url": validator.MIN_QUANTITY,
                        "valueQuantity": {
                            "value": 1,
                            "system": "https://example.org/units",
                            "code": "kg",
                        },
                    }
                ],
                "linkId": "mass",
                "text": "Mass",
                "type": "quantity",
            }
        ]
        self.assertEqual(
            {issue.rule for issue in validator.validate_questionnaire(questionnaire)},
            {"qg-quantity-bound-unit"},
        )

        questionnaire["item"][0]["extension"][0]["valueQuantity"]["system"] = (
            validator.UCUM_SYSTEM
        )
        self.assertEqual(validator.validate_questionnaire(questionnaire), [])

    def test_fractional_leap_seconds_are_rejected_without_a_comparison(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        response = load_json(PAIR_FIXTURES / "valid/response.json")
        questionnaire["item"] = [
            {
                "linkId": "captured-at",
                "text": "Captured at",
                "type": "dateTime",
            }
        ]
        response["item"] = [
            {
                "linkId": "captured-at",
                "answer": [{"valueDateTime": "2016-12-31T23:59:60.1Z"}],
            }
        ]
        self.assertEqual(
            {issue.rule for issue in validator.validate_pair(questionnaire, response)},
            {"pair-answer-temporal"},
        )

    def test_complete_valueset_expansion_is_definitive(self) -> None:
        value_set = {
            "resourceType": "ValueSet",
            "url": "https://example.org/ValueSet/filtered",
            "version": "1.0.0",
            "compose": {
                "include": [
                    {
                        "system": "https://example.org/CodeSystem/source",
                        "filter": [
                            {"property": "status", "op": "=", "value": "active"}
                        ],
                    }
                ]
            },
            "expansion": {
                "total": 1,
                "contains": [
                    {
                        "system": "https://example.org/CodeSystem/source",
                        "code": "included",
                    }
                ],
            },
        }
        resolver = validator.ValueSetResolver([value_set])
        self.assertTrue(
            resolver.contains(
                f"{value_set['url']}|{value_set['version']}",
                {
                    "system": "https://example.org/CodeSystem/source",
                    "code": "included",
                },
            )
        )
        self.assertFalse(
            resolver.contains(
                f"{value_set['url']}|{value_set['version']}",
                {
                    "system": "https://example.org/CodeSystem/source",
                    "code": "absent",
                },
            )
        )

        value_set["expansion"]["total"] = 2
        partial_resolver = validator.ValueSetResolver([value_set])
        self.assertIsNone(
            partial_resolver.contains(
                f"{value_set['url']}|{value_set['version']}",
                {
                    "system": "https://example.org/CodeSystem/source",
                    "code": "absent",
                },
            )
        )

        value_set["expansion"]["total"] = 1
        value_set["expansion"]["offset"] = False
        malformed_offset_resolver = validator.ValueSetResolver([value_set])
        self.assertIsNone(
            malformed_offset_resolver.contains(
                f"{value_set['url']}|{value_set['version']}",
                {
                    "system": "https://example.org/CodeSystem/source",
                    "code": "absent",
                },
            )
        )

    def test_json_and_numeric_validation_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            duplicate = Path(directory) / "duplicate.json"
            duplicate.write_text('{"resourceType":"Questionnaire","resourceType":"Patient"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON object key"):
                validator.load_json(duplicate)

            nonfinite = Path(directory) / "nonfinite.json"
            nonfinite.write_text('{"resourceType":"Questionnaire","value":NaN}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "non-finite JSON number"):
                validator.load_json(nonfinite)

        self.assertIsNone(validator.decimal_value(float("nan")))
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        response = load_json(PAIR_FIXTURES / "valid/response.json")
        questionnaire["item"] = [{
            "linkId": "decimal",
            "text": "Decimal",
            "type": "decimal",
        }]
        response["item"] = [{
            "linkId": "decimal",
            "answer": [{"valueDecimal": float("nan")}],
        }]
        self.assertEqual(
            {issue.rule for issue in validator.validate_pair(questionnaire, response)},
            {"pair-answer-number"},
        )

    def test_target_constraint_evaluation_is_status_and_severity_aware(self) -> None:
        questionnaire = load_json(PAIR_FIXTURES / "valid/questionnaire.json")
        completed = load_json(PAIR_FIXTURES / "valid/response.json")
        in_progress = load_json(PAIR_FIXTURES / "valid/response-in-progress.json")
        value_sets = [load_json(PAIR_FIXTURES / "valid/value-set.json")]

        def with_constraint(severity: str) -> dict:
            constrained = copy.deepcopy(questionnaire)
            constrained.setdefault("extension", []).append(
                {
                    "url": "http://hl7.org/fhir/StructureDefinition/targetConstraint",
                    "extension": [
                        {"url": "key", "valueId": f"review-{severity}"},
                        {"url": "severity", "valueCode": severity},
                        {
                            "url": "expression",
                            "valueExpression": {
                                "language": "text/fhirpath",
                                "expression": "%resource.item.exists()",
                            },
                        },
                        {"url": "human", "valueString": "Review the response."},
                    ],
                }
            )
            return constrained

        error_issues = validator.validate_pair(
            with_constraint("error"), completed, value_sets
        )
        warning_issues = validator.validate_pair(
            with_constraint("warning"), completed, value_sets
        )
        in_progress_issues = validator.validate_pair(
            with_constraint("error"), in_progress, value_sets
        )

        self.assertIn(
            ("pair-expression-engine-required", "error"),
            {(issue.rule, issue.severity) for issue in error_issues},
        )
        self.assertIn(
            ("pair-expression-engine-required", "warning"),
            {(issue.rule, issue.severity) for issue in warning_issues},
        )
        self.assertNotIn(
            "pair-expression-engine-required",
            {issue.rule for issue in in_progress_issues},
        )

    def test_built_package_pins_sdc_and_the_matching_extension_package(self) -> None:
        archive_path = OUTPUT / "package.tgz"
        if not archive_path.is_file():
            self.skipTest("Questionnaire Publisher package is not present")
        with tarfile.open(archive_path, "r:gz") as archive:
            package_file = archive.extractfile("package/package.json")
            self.assertIsNotNone(package_file)
            package = json.load(package_file)
        self.assertEqual(package["name"], "org.grovealliance.fhir.questionnaire")
        self.assertEqual(package["version"], RELEASE_VERSION)
        configuration = (ROOT / "questionnaire/sushi-config.yaml").read_text()
        for package_id in ("hl7.fhir.uv.sdc", "hl7.fhir.uv.extensions.r4", "hl7.terminology.r4"):
            declared = re.search(r"(?m)^  " + re.escape(package_id) + r": ([^\s]+)$", configuration)
            self.assertIsNotNone(declared)
            self.assertEqual(package["dependencies"].get(package_id), declared[1])


if __name__ == "__main__":
    unittest.main()
