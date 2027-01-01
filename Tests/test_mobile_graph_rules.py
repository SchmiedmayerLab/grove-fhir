"""The Mobile graph corpora against the producer check that restates their Bundle invariants."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import re
import unittest
from typing import Any

from Scripts.producer_validation import context, exchange_bundle
from Tests.producer_validation_test_support import ROOT, rekey_records

CORPORA = ROOT / "Conformance/corpora"
SUBJECT = ("https://study.example.org/fhir/identifiers/participant", "participant-001")
# The code the producer check reports for each case.
REFUSED = {
    "mobile-exchange-graph": {
        "recording-device-is-application": "mobile-exchange.device-role",
        "recording-device-is-host": "mobile-exchange.device-role",
        "assembler-is-host": "mobile-exchange.device-role",
        "gateway-is-host": "mobile-exchange.device-role",
        "device-missing": "mobile-exchange.resolved-reference",
        "device-relative": "mobile-exchange.resolved-reference",
        "device-external": "mobile-exchange.resolved-reference",
        "recording-device-unused": "mobile-support.connected",
        "second-source-identifier": "mobile-output.source-identifier-cap",
        "healthkit-other-source-type": "mobile-output.source-type-profile",
        "withings-other-source-type": "mobile-output.source-type-profile",
        "withings-blood-pressure-member": "mobile-output.source-type-profile",
        "oura-unsupported-measurement": "mobile-output.source-type-profile",
        "google-health-other-source-type": "mobile-output.source-type-profile",
        "second-sync-identifier": "mobile-output.source-identifier-cap",
        "healthkit-marker-without-profile": "mobile-output.adapter-source-marker",
        "second-adapter-marker": "mobile-output.adapter-source-marker",
        "health-connect-marker-without-profile": "mobile-output.adapter-source-marker",
        "sensorkit-marker-without-profile": "mobile-output.adapter-source-marker",
        "provider-marker-without-profile": "mobile-output.adapter-source-marker",
        "provider-source-type-without-profile": "mobile-output.adapter-source-marker",
        "healthkit-document-without-profile": "mobile-output.adapter-source-marker",
        "provider-document-without-profile": "mobile-output.adapter-source-marker",
    },
    "mobile-retraction-graph": {
        "assembler-logical": "mobile-retraction.literal-assembler",
        "assembler-is-host": "mobile-exchange.device-role",
        "assembler-missing": "mobile-exchange.resolved-reference",
        "recording-device-unused": "mobile-support.connected",
    },
}


def diagnostics(path: Any) -> list[str]:
    bundle = rekey_records(json.loads(path.read_text(encoding="utf-8")), subject=SUBJECT)
    return [item["code"] for item in exchange_bundle.exchange_bundle_diagnostics(bundle)]


class MobileGraphRuleTests(unittest.TestCase):
    def test_producer_check_agrees_with_the_graph_corpora(self) -> None:
        for name, refused in REFUSED.items():
            directory = CORPORA / name
            corpus = json.loads((directory / "corpus.json").read_text(encoding="utf-8"))
            self.assertEqual({case["path"] for case in corpus["cases"]}, {f"{case}.json" for case in refused})
            for path in sorted(directory.glob("*.json")):
                if path.name == "corpus.json":
                    continue
                with self.subTest(corpus=name, case=path.stem):
                    expected = [refused[path.stem]] if path.stem in refused else []
                    self.assertEqual(diagnostics(path), expected)

    def test_invariants_name_the_markers_and_profiles_of_the_catalogs(self) -> None:
        source = (ROOT / "mobile/input/fsh/profiles.fsh").read_text(encoding="utf-8")

        def canonicals(invariant: str, function: str) -> set[str]:
            block = source.split(f"Invariant: {invariant}\n", 1)[1].split("\n\n", 1)[0]
            return set(re.findall(rf"{function}'(https://grovealliance[^']*)'", block))

        catalogs = {
            name: json.loads((ROOT / f"catalog/{name}-adapter.json").read_text(encoding="utf-8"))
            for name in ("healthkit", "health-connect", "sensorkit", "providers")
        }
        providers = catalogs["providers"]
        marker = "grove-active-adapter-marker-1"
        self.assertEqual(
            canonicals(marker, r"extension\.where\(url = "),
            {catalog["sourceTypeExtension"]["url"] for catalog in catalogs.values()}
            | {providers["providerExtension"]["url"]},
        )
        self.assertEqual(
            canonicals(marker, r"startsWith\("),
            {f"https://grovealliance.org/fhir/{name}/StructureDefinition/" for name in catalogs if name != "providers"},
        )
        self.assertEqual(
            canonicals(marker, r"\$this = "),
            {provider["observationProfile"] for provider in providers["providers"]}
            | {providers["recordingDocument"]["adapterProfile"]},
        )
        for invariant, role in (
            ("grove-exchange-recording-device-1", "recording-device"),
            ("grove-exchange-application-device-1", "application"),
        ):
            self.assertEqual(
                canonicals(invariant, r"\$this = "),
                {profile for profile, name in context.DEVICE_NODE_ROLES.items() if name == role},
            )


if __name__ == "__main__":
    unittest.main()
