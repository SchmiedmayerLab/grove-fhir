#!/usr/bin/env python3
"""Check the published Mobile exchange example with the producer's test key."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import argparse
import json
import sys
import tarfile
from pathlib import Path

from producer_validation.context import EXCHANGE_BUNDLE_PROFILE, TEST_KEY_ID
from producer_validation.diagnostics import ProducerValidationError
from producer_validation.exchange_bundle import validate_entry_key, validate_exchange_bundle
from producer_validation.io import CanonicalJSONError, loads_lossless


EXAMPLE_ID = "GroveMobileExchangeBundleExample"
MEMBER = f"package/examples/Bundle-{EXAMPLE_ID}.json"


def check_example(raw: bytes, label: str) -> None:
    lossless = loads_lossless(raw)
    resource = json.loads(raw)
    if not isinstance(resource, dict) or resource.get("id") != EXAMPLE_ID or resource.get("resourceType") != "Bundle":
        raise ProducerValidationError(f"{label} must contain the Mobile exchange Bundle example")
    metadata = resource.get("meta")
    if not isinstance(metadata, dict) or metadata.get("profile") != [EXCHANGE_BUNDLE_PROFILE]:
        raise ProducerValidationError(f"{label} must claim exactly the active Mobile exchange profile")
    validate_exchange_bundle(resource, label, lossless_resource=lossless)
    for index, entry in enumerate(resource["entry"]):
        _, _, value = validate_entry_key(entry, index, True, label)
        if not value.startswith(f"v0:{TEST_KEY_ID}:"):
            raise ProducerValidationError(f"{label} entry[{index}] must use the conformance test key")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--site", type=Path, help="also check the guide's JSON download")
    args = parser.parse_args()
    try:
        with tarfile.open(args.package, "r:gz") as archive:
            examples = [member for member in archive if member.name == MEMBER]
            if len(examples) != 1 or not examples[0].isfile():
                raise ProducerValidationError(f"expected exactly one regular archive member at {MEMBER}")
            with archive.extractfile(examples[0]) as stream:
                check_example(stream.read(), f"{args.package}:{MEMBER}")
        if args.site is not None:
            check_example(args.site.read_bytes(), str(args.site))
    except (CanonicalJSONError, ProducerValidationError, OSError, ValueError, tarfile.TarError) as error:
        print(f"Mobile exchange example check failed: {error}", file=sys.stderr)
        return 1
    print("Published Mobile exchange example passed producer validation with the test key")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
