#!/usr/bin/env python3
"""Archive checksum-bound source-build evidence with deterministic tar/gzip metadata."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import argparse
import gzip
import hashlib
from pathlib import Path
import re
import tarfile


def digest(path: Path) -> str:
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def verify_evidence(evidence: Path) -> None:
    checksums = evidence / "SHA256SUMS"
    if evidence.is_symlink() or not evidence.is_dir() or checksums.is_symlink() or not checksums.is_file():
        raise ValueError("checksum-bound source-build evidence is required")
    contents = checksums.read_text(encoding="utf-8")
    if not contents.strip():
        raise ValueError("checksum-bound source-build evidence is required")
    listed = set()
    for line in contents.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._-]+)", line)
        if not match:
            raise ValueError("invalid evidence checksum entry")
        checksum, name = match.groups()
        if name in listed or name == "SHA256SUMS":
            raise ValueError(f"duplicate or self-referential evidence checksum: {name}")
        listed.add(name)
        asset = evidence / name
        if asset.is_symlink() or not asset.is_file() or digest(asset) != checksum:
            raise ValueError(f"source evidence checksum mismatch: {name}")
    if {path.name for path in evidence.iterdir()} != listed | {"SHA256SUMS"}:
        raise ValueError("source evidence contains entries not covered by SHA256SUMS")


def archive_directory(source: Path, output: Path) -> None:
    """Stable archive metadata; source content remains exactly as validated."""
    if source.is_symlink() or not source.is_dir() or output.resolve().is_relative_to(source.resolve()):
        raise ValueError("archive requires a regular source directory and a separate output")
    with output.open("xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0, compresslevel=9) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for path in sorted(source.rglob("*")):
                if path.is_symlink():
                    raise ValueError(f"publication contains a symlink: {path}")
                if not path.is_file():
                    continue
                info = tarfile.TarInfo(path.relative_to(source).as_posix())
                info.size, info.mode, info.mtime = path.stat().st_size, 0o644, 0
                with path.open("rb") as content:
                    archive.addfile(info, content)


def archive_source_evidence(evidence: Path, output: Path) -> None:
    verify_evidence(evidence)
    archive_directory(evidence, output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        archive_source_evidence(args.evidence, args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"source evidence archive failed: {error}\n")


if __name__ == "__main__":
    main()
