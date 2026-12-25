#!/usr/bin/env python3
#
# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT
#
"""Render the Questionnaire authoring catalog from the Questionnaire guide's profiles.

catalog/questionnaire-authoring.json states as data what the GroveQuestionnaire and
GroveQuestionnaireResponse profiles allow, so editors, renderers and servers read the
rules instead of copying them. Its parts have three sources:

- the FSH of the Questionnaire guide: every named extension slice the two profiles
  add or constrain, with its location, cardinality and Must Support flag; every
  invariant; and the item types an extension or element is limited to, read from the
  invariants that state the limit;
- the pinned FHIR packages the guide depends on: the slices the profiles inherit
  from SDC, and the value types of every extension;
- the catalog itself, for the rules the guide states only in prose: item types and
  their answer types, answer option value types, enableWhen operators and answer
  types, observationExtract values, and refused extensions. The Python reference
  validator reads or is tested against these sections.

Without --packages, the package-derived fields are taken from the committed catalog
and only the FSH-derived fields are verified.

Usage:
  Scripts/render-questionnaire-authoring.py --packages DIR          # write
  Scripts/render-questionnaire-authoring.py --check [--packages DIR]  # verify
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog/questionnaire-authoring.json"
GUIDE = ROOT / "questionnaire"
DEFAULT_PACKAGES = ROOT / ".build/fhir-home/.fhir/packages"
CANONICAL = "https://grovealliance.org/fhir/questionnaire"

# Sections stated only in prose; the renderer keeps them as committed.
AUTHORED = ("itemTypes", "answerOptionValueTypes", "enableWhen", "observationExtract", "refusedExtensions")
# Generated fields that come from the FHIR packages rather than the FSH.
PACKAGE_FIELDS = ("valueTypes", "parts", "binding", "contextInvariants")

RESOURCE_TYPES = {"grove-questionnaire": "Questionnaire", "grove-questionnaire-response": "QuestionnaireResponse"}
SDC_PARENTS = {
    "grove-questionnaire": "sdc-questionnaire",
    "grove-questionnaire-response": "sdc-questionnaireresponse",
}


class RenderError(ValueError):
    """The FSH or a package has a shape this renderer does not read."""


def fsh_string(text: str) -> str:
    """Unescape one FSH string literal body."""
    return re.sub(r"\\(.)", lambda match: match.group(1), text)


def read_aliases(path: Path) -> dict[str, str]:
    aliases = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"Alias: (\$\w+) = (\S+)", line.strip())
        if match:
            aliases[match.group(1)] = match.group(2)
    return aliases


def blocks(path: Path) -> list[tuple[str, str, list[str]]]:
    """Split an FSH file into (keyword, name, lines) blocks; rule continuations are joined.

    A RuleSet, Mapping, Logical or Resource block is refused: its rules would otherwise be
    attributed to the preceding profile.
    """
    result: list[tuple[str, str, list[str]]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("//") or not line.strip():
            continue
        if re.match(r"(RuleSet|Mapping|Logical|Resource): ", line):
            raise RenderError(f"{path.name}: unread FSH block {line!r}")
        header = re.fullmatch(r"(Invariant|Profile|Extension|Alias|Instance|ValueSet|CodeSystem): (.+)", line)
        if header:
            result.append((header.group(1), header.group(2).strip(), []))
        elif result:
            lines = result[-1][2]
            if line.startswith("    ") and lines:
                lines[-1] += " " + line.strip()
            else:
                lines.append(line.strip())
    return result


def keyword(lines: list[str], name: str) -> str | None:
    for line in lines:
        if line.startswith(f"{name}: "):
            return line[len(name) + 2 :]
    return None


def read_invariants(path: Path) -> list[dict[str, Any]]:
    invariants = []
    for kind, key, lines in blocks(path):
        if kind != "Invariant":
            continue
        human = re.fullmatch(r'"(.*)"', keyword(lines, "Description") or "")
        expression = re.fullmatch(r'"(.*)"', keyword(lines, "Expression") or "")
        severity = keyword(lines, "Severity")
        if not human or not expression or severity not in {"#error", "#warning"}:
            raise RenderError(f"invariant {key} lacks a description, severity or expression")
        invariants.append(
            {
                "key": key,
                "severity": severity[1:],
                "human": fsh_string(human.group(1)),
                "expression": fsh_string(expression.group(1)),
            }
        )
    return invariants


def location_of(resource_type: str, path: str) -> str:
    """The element a slice on `path` (ending in `extension`) extends."""
    if path == "extension":
        return resource_type
    if not path.endswith(".extension"):
        raise RenderError(f"not an extension path: {path}")
    return f"{resource_type}.{path[: -len('.extension')]}"


def split_url(reference: str) -> tuple[str, str | None]:
    url, _, version = reference.partition("|")
    return url, version or None


def read_local_extensions(path: Path) -> dict[str, dict[str, Any]]:
    """Grove's own extensions by FSH name: URL and parts with their value types."""
    extensions: dict[str, dict[str, Any]] = {}
    for kind, name, lines in blocks(path):
        if kind != "Extension":
            continue
        identifier = keyword(lines, "Id")
        parts: dict[str, dict[str, Any]] = {}
        for line in lines:
            contains = re.fullmatch(r"\* extension contains (.+)", line)
            if contains:
                for entry in contains.group(1).split(" and "):
                    match = re.fullmatch(r"(\w+) (\d+)\.\.(\d+|\*)(?: MS)?", entry.strip())
                    if not match:
                        raise RenderError(f"{name}: unreadable part {entry!r}")
                    parts[match.group(1)] = {"name": match.group(1), "min": int(match.group(2)), "max": match.group(3)}
            typed = re.fullmatch(r"\* extension\[(\w+)\]\.value\[x\] only (\w+)", line)
            if typed:
                parts[typed.group(1)]["valueTypes"] = [typed.group(2)]
        extensions[name] = {
            "url": f"{CANONICAL}/StructureDefinition/{identifier}",
            "parts": [
                {"name": part["name"], "min": part["min"], "max": part["max"], "valueTypes": part["valueTypes"]}
                for part in parts.values()
            ],
        }
    return extensions


