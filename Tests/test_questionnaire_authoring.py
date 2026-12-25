"""Verify the Questionnaire authoring catalog against the guide's FSH, packages, prose and validator."""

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
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog/questionnaire-authoring.json"
TEXTS = ROOT / "catalog/questionnaire-translatable-texts.json"
VALIDATOR_FIXTURES = ROOT / "questionnaire/fixtures/validator"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


renderer = load_module("render_questionnaire_authoring", ROOT / "Scripts/render-questionnaire-authoring.py")
validator = load_module("validate_questionnaire_authoring", ROOT / "Scripts/validate-questionnaire.py")

R4_CONDITION_TYPES = (
    "answerBoolean",
    "answerDecimal",
    "answerInteger",
    "answerDate",
    "answerDateTime",
    "answerTime",
    "answerString",
    "answerCoding",
    "answerQuantity",
    "answerReference",
)
SAMPLES = {
    "Boolean": True,
    "Decimal": 1.5,
    "Integer": 1,
    "Date": "2026-01-01",
    "DateTime": "2026-01-01T00:00:00Z",
    "Time": "12:00:00",
    "String": "text",
    "Code": "image/png",
    "Canonical": "https://example.org/fhir/ValueSet/units|1.0.0",
    "Uri": "https://example.org/help",
    "Coding": {"system": "http://unitsofmeasure.org", "code": "kg"},
    "Quantity": {"value": 1, "system": "http://unitsofmeasure.org", "code": "kg"},
    "Reference": {"reference": "Patient/example"},
    "CodeableConcept": {"coding": [{"system": "https://example.org/codes", "code": "a"}]},
    "Attachment": {"url": "https://example.org/media", "title": "Media"},
    "Expression": {"language": "text/fhirpath", "expression": "true", "name": "x"},
}


def catalog() -> dict:
    return json.loads(CATALOG.read_text(encoding="utf-8"))


