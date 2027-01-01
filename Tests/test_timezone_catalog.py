"""Tests for exact IANA edition provenance, alias identity and UTC offset agreement."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from datetime import datetime, timezone
import json
import os
import shutil
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zoneinfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))
from producer_validation.timezone_catalog import CATALOG, PinnedTimezones, TimezoneContractError, known_zone_names, verify_extension
from producer_validation.diagnostics import ProducerValidationError
from producer_validation.payloads import validate_timezone_offset

WHEEL = os.environ.get("GROVE_TZDATA_WHEEL")
EXTENSION = os.environ.get("GROVE_TIMEZONE_EXTENSION_PACKAGE")


class TimezoneCatalogTests(unittest.TestCase):
    def test_published_names_and_aliases_are_exact(self):
        catalog = json.loads(CATALOG.read_bytes())
        self.assertEqual(catalog["source"]["ianaEdition"], "2026f")
        self.assertEqual(len(catalog["zones"]), 345)
        self.assertEqual(len(catalog["links"]), 253)
        self.assertEqual(catalog["links"]["US/Pacific"], "America/Los_Angeles")
        self.assertTrue(set(catalog["links"].values()) <= set(catalog["zones"]))
        self.assertEqual(len(known_zone_names()), 598)
        self.assertNotIn("us/pacific", known_zone_names())
        self.assertNotIn("Mars/Olympus_Mons", known_zone_names())


@unittest.skipUnless(WHEEL and EXTENSION, "exact public timezone wheel and FHIR extension archive are required")
class PinnedTimezoneArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wheel = Path(WHEEL)
        cls.extension = Path(EXTENSION)
        cls.zones = PinnedTimezones(cls.wheel)

    def test_catalog_and_extension_are_reproducible(self):
        verify_extension(self.extension)
        data = json.loads(CATALOG.read_bytes())
        generated = self.zones.catalog(data["version"], data["fhirVersion"])
        self.assertEqual((json.dumps(generated, ensure_ascii=True, indent=2) + "\n").encode(), CATALOG.read_bytes())
        self.assertEqual(len(set(generated["zones"].values())), 345)
        previous = zoneinfo.TZPATH
        try:
            zoneinfo.reset_tzpath([])
            for name in known_zone_names():
                with self.subTest(name=name):
                    self.assertIsInstance(self.zones.offset_seconds(name, 0), int)
            for name, target in generated["links"].items():
                self.assertEqual(self.zones.offset_seconds(name, 0), self.zones.offset_seconds(target, 0))
        finally:
            zoneinfo.reset_tzpath(previous)

    def test_changed_public_assets_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wrong_wheel = root / "changed.whl"
            raw = bytearray(self.wheel.read_bytes())
            raw[100] ^= 1
            wrong_wheel.write_bytes(raw)
            with self.assertRaisesRegex(TimezoneContractError, "SHA-256 mismatch"):
                PinnedTimezones(wrong_wheel)
            wrong_extension = root / "changed.tgz"
            wrong_extension.write_bytes(b"changed")
            with self.assertRaisesRegex(TimezoneContractError, "SHA-256 mismatch"):
                verify_extension(wrong_extension)

    def test_dst_and_alias_boundaries_preserve_exact_fractions(self):
        valid = [
            ("2026-03-08T01:59:59.999999999999999999999-08:00", "America/Los_Angeles"),
            ("2026-03-08T03:00:00.000000000000000000001-07:00", "US/Pacific"),
            ("2026-11-01T01:59:59.999999999-07:00", "US/Pacific"),
            ("2026-11-01T01:00:00-08:00", "America/Los_Angeles"),
            ("2026-11-01T01:30:00-07:00", "US/Pacific"),
            ("2026-11-01T01:30:00-08:00", "US/Pacific"),
            ("2050-01-01T12:00:00-08:00", "America/Los_Angeles"),
            ("2050-07-01T12:00:00-07:00", "America/Los_Angeles"),
            ("2026-11-01T12:00:00+05:45", "Asia/Kathmandu"),
            ("2026-11-01T12:00:00+05:30", "Asia/Calcutta"),
            ("2026-11-01T12:00:00-05:00", "Etc/GMT+5"),
            ("2026-11-01T12:00:00Z", "UTC"),
        ]
        for value, name in valid:
            with self.subTest(value=value, name=name):
                validate_timezone_offset(value, name, self.zones, "valid")
        invalid = ["2026-03-08T02:30:00-08:00", "2026-03-08T02:30:00-07:00", "2026-11-01T01:30:00-06:00"]
        for value in invalid:
            with self.subTest(value=value), self.assertRaisesRegex(ProducerValidationError, "disagrees"):
                validate_timezone_offset(value, "America/Los_Angeles", self.zones, "wrong offset")

    def test_historical_nonminute_offset_and_pre_epoch_transition(self):
        # Paris changed from +00:09:21 at this exact UTC second. The fraction before it must not round forward.
        before = "1911-03-10T23:50:38.999999999999999999999Z"
        transition = "1911-03-10T23:50:39.000000000000000000001Z"
        with self.assertRaisesRegex(ProducerValidationError, "not representable"):
            validate_timezone_offset(before, "Europe/Paris", self.zones, "historic")
        validate_timezone_offset(transition, "Europe/Paris", self.zones, "historic")
        with self.assertRaisesRegex(ProducerValidationError, "not representable"):
            validate_timezone_offset("1890-01-01T00:00:00+00:09", "Europe/Paris", self.zones, "rounded history")
        whole = int(datetime(1911, 3, 10, 23, 50, 39, tzinfo=timezone.utc).timestamp())
        self.assertEqual(self.zones.offset_seconds("Europe/Paris", whole - 1), 561)
        self.assertEqual(self.zones.offset_seconds("Europe/Paris", whole), 0)

    def test_offline_bootstrap_requires_exact_wheel_and_current_catalog(self):
        tool_source = (ROOT / "Scripts/download-fhir-tools.sh").read_text()
        def function(name):
            start = tool_source.index(f"{name}() {{")
            return tool_source[start:tool_source.index("\n}\n", start) + 3]
        self.assertTrue(tool_source.rstrip().endswith("verify_timezone_catalog"))
        workflow = (ROOT / ".github/workflows/build-and-test.yml").read_text()
        gate = workflow.split("\n  release-gate:\n", 1)[1].split("\n  guides:\n", 1)[0]
        self.assertLess(gate.index("download-fhir-tools.sh --offline"), gate.index("npm run pages:build:parallel"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tools = root / "tools"
            tools.mkdir()
            module = "Scripts/producer_validation/timezone_catalog.py"
            for name in (module, "catalog/timezone-catalog.json", "catalog/release-manifest.json"):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, target)
            wheel = tools / "tzdata-2026.6-py2.py3-none-any.whl"
            extension = tools / "hl7.fhir.uv.extensions.r4-5.4.0.tgz"
            shutil.copyfile(self.wheel, wheel)
            shutil.copyfile(self.extension, extension)
            shell = ("set -euo pipefail\nOFFLINE=true\nREPOSITORY_ROOT=$1\nTOOLS_DIRECTORY=$2\n"
                     "curl() { echo offline network attempted >&2; exit 99; }\n"
                     + function("download_and_verify") + function("verify_timezone_catalog") + "\nverify_timezone_catalog\n")
            command = ["bash", "-c", shell, "test", str(root), str(tools)]
            def run():
                result = subprocess.run(command, text=True, capture_output=True)
                self.assertNotIn("offline network attempted", result.stderr)
                return result
            self.assertEqual(run().returncode, 0)
            wheel.unlink()
            missing = run()
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("Offline FHIR tool cache is missing or invalid", missing.stderr)
            shutil.copyfile(self.wheel, wheel)
            corrupt = bytearray(wheel.read_bytes())
            corrupt[100] ^= 1
            wheel.write_bytes(corrupt)
            self.assertNotEqual(run().returncode, 0)
            shutil.copyfile(self.wheel, wheel)
            extension.unlink()
            self.assertNotEqual(run().returncode, 0)
            shutil.copyfile(self.extension, extension)
            catalog = root / "catalog/timezone-catalog.json"
            catalog.write_bytes(catalog.read_bytes() + b"\n")
            stale = run()
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn("Timezone catalog is stale", stale.stderr)

    def test_utc_range_overflow_is_a_controlled_validation_error(self):
        for value in ("0001-01-01T00:00:00+01:00", "9999-12-31T23:59:59-08:00"):
            with self.subTest(value=value), self.assertRaises(ProducerValidationError):
                validate_timezone_offset(value, "UTC", self.zones, "UTC boundary")

    def test_unknown_and_unrepresentable_inputs_fail_closed(self):
        with self.assertRaisesRegex(ProducerValidationError, "Unknown pinned IANA timezone"):
            validate_timezone_offset("2026-01-01T12:00:00Z", "us/pacific", self.zones, "alias")
        with self.assertRaisesRegex(ProducerValidationError, "UTC offset outside the R4 range"):
            validate_timezone_offset("2026-01-01T12:00:00+00:60", "UTC", self.zones, "bad offset")
        with self.assertRaisesRegex(TimezoneContractError, "outside supported"):
            self.zones.offset_seconds("UTC", 10**50)
        with self.assertRaisesRegex(TimezoneContractError, "whole UTC second"):
            self.zones.offset_seconds("UTC", 0.5)
        with patch("producer_validation.timezone_catalog.ZoneInfo") as loader:
            loader.from_file.side_effect = ValueError("unsupported TZif rule")
            with self.assertRaisesRegex(TimezoneContractError, "Unsupported pinned timezone rules"):
                PinnedTimezones(self.wheel).offset_seconds("UTC", 0)


if __name__ == "__main__":
    unittest.main()
