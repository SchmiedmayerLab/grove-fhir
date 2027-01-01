#!/usr/bin/env python3
"""Generate the pinned IANA name/rule inventory and evaluate TZif offsets offline."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import tarfile
from zoneinfo import ZoneInfo
import zipfile

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "catalog/timezone-catalog.json"
SOURCE = {
    "ianaEdition": "2026f",
    "distributionVersion": "2026.6",
    "wheel": "tzdata-2026.6-py2.py3-none-any.whl",
    "wheelURL": "https://files.pythonhosted.org/packages/0a/66/9a06c2227fedfd4919f0eaaa8b94377d9730882a7e4f95823c9a331ab5e1/tzdata-2026.6-py2.py3-none-any.whl",
    "wheelSHA256": "0a10eec6e13ef16b627fabed9a5f2ba61a62b1c67f327305f4e7e412a70b4aec",
}
EXTENSION = {
    "url": "http://hl7.org/fhir/StructureDefinition/timezone",
    "version": "5.4.0",
    "package": "hl7.fhir.uv.extensions.r4#5.4.0",
    "packageSHA256": "e93eb1ece7d14e6b3dfaa7af5ac510577957cb5fd2b61ef95cdcfbbdca81c96d",
    "resourceSHA256": "ea450614deb0ddeb844c93bd356df399fa46652645694d2dcc4d372e4d0c7120",
}
POLICY = {
    "nameMatching": "exact-zone-or-link",
    "instant": "represented-utc-instant",
    "transitionResolution": "whole-utc-second",
    "offsetAgreement": "exact-seconds",
    "offsetRepresentation": "whole-minutes",
    "nonMinuteOffset": "unrepresentable",
}


class TimezoneContractError(ValueError):
    """The pinned time-zone contract cannot establish the requested result."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verified(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if sha256(data) != expected:
        raise TimezoneContractError(f"SHA-256 mismatch: {path.name}")
    return data


def verify_extension(package: Path) -> None:
    raw = verified(package, EXTENSION["packageSHA256"])
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        metadata = json.load(archive.extractfile("package/package.json"))
        resource = archive.extractfile("package/StructureDefinition-timezone.json").read()
    definition = json.loads(resource)
    if (metadata["name"] + "#" + metadata["version"] != EXTENSION["package"]
            or sha256(resource) != EXTENSION["resourceSHA256"]
            or definition["url"] != EXTENSION["url"] or definition["version"] != EXTENSION["version"]
            or "SHALL agree with the offset if provided" not in definition["description"]):
        raise TimezoneContractError("Unexpected standard timezone extension contract")


