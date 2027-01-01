"""Offline checks for public bootstrap provenance and canonical source evidence."""

# This source file is part of the Grove FHIR open-source project
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
# SPDX-License-Identifier: MIT

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / "Scripts" / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


COLLECT = load("collect_release_evidence", "collect-release-evidence.py")
ARCHIVE = load("source_evidence_archive", "archive-source-evidence.py")


def package(path, metadata):
    with tarfile.open(path, "w:gz") as tar:
        data = json.dumps(metadata).encode()
        member = tarfile.TarInfo("package/package.json")
        member.size = len(data)
        tar.addfile(member, io.BytesIO(data))
    return COLLECT.sha256(path)


class PublicSourceEvidenceTests(unittest.TestCase):
    def test_inventory_mode_is_sorted_and_side_effect_free(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = ROOT / "Scripts/download-fhir-tools.sh"
            args = ["bash", str(script), "--list-bootstrap-packages"]
            listing = subprocess.check_output(args, cwd=root, text=True)
            self.assertEqual(listing, subprocess.check_output(args, cwd=root, text=True))
            rows = listing.splitlines()
            self.assertEqual(len(rows), 28)
            self.assertEqual(rows, sorted(set(rows)))
            self.assertTrue(all(len(row.split("|")) == 3 for row in rows))
            self.assertFalse(any("template" in row or ".jar" in row for row in rows))
            self.assertEqual(list(root.iterdir()), [])
            rejected = subprocess.run([*args, "unexpected"], cwd=root, capture_output=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertEqual(list(root.iterdir()), [])

    def test_bootstrap_verifies_archive_identity_and_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            filename = "example.public-1.2.3.tgz"
            archive = root / filename
            digest = package(archive, {"name": "example.public", "version": "1.2.3"})
            row = f"example.public|1.2.3|{digest}\n"
            with mock.patch.object(COLLECT.subprocess, "check_output", return_value=row):
                self.assertEqual(COLLECT.public_bootstrap_inventory(root), [{
                    "packageId": "example.public", "version": "1.2.3", "file": filename, "sha256": digest,
                }])
                archive.write_bytes(b"tampered")
                with self.assertRaisesRegex(COLLECT.EvidenceError, "checksum mismatch"):
                    COLLECT.public_bootstrap_inventory(root)
                archive.unlink()
                with self.assertRaisesRegex(COLLECT.EvidenceError, "missing or unsafe"):
                    COLLECT.public_bootstrap_inventory(root)
            digest = package(archive, {"name": "wrong.package", "version": "1.2.3"})
            with mock.patch.object(COLLECT.subprocess, "check_output", return_value=f"example.public|1.2.3|{digest}\n"):
                with self.assertRaisesRegex(COLLECT.EvidenceError, "identity mismatch"):
                    COLLECT.public_bootstrap_inventory(root)
            digest = package(archive, {"name": "example.public", "version": "1.2.3"})
            row = f"example.public|1.2.3|{digest}\n"
            with mock.patch.object(COLLECT.subprocess, "check_output", return_value=row + row):
                with self.assertRaisesRegex(COLLECT.EvidenceError, "duplicate"):
                    COLLECT.public_bootstrap_inventory(root)
            with mock.patch.object(COLLECT.subprocess, "check_output", return_value="../bad|1|" + "a" * 64):
                with self.assertRaisesRegex(COLLECT.EvidenceError, "invalid public bootstrap"):
                    COLLECT.public_bootstrap_inventory(root)
            saved = root / "saved.tgz"
            archive.rename(saved)
            archive.symlink_to(saved)
            with mock.patch.object(COLLECT.subprocess, "check_output", return_value=row):
                with self.assertRaisesRegex(COLLECT.EvidenceError, "missing or unsafe"):
                    COLLECT.public_bootstrap_inventory(root)

    def test_timezone_evidence_requires_verified_catalog_and_wheel(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wheel = root / "tzdata-test.whl"
            wheel.write_bytes(b"wheel")
            extension = root / "example.public-1.2.3.tgz"
            extension.write_bytes(b"extension")
            digest = COLLECT.sha256(wheel)
            extension_digest = COLLECT.sha256(extension)
            catalog = root / "catalog/timezone-catalog.json"
            catalog.parent.mkdir()
            catalog.write_text(json.dumps({"source": {"wheelSHA256": digest},
                                           "extension": {"packageSHA256": extension_digest}}))
            index = {"artifacts": {"catalog/timezone-catalog.json": {"sha256": COLLECT.sha256(catalog)}}}
            inventory = [{"file": extension.name, "sha256": extension_digest}]
            pin = f"{wheel.name}|https://example.org/wheel|{digest}|{extension.name}"
            with mock.patch.object(COLLECT, "ROOT", root), \
                    mock.patch.object(COLLECT.subprocess, "check_output", return_value=pin), \
                    mock.patch.object(COLLECT.subprocess, "run") as check:
                self.assertEqual(COLLECT.public_timezone_evidence(root, inventory, index), {
                    "catalog": "catalog/timezone-catalog.json", "catalogSha256": COLLECT.sha256(catalog),
                    "wheel": {"file": wheel.name, "sha256": digest}, "extensionArchive": extension.name,
                })
                self.assertEqual(check.call_args.args[0][-5:], ["--check", "--wheel", str(wheel.resolve()),
                                                               "--extension-package", str(extension.resolve())])
                check.side_effect = subprocess.CalledProcessError(1, "--check")
                with self.assertRaisesRegex(COLLECT.EvidenceError, "catalog verification failed"):
                    COLLECT.public_timezone_evidence(root, inventory, index)
                check.side_effect = None
                with self.assertRaisesRegex(COLLECT.EvidenceError, "machine-contract index"):
                    COLLECT.public_timezone_evidence(root, inventory, {"artifacts": {}})
                with self.assertRaisesRegex(COLLECT.EvidenceError, "extension is missing"):
                    COLLECT.public_timezone_evidence(root, [], index)
                wheel.write_bytes(b"wrong")
                with self.assertRaisesRegex(COLLECT.EvidenceError, "wheel checksum mismatch"):
                    COLLECT.public_timezone_evidence(root, inventory, index)
                wheel.unlink()
                with self.assertRaisesRegex(COLLECT.EvidenceError, "missing or unsafe"):
                    COLLECT.public_timezone_evidence(root, inventory, index)

    def test_collector_binds_bootstrap_inventory_in_versioned_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest_path = root / "catalog/release-manifest.json"
            manifest_path.parent.mkdir()
            manifest = {"releaseVersion": "0.10.0", "fhirVersion": "4.0.1", "normativeCatalogs": [],
                        "toolchain": {}, "guides": [{"source": "mobile", "packageId": "example.guide",
                                                      "canonical": "https://example.org/guide"}]}
            manifest_path.write_text(json.dumps(manifest))
            semantic = root / "semantic.json"
            semantic.write_text("{}")
            guide_output = root / "mobile/output"
            guide_output.mkdir(parents=True)
            guide_hash = package(guide_output / "package.tgz", {"name": "example.guide", "version": "0.10.0",
                                                                "canonical": "https://example.org/guide"})
            (guide_output / "qa.json").write_text("{}")
            (guide_output / "qa.html").write_text("<html></html>")
            for name in ("package-lock.json", "Gemfile.lock", "Scripts/download-fhir-tools.sh"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("pinned lock")
            tools = root / "tools"
            tools.mkdir()
            filename = "example.public-1.2.3.tgz"
            bootstrap_hash = package(tools / filename, {"name": "example.public", "version": "1.2.3"})
            listing = f"example.public|1.2.3|{bootstrap_hash}\n"
            output = root / ".build/evidence"
            (root / ".build").mkdir()
            argv = ["collect", "--output", str(output), "--source-revision", "a" * 40,
                    "--lane", "offline-structural", "--bootstrap-directory", str(tools)]
            index = {"artifacts": {"catalog/release-manifest.json": {"sha256": COLLECT.sha256(manifest_path)}}}
            timezone_evidence = {"catalog": "catalog/timezone-catalog.json", "catalogSha256": "b" * 64,
                                 "wheel": {"file": "tzdata-test.whl", "sha256": "c" * 64},
                                 "extensionArchive": filename}
            guide_receipt = {"guide": "mobile", "packageSHA256": guide_hash,
                             "qaJsonSHA256": COLLECT.sha256(guide_output / "qa.json"),
                             "qaHtmlSHA256": COLLECT.sha256(guide_output / "qa.html")}
            with mock.patch.object(sys, "argv", argv), mock.patch.multiple(
                COLLECT, ROOT=root, MANIFEST=manifest_path, MOBILE_SEMANTICS=semantic,
                git_head=mock.Mock(return_value="a" * 40), git_status=mock.Mock(return_value=""),
                command_version=mock.Mock(return_value="fixture"), validate_json_schema=mock.Mock(),
                machine_contract_index=mock.Mock(return_value=(index, (manifest_path,))),
                public_timezone_evidence=mock.Mock(return_value=timezone_evidence),
                verify_build_inputs=mock.Mock(return_value=[guide_receipt]),
            ), mock.patch.object(COLLECT.subprocess, "check_output", return_value=listing), \
                    mock.patch.object(COLLECT.platform, "platform", return_value="fixture-os"):
                self.assertEqual(COLLECT.main(), 0)
                # Mutating either copied QA artifact must prevent checksum sealing.
                copy_new = COLLECT.copy_new
                for qa_name in ("qa.json", "qa.html"):
                    rejected = root / ".build" / f"changed-{qa_name}"
                    argv[2] = str(rejected)
                    def tamper(source, target):
                        copy_new(source, target)
                        if source.name == qa_name:
                            target.write_bytes(target.read_bytes() + b" ")
                    with mock.patch.object(COLLECT, "copy_new", side_effect=tamper):
                        with self.assertRaisesRegex(COLLECT.EvidenceError, "copied guide package or QA artifact"):
                            COLLECT.main()
                    self.assertFalse((rejected / "SHA256SUMS").exists())
            provenance = json.loads((output / "build-provenance-0.10.0.json").read_bytes())
            self.assertEqual(provenance["schemaVersion"], 1)
            self.assertEqual(provenance["sourceRevision"], "a" * 40)
            self.assertEqual(provenance["lane"], "offline-structural")
            self.assertEqual(provenance["releaseManifestSha256"], COLLECT.sha256(manifest_path))
            self.assertEqual(provenance["packages"], [{"packageId": "example.guide", "version": "0.10.0", "sha256": guide_hash}])
            self.assertEqual(provenance["dependencyBootstrap"]["publicFHIRArchives"], [{
                "packageId": "example.public", "version": "1.2.3", "file": filename, "sha256": bootstrap_hash,
            }])
            self.assertEqual(provenance["dependencyBootstrap"]["publicTimezone"], timezone_evidence)
            self.assertEqual(provenance["dependencyBootstrap"]["guidePackageInputs"],
                             [guide_receipt])
            self.assertFalse((output / filename).exists())
            ARCHIVE.verify_evidence(output)
            first, second = root / "first.tar.gz", root / "second.tar.gz"
            ARCHIVE.archive_source_evidence(output, first)
            ARCHIVE.archive_source_evidence(output, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with tarfile.open(first, "r:gz") as tar:
                self.assertEqual(tar.getnames(), sorted(path.name for path in output.iterdir()))
                self.assertEqual(json.load(tar.extractfile("build-provenance-0.10.0.json")), provenance)

    def test_archive_rejects_unlisted_or_changed_assets_and_checksum_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence = root / "evidence"
            evidence.mkdir()
            asset = evidence / "artifact.json"
            asset.write_bytes(b"verified")
            checksums = evidence / "SHA256SUMS"
            checksums.write_text(f"{hashlib.sha256(b'verified').hexdigest()}  artifact.json\n")
            output = root / "source.tar.gz"
            extra = evidence / "unlisted"
            extra.touch()
            with self.assertRaisesRegex(ValueError, "not covered"):
                ARCHIVE.archive_source_evidence(evidence, output)
            self.assertFalse(output.exists())
            extra.unlink()
            asset.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                ARCHIVE.archive_source_evidence(evidence, output)
            self.assertFalse(output.exists())
            asset.write_bytes(b"verified")
            checksum_copy = root / "external-sums"
            checksums.rename(checksum_copy)
            checksums.symlink_to(checksum_copy)
            with self.assertRaisesRegex(ValueError, "checksum-bound"):
                ARCHIVE.archive_source_evidence(evidence, output)
            self.assertFalse(output.exists())

    def test_release_gate_collects_and_archives_after_only_one_offline_build(self):
        workflow = (ROOT / ".github/workflows/build-and-test.yml").read_text()
        gate = workflow.split("\n  release-gate:\n", 1)[1].split("\n  guides:\n", 1)[0]
        self.assertEqual(gate.count("npm run pages:build:parallel"), 1)
        build = gate.index("npm run pages:build:parallel")
        collect = gate.index("Scripts/collect-release-evidence.py")
        archive = gate.index("Scripts/archive-source-evidence.py")
        transfer = gate.index("Retain exact public source evidence for review")
        self.assertLess(gate.index("python3 -B -m unittest Tests.test_timezone_catalog"), build)
        self.assertLess(build, collect)
        self.assertLess(collect, archive)
        self.assertLess(archive, transfer)
        self.assertIn("--lane offline-structural", gate)
        self.assertIn("grove-fhir-source-evidence-$version.tar.gz", gate)
        self.assertNotIn("gh release", gate)


if __name__ == "__main__":
    unittest.main()