RULE_PATH = r"(?P<path>[A-Za-z][\w.\[\]-]*)"


def fsh_value(text: str, aliases: dict[str, str]) -> Any:
    """A fixed value as FSH writes it: an alias, a #code, a "string", or a boolean."""
    if text.startswith("$"):
        if text not in aliases:
            raise RenderError(f"unknown alias {text}")
        return aliases[text]
    if text.startswith("#"):
        return text[1:]
    if re.fullmatch(r'".*"', text):
        return fsh_string(text[1:-1])
    if text in {"true", "false"}:
        return text == "true"
    raise RenderError(f"unread fixed value {text!r}")


def read_element_rule(line: str, aliases: dict[str, str]) -> tuple[str, dict[str, Any]] | None:
    """The FSH path and what one rule states about it; None for a rule this renderer does not read."""
    for pattern, read in (
        (rf"\* {RULE_PATH} (?P<min>\d+)\.\.(?P<max>\d+|\*)(?P<ms> MS)?", lambda m: {"min": int(m["min"]), "max": m["max"], **({"mustSupport": True} if m["ms"] else {})}),
        (rf"\* {RULE_PATH} MS", lambda m: {"mustSupport": True}),
        (rf"\* {RULE_PATH} = (?P<value>.+?)(?P<exactly> \(exactly\))?", lambda m: {("fixedValue" if m["exactly"] else "patternValue"): fsh_value(m["value"], aliases)}),
        (rf"\* {RULE_PATH} from (?P<set>\S+) \((?P<strength>required|extensible|preferred|example)\)", lambda m: {"binding": {"strength": m["strength"], "valueSet": aliases.get(m["set"], m["set"])}}),
        (rf"\* {RULE_PATH} only (?P<types>.+)", lambda m: {"types": m["types"].split(" or ")}),
        (rf"\* {RULE_PATH} \^short = \".*\"", lambda m: {}),
    ):
        match = re.fullmatch(pattern, line)
        if match and " contains " not in line:
            return match["path"], read(match)
    return None


