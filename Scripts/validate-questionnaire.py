#!/usr/bin/env python3
"""Validate Grove Questionnaire resources and Questionnaire/Response pairs.

The official FHIR Validator remains authoritative for base FHIR, SDC, and profile
validation.  This deterministic companion performs the static and cross-resource
checks that require the Questionnaire, QuestionnaireResponse, and referenced
ValueSets to be available together.
"""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from decimal import MAX_PREC, Context, Decimal, Inexact, InvalidOperation, localcontext
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Sequence

try:
    from fhir_fixture_corpus import strict_json_loads
except ModuleNotFoundError:  # Imported as Scripts.validate-questionnaire in tests.
    from Scripts.fhir_fixture_corpus import strict_json_loads


VERSION_ALGORITHM = "http://hl7.org/fhir/StructureDefinition/artifact-versionAlgorithm"
VERSION_ALGORITHM_SYSTEM = "http://hl7.org/fhir/version-algorithm"
VARIABLE = "http://hl7.org/fhir/StructureDefinition/variable"
TARGET_CONSTRAINT = "http://hl7.org/fhir/StructureDefinition/targetConstraint"
ENABLE_EXPRESSION = (
    "http://hl7.org/fhir/uv/sdc/StructureDefinition/"
    "sdc-questionnaire-enableWhenExpression"
)
INITIAL_EXPRESSION = (
    "http://hl7.org/fhir/uv/sdc/StructureDefinition/"
    "sdc-questionnaire-initialExpression"
)
CALCULATED_EXPRESSION = (
    "http://hl7.org/fhir/uv/sdc/StructureDefinition/"
    "sdc-questionnaire-calculatedExpression"
)
MIN_LENGTH = "http://hl7.org/fhir/StructureDefinition/minLength"
MIN_VALUE = "http://hl7.org/fhir/StructureDefinition/minValue"
MAX_VALUE = "http://hl7.org/fhir/StructureDefinition/maxValue"
MIN_QUANTITY = (
    "http://hl7.org/fhir/uv/sdc/StructureDefinition/"
    "sdc-questionnaire-minQuantity"
)
MAX_QUANTITY = (
    "http://hl7.org/fhir/uv/sdc/StructureDefinition/"
    "sdc-questionnaire-maxQuantity"
)
MAX_DECIMAL_PLACES = "http://hl7.org/fhir/StructureDefinition/maxDecimalPlaces"
QUESTIONNAIRE_UNIT = "http://hl7.org/fhir/StructureDefinition/questionnaire-unit"
UNIT_OPTION = "http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption"
UNIT_OPEN = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-unitOpen"
UNIT_VALUE_SET = "http://hl7.org/fhir/StructureDefinition/questionnaire-unitValueSet"
MIN_OCCURS = "http://hl7.org/fhir/StructureDefinition/questionnaire-minOccurs"
MAX_OCCURS = "http://hl7.org/fhir/StructureDefinition/questionnaire-maxOccurs"
MIME_TYPE = "http://hl7.org/fhir/StructureDefinition/mimeType"
MAX_SIZE = "http://hl7.org/fhir/StructureDefinition/maxSize"
OPTION_EXCLUSIVE = (
    "http://hl7.org/fhir/StructureDefinition/questionnaire-optionExclusive"
)
REGEX = "http://hl7.org/fhir/StructureDefinition/regex"
HIDDEN_ITEM = "http://hl7.org/fhir/StructureDefinition/questionnaire-hidden"
USAGE_MODE = "http://hl7.org/fhir/StructureDefinition/questionnaire-usageMode"
ITEM_WEIGHT = "http://hl7.org/fhir/StructureDefinition/itemWeight"
SLIDER_STEP = "http://hl7.org/fhir/StructureDefinition/questionnaire-sliderStepValue"
CHOICE_ORIENTATION = "http://hl7.org/fhir/StructureDefinition/questionnaire-choiceOrientation"
OPEN_LABEL = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-openLabel"
STYLE_SENSITIVE = (
    "http://hl7.org/fhir/StructureDefinition/rendering-styleSensitive"
)
COMPLETION_MODE = (
    "http://hl7.org/fhir/StructureDefinition/questionnaireresponse-completionMode"
)
PARTICIPATION_MODE = "http://terminology.hl7.org/CodeSystem/v3-ParticipationMode"
TRANSLATION = "http://hl7.org/fhir/StructureDefinition/translation"
UCUM_SYSTEM = "http://unitsofmeasure.org"

SEMVER_PATTERN = (
    r"(0|[1-9][0-9]*)\."
    r"(0|[1-9][0-9]*)\."
    r"(0|[1-9][0-9]*)"
    r"(?:-((?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
)
SEMVER = re.compile(rf"^{SEMVER_PATTERN}$")
QUESTIONNAIRE_CANONICAL_URL_PATTERN = r"https?://[^\s/?#|]+[^\s|#]*"
QUESTIONNAIRE_CANONICAL_URL = re.compile(
    rf"^{QUESTIONNAIRE_CANONICAL_URL_PATTERN}$"
)
CANONICAL_WITH_VERSION = re.compile(
    rf"^{QUESTIONNAIRE_CANONICAL_URL_PATTERN}\|{SEMVER_PATTERN}$"
)
FHIR_DATE_VALUE = re.compile(
    r"^(?P<year>[0-9]{4})"
    r"(?:-(?P<month>0[1-9]|1[0-2])"
    r"(?:-(?P<day>0[1-9]|[12][0-9]|3[01]))?)?$"
)
FHIR_DATETIME_VALUE = re.compile(
    r"^(?P<year>[0-9]{4})"
    r"(?:-(?P<month>0[1-9]|1[0-2])"
    r"(?:-(?P<day>0[1-9]|[12][0-9]|3[01])"
    r"(?:T(?P<hour>[01][0-9]|2[0-3]):(?P<minute>[0-5][0-9]):"
    r"(?P<second>[0-5][0-9]|60)(?P<fraction>\.[0-9]+)?"
    r"(?P<zone>Z|[+-](?:(?:0[0-9]|1[0-3]):[0-5][0-9]|14:00)))?"
    r")?)?$"
)
FHIR_TIME_VALUE = re.compile(
    r"^(?P<hour>[01][0-9]|2[0-3]):(?P<minute>[0-5][0-9]):"
    r"(?P<second>[0-5][0-9]|60)(?P<fraction>\.[0-9]+)?$"
)
EXPRESSION_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
RESERVED_VARIABLES = {
    "context",
    "definition",
    "loinc",
    "qitem",
    "questionnaire",
    "resource",
    "rootResource",
    "sct",
    "target",
    "ucum",
}
EXPRESSION_URLS = {VARIABLE, ENABLE_EXPRESSION, INITIAL_EXPRESSION, CALCULATED_EXPRESSION}
COMPLETED_STATUSES = {"amended", "completed"}

CATALOG_ROOT = Path(__file__).resolve().parents[1] / "catalog"
AUTHORING = json.loads((CATALOG_ROOT / "questionnaire-authoring.json").read_text(encoding="utf-8"))
# The response value[x] of every item type that takes answers.
ANSWER_TYPES: dict[str, frozenset[str]] = {
    item_type["code"]: frozenset(item_type["answerTypes"])
    for item_type in AUTHORING["itemTypes"]
    if item_type["answerTypes"]
}
CONDITION_TYPES: dict[str, frozenset[str]] = {
    item_type["code"]: frozenset(name.replace("answer", "value", 1) for name in item_type["enableWhenAnswerTypes"])
    for item_type in AUTHORING["itemTypes"]
    if item_type["answerTypes"]
}
CHOICE_TYPES = frozenset(item_type["code"] for item_type in AUTHORING["itemTypes"] if item_type.get("optionsReplaceCoding"))
OPTION_TYPES: dict[str, frozenset[str]] = {
    item_type["code"]: frozenset(item_type["answerOptionTypes"])
    for item_type in AUTHORING["itemTypes"]
    if "refusedBy" not in item_type
}
OPTION_VALUE_KEYS = frozenset(AUTHORING["answerOptionValueTypes"])
ORDER_OPERATORS = frozenset({">", "<", ">=", "<="})
NUMERIC_VALUE_KEYS = frozenset({"valueInteger", "valueDecimal"})
TEMPORAL_VALUE_KEYS = frozenset({"valueDate", "valueDateTime", "valueTime"})
UNORDERED_VALUE_KEYS = frozenset({"valueBoolean", "valueString", "valueCoding"})
ANSWER_VALUE_KEYS = frozenset().union(*ANSWER_TYPES.values(), {"valueReference"})


@dataclass(frozen=True, order=True)
class Issue:
    rule: str
    path: str
    message: str
    severity: str = "error"


@dataclass(frozen=True)
class TypedAnswerValue:
    """One QuestionnaireResponse answer with its exact FHIR value[x] choice."""

    key: str
    value: Any


@dataclass(frozen=True)
class TemporalInterval:
    """The range represented by one precision-bearing FHIR temporal primitive."""

    family: str
    start: Decimal
    end: Decimal
    # The calendar day a dateTime with a time states, in the offset it is written in.
    day: TemporalInterval | None = None


def extensions(element: dict[str, Any], url: str) -> list[dict[str, Any]]:
    return [
        extension
        for extension in element.get("extension", [])
        if isinstance(extension, dict) and extension.get("url") == url
    ]


def extension_value(extension: dict[str, Any]) -> tuple[str | None, Any]:
    values = [
        (key, value)
        for key, value in extension.items()
        if key.startswith("value") and key != "valueSet"
    ]
    if len(values) != 1:
        return None, None
    return values[0]


def first_extension_value(
    element: dict[str, Any], url: str
) -> tuple[str | None, Any]:
    matches = extensions(element, url)
    return extension_value(matches[0]) if matches else (None, None)


def iter_items(
    items: Iterable[dict[str, Any]], path: str = "Questionnaire.item"
) -> Iterator[tuple[dict[str, Any], str]]:
    for index, item in enumerate(items):
        item_path = f"{path}[{index}]"
        yield item, item_path
        yield from iter_items(item.get("item", []), f"{item_path}.item")


def elements_of(node: Any) -> Iterator[dict[str, Any]]:
    """Yield every JSON object in a resource, the resource included."""
    if isinstance(node, list):
        for child in node:
            yield from elements_of(child)
    elif isinstance(node, dict):
        yield node
        for child in node.values():
            yield from elements_of(child)


def ucum_display_paths(node: Any, path: str, member: str = "") -> Iterator[str]:
    """Yield the path of every UCUM coding, expansion entry or include concept whose display is not its code."""
    if isinstance(node, list):
        for index, child in enumerate(node):
            yield from ucum_display_paths(child, f"{path}[{index}]", member)
    elif isinstance(node, dict):
        if node.get("system") == UCUM_SYSTEM:
            coded = [(path, node)]
            if member == "include":
                coded += [(f"{path}.concept[{index}]", concept) for index, concept in enumerate(node.get("concept", []))]
            for coded_path, entry in coded:
                if isinstance(entry, dict) and entry.get("display") and entry.get("code") and entry["display"] != entry["code"]:
                    yield coded_path
        for key, child in node.items():
            yield from ucum_display_paths(child, f"{path}.{key}", key)


def translated_elements(node: Any) -> Iterator[dict[str, Any]]:
    """Yield every element that carries at least one translation extension."""
    if isinstance(node, list):
        for child in node:
            yield from translated_elements(child)
    elif isinstance(node, dict):
        if extensions(node, TRANSLATION):
            yield node
        for child in node.values():
            yield from translated_elements(child)


def translation_languages(element: dict[str, Any]) -> list[str]:
    languages = []
    for translation in extensions(element, TRANSLATION):
        for part in translation.get("extension", []):
            if isinstance(part, dict) and part.get("url") == "lang":
                language = part.get("valueCode")
                if isinstance(language, str):
                    languages.append(language)
    return languages


def offered_languages(questionnaire: dict[str, Any]) -> set[str]:
    """The languages a response may name, lowercased because BCP 47 tags are case-insensitive."""
    return {language.lower() for language in questionnaire_languages(questionnaire)}