class PinnedTimezones:
    """Use only verified wheel TZif bytes, independent of the system's tzdb."""

    def __init__(self, wheel: Path):
        if wheel.stat().st_size != 348210:
            raise TimezoneContractError("Unexpected pinned tzdata wheel size")
        raw = verified(wheel, SOURCE["wheelSHA256"])
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            zi = archive.read("tzdata/zoneinfo/tzdata.zi")
            index = archive.read("tzdata/zones")
            if zi.splitlines()[0] != f"# version {SOURCE['ianaEdition']}".encode():
                raise TimezoneContractError("Unexpected IANA source edition")
            zones, links = set(), {}
            for line in zi.decode("utf-8").splitlines():
                parts = line.split()
                if not parts:
                    continue
                if parts[0] == "Z":
                    if parts[1] in zones:
                        raise TimezoneContractError("Duplicate IANA zone")
                    zones.add(parts[1])
                elif parts[0] == "L":
                    target, name = parts[1:]
                    if name in links:
                        raise TimezoneContractError("Duplicate IANA link")
                    links[name] = target
            names = index.decode("utf-8").splitlines()
            if (len(zones) != 345 or len(links) != 253 or zones.intersection(links)
                    or set(links.values()) - zones or len(names) != 598 or set(names) != zones.union(links)):
                raise TimezoneContractError("IANA Zone/Link inventory disagreement")
            self._rules = {name: archive.read(f"tzdata/zoneinfo/{name}") for name in sorted(zones)}
            for name, target in links.items():
                if archive.read(f"tzdata/zoneinfo/{name}") != self._rules[target]:
                    raise TimezoneContractError(f"IANA link rules differ: {name}")
            if any(not rule.startswith(b"TZif") for rule in self._rules.values()):
                raise TimezoneContractError("Expected TZif zone rule data")
        self._links = dict(sorted(links.items()))
        self._source = {**SOURCE, "tzdataZiSHA256": sha256(zi), "zoneIndexSHA256": sha256(index)}
        self._zones: dict[str, ZoneInfo] = {}

    def catalog(self, version: str, fhir_version: str) -> dict:
        return {
            "$schema": "https://grovealliance.org/fhir/catalog/schemas/timezone-catalog.schema.json",
            "schemaVersion": 0, "version": version, "fhirVersion": fhir_version,
            "source": dict(self._source), "extension": dict(EXTENSION), "offsetPolicy": dict(POLICY),
            "zones": {name: sha256(rule) for name, rule in self._rules.items()},
            "links": dict(self._links),
        }

    def offset_seconds(self, name: str, utc_second: int) -> int:
        """Look up the offset at the floor of the exact represented UTC instant."""
        if not isinstance(name, str) or type(utc_second) is not int:
            raise TimezoneContractError("Timezone name and exact whole UTC second are required")
        canonical = self._links.get(name, name)
        if canonical not in self._rules:
            raise TimezoneContractError(f"Unknown pinned IANA timezone: {name}")
        if canonical not in self._zones:
            try:
                self._zones[canonical] = ZoneInfo.from_file(io.BytesIO(self._rules[canonical]), key=canonical)
            except (ValueError, NotImplementedError) as error:
                raise TimezoneContractError(f"Unsupported pinned timezone rules: {canonical}") from error
        try:
            instant = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=utc_second)
            offset = instant.astimezone(self._zones[canonical]).utcoffset()
        except (OverflowError, ValueError) as error:
            raise TimezoneContractError("UTC instant is outside supported timezone conversion") from error
        if offset is None or offset.microseconds != 0:
            raise TimezoneContractError("Timezone rule did not produce whole seconds")
        return offset.days * 86400 + offset.seconds

    def require_offset(self, name: str, utc_second: int, represented_minutes: int) -> None:
        if type(represented_minutes) is not int:
            raise TimezoneContractError("Represented UTC offset must be an integer minute count")
        actual = self.offset_seconds(name, utc_second)
        if actual % 60:
            raise TimezoneContractError("IANA timezone offset is not representable in whole FHIR minutes")
        if actual != represented_minutes * 60:
            raise TimezoneContractError("IANA timezone disagrees with the represented UTC offset")


def known_zone_names(catalog: Path = CATALOG) -> set[str]:
    data = json.loads(catalog.read_bytes())
    return set(data["zones"]) | set(data["links"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--extension-package", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--bootstrap-pin", action="store_true", help="print the wheel filename, URL, SHA-256 and extension archive")
    args = parser.parse_args()
    if args.bootstrap_pin:
        if args.wheel or args.extension_package or args.check:
            parser.error("--bootstrap-pin takes no archive arguments")
        print("|".join([SOURCE["wheel"], SOURCE["wheelURL"], SOURCE["wheelSHA256"], EXTENSION["package"].replace("#", "-") + ".tgz"]))
        return
    if not args.wheel or not args.extension_package:
        parser.error("--wheel and --extension-package are required")
    try:
        verify_extension(args.extension_package)
        release = json.loads((ROOT / "catalog/release-manifest.json").read_bytes())
        catalog = PinnedTimezones(args.wheel).catalog(release["releaseVersion"], release["fhirVersion"])
        expected = (json.dumps(catalog, ensure_ascii=True, indent=2) + "\n").encode()
        if args.check:
            if CATALOG.read_bytes() != expected:
                raise TimezoneContractError("Timezone catalog is stale")
        else:
            CATALOG.write_bytes(expected)
    except (OSError, ValueError, tarfile.TarError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Timezone catalog verification failed: {error}\n")


if __name__ == "__main__":
    main()
