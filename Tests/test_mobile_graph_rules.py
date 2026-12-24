"""The Mobile graph corpora against the producer check that restates their Bundle invariants."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import unittest
from typing import Any

from Scripts.producer_validation import exchange_bundle
from Tests.producer_validation_test_support import ROOT, rekey_records

CORPORA = ROOT / "Conformance/corpora"
SUBJECT = ("https://study.example.org/fhir/identifiers/participant", "participant-001")
# The code of the producer check for each case, or None where that check has no registered code.
REFUSED = {
    "mobile-exchange-graph": {
        "recording-device-is-application": "mobile-exchange.reference-target-type",
        "recording-device-is-host": "mobile-exchange.reference-target-type",
        "assembler-is-host": "mobile-exchange.reference-target-type",
        "gateway-is-host": "mobile-exchange.reference-target-type",
        "device-missing": "mobile-exchange.resolved-reference",
        "device-relative": "mobile-exchange.resolved-reference",
        "device-external": "mobile-exchange.resolved-reference",
        "recording-device-unused": "mobile-support.connected",
        "second-source-identifier": "mobile-exchange.unclassified",
        "adapter-marker-without-profile": "mobile-output.adapter-source-marker",
    },
    "mobile-retraction-graph": {
        "assembler-is-host": "mobile-exchange.reference-target-type",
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


if __name__ == "__main__":
    unittest.main()