TRANSLATABLE_CATALOG = json.loads((CATALOG_ROOT / "questionnaire-translatable-texts.json").read_text(encoding="utf-8"))
TRANSLATABLE_TEXTS = TRANSLATABLE_CATALOG["texts"]
SKIPPED_ITEMS = TRANSLATABLE_CATALOG["skippedItems"]


def is_hidden(item: Any) -> bool:
    """Whether an item carries an extension value the translatable-texts catalog skips."""
    return isinstance(item, dict) and any(
        extension.get("valueBoolean") is skipped["valueBoolean"]
        for skipped in SKIPPED_ITEMS
        for extension in extensions(item, skipped["extension"])
    )


def resolve_value_set(questionnaire: dict[str, Any], reference: Any) -> Iterator[tuple[int, dict[str, Any]]]:
    """The contained ValueSets an answerValueSet names: `#id` by id, any other canonical by url and version."""
    if not isinstance(reference, str) or not reference:
        return
    if reference.startswith("#"):
        matches = lambda resource: resource.get("id") == reference[1:]
    else:
        url, _, version = reference.partition("|")
        matches = lambda resource: resource.get("url") == url and (not version or resource.get("version") == version)
    for index, resource in enumerate(questionnaire.get("contained", [])):
        if isinstance(resource, dict) and resource.get("resourceType") == "ValueSet" and matches(resource):
            yield index, resource


def translatable_texts(
    questionnaire: dict[str, Any], texts: Sequence[dict[str, Any]] | None = None
) -> Iterator[tuple[str, dict[str, Any], str]]:
    """Yield the FHIRPath, the holding object and the member of every listed text that has content, once per path."""

    def walk(node: Any, steps: list[Any], path: str) -> Iterator[tuple[str, dict[str, Any], str]]:
        if not isinstance(node, dict) or not steps:
            return
        step, rest = steps[0], steps[1:]
        if isinstance(step, dict) and "resolve" in step:
            for index, value_set in resolve_value_set(questionnaire, node.get(step["resolve"])):
                yield from walk(value_set, rest, f"Questionnaire.contained[{index}]")
        elif isinstance(step, dict) and "unless" in step:
            if node.get(step["unless"]) in (None, [], {}, ""):
                yield from walk(node, rest, path)
        elif isinstance(step, dict) and "unlessSystem" in step:
            if node.get("system") != step["unlessSystem"]:
                yield from walk(node, rest, path)
        elif isinstance(step, dict) and "repeat" in step:
            member = step["repeat"]
            children = node.get(member)
            for index, entry in enumerate(children if isinstance(children, list) else []):
                yield from walk(entry, rest, f"{path}.{member}[{index}]")
                yield from walk(entry, steps, f"{path}.{member}[{index}]")
        elif isinstance(step, dict):
            key = "extension" if "extension" in step else "contained"
            for index, entry in enumerate(node.get(key, [])):
                if isinstance(entry, dict) and entry.get("url" if key == "extension" else "resourceType") == step[key]:
                    yield from walk(entry, rest, f"{path}.{key}[{index}]")
        elif not rest:
            value = node.get(step)
            if isinstance(value, str) and value.strip():
                yield f"{path}.{step}", node, step
        else:
            child = node.get(step)
            entries = child if isinstance(child, list) else [child]
            # FHIRPath names the JSON `_text` element of a primitive `text`.
            name = step.removeprefix("_")
            for index, entry in enumerate(entries):
                if step == "item" and is_hidden(entry):
                    # A participant never sees a hidden item or anything beneath it.
                    continue
                entry_path = f"{path}.{name}[{index}]" if isinstance(child, list) else f"{path}.{name}"
                yield from walk(entry, rest, entry_path)
                if step == "item":
                    yield from walk(entry, steps, entry_path)

    seen: set[str] = set()
    for text in TRANSLATABLE_TEXTS if texts is None else texts:
        for found in walk(questionnaire, text["path"], "Questionnaire"):
            if found[0] not in seen:
                seen.add(found[0])
                yield found


def text_translation(holder: dict[str, Any], member: str, language: str) -> str | None:
    """The translation of `holder[member]` into `language`, compared without regard to case."""
    element = holder.get(f"_{member}")
    if not isinstance(element, dict):
        return None
    for translation in extensions(element, TRANSLATION):
        parts = [part for part in translation.get("extension", []) if isinstance(part, dict)]
        lang = next((part.get("valueCode") for part in parts if part.get("url") == "lang"), None)
        if isinstance(lang, str) and lang.lower() == language.lower():
            content = next((part for part in parts if part.get("url") == "content"), {})
            value = content.get("valueString", content.get("valueMarkdown"))
            return value if isinstance(value, str) else None
    return None


def untranslated_texts(questionnaire: dict[str, Any], language: str) -> list[str]:
    """The paths of the listed texts that have no translation with content into `language`."""
    return [
        path
        for path, holder, member in translatable_texts(questionnaire)
        if not (text_translation(holder, member, language) or "").strip()
    ]


def questionnaire_languages(questionnaire: dict[str, Any]) -> list[str]:
    """The base language, then the languages the listed texts are translated into, without case duplicates."""
    base = questionnaire.get("language")
    seen = {base.lower()} if isinstance(base, str) else set()
    found = []
    for _, holder, member in translatable_texts(questionnaire):
        element = holder.get(f"_{member}")
        for language in translation_languages(element) if isinstance(element, dict) else []:
            # A translation without content shows the participant only base text.
            if not (text_translation(holder, member, language) or "").strip():
                continue
            if language.lower() not in seen:
                seen.add(language.lower())
                found.append(language)
    return ([base] if isinstance(base, str) else []) + sorted(found, key=str.lower)


def expression_is_valid(value: Any, *, require_name: bool = False) -> bool:
    if not isinstance(value, dict):
        return False
    if value.get("language") != "text/fhirpath":
        return False
    if not isinstance(value.get("expression"), str) or not value["expression"].strip():
        return False
    if require_name and (
        not isinstance(value.get("name"), str) or not value["name"].strip()
    ):
        return False
    return True


def validate_expression_scope(
    element: dict[str, Any], path: str, issues: list[Issue], keys: set[str]
) -> None:
    names: set[str] = set()
    for index, extension in enumerate(element.get("extension", [])):
        if not isinstance(extension, dict):
            continue
        url = extension.get("url")
        extension_path = f"{path}.extension[{index}]"
        if url in EXPRESSION_URLS:
            _, value = extension_value(extension)
            if not expression_is_valid(value, require_name=url == VARIABLE):
                rule = "qg-variable-name-1" if url == VARIABLE and isinstance(value, dict) and not value.get("name") else "qg-expression-1"
                issues.append(
                    Issue(rule, extension_path, "Expression must contain the required FHIRPath fields")
                )
            if url == VARIABLE and isinstance(value, dict):
                name = value.get("name")
                if isinstance(name, str) and name:
                    if not EXPRESSION_NAME.fullmatch(name) or name in RESERVED_VARIABLES:
                        issues.append(
                            Issue(
                                "qg-variable-name-reserved",
                                f"{extension_path}.valueExpression.name",
                                f"Variable name {name!r} is invalid or reserved",
                            )
                        )
                    if name in names:
                        issues.append(
                            Issue(
                                "qg-variable-name-duplicate",
                                f"{extension_path}.valueExpression.name",
                                f"Variable name {name!r} is duplicated in this scope",
                            )
                        )
                    names.add(name)
        if url == TARGET_CONSTRAINT:
            parts = {
                part.get("url"): part
                for part in extension.get("extension", [])
                if isinstance(part, dict) and isinstance(part.get("url"), str)
            }
            key = parts.get("key", {}).get("valueId")
            severity = parts.get("severity", {}).get("valueCode")
            human = parts.get("human", {}).get("valueString")
            expression = parts.get("expression", {}).get("valueExpression")
            if not isinstance(key, str) or not key:
                issues.append(
                    Issue("qg-target-constraint-shape", extension_path, "targetConstraint requires a non-empty key")
                )
            elif key in keys:
                issues.append(
                    Issue("qg-target-constraint-key", extension_path, f"targetConstraint key {key!r} is not unique")
                )
            else:
                keys.add(key)
            if severity not in {"error", "warning"}:
                issues.append(
                    Issue("qg-target-constraint-shape", extension_path, "targetConstraint severity must be error or warning")
                )
            if not isinstance(human, str) or not human.strip():
                issues.append(
                    Issue("qg-target-constraint-shape", extension_path, "targetConstraint requires human guidance")
                )
            if not expression_is_valid(expression):
                issues.append(
                    Issue("qg-expression-1", extension_path, "targetConstraint requires a non-empty FHIRPath expression")
                )


def decimal_value(value: Any) -> Decimal | None:
    try:
        if isinstance(value, bool) or value is None:
            return None
        decimal = Decimal(str(value))
        return decimal if decimal.is_finite() else None
    except InvalidOperation:
        return None


def comparable_quantity(value: Any) -> tuple[Decimal, str, str] | None:
    if not isinstance(value, dict):
        return None
    number = decimal_value(value.get("value"))
    system = value.get("system")
    code = value.get("code")
    if (
        number is None
        or not isinstance(system, str)
        or not system
        or not isinstance(code, str)
        or not code
    ):
        return None
    return number, system, code


def equal_quantities(left: Any, right: Any) -> bool | None:
    """Compare the value-bearing fields of two FHIR Quantity objects.

    Quantity and Coding both expose ``system`` and ``code``.  Dispatching on
    ``code`` first therefore silently ignored Quantity.value and Quantity.unit.
    ``None`` means neither operand has Quantity shape; ``False`` means at least
    one does, but the two quantities are not equal.
    """

    left_is_quantity = isinstance(left, dict) and "value" in left
    right_is_quantity = isinstance(right, dict) and "value" in right
    if not left_is_quantity and not right_is_quantity:
        return None
    if not left_is_quantity or not right_is_quantity:
        return False
    left_number = decimal_value(left.get("value"))
    right_number = decimal_value(right.get("value"))
    if left_number is None or right_number is None:
        return False
    left_identity = left.get("system"), left.get("code")
    right_identity = right.get("system"), right.get("code")
    if all(isinstance(part, str) and part for part in (*left_identity, *right_identity)):
        # Quantity.unit is human-facing presentation text. The coded unit carries
        # semantic identity and must not become unequal merely because its display differs.
        return left_number == right_number and left_identity == right_identity
    if left_identity == (None, None) and right_identity == (None, None):
        return left_number == right_number and left.get("unit") == right.get("unit")
    return False