def read_profiles(path: Path, aliases: dict[str, str], local: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Every profile's own slices and the constraints it places on inherited slices."""
    profiles = {}
    for kind, name, lines in blocks(path):
        if kind != "Profile":
            continue
        identifier = keyword(lines, "Id")
        resource_type = RESOURCE_TYPES[identifier]
        own: list[dict[str, Any]] = []
        constrained: dict[tuple[str, str], dict[str, Any]] = {}
        element_rules: dict[str, dict[str, Any]] = {}
        obeys: list[str] = []
        for line in lines:
            match = re.fullmatch(r"\* obeys (.+)", line)
            if match:
                obeys += [key.strip() for key in match.group(1).split(" and ")]
                continue
            match = re.fullmatch(r"\* ((?:[\w]+\.)*extension) contains (.+)", line)
            if match:
                location = location_of(resource_type, match.group(1))
                for entry in match.group(2).split(" and "):
                    slice_match = re.fullmatch(
                        r"(\$?\w+) named (\w+) (\d+)\.\.(\d+|\*)( MS)?", entry.strip()
                    )
                    if not slice_match:
                        raise RenderError(f"{name}: unreadable slice {entry!r}")
                    reference, slice_name, minimum, maximum, must_support = slice_match.groups()
                    if reference.startswith("$"):
                        if reference not in aliases:
                            raise RenderError(f"{name}: unknown alias {reference}")
                        (url, canonical_version), parts = split_url(aliases[reference]), None
                    elif reference in local:
                        url, canonical_version, parts = local[reference]["url"], None, local[reference]["parts"]
                    else:
                        raise RenderError(f"{name}: unknown extension {reference}")
                    own.append(
                        {
                            "id": slice_name,
                            "url": url,
                            "canonicalVersion": canonical_version,
                            "location": location,
                            "min": int(minimum),
                            "max": maximum,
                            "mustSupport": bool(must_support),
                            "localParts": parts,
                        }
                    )
                continue
            match = re.fullmatch(r"\* ((?:[\w]+\.)*extension)\[(\w+)\]\.value\[x\] only (\w+(?: or \w+)*)", line)
            if match:
                path_text, slice_name, types = match.groups()
                rule = constrained.setdefault((location_of(resource_type, path_text), slice_name), {})
                rule["valueTypes"] = types.split(" or ")
                continue
            match = re.fullmatch(r"\* ((?:[\w]+\.)*extension)\[(\w+)\](?: (\d+)\.\.(\d+|\*))?( MS)?", line)
            if match:
                path_text, slice_name, minimum, maximum, must_support = match.groups()
                rule = constrained.setdefault((location_of(resource_type, path_text), slice_name), {})
                if minimum is not None:
                    rule["min"], rule["max"] = int(minimum), maximum
                if must_support:
                    rule["mustSupport"] = True
                continue
            if not line.startswith("* "):
                continue
            if line.startswith("* insert "):
                raise RenderError(f"{name}: unread rule set insertion {line!r}")
            element_rule = read_element_rule(line, aliases)
            if element_rule is None:
                raise RenderError(f"{name}: unread rule {line!r}")
            rule_path, stated = element_rule
            if stated:
                entry = element_rules.setdefault(rule_path, {"r4Path": f"{resource_type}.{rule_path}"})
                entry.update(stated)
        profiles[identifier] = {
            "resourceType": resource_type,
            "own": own,
            "constrained": constrained,
            "obeys": obeys,
            "elementRules": list(element_rules.values()),
        }
    return profiles


TYPE_LIST = r"type = '[A-Za-z-]+'(?: or type = '[A-Za-z-]+')*"
PRESENT = r"(?:extension\('[^']+'\)|maxLength)\.exists\(\)"
LIMITED_WHERE = re.compile(
    rf"repeat\(item\)\.where\((?P<present>{PRESENT}(?: or {PRESENT})*)\)\.all\((?P<types>{TYPE_LIST})\)"
)
REQUIRED_QUESTIONS = re.compile(r"\.where\(required = true and type != 'group'\)")
# A filter that yields linkIds selects the questions a condition names.
NAMED_QUESTIONS = re.compile(r"(?:\bin %resource\.|\.intersect\()repeat\(item\)\.where\((?:(?!repeat\(item\)).)*?\)\.linkId")
OPTION_ITEMS = "repeat(item).where(answerOption.exists()).all("
EMPTY = r"extension\('[^']+'\)\.empty\(\)"
LIMITED_BESIDE_OPTIONS = re.compile(rf"\((?P<types>{TYPE_LIST}) or \((?P<absent>{EMPTY}(?: and {EMPTY})*)\)\)")
LIMITED_EMPTY = re.compile(rf"\(extension\('(?P<url>[^']+)'\)\.empty\(\) or (?P<types>{TYPE_LIST})\)")


def item_type_limits(invariants: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The item types each extension URL or item element is limited to, by the invariants that say so."""
    limits: dict[str, dict[str, Any]] = {}

    def add(subject: str, types: str, key: str) -> None:
        codes = re.findall(r"type = '([A-Za-z-]+)'", types)
        entry = limits.setdefault(subject, {"itemTypes": codes, "invariants": []})
        if entry["itemTypes"] != codes:
            raise RenderError(f"{subject} is limited to different item types by {key}")
        entry["invariants"].append(key)

    for invariant in invariants:
        for match in LIMITED_WHERE.finditer(invariant["expression"]):
            for subject in re.findall(r"extension\('([^']+)'\)|(maxLength)", match.group("present")):
                add(subject[0] or subject[1], match.group("types"), invariant["key"])
        for match in LIMITED_EMPTY.finditer(invariant["expression"]):
            add(match.group("url"), match.group("types"), invariant["key"])
        # A filter for required or named questions selects the items a rule reads and places no extension.
        placed = NAMED_QUESTIONS.sub("", REQUIRED_QUESTIONS.sub("", invariant["expression"]))
        if placed.startswith(OPTION_ITEMS):
            # option_limits reads these.
            placed = LIMITED_BESIDE_OPTIONS.sub("", placed)
        if re.search(r"type !?= '", placed):
            for url in re.findall(r"extension\('([^']+)'\)", invariant["expression"]):
                if invariant["key"] not in limits.get(url, {}).get("invariants", []):
                    raise RenderError(f"{invariant['key']} names {url} and item types in a form this renderer does not read")
    return limits


def option_limits(invariants: list[dict[str, Any]]) -> dict[str, list[str]]:
    """The item types that may combine an extension with answerOption, for each extension an invariant limits there."""
    limits: dict[str, list[str]] = {}

    def add(url: str, codes: list[str], key: str) -> None:
        if limits.setdefault(url, codes) != codes:
            raise RenderError(f"{url} is limited to different item types beside answerOption by {key}")

    for invariant in invariants:
        if not invariant["expression"].startswith(OPTION_ITEMS):
            continue
        for match in LIMITED_BESIDE_OPTIONS.finditer(invariant["expression"]):
            for url in re.findall(r"extension\('([^']+)'\)", match["absent"]):
                add(url, re.findall(r"type = '([A-Za-z-]+)'", match["types"]), invariant["key"])
        for url in re.findall(r"extension\('([^']+)'\)\.empty\(\)", LIMITED_BESIDE_OPTIONS.sub("", invariant["expression"])):
            add(url, [], invariant["key"])
    return limits


class Packages:
    """StructureDefinitions of the pinned packages the Questionnaire guide depends on."""

    def __init__(self, root: Path, dependencies: dict[str, str]) -> None:
        self.root = root
        self.dependencies = dependencies
        self.cache: dict[str, dict[str, Any]] = {}

    def package(self, url: str) -> str:
        if url.startswith("http://hl7.org/fhir/uv/sdc/"):
            return "hl7.fhir.uv.sdc"
        if url.startswith("http://hl7.org/fhir/StructureDefinition/"):
            return "hl7.fhir.uv.extensions.r4"
        raise RenderError(f"no dependency defines {url}")

    def definition(self, package: str, name: str) -> dict[str, Any]:
        path = self.root / f"{package}#{self.dependencies[package]}" / "package" / f"StructureDefinition-{name}.json"
        if not path.is_file():
            raise RenderError(f"missing package file {path}")
        if str(path) not in self.cache:
            self.cache[str(path)] = json.loads(path.read_text(encoding="utf-8"))
        return self.cache[str(path)]

    def extension(self, url: str) -> dict[str, Any]:
        package = self.package(url)
        return self.definition(package, url.rsplit("/", 1)[1])

    def value_types(self, url: str) -> dict[str, Any]:
        """valueTypes of a simple extension, or the parts of a complex one."""
        cross_version = re.fullmatch(r"http://hl7.org/fhir/5\.0/StructureDefinition/extension-(\w+(?:\.\w+)*)", url)
        if cross_version:
            # A cross-version extension takes the type of the R5 element it names.
            element_path = cross_version.group(1)
            resource = self.definition_r5(element_path.split(".")[0])
            element = next(e for e in resource["snapshot"]["element"] if e["path"] == element_path)
            return {"valueTypes": sorted({entry["code"] for entry in element["type"]})}
        definition = self.extension(url)
        context = {"contextInvariants": definition["contextInvariant"]} if definition.get("contextInvariant") else {}
        elements = definition["snapshot"]["element"]
        value = next(e for e in elements if e["id"] == "Extension.value[x]")
        if value.get("max") != "0":
            binding = value.get("binding")
            bound = (
                {"binding": {"strength": binding["strength"], "valueSet": binding["valueSet"]}}
                if binding and binding.get("valueSet")
                else {}
            )
            return {"valueTypes": [entry["code"] for entry in value["type"]], **bound, **context}
        parts = []
        for element in elements:
            match = re.fullmatch(r"Extension\.extension:([\w-]+)", element["id"])
            if match and element.get("max") != "0":
                part_value = next(e for e in elements if e["id"] == f"{element['id']}.value[x]")
                parts.append(
                    {
                        "name": match.group(1),
                        "min": element["min"],
                        "max": element["max"],
                        "valueTypes": [entry["code"] for entry in part_value.get("type", [])],
                    }
                )
        return {"parts": parts, **context}

    def definition_r5(self, resource_type: str) -> dict[str, Any]:
        path = self.root / "hl7.fhir.r5.core#5.0.0" / "package" / f"StructureDefinition-{resource_type}.json"
        if not path.is_file():
            raise RenderError(f"missing package file {path}")
        return json.loads(path.read_text(encoding="utf-8"))

    def inherited_slices(self, parent: str, resource_type: str) -> list[dict[str, Any]]:
        slices = []
        for element in self.definition("hl7.fhir.uv.sdc", parent)["snapshot"]["element"]:
            if not element["path"].endswith(".extension") or "sliceName" not in element:
                continue
            profiles = [profile for entry in element.get("type", []) for profile in entry.get("profile", [])]
            if len(profiles) != 1:
                raise RenderError(f"{element['id']} does not name one extension")
            slices.append(
                {
                    "id": element["sliceName"],
                    "url": split_url(profiles[0])[0],
                    "canonicalVersion": split_url(profiles[0])[1],
                    "location": location_of(resource_type, element["path"].split(".", 1)[1]),
                    "min": element["min"],
                    "max": element["max"],
                    "mustSupport": bool(element.get("mustSupport")),
                }
            )
        return slices


def sushi_dependencies(guide: Path = GUIDE) -> dict[str, str]:
    dependencies = {}
    lines = (guide / "sushi-config.yaml").read_text(encoding="utf-8").splitlines()
    start = lines.index("dependencies:")
    for line in lines[start + 1 :]:
        match = re.fullmatch(r"  ([\w.-]+): (\S+)", line)
        if not match:
            break
        dependencies[match.group(1)] = match.group(2)
    version = next(line.split(": ", 1)[1] for line in lines if line.startswith("version: "))
    dependencies["org.grovealliance.fhir.questionnaire"] = version
    return dependencies


def package_of(url: str, dependencies: dict[str, str]) -> dict[str, str] | None:
    """The package that defines an extension, or None for an R5 cross-version extension."""
    if url.startswith(f"{CANONICAL}/"):
        package = "org.grovealliance.fhir.questionnaire"
    elif url.startswith("http://hl7.org/fhir/uv/sdc/"):
        package = "hl7.fhir.uv.sdc"
    elif url.startswith("http://hl7.org/fhir/StructureDefinition/"):
        package = "hl7.fhir.uv.extensions.r4"
    elif url.startswith("http://hl7.org/fhir/5.0/StructureDefinition/extension-"):
        return None
    else:
        raise RenderError(f"no package defines {url}")
    return {"id": package, "version": dependencies[package]}


def render(committed: dict[str, Any], packages: Packages | None, guide: Path = GUIDE) -> dict[str, Any]:
    dependencies = sushi_dependencies(guide)
    aliases = {alias: url for path in sorted((guide / "input/fsh").glob("*.fsh")) for alias, url in read_aliases(path).items()}
    sources = sorted((guide / "input/fsh").glob("*.fsh"))
    local = {name: entry for path in sources for name, entry in read_local_extensions(path).items()}
    invariants = [
        invariant for path in sorted((guide / "input/fsh").glob("*.fsh")) for invariant in read_invariants(path)
    ]
    profiles = {identifier: profile for path in sources for identifier, profile in read_profiles(path, aliases, local).items()}
    for alias, reference in aliases.items():
        url, version = split_url(reference)
        if version is not None and "/StructureDefinition/" in url:
            package = package_of(url, dependencies)
            if package is not None and package["version"] != version:
                raise RenderError(f"{alias} pins {version}, but the guide depends on {package['id']} {package['version']}")
    limits = item_type_limits(invariants)
    beside_options = option_limits(invariants)
    committed_extensions = {(entry["r4Location"], entry["id"]): entry for entry in committed.get("extensions", [])}

    extensions: list[dict[str, Any]] = []
    obeyed: dict[str, str] = {}
    for identifier, profile in profiles.items():
        for key in profile["obeys"]:
            obeyed[key] = identifier
        resource_type = profile["resourceType"]
        if packages is not None:
            inherited = packages.inherited_slices(SDC_PARENTS[identifier], resource_type)
        else:
            inherited = [
                {
                    "location": entry["r4Location"],
                    **{name: entry[name] for name in ("id", "url", "canonicalVersion", "min", "max", "mustSupport")},
                }
                for entry in committed.get("extensions", [])
                if entry["inherited"] and entry["r4Location"].split(".")[0] == resource_type
            ]
            # The committed entries hold the profile's constraints; reapply them from the FSH below.
        for entry in inherited:
            entry["inherited"] = True
        for entry in profile["own"]:
            entry["inherited"] = False
        slices = inherited + profile["own"]
        by_key = {(entry["location"], entry["id"]): entry for entry in slices}
        for slice_key, rule in profile["constrained"].items():
            if slice_key not in by_key:
                raise RenderError(f"{identifier} constrains an unknown slice {slice_key}")
            by_key[slice_key].update(rule)
            by_key[slice_key]["profileConstraints"] = sorted(
                {"cardinality" if field in {"min", "max"} else field for field in rule}
            )
        for entry in slices:
            local_parts = entry.pop("localParts", None)
            if local_parts is not None:
                types: dict[str, Any] = {"parts": local_parts}
            elif packages is not None:
                types = packages.value_types(entry["url"])
            else:
                previous = committed_extensions.get((entry["location"], entry["id"]), {})
                types = {name: previous[name] for name in PACKAGE_FIELDS if name in previous}
            if "valueTypes" in entry:
                # The profile narrows the extension's value types.
                types = {**{k: v for k, v in types.items() if k != "parts"}, "valueTypes": entry["valueTypes"]}
            limit = limits.get(entry["url"]) if entry["location"].endswith(".item") else None
            rendered = {
                "id": entry["id"],
                "url": entry["url"],
                "canonicalVersion": entry["canonicalVersion"],
                "package": package_of(entry["url"], dependencies),
                "r4Location": entry["location"],
                "min": entry["min"],
                "max": entry["max"],
                "mustSupport": entry["mustSupport"],
                "inherited": entry["inherited"],
                **types,
            }
            if entry["inherited"] and entry.get("profileConstraints"):
                rendered["profileConstraints"] = entry["profileConstraints"]
            if limit:
                rendered["itemTypes"] = limit["itemTypes"]
                if entry["url"] in beside_options:
                    rendered["itemTypesWithAnswerOption"] = beside_options[entry["url"]]
            keys = [
                invariant["key"]
                for invariant in invariants
                if f"'{entry['url']}'" in invariant["expression"] and obeyed.get(invariant["key"]) == identifier
            ]
            if keys:
                rendered["invariants"] = keys
            extensions.append(rendered)

    unclaimed = set(limits) - {entry["url"] for entry in extensions} - {"maxLength"}
    if unclaimed:
        raise RenderError(f"invariants limit extensions no profile slices: {sorted(unclaimed)}")
    for invariant in invariants:
        if invariant["key"] not in obeyed:
            raise RenderError(f"no profile obeys {invariant['key']}")
    undefined = set(obeyed) - {invariant["key"] for invariant in invariants}
    if undefined:
        raise RenderError(f"profiles obey undefined invariants: {sorted(undefined)}")

    catalog = {
        "$schema": "https://grovealliance.org/fhir/catalog/schemas/questionnaire-authoring.schema.json",
        "schemaVersion": 0,
        "fhirVersion": committed["fhirVersion"],
        "version": committed["version"],
        "description": committed["description"],
        "profiles": {
            "questionnaire": f"{CANONICAL}/StructureDefinition/grove-questionnaire",
            "response": f"{CANONICAL}/StructureDefinition/grove-questionnaire-response",
        },
    }
    for name in AUTHORED:
        catalog[name] = committed[name]
    catalog["itemElements"] = [
        {"r4Element": "maxLength", "itemTypes": limits["maxLength"]["itemTypes"], "invariants": limits["maxLength"]["invariants"]}
    ]
    catalog["extensions"] = extensions
    catalog["elementRules"] = [rule for profile in profiles.values() for rule in profile["elementRules"]]
    catalog["invariants"] = [
        {"key": invariant["key"], "profile": catalog["profiles"]["questionnaire" if obeyed[invariant["key"]] == "grove-questionnaire" else "response"], **{k: invariant[k] for k in ("severity", "human", "expression")}}
        for invariant in invariants
    ]
    return catalog


def serialize(catalog: dict[str, Any]) -> str:
    return json.dumps(catalog, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="verify the committed catalog instead of writing it")
    parser.add_argument("--packages", type=Path, help="FHIR package cache with the guide's pinned dependencies")
    arguments = parser.parse_args(argv)
    committed = json.loads(CATALOG.read_text(encoding="utf-8"))
    package_root = arguments.packages
    if package_root is None and not arguments.check:
        package_root = DEFAULT_PACKAGES
    packages = Packages(package_root, sushi_dependencies()) if package_root is not None else None
    try:
        rendered = serialize(render(committed, packages))
    except RenderError as error:
        print(f"questionnaire authoring catalog: {error}", file=sys.stderr)
        return 1
    current = CATALOG.read_text(encoding="utf-8")
    scope = "FSH and package" if packages is not None else "FSH"
    if arguments.check:
        if rendered != current:
            print(f"{CATALOG.relative_to(ROOT)} differs from the {scope} sources; run Scripts/render-questionnaire-authoring.py", file=sys.stderr)
            return 1
        print(f"questionnaire authoring catalog: current with its {scope} sources")
        return 0
    CATALOG.write_text(rendered, encoding="utf-8")
    print(f"questionnaire authoring catalog: rendered from its {scope} sources")
    return 0


if __name__ == "__main__":
    sys.exit(main())