class QuestionnaireAuthoringCatalogTests(unittest.TestCase):
    def test_catalog_is_current_with_the_fsh(self) -> None:
        committed = catalog()
        self.assertEqual(renderer.serialize(renderer.render(committed, None)), CATALOG.read_text(encoding="utf-8"))

    def test_catalog_is_current_with_the_pinned_packages(self) -> None:
        packages = renderer.DEFAULT_PACKAGES
        if not (packages / "hl7.fhir.uv.sdc#4.0.0/package").is_dir():
            raise unittest.SkipTest("the pinned FHIR packages are not installed")
        rendered = renderer.render(catalog(), renderer.Packages(packages, renderer.sushi_dependencies()))
        self.assertEqual(renderer.serialize(rendered), CATALOG.read_text(encoding="utf-8"))

    def test_a_changed_profile_makes_the_catalog_stale(self) -> None:
        edits = {
            "cardinality": ("$sliderStepValue named sliderStepValue 0..1", "$sliderStepValue named sliderStepValue 0..2"),
            "must support": ("$maxSize named maxSize 0..1 MS", "$maxSize named maxSize 0..1"),
            "item types": ("regex').exists()).all(type = 'string' or type = 'text' or type = 'url' or type = 'open-choice')", "regex').exists()).all(type = 'string' or type = 'text')"),
            "fixed value": ("= #semver (exactly)", "= #date (exactly)"),
            "pattern instead of fixed value": ("= #semver (exactly)", "= #semver"),
            "type narrowing": ("* subject only Reference(Patient)", "* subject only Reference(Patient or Group)"),
            "invariant text": ("A regex pattern is used only", "A regex is used only"),
            "inherited cardinality": ("* extension[versionAlgorithm] 1..1 MS\n", ""),
            "inherited value type": ("* extension[versionAlgorithm].value[x] only Coding\n", ""),
            "response slice": ("* extension[completionMode] 1..1 MS\n", ""),
        }
        committed = catalog()
        for name, (old, new) in edits.items():
            with self.subTest(edit=name), tempfile.TemporaryDirectory() as temporary:
                guide = Path(temporary) / "questionnaire"
                shutil.copytree(ROOT / "questionnaire/input/fsh", guide / "input/fsh")
                shutil.copy(ROOT / "questionnaire/sushi-config.yaml", guide / "sushi-config.yaml")
                profiles = guide / "input/fsh/profiles.fsh"
                text = profiles.read_text(encoding="utf-8")
                self.assertEqual(text.count(old), 1)
                profiles.write_text(text.replace(old, new), encoding="utf-8")
                self.assertNotEqual(renderer.render(committed, None, guide), committed)

    def test_an_unread_rule_fails_instead_of_dropping_it(self) -> None:
        edits = {
            "unreadable slice": ("$regex named regex 0..1", "$regex named regex 0..1 ?!"),
            "slice below an element": ("* item.maxLength MS\n", "* item.maxLength MS\n* item.initial.value[x].extension contains $regex named initialRegex 0..1\n"),
            "slice inside a slice": ("* item.maxLength MS\n", "* item.maxLength MS\n* item.extension[itemMedia].valueAttachment.extension contains $regex named mediaRegex 0..1\n"),
            "unread flag": ("* item.extension[hidden] MS", "* item.extension[hidden] MS SU"),
            "unread caret rule": ("* item.maxLength MS\n", "* item.maxLength MS\n* item.text ^definition = \"Prompt\"\n"),
            "unread item-type limit": ("regex').exists()).all(type = 'string' or type = 'text' or type = 'url' or type = 'open-choice')", "regex').exists()).all(type = 'string' or type != 'integer')"),
            "unknown alias": ("$regex named regex 0..1", "$unknownAlias named regex 0..1"),
            "undefined invariant": ("and qg-regex-1 and", "and qg-undefined-1 and qg-regex-1 and"),
            "rule set": ("* item.maxLength MS\n", "* item.maxLength MS\n* insert Presentation\n"),
            "unread limit in parentheses": ("(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').empty() or type = 'quantity')", "(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').empty() or type != 'group')"),
            "unread limit in a filter": ("repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-sliderStepValue').exists()).all(type = 'integer')", "repeat(item).where(type != 'integer').extension('http://hl7.org/fhir/StructureDefinition/questionnaire-sliderStepValue').empty()"),
            "unread negated limit": ("sliderStepValue').exists()).all(type = 'integer')", "sliderStepValue').exists()).all(type != 'string')"),
        }
        for name, (old, new) in edits.items():
            with self.subTest(edit=name), tempfile.TemporaryDirectory() as temporary:
                guide = Path(temporary) / "questionnaire"
                shutil.copytree(ROOT / "questionnaire/input/fsh", guide / "input/fsh")
                shutil.copy(ROOT / "questionnaire/sushi-config.yaml", guide / "sushi-config.yaml")
                profiles = guide / "input/fsh/profiles.fsh"
                text = profiles.read_text(encoding="utf-8")
                self.assertEqual(text.count(old), 1)
                profiles.write_text(text.replace(old, new), encoding="utf-8")
                with self.assertRaises(renderer.RenderError):
                    renderer.render(catalog(), None, guide)

    def test_every_presentation_extension_grove_reads_is_a_named_slice(self) -> None:
        slices = {(entry["r4Location"], entry["id"]): entry for entry in catalog()["extensions"]}
        for location, name in (
            ("Questionnaire", "entryMode"),
            ("Questionnaire.item", "itemControl"),
            ("Questionnaire.item", "sliderStepValue"),
            ("Questionnaire.item", "choiceOrientation"),
            ("Questionnaire.item", "keyboard"),
            ("Questionnaire.item", "itemMedia"),
            ("Questionnaire.item", "openLabel"),
            ("Questionnaire.item", "shortText"),
            ("Questionnaire.item", "supportHyperlink"),
            ("Questionnaire.item", "usageMode"),
            ("Questionnaire.item", "regex"),
            ("Questionnaire.item", "entryFormat"),
            ("Questionnaire.item.text", "markdown"),
            ("Questionnaire.item.answerOption", "optionPrefix"),
        ):
            with self.subTest(slice=name):
                self.assertIn((location, name), slices)
                self.assertFalse(slices[(location, name)]["mustSupport"])
        self.assertEqual(slices[("Questionnaire.item", "regex")]["itemTypes"], ["string", "text", "url", "open-choice"])
        self.assertEqual(slices[("Questionnaire.item", "choiceOrientation")]["itemTypes"], ["boolean", "choice", "open-choice"])

    def test_every_translatable_extension_is_a_named_slice(self) -> None:
        urls = {entry["url"] for entry in catalog()["extensions"]}
        for text in json.loads(TEXTS.read_text(encoding="utf-8"))["texts"]:
            for step in text["path"]:
                if isinstance(step, dict) and "extension" in step and step["extension"].startswith("http"):
                    with self.subTest(text=text["id"]):
                        self.assertIn(step["extension"], urls)

    def test_item_type_limits_match_the_reference_validator(self) -> None:
        base = json.loads((VALIDATOR_FIXTURES / "valid/questionnaire.json").read_text(encoding="utf-8"))
        data = catalog()
        codes = [item_type["code"] for item_type in data["itemTypes"]]
        limited = [entry for entry in data["extensions"] if "itemTypes" in entry]
        self.assertTrue(limited)
        for entry in limited:
            value_type = (entry.get("valueTypes") or ["String"])[0]
            sample = SAMPLES[value_type[0].upper() + value_type[1:]]
            keys = set(entry["invariants"])
            for code in codes:
                with self.subTest(extension=entry["id"], itemType=code):
                    questionnaire = copy.deepcopy(base)
                    questionnaire["item"][0]["type"] = code
                    questionnaire["item"][0]["extension"] = [
                        {"url": entry["url"], f"value{value_type[0].upper()}{value_type[1:]}": sample}
                    ]
                    rules = {issue.rule for issue in validator.validate_questionnaire(questionnaire)} & keys
                    self.assertEqual(bool(rules), code not in entry["itemTypes"])
        for element in data["itemElements"]:
            for code in codes:
                with self.subTest(element=element["r4Element"], itemType=code):
                    questionnaire = copy.deepcopy(base)
                    questionnaire["item"][0]["type"] = code
                    questionnaire["item"][0][element["r4Element"]] = 5
                    rules = {issue.rule for issue in validator.validate_questionnaire(questionnaire)}
                    self.assertEqual(bool(rules & set(element["invariants"])), code not in element["itemTypes"])

    def test_shared_translation_cases_keep_the_item_type_limits(self) -> None:
        data = catalog()
        keys = {key for entry in data["extensions"] if "itemTypes" in entry for key in entry["invariants"]}
        keys |= {key for element in data["itemElements"] for key in element["invariants"]}
        cases = json.loads((ROOT / "questionnaire/fixtures/translation/cases.json").read_text(encoding="utf-8"))["cases"]
        for case in cases:
            with self.subTest(case=case["name"]):
                rules = {issue.rule for issue in validator.validate_questionnaire(case["questionnaire"])}
                self.assertEqual(rules & keys, set())

    def test_a_hidden_required_group_needs_values_only_on_its_questions(self) -> None:
        questionnaire = json.loads((VALIDATOR_FIXTURES / "valid/questionnaire.json").read_text(encoding="utf-8"))
        hidden = {"url": "http://hl7.org/fhir/StructureDefinition/questionnaire-hidden", "valueBoolean": True}
        child = {"linkId": "score", "text": "Score", "type": "integer", "required": True}
        questionnaire["item"].append({"linkId": "scoring", "type": "group", "required": True, "extension": [hidden], "item": [child]})
        rules = [issue.rule for issue in validator.validate_questionnaire(questionnaire)]
        self.assertEqual(rules.count("qg-hidden-required-1"), 1)
        child["initial"] = [{"valueInteger": 0}]
        self.assertNotIn("qg-hidden-required-1", {issue.rule for issue in validator.validate_questionnaire(questionnaire)})

    def test_answer_types_match_the_response_page(self) -> None:
        page = (ROOT / "questionnaire/input/pagecontent/responses.md").read_text(encoding="utf-8")
        table = page.split("| Questionnaire `item.type` | QuestionnaireResponse answer |", 1)[1].split("\n\n", 1)[0]
        stated = {}
        for row in re.findall(r"^\| ([a-zA-Z, -]+) \| (.+) \|$", table, re.MULTILINE):
            for code in row[0].split(", "):
                stated[code] = re.findall(r"`(value[A-Za-z]+)`", row[1])
        data = catalog()
        self.assertEqual(
            {item["code"]: item["answerTypes"] for item in data["itemTypes"] if "refusedBy" not in item},
            stated,
        )
        refused = [item for item in data["itemTypes"] if "refusedBy" in item]
        self.assertEqual([item["code"] for item in refused], ["reference"])
        invariants = {invariant["key"]: invariant for invariant in data["invariants"]}
        self.assertIn("type = 'reference'", invariants[refused[0]["refusedBy"]]["expression"])

    def test_condition_invariant_states_the_answer_types_of_the_catalog(self) -> None:
        data = json.loads(CATALOG.read_text(encoding="utf-8"))
        expression = next(rule["expression"] for rule in data["invariants"] if rule["key"] == "qg-enable-condition-1")
        stated = {}
        for answers, types in re.findall(
            r"where\(operator != 'exists'((?: and answer\.ofType\(\w+\)\.empty\(\))*)\)\.question"
            r"\.intersect\(repeat\(item\)\.where\(((?:type = '[\w-]+'(?: or )?)+)\)\.linkId\)",
            expression,
        ):
            for item_type in re.findall(r"type = '([^']+)'", types):
                self.assertNotIn(item_type, stated)
                stated[item_type] = {f"answer{name[0].upper()}{name[1:]}" for name in re.findall(r"ofType\((\w+)\)", answers)}
        # A choice item takes the types its options use, which the invariant checks option by option.
        options = {name.replace("value", "answer", 1) for name in data["answerOptionValueTypes"]}
        self.assertEqual(
            stated,
            {
                item["code"]: options if item.get("optionsReplaceCoding") else set(item["enableWhenAnswerTypes"])
                for item in data["itemTypes"]
                if item["answerTypes"]
            },
        )
        for name in data["answerOptionValueTypes"]:
            code = name.removeprefix("value")
            code = code if code == "Coding" else code[0].lower() + code[1:]
            self.assertIn(f"answerOption.value.ofType({code}).empty()", expression)

    def test_initial_and_option_invariants_state_the_types_of_the_catalog(self) -> None:
        data = json.loads(CATALOG.read_text(encoding="utf-8"))
        expressions = {rule["key"]: rule["expression"] for rule in data["invariants"]}

        def value_type(name: str) -> str:
            code = name.removeprefix("value")
            return code if code in {"Coding", "Attachment", "Quantity"} else code[0].lower() + code[1:]

        initial = {
            item_type: set(re.findall(r"ofType\((\w+)\)", types))
            for item_type, types in re.findall(
                r"where\(type = '([\w-]+)'\)\.initial\.all\(((?:value\.ofType\(\w+\)\.exists\(\)(?: or )?)+)\)",
                expressions["qg-initial-type-1"],
            )
        }
        self.assertEqual(
            initial,
            {item["code"]: set(map(value_type, item["answerTypes"])) for item in data["itemTypes"] if item["answerTypes"]},
        )
        options = {
            item_type: {name}
            for item_type, name in re.findall(
                r"type = '([\w-]+)' and answerOption\.all\(value\.ofType\((\w+)\)", expressions["qg-option-type-1"]
            )
        }
        every = {name for name in data["answerOptionValueTypes"]}
        for item in data["itemTypes"]:
            if item.get("optionsReplaceCoding"):
                self.assertEqual(set(item["answerOptionTypes"]), every)
            else:
                self.assertEqual(set(map(value_type, item["answerOptionTypes"])), options.get(item["code"], set()))

    def test_limits_beside_options_match_the_reference_validator(self) -> None:
        base = json.loads((VALIDATOR_FIXTURES / "valid/questionnaire.json").read_text(encoding="utf-8"))
        limited = [entry for entry in catalog()["extensions"] if "itemTypesWithAnswerOption" in entry]
        self.assertEqual({entry["id"] for entry in limited}, {"minValue", "maxValue", "minLength", "regex"})
        for entry in limited:
            name = entry["valueTypes"][0]
            name = name[0].upper() + name[1:]
            for code in ("integer", "date", "time", "string", "choice", "open-choice"):
                with self.subTest(extension=entry["id"], itemType=code):
                    limit = {"url": entry["url"], f"value{name}": SAMPLES[name]}
                    item = {"linkId": "q", "text": "Q", "type": code, "extension": [limit], "answerOption": [{"valueInteger": 1}]}
                    rules = {issue.rule for issue in validator.validate_questionnaire({**base, "item": [item]})}
                    self.assertEqual("qg-option-limits-1" in rules, code not in entry["itemTypesWithAnswerOption"])

    def test_enable_when_table_matches_the_reference_validator(self) -> None:
        data = catalog()
        for item_type in data["itemTypes"]:
            if not item_type["answerTypes"]:
                continue
            question = validator.question_types({"type": item_type["code"]})
            for operator in data["enableWhen"]["operators"]:
                for condition_type in R4_CONDITION_TYPES:
                    listed = operator["answerTypes"]
                    if listed == "item":
                        listed = item_type["enableWhenAnswerTypes"]
                    expected = condition_type in listed and (
                        operator["code"] == "exists" or condition_type in item_type["enableWhenAnswerTypes"]
                    )
                    sample = SAMPLES[condition_type.removeprefix("answer")]
                    value = validator.TypedAnswerValue(condition_type.replace("answer", "value", 1), sample)
                    with self.subTest(itemType=item_type["code"], operator=operator["code"], answer=condition_type):
                        self.assertEqual(validator.is_comparable(operator["code"], value, question), expected)

    def test_refused_extensions_name_their_invariant(self) -> None:
        data = catalog()
        invariants = {invariant["key"]: invariant["expression"] for invariant in data["invariants"]}
        for refused in data["refusedExtensions"]:
            with self.subTest(url=refused["url"]):
                self.assertIn(f"'{refused['url']}'", invariants[refused["invariant"]])
                questionnaire = json.loads((VALIDATOR_FIXTURES / "valid/questionnaire.json").read_text(encoding="utf-8"))
                questionnaire["item"][0]["extension"] = [{"url": refused["url"], "valueBoolean": True}]
                self.assertIn(refused["invariant"], {issue.rule for issue in validator.validate_questionnaire(questionnaire)})

    def test_observation_extract_values_match_the_measurement_page(self) -> None:
        page = (ROOT / "questionnaire/input/pagecontent/measurements.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| `([a-z]+)` \| (.+?) \|$", page, re.MULTILINE)
        values = [("true" if value["value"] is True else value["value"], value["result"]) for value in catalog()["observationExtract"]["values"]]
        self.assertEqual(
            [(value, result.replace("`", "")) for value, result in rows if value in {"true", "component", "member", "derived", "independent"}],
            values,
        )

    def test_answer_option_value_types_are_the_r4_types_without_reference(self) -> None:
        definition = renderer.DEFAULT_PACKAGES / "hl7.fhir.r4.core#4.0.1/package/StructureDefinition-Questionnaire.json"
        if not definition.is_file():
            raise unittest.SkipTest("the pinned FHIR packages are not installed")
        element = next(
            entry
            for entry in json.loads(definition.read_text(encoding="utf-8"))["snapshot"]["element"]
            if entry["path"] == "Questionnaire.item.answerOption.value[x]"
        )
        expected = {"value" + entry["code"][0].upper() + entry["code"][1:] for entry in element["type"]} - {"valueReference"}
        self.assertEqual(set(catalog()["answerOptionValueTypes"]), expected)

    def test_item_types_are_the_r4_item_types(self) -> None:
        value_set = renderer.DEFAULT_PACKAGES / "hl7.fhir.r4.core#4.0.1/package/CodeSystem-item-type.json"
        if not value_set.is_file():
            raise unittest.SkipTest("the pinned FHIR packages are not installed")
        concepts = []

        def walk(nodes: list) -> None:
            for node in nodes:
                concepts.append(node["code"])
                walk(node.get("concept", []))

        walk(json.loads(value_set.read_text(encoding="utf-8"))["concept"])
        self.assertEqual(sorted(item["code"] for item in catalog()["itemTypes"]), sorted(code for code in concepts if code != "question"))


if __name__ == "__main__":
    unittest.main()
