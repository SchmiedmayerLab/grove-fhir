"""Keep every committed fixture inside the official-Validator lane."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "Conformance/fixture-validator-manifest.json"

sys.path.insert(0, str(ROOT / "Scripts"))
_spec = importlib.util.spec_from_file_location(
    "validate_fixtures", ROOT / "Scripts/validate-fixtures.py"
)
if _spec is None or _spec.loader is None:
    raise RuntimeError("Cannot load the fixture validator lane")
lane = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = lane
_spec.loader.exec_module(lane)


class FixtureValidatorLaneTests(unittest.TestCase):
    def test_every_committed_fixture_is_validated_or_excluded_with_a_reason(self) -> None:
        """A worked example nothing validates is how the step-count defect shipped.

        The lane only closes that hole while it covers everything: each JSON file beneath the
        declared roots is either sent to the official Validator or excluded on the record.
        """
        self.assertEqual(lane.main(["--coverage-only"]), 0)

    def test_the_lane_refuses_a_fixture_nobody_classified(self) -> None:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(
            dir=ROOT / "questionnaire/fixtures", prefix="unclassified-"
        ) as directory:
            stray = Path(directory) / "stray.json"
            stray.write_text('{"resourceType":"Basic"}\n', encoding="utf-8")
            with self.assertRaisesRegex(
                lane.ProducerValidationError, "or excluded with a reason"
            ):
                lane.validate_coverage(manifest)

    def test_the_lane_refuses_a_manifest_that_misstates_a_claimed_profile(self) -> None:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        manifest["resources"][0]["profiles"] = [
            "https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-heart-rate"
        ]
        with self.assertRaisesRegex(lane.ProducerValidationError, "but the fixture claims"):
            lane.validate_coverage(manifest)

    def test_every_declared_package_is_a_published_grove_release_package(self) -> None:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        graph = json.loads(
            (ROOT / "catalog/package-graph.json").read_text(encoding="utf-8")
        )
        published = {package["packageId"] for package in graph["packages"]}
        release = json.loads(
            (ROOT / "catalog/release-manifest.json").read_text(encoding="utf-8")
        )["releaseVersion"]
        for package in manifest["packages"]:
            with self.subTest(package=package["packageId"]):
                self.assertIn(package["packageId"], published)
                self.assertEqual(package["version"], release)

    def test_every_grove_profile_a_fixture_claims_is_covered_by_a_declared_package(
        self,
    ) -> None:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        graph = json.loads(
            (ROOT / "catalog/package-graph.json").read_text(encoding="utf-8")
        )
        declared = {package["alias"] for package in manifest["packages"]}
        available = {
            f"https://grovealliance.org/fhir/{package['source']}/StructureDefinition/{profile}"
            for package in graph["packages"]
            if package["source"] in declared
            for profile in package["profiles"]
        }
        for entry in manifest["resources"]:
            for profile in entry["profiles"]:
                with self.subTest(path=entry["path"], profile=profile):
                    self.assertIn(profile, available)
        for corpus in manifest["negativeCorpora"]:
            with self.subTest(corpus=corpus):
                profile = json.loads((ROOT / corpus).read_text(encoding="utf-8"))["profile"]
                self.assertLessEqual(set(profile if isinstance(profile, list) else [profile]), available)

    def test_a_negative_case_must_fail_for_exactly_its_declared_reason(self) -> None:
        case = {
            "path": Path("date-only-effective.json"),
            "expectedInvariant": "grove-mobile-effective-1",
        }
        invariant = {
            "severity": "error",
            "code": "invariant",
            "details": {"text": "Constraint failed: grove-mobile-effective-1: 'A time of day.'"},
        }
        stray = {"severity": "error", "code": "value", "details": {"text": "Expected 1 coding"}}
        clean = {"severity": "information", "code": "informational", "details": {"text": "All OK"}}
        lane.reject_negative_case(case, {"issue": [invariant]})
        with self.assertRaisesRegex(lane.ProducerValidationError, "did not reject"):
            lane.reject_negative_case(case, {"issue": [clean]})
        with self.assertRaisesRegex(lane.ProducerValidationError, "undeclared reason"):
            lane.reject_negative_case(case, {"issue": [invariant, stray]})
        lane.reject_negative_case(
            {**case, "alsoRejected": ["Expected 1 coding"]}, {"issue": [invariant, stray]}
        )
        binding = {
            "path": Path("foreign-data-absent-reason.json"),
            "expectedBinding": "http://hl7.org/fhir/ValueSet/data-absent-reason",
        }
        with self.assertRaisesRegex(lane.ProducerValidationError, "did not reject"):
            lane.reject_negative_case(binding, {"issue": [invariant]})
        required = {
            "path": Path("reason-without-dose.json"),
            "expectedRequired": "Observation.value[x]",
        }
        missing = {
            "severity": "error",
            "code": "structure",
            "details": {"text": "Observation.value[x]: minimum required = 1, but only found 0 "
                        "(from https://grovealliance.org/fhir/healthkit/StructureDefinition/"
                        "healthkit-insulin-delivery|0.6.0)"},
        }
        lane.reject_negative_case(required, {"issue": [missing]})
        with self.assertRaisesRegex(lane.ProducerValidationError, "did not reject"):
            lane.reject_negative_case(required, {"issue": [invariant]})
        with self.assertRaisesRegex(lane.ProducerValidationError, "did not reject"):
            lane.reject_negative_case(
                {**required, "expectedRequired": "Observation.component"}, {"issue": [missing]}
            )
        fixed = {"path": Path("other-source-type.json"), "expectedFixed": "HKDataTypeStateOfMind"}
        other = {
            "severity": "error",
            "code": "value",
            "details": {"text": "Value is 'HKQuantityTypeIdentifierHeartRate' but is fixed to "
                        "'HKDataTypeStateOfMind' in the profile https://grovealliance.org/fhir"},
        }
        lane.reject_negative_case(fixed, {"issue": [other]})
        with self.assertRaisesRegex(lane.ProducerValidationError, "did not reject"):
            lane.reject_negative_case({**fixed, "expectedFixed": "HKWorkoutTypeIdentifier"}, {"issue": [other]})
        minimum = {"path": Path("negative-pressure.json"), "expectedMinimum": "0"}
        below = {
            "severity": "error",
            "code": "invalid",
            "details": {"text": "decimal value is less than permitted minimum value of DecimalType[0]"},
        }
        lane.reject_negative_case(minimum, {"issue": [below]})
        with self.assertRaisesRegex(lane.ProducerValidationError, "did not reject"):
            lane.reject_negative_case({**minimum, "expectedMinimum": "1"}, {"issue": [below]})


class FixtureValidatorLaneToolingTests(unittest.TestCase):
    def test_a_symlinked_fixture_root_member_is_refused(self) -> None:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(
            dir=ROOT / "questionnaire/fixtures", prefix="linked-"
        ) as directory:
            target = Path(directory) / "target.json"
            target.write_text("{}\n", encoding="utf-8")
            link = Path(directory) / "linked.json"
            link.symlink_to(target)
            with self.assertRaisesRegex(
                lane.ProducerValidationError, "is not a regular file"
            ):
                lane.committed_json_files(manifest)
            shutil.rmtree(directory, ignore_errors=True)


    def test_groups_interact_only_across_groups(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def resource(name: str, value: dict) -> Path:
                path = root / f"{name}.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                return path

            definition = resource(
                "definition", {"resourceType": "Questionnaire", "url": "https://example.org/Q"}
            )
            reference = resource(
                "reference",
                {"resourceType": "QuestionnaireResponse", "questionnaire": "https://example.org/Q|1"},
            )
            redefinition = resource(
                "redefinition", {"resourceType": "Questionnaire", "url": "https://example.org/Q"}
            )
            unrelated = resource("unrelated", {"resourceType": "Observation", "status": "final"})

            # Within one group the inputs always shared a run, so that is nothing new.
            self.assertFalse(lane.groups_interact([[definition, reference], [unrelated]]))
            self.assertTrue(lane.groups_interact([[definition], [reference]]))
            self.assertTrue(lane.groups_interact([[definition], [redefinition]]))
            self.assertFalse(lane.groups_interact([[definition], [unrelated]]))

    def test_validate_all_merges_runs_only_when_the_groups_cannot_interact(self) -> None:
        resources = [Path("/fixtures/a.json"), Path("/fixtures/b.json")]
        corpora = [
            {
                "manifest": Path(f"/negative/{name}/corpus.json"),
                "control": Path(f"/negative/{name}/control.json"),
                "cases": [{"path": Path(f"/negative/{name}/case.json")}],
            }
            for name in ("one", "two")
        ]
        members = [
            path
            for corpus in corpora
            for path in (corpus["control"], *(case["path"] for case in corpus["cases"]))
        ]

        def outcomes(validator, packages, paths, **_: object) -> list:
            return [(path, {"resourceType": "OperationOutcome"}) for path in paths]

        for interact in (False, True):
            with self.subTest(interact=interact), \
                    mock.patch.object(lane, "groups_interact", return_value=interact), \
                    mock.patch.object(lane, "collect_validator_outcomes", side_effect=outcomes) as collect, \
                    mock.patch.object(lane, "run_validator") as run, \
                    mock.patch.object(lane, "reject_validator_errors") as reject, \
                    mock.patch.object(lane, "check_negative_corpus") as check:
                lane.validate_all(Path("validator.jar"), [Path("package.tgz")], resources, corpora)
                if interact:
                    run.assert_called_once_with(
                        Path("validator.jar"), [Path("package.tgz")], resources,
                        allow_example_urls=True,
                    )
                    self.assertEqual(
                        [call.args[2] for call in collect.call_args_list],
                        [members[:2], members[2:]],
                    )
                else:
                    run.assert_not_called()
                    collect.assert_called_once()
                    self.assertEqual(collect.call_args.args[2], [*resources, *members])
                    self.assertEqual(
                        [call.args[1] for call in reject.call_args_list],
                        ["a.json", "b.json"],
                    )
                self.assertEqual(check.call_count, 2)


if __name__ == "__main__":
    unittest.main()