def is_leap_year(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def days_in_month(year: int, month: int) -> int:
    lengths = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    return lengths[month - 1] + (1 if month == 2 and is_leap_year(year) else 0)


def days_before_date(year: int, month: int, day: int) -> int:
    """Count proleptic-Gregorian days before a date, including year 10000."""

    prior_year = year - 1
    days = (
        365 * prior_year
        + prior_year // 4
        - prior_year // 100
        + prior_year // 400
    )
    for prior_month in range(1, month):
        days += days_in_month(year, prior_month)
    return days + day - 1


def date_interval(
    year: int, month: int | None, day: int | None, *, family: str
) -> TemporalInterval | None:
    if not 1 <= year <= 9999:
        return None
    if month is None:
        start = days_before_date(year, 1, 1)
        end = days_before_date(year + 1, 1, 1)
    elif day is None:
        start = days_before_date(year, month, 1)
        if month == 12:
            end = days_before_date(year + 1, 1, 1)
        else:
            end = days_before_date(year, month + 1, 1)
    else:
        if day > days_in_month(year, month):
            return None
        start = days_before_date(year, month, day)
        end = start + 1
    return TemporalInterval(family, Decimal(start * 86_400), Decimal(end * 86_400))


def fraction_and_width(fraction: str | None) -> tuple[Decimal, Decimal]:
    if fraction is None:
        return Decimal(0), Decimal(1)
    digits = fraction[1:]
    return Decimal(f"0.{digits}"), Decimal(1).scaleb(-len(digits))


def zone_offset_seconds(zone: str) -> int:
    if zone == "Z":
        return 0
    sign = 1 if zone[0] == "+" else -1
    hours, minutes = (int(part) for part in zone[1:].split(":"))
    return sign * (hours * 3_600 + minutes * 60)


# Temporal arithmetic is exact: a fraction of any length keeps every digit, so lexically
# different times at the same precision never compare equal.
EXACT = Context(prec=MAX_PREC, traps=[Inexact])


def temporal_interval(value_key: str, value: Any) -> TemporalInterval | None:
    with localcontext(EXACT):
        return exact_temporal_interval(value_key, value)


def exact_temporal_interval(value_key: str, value: Any) -> TemporalInterval | None:
    if not isinstance(value, str):
        return None
    if value_key == "valueDate":
        match = FHIR_DATE_VALUE.fullmatch(value)
        if match is None:
            return None
        return date_interval(
            int(match["year"]),
            int(match["month"]) if match["month"] else None,
            int(match["day"]) if match["day"] else None,
            family="date",
        )
    if value_key == "valueDateTime":
        match = FHIR_DATETIME_VALUE.fullmatch(value)
        if match is None:
            return None
        year = int(match["year"])
        month = int(match["month"]) if match["month"] else None
        day = int(match["day"]) if match["day"] else None
        if match["hour"] is None:
            return date_interval(year, month, day, family="dateTime-civil")
        if month is None or day is None or day > days_in_month(year, month):
            return None
        second = int(match["second"])
        if second == 60 and match["fraction"] is not None:
            return None
        fraction, width = fraction_and_width(match["fraction"])
        start = Decimal(days_before_date(year, month, day) * 86_400)
        start += Decimal(int(match["hour"]) * 3_600)
        start += Decimal(int(match["minute"]) * 60)
        start += Decimal(second) + fraction
        start -= Decimal(zone_offset_seconds(match["zone"]))
        # R4 permits second 60, while Grove's producer deliberately permits it
        # only without a fractional part.  Model it as the ordered boundary
        # between :59 and the next minute: this keeps it distinct from both
        # neighbours and makes offset-equivalent leap-second labels equal.
        if second == 60:
            width = Decimal(0)
        return TemporalInterval(
            "dateTime-instant",
            start,
            start + width,
            day=date_interval(year, month, day, family="dateTime-civil"),
        )
    if value_key == "valueTime":
        match = FHIR_TIME_VALUE.fullmatch(value)
        if match is None:
            return None
        second = int(match["second"])
        if second == 60 and match["fraction"] is not None:
            return None
        fraction, width = fraction_and_width(match["fraction"])
        start = Decimal(int(match["hour"]) * 3_600)
        start += Decimal(int(match["minute"]) * 60)
        start += Decimal(second) + fraction
        if second == 60:
            width = Decimal(0)
        return TemporalInterval("time", start, start + width)
    return None


def compare_temporals(left: TemporalInterval, right: TemporalInterval) -> int | None:
    """Return -1/0/1, or None when differing precision makes order unknown."""

    if left.family != right.family:
        # A dateTime without a time names no instant.  It compares with the
        # calendar day the other value states, and equals any time on that day.
        left_day, right_day = left.day or left, right.day or right
        if left_day.family != right_day.family:
            return None
        return compare_temporals(left_day, right_day)
    if left.start == right.start and left.end == right.end:
        return 0
    if left.end <= right.start:
        return -1
    if right.end <= left.start:
        return 1
    return None


def item_value_types(item: dict[str, Any], table: dict[str, frozenset[str]]) -> frozenset[str] | None:
    """The types `table` lists for the item, or None for an item without answers.

    The value types of a choice item's options, when it has any, take the place of the Coding.
    """
    item_type = str(item.get("type"))
    types = table.get(item_type)
    options = item.get("answerOption")
    if types is None or item_type not in CHOICE_TYPES or not options:
        return types
    return types - {"valueCoding"} | {key for option in options for key in option if key in OPTION_VALUE_KEYS}


def coded_unit(value: Any) -> tuple[Any, Any]:
    """The system and code of a Quantity's unit or a unit option."""
    return (value.get("system"), value.get("code")) if isinstance(value, dict) else (None, None)


def listed_units(item: dict[str, Any]) -> frozenset[tuple[Any, Any]] | None:
    """The coded units of the item's unitOption, or None when it has none."""
    options = [coded_unit(extension_value(option)[1]) for option in extensions(item, UNIT_OPTION)]
    return frozenset(unit for unit in options if unit[1]) if options else None


def other_units(item: dict[str, Any]) -> str:
    """The item's unitOpen; without one, only the units of unitOption or unitValueSet are allowed."""
    _, code = first_extension_value(item, UNIT_OPEN)
    return code if code in ("optionsOrType", "optionsOrString") else "optionsOnly"


def allows_other_unit(item: dict[str, Any], quantity: dict[str, Any]) -> bool:
    """Whether unitOpen allows the unit of a Quantity that is not among the item's units."""
    if other_units(item) == "optionsOrType":
        return all(coded_unit(quantity))
    return other_units(item) == "optionsOrString" and not quantity.get("code") and bool(quantity.get("unit"))


def is_unknown_quantity(value: TypedAnswerValue) -> bool:
    """Whether a Quantity has a unit code without a system, which R4 qty-3 forbids, so its unit is unknown."""
    return (
        value.key == "valueQuantity"
        and isinstance(value.value, dict)
        and "code" in value.value
        and not value.value.get("system")
    )


def has_comparator(value: TypedAnswerValue) -> bool:
    """Whether a Quantity has a comparator, a modifier that makes it a bound rather than a known value."""
    return value.key == "valueQuantity" and isinstance(value.value, dict) and "comparator" in value.value


def is_uncomparable_condition(expected: TypedAnswerValue) -> bool:
    """Whether a condition Quantity has a comparator or an unknown unit; such a condition cannot be evaluated."""
    return is_unknown_quantity(expected) or (
        expected.key == "valueQuantity" and isinstance(expected.value, dict) and "comparator" in expected.value
    )


def compare_typed_values(
    left: TypedAnswerValue, right: TypedAnswerValue
) -> int | None:
    if {left.key, right.key} <= NUMERIC_VALUE_KEYS:
        # An integer and a decimal compare by value, exactly.
        left_decimal = decimal_value(left.value)
        right_decimal = decimal_value(right.value)
        if left_decimal is None or right_decimal is None:
            return None
        return (left_decimal > right_decimal) - (left_decimal < right_decimal)
    if left.key != right.key:
        return None
    if left.key in {"valueDate", "valueDateTime", "valueTime"}:
        left_temporal = temporal_interval(left.key, left.value)
        right_temporal = temporal_interval(right.key, right.value)
        if left_temporal is None or right_temporal is None:
            return None
        return compare_temporals(left_temporal, right_temporal)
    if left.key == "valueQuantity":
        # `right` is the condition; an answer with a comparator is a bound, so its order is unknown.
        if has_comparator(left) or is_uncomparable_condition(right):
            return None
        left_quantity = comparable_quantity(left.value)
        right_quantity = comparable_quantity(right.value)
        if (
            left_quantity is None
            or right_quantity is None
            or left_quantity[1:] != right_quantity[1:]
        ):
            return None
        return (left_quantity[0] > right_quantity[0]) - (
            left_quantity[0] < right_quantity[0]
        )
    return None


def equal_typed_values(
    left: TypedAnswerValue, right: TypedAnswerValue
) -> bool | None:
    if left.key != right.key and not {left.key, right.key} <= NUMERIC_VALUE_KEYS:
        return None
    if has_comparator(left) or is_uncomparable_condition(right):
        return None
    if left.key in {"valueDate", "valueDateTime", "valueTime"} | NUMERIC_VALUE_KEYS:
        comparison = compare_typed_values(left, right)
        return comparison == 0 if comparison is not None else None
    return values_equal(left.value, right.value)


def compare_bound_values(
    left: Any, right: Any, *, value_key: str | None = None
) -> bool | None:
    if value_key in {"valueDate", "valueDateTime", "valueTime"}:
        comparison = compare_typed_values(
            TypedAnswerValue(value_key, left), TypedAnswerValue(value_key, right)
        )
        return comparison in {-1, 0} if comparison is not None else None
    if value_key == "valueQuantity":
        if any(isinstance(side, dict) and "comparator" in side for side in (left, right)):
            # A comparator makes the Quantity a bound, so whether it lies within another bound is unknown.
            return None
        left_quantity = comparable_quantity(left)
        right_quantity = comparable_quantity(right)
        if (
            left_quantity is None
            or right_quantity is None
            or left_quantity[1] != UCUM_SYSTEM
            or right_quantity[1] != UCUM_SYSTEM
            or left_quantity[1:] != right_quantity[1:]
        ):
            return None
        return left_quantity[0] <= right_quantity[0]
    left_decimal = decimal_value(left)
    right_decimal = decimal_value(right)
    if left_decimal is not None and right_decimal is not None:
        return left_decimal <= right_decimal
    left_quantity = comparable_quantity(left)
    right_quantity = comparable_quantity(right)
    if left_quantity and right_quantity:
        if left_quantity[1:] != right_quantity[1:]:
            return None
        return left_quantity[0] <= right_quantity[0]
    return None


def validate_bound_pair(
    item: dict[str, Any],
    path: str,
    minimum_url: str,
    maximum_url: str,
    rule: str,
    issues: list[Issue],
) -> None:
    minimum_key, minimum = first_extension_value(item, minimum_url)
    maximum_key, maximum = first_extension_value(item, maximum_url)
    if minimum_key is None or maximum_key is None:
        return
    if (
        minimum_key != maximum_key
        or compare_bound_values(
            minimum, maximum, value_key=minimum_key
        )
        is not True
    ):
        issues.append(
            Issue(rule, path, "Minimum and maximum must use comparable values and minimum must not exceed maximum")
        )


def element_list(item: dict[str, Any], name: str) -> list[dict[str, Any]]:
    """The objects of a repeating element, without anything malformed."""
    value = item.get(name)
    return [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []


def initial_and_option_issues(item: dict[str, Any], path: str, resolver: ValueSetResolver) -> Iterator[Issue]:
    """The issues of the item's initial values and answer options."""
    item_type = str(item.get("type"))
    options = element_list(item, "answerOption")
    initial = [answer_value(value) for value in element_list(item, "initial")]
    if options and initial:
        yield Issue("que-11", path, "An item with answerOption preselects with initialSelected, not with initial")
    if len(initial) > 1 and item.get("repeats") is not True:
        yield Issue("que-13", path, "Only a repeating item has several initial values")
    if item.get("repeats") is not True and sum(option.get("initialSelected") is True for option in options) > 1:
        yield Issue("qg-initial-selected-1", path, "Only a repeating item preselects several options")
    if any(key not in ANSWER_TYPES.get(item_type, {key}) for key, _ in initial):
        yield Issue("qg-initial-type-1", path, "An initial value has the answer type of the item")

    # A form stores an unchanged initial value as the answer, so its unit and code follow the rules of an answer.
    units = listed_units(item)
    other = [
        value
        for key, value in initial
        if key == "valueQuantity" and isinstance(value, dict) and not allows_other_unit(item, value)
    ]
    if units is not None and any(coded_unit(value) not in units for value in other):
        yield Issue("qg-initial-unit-1", path, "The unit of an initial Quantity is one the question offers")
    _, unit_value_set = first_extension_value(item, UNIT_VALUE_SET)
    codings = [(item.get("answerValueSet"), value) for key, value in initial if key == "valueCoding"]
    codings += [(unit_value_set, dict(zip(("system", "code"), coded_unit(value)))) for value in other]
    if any(resolver.contains(reference, coding) is False for reference, coding in codings):
        yield Issue("qg-initial-value-set", path, "An initial code or unit is in the ValueSet of the item")

    if not options:
        return
    # qg-reference-1 refuses reference-valued options.
    values = [(key, option[key]) for option in options for key in option if key.startswith("value") and key != "valueReference"]
    if any(key not in OPTION_TYPES.get(item_type, {key}) for key, _ in values):
        yield Issue("qg-option-type-1", path, "The item type takes no options, or an option has another type than the item")
    limits = [MIN_VALUE, MAX_VALUE] + ([] if item_type == "open-choice" else [MIN_LENGTH, REGEX])
    if any(extensions(item, url) for url in limits):
        yield Issue("qg-option-limits-1", path, "The options state the allowed answers, so the item has no other limits")
    maximum_length = item.get("maxLength")
    if isinstance(maximum_length, int) and any(
        key == "valueString" and isinstance(value, str) and len(value) > maximum_length for key, value in values
    ):
        yield Issue("qg-option-limits-1", path, "An answer option is longer than maxLength")


def is_hidden_during_capture(item: dict[str, Any]) -> bool:
    """Whether questionnaire-hidden or a display-only usageMode keeps the item out of capture."""
    return any(extension.get("valueBoolean") is True for extension in extensions(item, HIDDEN_ITEM)) or any(
        extension.get("valueCode") in {"display", "display-non-empty"} for extension in extensions(item, USAGE_MODE)
    )


def validate_questionnaire(
    questionnaire: dict[str, Any], value_sets: Sequence[dict[str, Any]] = ()
) -> list[Issue]:
    issues: list[Issue] = []
    if questionnaire.get("resourceType") != "Questionnaire":
        return [Issue("qg-resource-type", "Questionnaire", "Expected a Questionnaire resource")]

    canonical_url = questionnaire.get("url")
    if (
        not isinstance(canonical_url, str)
        or QUESTIONNAIRE_CANONICAL_URL.fullmatch(canonical_url) is None
    ):
        issues.append(
            Issue(
                "qg-canonical-1",
                "Questionnaire.url",
                "Use one absolute HTTP(S) canonical URL without a version separator or fragment",
            )
        )

    version = questionnaire.get("version")
    if not isinstance(version, str) or not SEMVER.fullmatch(version):
        issues.append(Issue("qg-version-1", "Questionnaire.version", "Version is not valid SemVer 2.0.0"))

    base_language = questionnaire.get("language")
    if not isinstance(base_language, str) or not base_language:
        issues.append(
            Issue(
                "qg-language-required",
                "Questionnaire.language",
                "The base language of every human-readable string is required",
            )
        )
    for element in translated_elements(questionnaire):
        languages = [language.lower() for language in translation_languages(element)]
        if len(set(languages)) != len(languages) or (
            isinstance(base_language, str) and base_language.lower() in languages
        ):
            issues.append(
                Issue(
                    "qg-translation-1",
                    "Questionnaire",
                    "A translation repeats the base language or another translation of the same string",
                )
            )

    if questionnaire.get("subjectType") != ["Patient"]:
        issues.append(
            Issue(
                "qg-subject-type",
                "Questionnaire.subjectType",
                "The Grove Questionnaire contract requires exactly Patient subjectType",
            )
        )

    algorithm = extensions(questionnaire, VERSION_ALGORITHM)
    algorithm_value = extension_value(algorithm[0]) if len(algorithm) == 1 else (None, None)
    algorithm_coding = algorithm_value[1]
    if (
        algorithm_value[0] != "valueCoding"
        or not isinstance(algorithm_coding, dict)
        or algorithm_coding.get("system") != VERSION_ALGORITHM_SYSTEM
        or algorithm_coding.get("code") != "semver"
    ):
        issues.append(
            Issue(
                "qg-version-algorithm-1",
                "Questionnaire.extension",
                "Exactly one Coding must declare the semver version algorithm",
            )
        )

    if extensions(questionnaire, STYLE_SENSITIVE):
        issues.append(Issue("qg-style-sensitive-1", "Questionnaire.extension", "styleSensitive is not supported"))
    for path in ucum_display_paths(questionnaire, "Questionnaire"):
        issues.append(Issue("qg-ucum-display-1", path, "The display of a UCUM code is the code itself", "warning"))
    contained_value_sets = [
        resource
        for resource in questionnaire.get("contained", [])
        if isinstance(resource, dict) and resource.get("resourceType") == "ValueSet" and resource.get("url")
    ]
    canonicals = [(resource["url"], resource.get("version")) for resource in contained_value_sets]
    if len(set(canonicals)) != len(canonicals) or any(
        version is None and sum(other == url for other, _ in canonicals) > 1 for url, version in canonicals
    ):
        # An answerValueSet or unitValueSet canonical must name one contained ValueSet.
        issues.append(
            Issue("qg-contained-value-set-1", "Questionnaire.contained", "Contained ValueSets with one url need distinct versions")
        )
    for index, resource in enumerate(questionnaire.get("contained", [])):
        if isinstance(resource, dict) and resource.get("resourceType") == "ValueSet" and any(
            extensions(element, ITEM_WEIGHT) for element in elements_of(resource)
        ):
            issues.append(
                Issue("qg-weight-1", f"Questionnaire.contained[{index}]", "Item weights belong on inline answer options")
            )

    target_keys: set[str] = set()
    validate_expression_scope(questionnaire, "Questionnaire", issues, target_keys)
    resolver = ValueSetResolver(value_sets, questionnaire)
    seen_link_ids: set[str] = set()
    all_items = list(iter_items(questionnaire.get("item", [])))
    hidden_paths = {
        path
        for path in (item_path for _, item_path in all_items)
        if any(path == hidden or path.startswith(f"{hidden}.") for hidden in (
            hidden_path for candidate, hidden_path in all_items if is_hidden_during_capture(candidate)
        ))
    }
    for item, path in all_items:
        link_id = item.get("linkId")
        if not isinstance(link_id, str) or not link_id:
            issues.append(Issue("qg-linkid", f"{path}.linkId", "Item linkId is required"))
        elif link_id in seen_link_ids:
            issues.append(Issue("qg-linkid-duplicate", f"{path}.linkId", f"Duplicate Questionnaire linkId {link_id!r}"))
        else:
            seen_link_ids.add(link_id)

        item_type = item.get("type")
        item_text = item.get("text")
        if item_type != "group" and (
            not isinstance(item_text, str) or not item_text.strip()
        ):
            issues.append(Issue("qg-item-text-1", f"{path}.text", "Question and display items require text"))
        if item_type == "reference" or any("valueReference" in option for option in item.get("answerOption", [])):
            issues.append(Issue("qg-reference-1", path, "Reference answers are outside this contract"))
        if item.get("enableWhen") and extensions(item, ENABLE_EXPRESSION):
            issues.append(Issue("qg-enable-1", path, "Use either enableWhen or enableWhenExpression"))
        if item.get("initial") and extensions(item, INITIAL_EXPRESSION):
            issues.append(Issue("qg-initial-1", path, "Use either initial or initialExpression"))
        issues.extend(initial_and_option_issues(item, path, resolver))
        if extensions(item, STYLE_SENSITIVE):
            issues.append(Issue("qg-style-sensitive-1", f"{path}.extension", "styleSensitive is not supported"))

        validate_expression_scope(item, path, issues, target_keys)

        has_length = item.get("maxLength") is not None or bool(extensions(item, MIN_LENGTH))
        if has_length and item_type not in {"string", "text", "url", "open-choice"}:
            issues.append(Issue("qg-length-1", path, "Length constraints require a textual item"))
        _, minimum_length = first_extension_value(item, MIN_LENGTH)
        maximum_length = item.get("maxLength")
        if minimum_length is not None and (
            not isinstance(minimum_length, int)
            or minimum_length < 0
            or (isinstance(maximum_length, int) and minimum_length > maximum_length)
        ):
            issues.append(Issue("qg-min-max-1", path, "Text length bounds are invalid or reversed"))

        _, decimal_places = first_extension_value(item, MAX_DECIMAL_PLACES)
        if decimal_places is not None and item_type != "decimal":
            issues.append(Issue("qg-decimal-1", path, "maxDecimalPlaces requires a decimal item"))
        if decimal_places is not None and (
            not isinstance(decimal_places, int) or decimal_places < 0
        ):
            issues.append(Issue("qg-decimal-precision", path, "maxDecimalPlaces must be non-negative"))

        lower_key, _ = first_extension_value(item, MIN_VALUE)
        upper_key, _ = first_extension_value(item, MAX_VALUE)
        if (lower_key or upper_key) and item_type not in {"integer", "decimal", "date", "dateTime", "time"}:
            issues.append(Issue("qg-value-bounds-1", path, "Generic value bounds do not match the item type"))
        expected_bound_type = {
            "integer": "valueInteger",
            "decimal": "valueDecimal",
            "date": "valueDate",
            "dateTime": "valueDateTime",
            "time": "valueTime",
        }.get(item_type)
        bound_type_mismatch = bool(
            expected_bound_type
            and any(
                key and key != expected_bound_type
                for key in (lower_key, upper_key)
            )
        )
        if bound_type_mismatch:
            issues.append(Issue("qg-value-bound-type", path, "Bound datatype must match the Questionnaire item type"))
        else:
            validate_bound_pair(
                item,
                path,
                MIN_VALUE,
                MAX_VALUE,
                "qg-value-bounds-order",
                issues,
            )

        quantity_bound_extensions = extensions(item, MIN_QUANTITY) + extensions(
            item, MAX_QUANTITY
        )
        has_quantity_bounds = bool(quantity_bound_extensions)
        if has_quantity_bounds and item_type != "quantity":
            issues.append(Issue("qg-quantity-1", path, "Quantity bounds require a quantity item"))
        bound_has_comparator = any(
            isinstance(value, dict) and "comparator" in value
            for _, value in map(extension_value, quantity_bound_extensions)
        )
        if bound_has_comparator:
            # A bound with a comparator can never be satisfied, so its order is not checked either.
            issues.append(Issue("qg-quantity-comparator-1", path, "Quantity bounds state a value without a comparator"))
        quantity_bounds_are_ucum = all(
            key == "valueQuantity"
            and (quantity := comparable_quantity(value)) is not None
            and quantity[1] == UCUM_SYSTEM
            for key, value in map(extension_value, quantity_bound_extensions)
        )
        if has_quantity_bounds and not quantity_bounds_are_ucum:
            issues.append(
                Issue(
                    "qg-quantity-bound-unit",
                    path,
                    "Quantity bounds require a finite value and a non-empty UCUM system and code",
                )
            )
        elif quantity_bounds_are_ucum and not bound_has_comparator:
            validate_bound_pair(
                item,
                path,
                MIN_QUANTITY,
                MAX_QUANTITY,
                "qg-quantity-bounds-order",
                issues,
            )

        fixed_units = extensions(item, QUESTIONNAIRE_UNIT)
        unit_options = extensions(item, UNIT_OPTION)
        unit_value_sets = extensions(item, UNIT_VALUE_SET)
        if fixed_units and item_type not in {"integer", "decimal"}:
            issues.append(Issue("qg-unit-1", path, "A fixed unit requires an integer or decimal item"))
        if (unit_options or unit_value_sets or extensions(item, UNIT_OPEN)) and item_type != "quantity":
            issues.append(Issue("qg-unit-1", path, "Selectable units and unitOpen require a quantity item"))
        if unit_options and unit_value_sets:
            issues.append(Issue("qg-unit-1", path, "Use unitOption or unitValueSet, not both"))

        if (extensions(item, MIME_TYPE) or extensions(item, MAX_SIZE)) and item_type != "attachment":
            issues.append(Issue("qg-attachment-1", path, "Attachment constraints require an attachment item"))
        _, maximum_size = first_extension_value(item, MAX_SIZE)
        if maximum_size is not None and (
            decimal_value(maximum_size) is None or decimal_value(maximum_size) <= 0
        ):
            issues.append(Issue("qg-attachment-size", path, "Maximum attachment size must be positive"))

        if item.get("required") is True and item_type != "group" and path in hidden_paths and not (
            item.get("initial") or extensions(item, INITIAL_EXPRESSION) or extensions(item, CALCULATED_EXPRESSION)
        ):
            # Nobody can answer a hidden item, so only a value the Questionnaire supplies completes it.
            issues.append(Issue("qg-hidden-required-1", path, "A hidden required item needs an initial value, an initial expression, or a calculated expression"))
        if extensions(item, REGEX) and item_type not in {"string", "text", "url", "open-choice"}:
            issues.append(Issue("qg-regex-1", path, "A regex pattern requires a string, text, url, or open-choice item"))
        if extensions(item, SLIDER_STEP) and item_type != "integer":
            issues.append(Issue("qg-presentation-1", path, "A slider step requires an integer item"))
        if extensions(item, CHOICE_ORIENTATION) and item_type not in {"boolean", "choice", "open-choice"}:
            issues.append(Issue("qg-presentation-1", path, "A choice orientation requires a boolean, choice, or open-choice item"))
        if extensions(item, OPEN_LABEL) and item_type != "open-choice":
            issues.append(Issue("qg-presentation-1", path, "An open label requires an open-choice item"))

        _, minimum_occurs = first_extension_value(item, MIN_OCCURS)
        _, maximum_occurs = first_extension_value(item, MAX_OCCURS)
        if (minimum_occurs is not None or maximum_occurs is not None) and item.get("repeats") is not True:
            issues.append(Issue("qg-occurrence-1", path, "Occurrence constraints require repeats=true"))
        if minimum_occurs is not None and item.get("required") is not True:
            issues.append(
                Issue(
                    "qg-occurrence-1",
                    path,
                    "minOccurs requires required=true",
                )
            )
        invalid_occurrence = (
            minimum_occurs is not None
            and (not isinstance(minimum_occurs, int) or minimum_occurs < 0)
        ) or (
            maximum_occurs is not None
            and (not isinstance(maximum_occurs, int) or maximum_occurs < 1)
        ) or (
            isinstance(minimum_occurs, int)
            and isinstance(maximum_occurs, int)
            and minimum_occurs > maximum_occurs
        )
        if invalid_occurrence:
            issues.append(Issue("qg-min-max-1", path, "Occurrence bounds are invalid or reversed"))

    enable_targets = seen_link_ids
    for path in conditions_without_shared_unit(all_items):
        issues.append(
            Issue(
                "qg-enable-condition-unit-1",
                path,
                "The question takes answers in another unit or without a coded one, which have no order to the condition",
                "warning",
            )
        )
    for path in conditions_without_shared_type(all_items):
        issues.append(
            Issue(
                "qg-enable-condition-type-1",
                path,
                "The question takes answers of a type that has no order to the condition",
                "warning",
            )
        )
    for refusal in refused_conditions(all_items):
        issues.append(
            Issue(
                "qg-enable-condition-1",
                refusal.path,
                f"The condition on item {refusal.link_id!r} about question {refusal.question!r} cannot be evaluated: "
                + "; ".join(REFUSAL_REASONS[reason] for reason in refusal.reasons),
            )
        )
    for item, path in all_items:
        for index, condition in enumerate(item.get("enableWhen", [])):
            if condition.get("question") not in enable_targets:
                issues.append(
                    Issue(
                        "qg-enable-question",
                        f"{path}.enableWhen[{index}].question",
                        "enableWhen references an unknown Questionnaire linkId",
                    )
                )
    return sorted(set(issues))


def response_items(items: Iterable[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    for item in items:
        yield item
        yield from response_items(item.get("item", []))
        for answer in item.get("answer", []):
            yield from response_items(answer.get("item", []))


def validate_response(response: dict[str, Any]) -> list[Issue]:
    issues: list[Issue] = []
    if response.get("resourceType") != "QuestionnaireResponse":
        return [Issue("gqr-resource-type", "QuestionnaireResponse", "Expected a QuestionnaireResponse resource")]
    canonical = response.get("questionnaire")
    if not isinstance(canonical, str) or not CANONICAL_WITH_VERSION.fullmatch(canonical):
        issues.append(
            Issue(
                "gqr-canonical-1",
                "QuestionnaireResponse.questionnaire",
                "Use one absolute HTTP(S) canonical URL with a non-blank authority, "
                "followed by one separator and an exact SemVer version",
            )
        )
    language = response.get("language")
    if not isinstance(language, str) or not language:
        issues.append(
            Issue(
                "gqr-language-required",
                "QuestionnaireResponse.language",
                "The language the participant saw is required",
            )
        )
    identifier = response.get("identifier")
    if not isinstance(identifier, dict) or not identifier.get("system") or not identifier.get("value"):
        issues.append(Issue("gqr-identifier-1", "QuestionnaireResponse.identifier", "A complete business identifier is required"))
    if not isinstance(response.get("subject"), dict):
        issues.append(
            Issue(
                "gqr-subject-required",
                "QuestionnaireResponse.subject",
                "A Patient subject reference is required",
            )
        )
    if not isinstance(response.get("authored"), str) or not response["authored"].strip():
        issues.append(
            Issue(
                "gqr-authored-required",
                "QuestionnaireResponse.authored",
                "The response authored time is required",
            )
        )
    completion = extensions(response, COMPLETION_MODE)
    completion_value = extension_value(completion[0]) if len(completion) == 1 else (None, None)
    expected_coding = {"system": PARTICIPATION_MODE, "code": "ELECTRONIC"}
    completion_valid = False
    if completion_value[0] == "valueCodeableConcept" and isinstance(completion_value[1], dict):
        codings = completion_value[1].get("coding")
        completion_valid = (
            isinstance(codings, list)
            and len(codings) == 1
            and isinstance(codings[0], dict)
            and codings[0].get("system") == expected_coding["system"]
            and codings[0].get("code") == expected_coding["code"]
        )
    if not completion_valid:
        issues.append(Issue("gqr-completion-mode-1", "QuestionnaireResponse.extension", "Completion mode must contain exactly one ELECTRONIC ParticipationMode coding"))
    return sorted(set(issues))


def coding_key(coding: Any) -> tuple[Any, Any, Any] | None:
    if not isinstance(coding, dict) or not coding.get("code"):
        return None
    return coding.get("system"), coding.get("version"), coding.get("code")


def codings_equal(left: Any, right: Any) -> bool:
    left_key = coding_key(left)
    right_key = coding_key(right)
    return (
        left_key is not None
        and right_key is not None
        and left_key[0] == right_key[0]
        and left_key[2] == right_key[2]
    )


def values_equal(left: Any, right: Any) -> bool:
    if isinstance(left, dict) and isinstance(right, dict):
        quantity_equality = equal_quantities(left, right)
        if quantity_equality is not None:
            return quantity_equality
        if "code" in left or "code" in right:
            return codings_equal(left, right)
        return left == right
    return left == right


def answer_value(answer: dict[str, Any]) -> tuple[str | None, Any]:
    values = [(key, answer[key]) for key in ANSWER_VALUE_KEYS if key in answer]
    if len(values) != 1:
        return None, None
    return values[0]


def answer_values(answers: Any) -> list[TypedAnswerValue]:
    values: list[TypedAnswerValue] = []
    for answer in answers if isinstance(answers, list) else []:
        if not isinstance(answer, dict):
            continue
        key, value = answer_value(answer)
        if key is not None and value is not None:
            values.append(TypedAnswerValue(key, value))
    return values


def any_tristate(outcomes: Sequence[bool | None]) -> bool | None:
    if any(outcome is True for outcome in outcomes):
        return True
    if any(outcome is None for outcome in outcomes):
        return None
    return False


def all_tristate(outcomes: Sequence[bool | None]) -> bool | None:
    if any(outcome is False for outcome in outcomes):
        return False
    if any(outcome is None for outcome in outcomes):
        return None
    return True


def condition_outcome(
    operator: Any,
    expected: TypedAnswerValue,
    values: Sequence[TypedAnswerValue],
    fitting: frozenset[str] | None,
) -> bool | None:
    def equal(value: TypedAnswerValue) -> bool | None:
        # An open-choice question takes codes and free text: an answer of the type
        # the condition does not name is not equal to it.
        if (
            fitting is not None
            and value.key != expected.key
            and not {value.key, expected.key} <= NUMERIC_VALUE_KEYS
            and {value.key, expected.key} <= fitting
        ):
            return False
        return equal_typed_values(value, expected)

    if operator == "exists":
        return bool(values) is expected.value
    if operator == "=":
        return any_tristate([equal(value) for value in values])
    if operator == "!=":
        # R5 states the R4 intent explicitly: true when no answer equals the
        # condition's answer, which includes a question without answers.
        any_equal = any_tristate([equal(value) for value in values])
        return None if any_equal is None else not any_equal
    comparisons: list[bool | None] = []
    for value in values:
        comparison = compare_typed_values(value, expected)
        comparisons.append(
            None
            if comparison is None
            else {
                ">": comparison > 0,
                "<": comparison < 0,
                ">=": comparison >= 0,
                "<=": comparison <= 0,
            }[operator]
        )
    return any_tristate(comparisons)


def condition_value(condition: dict[str, Any]) -> TypedAnswerValue | None:
    """The one answer[x] of an enableWhen condition, or None when it states none or several."""
    values = [
        TypedAnswerValue(key.replace("answer", "value", 1), value)
        for key, value in condition.items()
        if key.startswith("answer")
    ]
    return values[0] if len(values) == 1 else None


REFUSAL_REASONS = {
    "answer-unreadable": "its answer is not a valid value",
    "answer-type": "its answer has a type that does not fit the question",
    "answer-unordered": "its operator needs an order that its answer type does not have",
    "answer-incomplete": "its answer has no code or value to compare",
    "unit-code-without-system": "its unit has a code but no system",
    "quantity-comparator": "its quantity has a comparator",
    "unit-without-code": "its operator orders a quantity without a coded unit",
    "unit-not-listed": "its operator orders a quantity in a unit the question does not offer",
}


@dataclass(frozen=True)
class RefusedCondition:
    """An enableWhen condition the guide refuses, with its reasons in the order of REFUSAL_REASONS."""

    path: str
    link_id: Any
    question: Any
    reasons: tuple[str, ...]


def is_unreadable(value: TypedAnswerValue) -> bool:
    """Whether a date or time does not exist or states a fractional leap second, which the contracts reject."""
    return value.key in TEMPORAL_VALUE_KEYS and temporal_interval(value.key, value.value) is None


@dataclass(frozen=True)
class QuestionTypes:
    """What a condition on a question can name."""

    # The value types of its answers.
    values: frozenset[str]
    # The coded units an answer can have, or None when any is possible.
    units: frozenset[tuple[Any, Any]] | None = None


def question_types(item: dict[str, Any]) -> QuestionTypes | None:
    """What a condition on the item can name, or None for an item without answers."""
    values = item_value_types(item, CONDITION_TYPES)
    if values is None:
        return None
    # optionsOrString adds only unit text, so the coded units are still the listed ones.
    return QuestionTypes(values, None if other_units(item) == "optionsOrType" else listed_units(item))


def refusal_reasons(operator: Any, expected: TypedAnswerValue, question: QuestionTypes | None) -> tuple[str, ...]:
    """Why a condition is refused; `question` is None when it has no answers or is unknown."""
    if is_unreadable(expected):
        return ("answer-unreadable",)
    fitting = question.values if question else None
    if operator == "exists":
        fitting = frozenset({"valueBoolean"})
    member = {"valueCoding": "code", "valueQuantity": "value"}.get(expected.key)
    ordered = isinstance(operator, str) and operator in ORDER_OPERATORS
    unit = coded_unit(expected.value) if ordered and expected.key == "valueQuantity" else None
    applies = {
        "answer-type": fitting is not None and expected.key not in fitting,
        "answer-unordered": ordered and expected.key in UNORDERED_VALUE_KEYS,
        "answer-incomplete": member is not None and isinstance(expected.value, dict) and member not in expected.value,
        "unit-code-without-system": is_unknown_quantity(expected),
        "quantity-comparator": has_comparator(expected),
        "unit-without-code": unit is not None and not unit[1],
        "unit-not-listed": unit is not None
        and all(unit)
        and question is not None
        and question.units is not None
        and unit not in question.units,
    }
    return tuple(reason for reason, found in applies.items() if found)


def is_comparable(operator: Any, expected: TypedAnswerValue, question: QuestionTypes | None) -> bool:
    """Whether a condition has an outcome for some answer of the question."""
    if operator not in ("exists", "=", "!=", ">", "<", ">=", "<=") or refusal_reasons(operator, expected, question):
        return False
    if operator == "exists":
        return isinstance(expected.value, bool)
    if expected.key in NUMERIC_VALUE_KEYS:
        return decimal_value(expected.value) is not None
    if expected.key in TEMPORAL_VALUE_KEYS:
        return temporal_interval(expected.key, expected.value) is not None
    if expected.key == "valueCoding":
        return isinstance(expected.value, dict) and bool(expected.value.get("code"))
    if expected.key == "valueQuantity":
        return isinstance(expected.value, dict) and decimal_value(expected.value.get("value")) is not None
    return True


def stated_conditions(
    all_items: list[tuple[dict[str, Any], str]],
) -> Iterator[tuple[str, dict[str, Any], dict[str, Any], TypedAnswerValue, dict[str, Any] | None]]:
    """The path, item, condition, answer and question item of every condition with one answer, in document order."""
    questions: dict[str, dict[str, Any]] = {}
    for item, _ in all_items:
        if isinstance(item.get("linkId"), str):
            questions.setdefault(item["linkId"], item)
    for item, path in all_items:
        for index, condition in enumerate(item.get("enableWhen", [])):
            expected = condition_value(condition)
            if expected is not None:
                question = condition.get("question")
                named = questions.get(question) if isinstance(question, str) else None
                yield f"{path}.enableWhen[{index}]", item, condition, expected, named


def refused_conditions(all_items: list[tuple[dict[str, Any], str]]) -> list[RefusedCondition]:
    """The enableWhen conditions the guide refuses, in document order."""
    refused: list[RefusedCondition] = []
    for path, item, condition, expected, question in stated_conditions(all_items):
        reasons = refusal_reasons(condition.get("operator"), expected, question_types(question) if question else None)
        if reasons:
            refused.append(RefusedCondition(path, item.get("linkId"), condition.get("question"), reasons))
    return refused


def conditions_without_shared_unit(all_items: list[tuple[dict[str, Any], str]]) -> list[str]:
    """The paths of accepted order conditions whose quantity question also takes an answer in another unit or none."""
    return [
        path
        for path, _, condition, expected, question in stated_conditions(all_items)
        if question is not None
        and question.get("type") == "quantity"
        and expected.key == "valueQuantity"
        and condition.get("operator") in ORDER_OPERATORS
        and not refusal_reasons(condition.get("operator"), expected, question_types(question))
        and (other_units(question) != "optionsOnly" or listed_units(question) != {coded_unit(expected.value)})
    ]


def conditions_without_shared_type(all_items: list[tuple[dict[str, Any], str]]) -> list[str]:
    """The paths of accepted order conditions whose question also takes an answer of a type without an order to theirs."""
    paths = []
    for path, _, condition, expected, question in stated_conditions(all_items):
        types = question_types(question) if question else None
        operator = condition.get("operator")
        if types is None or not isinstance(operator, str) or operator not in ORDER_OPERATORS:
            continue
        if refusal_reasons(operator, expected, types):
            continue
        shared = NUMERIC_VALUE_KEYS if expected.key in NUMERIC_VALUE_KEYS else {expected.key}
        if types.values - shared:
            paths.append(path)
    return paths


QuestionSource = Callable[[str], "tuple[list[TypedAnswerValue], bool | None, QuestionTypes | None] | None"]


def evaluate_enable_when(item: dict[str, Any], source: QuestionSource) -> bool | None:
    """Evaluate the item's core enableWhen.

    `source` returns the answers of the question occurrence a condition reads,
    whether that occurrence is enabled, and what a condition on the question can
    name (None for an item without answers), or None when the condition has no
    occurrence to read. A disabled question counts
    as unanswered.
    """
    conditions = item.get("enableWhen", [])
    if not conditions:
        return True
    outcomes: list[bool | None] = []
    for condition in conditions:
        operator = condition.get("operator")
        expected = condition_value(condition)
        if expected is None:
            return None
        if operator == "exists":
            if expected.key != "valueBoolean" or not isinstance(expected.value, bool):
                return None
        elif operator not in {"=", "!=", ">", "<", ">=", "<="}:
            return None
        question = source(str(condition.get("question", "")))
        if question is None:
            outcomes.append(None)
            continue
        answers, enabled, types = question
        if types is not None and not is_comparable(operator, expected, types):
            outcomes.append(None)
            continue
        fitting = types.values if types else None
        if enabled is True:
            outcomes.append(condition_outcome(operator, expected, answers, fitting))
        elif enabled is False:
            outcomes.append(condition_outcome(operator, expected, [], fitting))
        else:
            # The outcome is known when it does not depend on whether the question is enabled.
            with_answers = condition_outcome(operator, expected, answers, fitting)
            without_answers = condition_outcome(operator, expected, [], fitting)
            outcomes.append(with_answers if with_answers == without_answers else None)
    behavior = item.get("enableBehavior", "all")
    return any_tristate(outcomes) if behavior == "any" else all_tristate(outcomes)


def cyclic_link_ids(items: Iterable[dict[str, Any]]) -> set[str]:
    """Return the linkIds whose enablement depends on itself, through conditions or enclosing items.

    A condition that has no outcome whatever its question's answers are never closes a cycle.
    """
    items = list(items)
    types = {item.get("linkId"): question_types(item) for item, _ in iter_items(items)}
    dependencies: dict[str, set[str]] = {}

    def has_outcome(condition: Any) -> bool:
        if not isinstance(condition, dict) or not isinstance(condition.get("question"), str):
            return False
        expected = condition_value(condition)
        question = types.get(condition["question"])
        return question is not None and expected is not None and is_comparable(condition.get("operator"), expected, question)

    def collect(entries: Iterable[dict[str, Any]], parent: str | None) -> None:
        for item in entries:
            link_id = item.get("linkId")
            if isinstance(link_id, str):
                bucket = dependencies.setdefault(link_id, set())
                bucket.update(
                    condition["question"]
                    for condition in item.get("enableWhen", [])
                    if has_outcome(condition)
                )
                if parent is not None:
                    bucket.add(parent)
            collect(item.get("item", []), link_id if isinstance(link_id, str) else parent)

    collect(items, None)
    cyclic: set[str] = set()
    for start in dependencies:
        visited: set[str] = set()
        pending = list(dependencies[start])
        while pending:
            current = pending.pop()
            if current == start:
                cyclic.add(start)
                break
            if current not in visited:
                visited.add(current)
                pending.extend(dependencies.get(current, ()))
    return cyclic


def omitted_key(container: str, link_id: Any) -> str:
    """The key of an occurrence the response omits: the quoted linkId keeps `a.item.b` apart from `b` within `a`."""
    return f"{container}.{json.dumps(link_id)}"


class ResponseOccurrences:
    """Every item occurrence of a response in document order, with the enablement enableWhen gives it.

    An occurrence exists for each Questionnaire item wherever the item can appear,
    also where the response omits it: once in every instance of an enclosing
    group, and once beneath every answer of an enclosing question, or once when
    that question has no answer. A question the response omits in one repetition
    is therefore an occurrence without answers in that repetition, and a
    condition reads that occurrence instead of another repetition's answers.
    Only the first of several response items for a non-repeating item counts as
    an occurrence that conditions read.
    """

    def __init__(self, questionnaire: dict[str, Any], response: dict[str, Any]) -> None:
        self.definitions: list[dict[str, Any]] = []
        self.parents: list[int | None] = []
        self.answers: list[list[TypedAnswerValue]] = []
        # Whether the response item carries any answer, with or without a value.
        self.answered: list[bool] = []
        self.by_link_id: dict[Any, list[int]] = {}
        self.by_path: dict[str, int] = {}
        self.cyclic = cyclic_link_ids(questionnaire.get("item", []))
        self.place(
            questionnaire.get("item", []),
            response.get("item", []),
            None,
            "QuestionnaireResponse.item",
            True,
        )
        self.states: dict[int, bool | None] = {}
        self.condition_states: dict[int, bool | None] = {}
        self.evaluating: set[int] = set()
        for index in range(len(self.definitions)):
            self.state(index)

    def place(
        self,
        definitions: Iterable[dict[str, Any]],
        responses: Any,
        parent: int | None,
        path: str,
        readable: bool,
    ) -> None:
        found: dict[Any, list[tuple[dict[str, Any], str]]] = {}
        for index, item in enumerate(responses if isinstance(responses, list) else []):
            if isinstance(item, dict):
                found.setdefault(item.get("linkId"), []).append((item, f"{path}[{index}]"))
        for definition in definitions:
            link_id = definition.get("linkId")
            entries = found.get(link_id, [])
            repeating_group = definition.get("type") == "group" and definition.get("repeats") is True
            instances: list[tuple[dict[str, Any] | None, str]] = list(entries) or [(None, omitted_key(path, link_id))]
            for position, (item, item_path) in enumerate(instances):
                self.add(definition, item, item_path, parent, readable and (repeating_group or position == 0))

    def add(
        self,
        definition: dict[str, Any],
        item: dict[str, Any] | None,
        path: str,
        parent: int | None,
        readable: bool,
    ) -> None:
        index = len(self.definitions)
        raw_answers = item.get("answer", []) if item is not None else []
        raw_answers = raw_answers if isinstance(raw_answers, list) else []
        self.definitions.append(definition)
        self.parents.append(parent)
        self.answers.append(answer_values(raw_answers))
        self.answered.append(bool(raw_answers))
        self.by_path[path] = index
        if readable:
            self.by_link_id.setdefault(definition.get("linkId"), []).append(index)
        children = definition.get("item", [])
        if not children:
            return
        if definition.get("type") == "group":
            self.place(children, item.get("item", []) if item is not None else [], index, f"{path}.item", readable)
        elif not raw_answers:
            self.place(children, [], index, f"{path}.answer.item", readable)
        else:
            for answer_index, answer in enumerate(raw_answers):
                self.place(
                    children,
                    answer.get("item", []) if isinstance(answer, dict) else [],
                    index,
                    f"{path}.answer[{answer_index}].item",
                    readable,
                )

    def is_descendant(self, candidate: int, occurrence: int) -> bool:
        parent = self.parents[candidate]
        while parent is not None:
            if parent == occurrence:
                return True
            parent = self.parents[parent]
        return False

    def source(self, link_id: str, occurrence: int) -> int | None:
        """Return the occurrence of `link_id` that a condition of `occurrence` reads.

        Follows FHIR R4 Questionnaire.item.enableWhen.question: the nearest
        occurrence on the ancestor axis, then on the preceding axis, then on the
        following axis. A condition never reads its own item.
        """
        if self.definitions[occurrence].get("linkId") == link_id:
            return None
        ancestor = self.parents[occurrence]
        while ancestor is not None:
            if self.definitions[ancestor].get("linkId") == link_id:
                return ancestor
            ancestor = self.parents[ancestor]
        candidates = self.by_link_id.get(link_id, [])
        preceding = [candidate for candidate in candidates if candidate < occurrence]
        if preceding:
            return preceding[-1]
        return next(
            (
                candidate
                for candidate in candidates
                if candidate > occurrence and not self.is_descendant(candidate, occurrence)
            ),
            None,
        )

    def dependencies(self, index: int) -> list[int]:
        """The occurrences whose enablement decides this one's: its enclosing item and the questions it reads."""
        parent = self.parents[index]
        needed = [] if parent is None else [parent]
        definition = self.definitions[index]
        if definition.get("linkId") not in self.cyclic:
            for condition in definition.get("enableWhen", []):
                source = self.source(str(condition.get("question", "")), index)
                if source is not None:
                    needed.append(source)
        return needed

    def state(self, index: int) -> bool | None:
        """Whether the occurrence is enabled, by its enclosing items and its own enablement.

        Uses its own stack, so a long chain of conditions cannot exceed the recursion limit.
        """
        pending = [index]
        while pending:
            current = pending[-1]
            if current in self.states:
                pending.pop()
                continue
            if current not in self.evaluating:
                self.evaluating.add(current)
                needed = [
                    dependency for dependency in self.dependencies(current)
                    if dependency not in self.states and dependency not in self.evaluating
                ]
                if needed:
                    pending.extend(needed)
                    continue
            self.states[current] = self.evaluate(current)
            self.evaluating.discard(current)
            pending.pop()
        return self.states[index]

    def evaluate(self, index: int) -> bool | None:
        """The enablement of an occurrence whose dependencies are evaluated; one still open is a cycle and unknown."""
        parent = self.parents[index]
        enclosing = True if parent is None else self.states.get(parent)
        definition = self.definitions[index]
        if (
            parent is not None
            and self.definitions[parent].get("type") != "group"
            and not self.answered[parent]
            and definition.get("type") != "display"
        ):
            # An item beneath a question belongs to one of its answers; a display annotates the question itself.
            self.condition_states[index] = False
            return False
        if definition.get("linkId") in self.cyclic:
            # An item that depends on itself has no enablement of its own.
            self.condition_states[index] = None
            return all_tristate([enclosing, None])
        condition = evaluate_enable_when(definition, lambda link_id: self.read(link_id, index))
        self.condition_states[index] = condition
        # FHIRPath enablement is not evaluated here, so such an item is an unknown source.
        own = None if extensions(definition, ENABLE_EXPRESSION) else condition
        return all_tristate([enclosing, own])

    def read(
        self, link_id: str, occurrence: int
    ) -> tuple[list[TypedAnswerValue], bool | None, frozenset[str]] | None:
        source = self.source(link_id, occurrence)
        if source is None:
            return None
        return self.answers[source], self.states.get(source), question_types(self.definitions[source])

    def condition_state(self, path: str) -> bool | None:
        """The outcome of the occurrence's own enablement at a response path, or at the key of an omitted one.

        This is its core enableWhen, or False for an item beneath a question without an answer.
        """
        index = self.by_path.get(path)
        return None if index is None else self.condition_states.get(index)


class ValueSetResolver:
    """Decides membership in the ValueSets a Questionnaire contains and in supplied ones."""

    def __init__(self, value_sets: Sequence[dict[str, Any]], questionnaire: dict[str, Any] | None = None) -> None:
        self._questionnaire = questionnaire or {}
        self._resources: dict[str, dict[str, Any]] = {}
        for value_set in value_sets:
            if value_set.get("resourceType") != "ValueSet" or not value_set.get("url"):
                continue
            url = value_set["url"]
            self._resources[url] = value_set
            if value_set.get("version"):
                self._resources[f"{url}|{value_set['version']}"] = value_set

    def contains(self, canonical: Any, coding: Any) -> bool | None:
        """Whether the ValueSet has the coding; None when it is unavailable, ambiguous or not enumerable."""
        if not isinstance(canonical, str):
            return None
        contained = [value_set for _, value_set in resolve_value_set(self._questionnaire, canonical)]
        # A supplied ValueSet decides when the canonical names several contained ones or one that enumerates nothing.
        named = contained if len(contained) == 1 else []
        value_sets = [value_set for value_set in (*named, self._resources.get(canonical)) if value_set is not None]
        if not value_sets:
            return None
        key = coding_key(coding)
        if key is None:
            return False
        memberships = (self._membership(value_set, key) for value_set in value_sets)
        return next((membership for membership in memberships if membership is not None), None)

    @staticmethod
    def _membership(value_set: dict[str, Any], key: tuple[Any, Any, Any]) -> bool | None:
        expansion = value_set.get("expansion")
        if isinstance(expansion, dict):
            contains = expansion.get("contains", [])
            if not isinstance(contains, list):
                return None

            expanded_codes: set[tuple[Any, Any]] = set()
            selectable_codes: set[tuple[Any, Any]] = set()

            def collect(entries: list[Any]) -> None:
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    if entry.get("system") is not None and entry.get("code") is not None:
                        expanded_codes.add((entry.get("system"), entry.get("code")))
                        if entry.get("abstract") is not True:
                            selectable_codes.add((entry.get("system"), entry.get("code")))
                    nested = entry.get("contains")
                    if isinstance(nested, list):
                        collect(nested)

            collect(contains)
            if (key[0], key[2]) in expanded_codes:
                # An abstract entry is a heading that cannot be selected; the total still counts its code.
                return (key[0], key[2]) in selectable_codes

            limited = any(
                isinstance(parameter, dict)
                and parameter.get("name") == "limitedExpansion"
                and parameter.get("valueBoolean") is True
                for parameter in expansion.get("parameter", [])
            )
            offset = expansion.get("offset")
            offset_is_zero = offset is None or (
                isinstance(offset, int)
                and not isinstance(offset, bool)
                and offset == 0
            )
            total = expansion.get("total")
            complete = (
                not limited
                and offset_is_zero
                and ("contains" in expansion or total == 0)
                and (
                    total is None
                    or (
                        isinstance(total, int)
                        and not isinstance(total, bool)
                        and total == len(expanded_codes)
                    )
                )
            )
            if complete:
                return False

        compose = value_set.get("compose", {})
        includes = compose.get("include", [])
        # Without a complete expansion or an include, nothing lists the codes.
        unresolved = not includes or bool(compose.get("exclude"))
        for include in includes:
            if include.get("filter") or include.get("valueSet"):
                unresolved = True
                continue
            if include.get("system") != key[0]:
                continue
            concepts = include.get("concept")
            if concepts is None:
                unresolved = True
                continue
            if any(concept.get("code") == key[2] for concept in concepts):
                return True
        return None if unresolved else False


def selected_inline_option(
    item: dict[str, Any], value: TypedAnswerValue
) -> dict[str, Any] | None:
    for option in item.get("answerOption", []):
        candidate_key, candidate = next(
            ((key, option[key]) for key in option if key.startswith("value")),
            (None, None),
        )
        if (
            candidate_key == value.key
            and equal_typed_values(
                value, TypedAnswerValue(candidate_key, candidate)
            )
            is True
        ):
            return option
    return None


def validate_answer_constraints(
    definition: dict[str, Any],
    answers: list[dict[str, Any]],
    path: str,
    resolver: ValueSetResolver,
    issues: list[Issue],
    *,
    enforce_minimum_occurs: bool,
    enforce_maximum_occurs: bool,
) -> None:
    expected_types = item_value_types(definition, ANSWER_TYPES) or frozenset()
    selected_options: list[dict[str, Any]] = []
    for index, answer in enumerate(answers):
        answer_path = f"{path}.answer[{index}]"
        value_key, value = answer_value(answer)
        if value_key not in expected_types:
            issues.append(Issue("pair-answer-type", answer_path, f"Expected one of {sorted(expected_types)}, found {value_key!r}"))
            continue
        if value_key == "valueDecimal" and decimal_value(value) is None:
            issues.append(Issue("pair-answer-number", answer_path, "Decimal answer must be finite"))
            continue
        if (
            value_key in {"valueDate", "valueDateTime", "valueTime"}
            and temporal_interval(value_key, value) is None
        ):
            issues.append(
                Issue(
                    "pair-answer-temporal",
                    answer_path,
                    "Temporal answer is invalid or uses a fractional leap second",
                )
            )
            continue
        if (
            value_key == "valueQuantity"
            and (
                not isinstance(value, dict)
                or decimal_value(value.get("value")) is None
            )
        ):
            issues.append(Issue("pair-answer-number", answer_path, "Quantity answer must carry a finite numeric value"))
            continue
        options = definition.get("answerOption", [])
        option = None
        if options and value_key in {"valueCoding", "valueString", "valueInteger", "valueDate", "valueTime"}:
            option = selected_inline_option(
                definition, TypedAnswerValue(value_key, value)
            )
            if option is None and not (definition.get("type") == "open-choice" and value_key == "valueString"):
                issues.append(Issue("pair-inline-option", answer_path, "Answer is not one of the inline options"))
            elif option is not None:
                selected_options.append(option)
        answer_value_set = definition.get("answerValueSet")
        if answer_value_set and value_key == "valueCoding":
            membership = resolver.contains(answer_value_set, value)
            if membership is None:
                issues.append(Issue("pair-valueset-unresolved", answer_path, f"Cannot resolve and deterministically expand {answer_value_set!r}"))
            elif not membership:
                issues.append(Issue("pair-valueset-membership", answer_path, "Coded answer is not in the referenced ValueSet"))

        if value_key in {"valueString", "valueUri"}:
            _, minimum_length = first_extension_value(definition, MIN_LENGTH)
            maximum_length = definition.get("maxLength")
            # The minimum of an open choice applies to its free text, not to a listed option.
            if isinstance(minimum_length, int) and option is None and len(value) < minimum_length:
                issues.append(Issue("pair-answer-length", answer_path, "Answer is shorter than minLength"))
            if isinstance(maximum_length, int) and len(value) > maximum_length:
                issues.append(Issue("pair-answer-length", answer_path, "Answer exceeds maxLength"))

        if value_key == "valueDecimal":
            _, places = first_extension_value(definition, MAX_DECIMAL_PLACES)
            if isinstance(places, int):
                decimal = decimal_value(value)
                assert decimal is not None
                actual_places = max(0, -decimal.as_tuple().exponent)
                if actual_places > places:
                    issues.append(Issue("pair-answer-decimal-places", answer_path, "Answer exceeds maxDecimalPlaces"))

        for url, operator, rule in (
            (MIN_VALUE, "minimum", "pair-answer-value-bound"),
            (MAX_VALUE, "maximum", "pair-answer-value-bound"),
            (MIN_QUANTITY, "minimum", "pair-answer-quantity-bound"),
            (MAX_QUANTITY, "maximum", "pair-answer-quantity-bound"),
        ):
            bound_key, bound = first_extension_value(definition, url)
            if bound_key is None:
                continue
            if bound_key != value_key:
                valid = None
            elif operator == "minimum":
                valid = compare_bound_values(bound, value, value_key=value_key)
            else:
                valid = compare_bound_values(value, bound, value_key=value_key)
            if valid is not True:
                issues.append(Issue(rule, answer_path, f"Answer violates the {operator} bound or uses an incomparable unit"))

        if value_key == "valueQuantity" and isinstance(value, dict):
            units = listed_units(definition)
            other_unit = allows_other_unit(definition, value)
            if units is not None and coded_unit(value) not in units and not other_unit:
                issues.append(Issue("pair-answer-unit", answer_path, "Quantity unit is not one of unitOption"))
            _, unit_value_set = first_extension_value(definition, UNIT_VALUE_SET)
            if isinstance(unit_value_set, str) and not other_unit:
                unit_coding = {"system": value.get("system"), "code": value.get("code")}
                membership = resolver.contains(unit_value_set, unit_coding)
                if membership is not True:
                    rule = "pair-valueset-unresolved" if membership is None else "pair-answer-unit"
                    issues.append(Issue(rule, answer_path, "Quantity unit is not certified by unitValueSet"))

        if value_key == "valueAttachment" and isinstance(value, dict):
            allowed_types = {extension_value(extension)[1] for extension in extensions(definition, MIME_TYPE)}
            if allowed_types and value.get("contentType") not in allowed_types:
                issues.append(Issue("pair-answer-attachment", answer_path, "Attachment contentType is not allowed"))
            _, maximum_size = first_extension_value(definition, MAX_SIZE)
            size = value.get("size")
            if maximum_size is not None and (not isinstance(size, int) or Decimal(size) > Decimal(str(maximum_size))):
                issues.append(Issue("pair-answer-attachment", answer_path, "Attachment exceeds maxSize or does not declare size"))

    exclusive = [
        option
        for option in selected_options
        if any(extension_value(extension) == ("valueBoolean", True) for extension in extensions(option, OPTION_EXCLUSIVE))
    ]
    if exclusive and len(answers) > 1:
        issues.append(Issue("pair-option-exclusive", path, "An exclusive option cannot be combined with another answer"))

    if definition.get("repeats") is not True and len(answers) > 1:
        issues.append(Issue("pair-repeats", path, "Non-repeating item has multiple answers"))
    _, minimum_occurs = first_extension_value(definition, MIN_OCCURS)
    _, maximum_occurs = first_extension_value(definition, MAX_OCCURS)
    if (
        enforce_minimum_occurs
        and isinstance(minimum_occurs, int)
        and len(answers) < minimum_occurs
    ):
        issues.append(Issue("pair-answer-occurrence", path, "Answer count is below minOccurs"))
    if (
        enforce_maximum_occurs
        and isinstance(maximum_occurs, int)
        and len(answers) > maximum_occurs
    ):
        issues.append(Issue("pair-answer-occurrence", path, "Answer count exceeds maxOccurs"))


def reference_resource_type(
    reference: Any, containing_resource: dict[str, Any]
) -> str | None:
    """Return a Reference target type when it is explicit or locally resolvable."""
    if not isinstance(reference, dict):
        return None
    declared_type = reference.get("type")
    declared_resource_type: str | None = None
    if isinstance(declared_type, str):
        if re.fullmatch(r"[A-Z][A-Za-z0-9]*", declared_type):
            declared_resource_type = declared_type
        else:
            canonical_prefix = "http://hl7.org/fhir/StructureDefinition/"
            if declared_type.startswith(canonical_prefix):
                candidate = declared_type[len(canonical_prefix) :]
                if re.fullmatch(r"[A-Z][A-Za-z0-9]*", candidate):
                    declared_resource_type = candidate
    if "type" in reference and declared_resource_type is None:
        # R4 Reference.type names a resource by its relative resource code or by
        # the canonical core StructureDefinition URL. An arbitrary URI whose
        # final path segment happens to look like a resource type proves nothing.
        return None

    literal = reference.get("reference")
    if not isinstance(literal, str) or not literal:
        return declared_resource_type
    literal_resource_type: str | None = None
    if literal.startswith("#"):
        contained_id = literal[1:]
        matches = [
            resource
            for resource in containing_resource.get("contained", [])
            if isinstance(resource, dict) and resource.get("id") == contained_id
        ]
        if len(matches) == 1 and isinstance(matches[0].get("resourceType"), str):
            literal_resource_type = matches[0]["resourceType"]
    else:
        match = re.search(
            r"(?:^|/)([A-Z][A-Za-z0-9]*)/[^/?#]+(?:/_history/[^/?#]+)?$",
            literal,
        )
        literal_resource_type = match.group(1) if match else None

    if (
        declared_resource_type is not None
        and literal_resource_type is not None
        and declared_resource_type != literal_resource_type
    ):
        return None
    return declared_resource_type or literal_resource_type


def validate_pair(
    questionnaire: dict[str, Any],
    response: dict[str, Any],
    value_sets: Sequence[dict[str, Any]] = (),
) -> list[Issue]:
    issues = validate_questionnaire(questionnaire, value_sets) + validate_response(response)
    expected_canonical = f"{questionnaire.get('url', '')}|{questionnaire.get('version', '')}"
    if response.get("questionnaire") != expected_canonical:
        issues.append(Issue("pair-questionnaire-canonical", "QuestionnaireResponse.questionnaire", f"Expected exact canonical {expected_canonical!r}"))
    subject = response.get("subject")
    admitted_subject_types = questionnaire.get("subjectType", [])
    if admitted_subject_types != ["Patient"]:
        issues.append(
            Issue(
                "pair-subject-type",
                "Questionnaire.subjectType",
                "Questionnaire.subjectType must be exactly ['Patient']",
            )
        )
    elif subject is not None:
        actual_subject_type = reference_resource_type(subject, response)
        if actual_subject_type not in admitted_subject_types:
            issues.append(
                Issue(
                    "pair-subject-type",
                    "QuestionnaireResponse.subject",
                    "QuestionnaireResponse.subject must target one of "
                    f"Questionnaire.subjectType {sorted(admitted_subject_types)!r}; "
                    f"found {actual_subject_type!r}",
                )
            )
    language = response.get("language")
    if isinstance(language, str) and language and language.lower() not in offered_languages(questionnaire):
        issues.append(
            Issue(
                "pair-response-language",
                "QuestionnaireResponse.language",
                f"Language {language!r} is neither the Questionnaire's base language nor one of its translations",
            )
        )
    if response.get("status") == "entered-in-error":
        issues.append(Issue("pair-response-entered-in-error", "QuestionnaireResponse.status", "An entered-in-error response must not be accepted as answer data"))

    definitions = {item.get("linkId"): item for item, _ in iter_items(questionnaire.get("item", [])) if item.get("linkId")}
    response_occurrences = ResponseOccurrences(questionnaire, response)
    resolver = ValueSetResolver(value_sets, questionnaire)
    completed = response.get("status") in COMPLETED_STATUSES

    def check_container(
        expected_items: list[dict[str, Any]],
        actual_items: list[dict[str, Any]],
        path: str,
        key: str | None = None,
    ) -> None:
        # Below an omitted group, the reported path differs from the key of its occurrences.
        key = path if key is None else key
        expected = {item.get("linkId"): item for item in expected_items}
        actual_by_link: dict[str, list[tuple[dict[str, Any], str]]] = {}
        for index, actual in enumerate(actual_items):
            actual_path = f"{path}[{index}]"
            link_id = actual.get("linkId")
            if link_id not in expected:
                rule = "pair-item-misplaced" if link_id in definitions else "pair-item-unknown"
                issues.append(Issue(rule, f"{actual_path}.linkId", f"Item {link_id!r} is not valid at this location"))
                continue
            actual_by_link.setdefault(link_id, []).append((actual, actual_path))

        for link_id, occurrences in actual_by_link.items():
            definition = expected[link_id]
            is_repeating_group = (
                definition.get("type") == "group"
                and definition.get("repeats") is True
            )
            if len(occurrences) > 1 and not is_repeating_group:
                issues.append(Issue("pair-item-duplicate", path, f"Item {link_id!r} appears more than once in one response context"))

        for link_id, definition in expected.items():
            present = actual_by_link.get(link_id, [])
            # Every instance of an item in one container reads the same question
            # occurrences, so the first instance, or the omitted one, decides.
            enabled = response_occurrences.condition_state(
                present[0][1] if present else omitted_key(key, link_id)
            )
            has_expression_enablement = bool(extensions(definition, ENABLE_EXPRESSION))
            if has_expression_enablement and completed:
                issues.append(Issue("pair-expression-engine-required", path, f"Completed response requires FHIRPath enablement evaluation for {link_id!r}"))
            if enabled is None and completed:
                issues.append(Issue("pair-enable-evaluation", path, f"Cannot evaluate enableWhen for {link_id!r}"))
            item_type = definition.get("type")
            _, minimum_occurs = first_extension_value(definition, MIN_OCCURS)
            _, maximum_occurs = first_extension_value(definition, MAX_OCCURS)
            if item_type == "group" and definition.get("repeats") is True:
                if (
                    completed
                    and enabled is True
                    and isinstance(minimum_occurs, int)
                    and len(present) < minimum_occurs
                ):
                    issues.append(Issue("pair-answer-occurrence", path, f"Group {link_id!r} occurrence count is below minOccurs"))
                if (
                    enabled is True
                    and isinstance(maximum_occurs, int)
                    and len(present) > maximum_occurs
                ):
                    issues.append(Issue("pair-answer-occurrence", path, f"Group {link_id!r} occurrence count exceeds maxOccurs"))
            elif (
                completed
                and item_type in ANSWER_TYPES
                and isinstance(minimum_occurs, int)
                and minimum_occurs > 0
                and not present
                and enabled is True
            ):
                issues.append(Issue("pair-answer-occurrence", path, f"Answer count for {link_id!r} is below minOccurs"))
            if enabled is False and present:
                issues.append(Issue("pair-item-disabled", present[0][1], f"Disabled item {link_id!r} must not be present"))
            if completed and definition.get("required") is True and enabled is True and not present:
                issues.append(Issue("pair-required-item", path, f"Required enabled item {link_id!r} is missing"))

            for actual, actual_path in present:
                text = actual.get("text")
                if text is not None and text != definition.get("text"):
                    issues.append(
                        Issue(
                            "pair-item-text",
                            f"{actual_path}.text",
                            f"Text for {link_id!r} must be omitted or equal the base Questionnaire text",
                        )
                    )
                answers = actual.get("answer", [])
                if item_type in {"group", "display"} and answers:
                    issues.append(Issue("pair-answer-type", f"{actual_path}.answer", f"{item_type} items cannot have answers"))
                elif item_type in ANSWER_TYPES:
                    validate_answer_constraints(
                        definition,
                        answers,
                        actual_path,
                        resolver,
                        issues,
                        enforce_minimum_occurs=completed and enabled is True,
                        enforce_maximum_occurs=enabled is True,
                    )
                    if completed and definition.get("required") is True and enabled is True and not answers:
                        issues.append(Issue("pair-required-item", actual_path, f"Required enabled item {link_id!r} has no answer"))
                if actual.get("item") and item_type != "group":
                    issues.append(Issue("pair-item-nesting", f"{actual_path}.item", "Children of a question belong beneath the answer that supplies their context"))
                if item_type == "group":
                    check_container(
                        definition.get("item", []),
                        actual.get("item", []),
                        f"{actual_path}.item",
                    )
                else:
                    for answer_index, answer in enumerate(answers):
                        check_container(
                            definition.get("item", []),
                            answer.get("item", []) if isinstance(answer, dict) else [],
                            f"{actual_path}.answer[{answer_index}].item",
                        )

                for constraint in extensions(definition, TARGET_CONSTRAINT):
                    if not completed or enabled is not True:
                        continue
                    parts = {part.get("url"): part for part in constraint.get("extension", []) if isinstance(part, dict)}
                    severity = parts.get("severity", {}).get("valueCode", "error")
                    key = parts.get("key", {}).get("valueId", "targetConstraint")
                    issues.append(
                        Issue(
                            "pair-expression-engine-required",
                            actual_path,
                            f"FHIRPath engine must evaluate target constraint {key!r}",
                            "warning" if severity == "warning" else "error",
                        )
                    )

            # A group is structural, so omitting the group does not make enabled,
            # required descendants optional in a completed response.  Question
            # children are different: they exist in an answer context and cannot be
            # required until that answer context exists.
            if (
                completed
                and enabled is True
                and definition.get("type") == "group"
                and definition.get("repeats") is not True
                and not present
            ):
                check_container(
                    definition.get("item", []),
                    [],
                    f"{path}.{link_id}.item",
                    f"{omitted_key(key, link_id)}.item",
                )

    check_container(
        questionnaire.get("item", []),
        response.get("item", []),
        "QuestionnaireResponse.item",
    )
    for constraint in extensions(questionnaire, TARGET_CONSTRAINT):
        if not completed:
            continue
        parts = {part.get("url"): part for part in constraint.get("extension", []) if isinstance(part, dict)}
        severity = parts.get("severity", {}).get("valueCode", "error")
        key = parts.get("key", {}).get("valueId", "targetConstraint")
        issues.append(
            Issue(
                "pair-expression-engine-required",
                "QuestionnaireResponse",
                f"FHIRPath engine must evaluate root target constraint {key!r}",
                "warning" if severity == "warning" else "error",
            )
        )
    return sorted(set(issues))


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = strict_json_loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise ValueError(f"Cannot read {path}: {error}") from error
    if not isinstance(value, dict):
        raise ValueError(f"{path} does not contain one FHIR resource object")
    return value


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questionnaire", required=True, type=Path)
    parser.add_argument("--response", type=Path)
    parser.add_argument("--value-set", action="append", default=[], type=Path)
    parser.add_argument("--json", action="store_true", dest="json_output", help="emit a JSON report")
    arguments = parser.parse_args(argv)
    try:
        questionnaire = load_json(arguments.questionnaire)
        response = load_json(arguments.response) if arguments.response else None
        value_sets = [load_json(path) for path in arguments.value_set]
    except ValueError as error:
        parser.error(str(error))

    issues = (
        validate_pair(questionnaire, response, value_sets)
        if response is not None
        else validate_questionnaire(questionnaire, value_sets)
    )
    if arguments.json_output:
        print(json.dumps({"valid": not any(issue.severity == "error" for issue in issues), "issues": [asdict(issue) for issue in issues]}, indent=2, sort_keys=True))
    elif issues:
        for issue in issues:
            print(f"{issue.severity.upper()} {issue.rule} {issue.path}: {issue.message}")
    else:
        print("Questionnaire validation passed")
    return int(any(issue.severity == "error" for issue in issues))


if __name__ == "__main__":
    raise SystemExit(main())
