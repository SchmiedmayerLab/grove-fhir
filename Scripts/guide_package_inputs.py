"""Record the public package selections from each isolated guide build."""

# This source file is part of the Grove FHIR open-source project
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
# SPDX-License-Identifier: MIT

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TOOLS = "hl7.fhir.uv.tools.r4#1.3.0"
# Exact resource count of the checksum-pinned tools 1.3.0 package's root JSON index.
TOOLS_RESOURCE_COUNT = 128
ANSI = re.compile(r"\x1b\[[0-9;]*m")
IDENTITY = r"[a-z0-9][a-z0-9.-]*#[A-Za-z0-9][A-Za-z0-9.+-]*"


def digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or unsafe guide input: {path}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def allowed_cache(manifest: dict, bootstrap: set[str], guide: str | None) -> tuple[set[str], set[str]]:
    template = manifest["toolchain"]["template"]
    public = bootstrap | {f"{template['packageId']}#{template['version']}"}
    local = set()
    if guide is not None:
        guides = {entry["source"]: entry["packageId"] for entry in manifest["guides"]}
        local = {f"{package}#{manifest['releaseVersion']}" for package in guides.values()}
        local.add(f"{guides[guide]}#dev")
    return public, local


def validate_cache(cache: list[str], public: set[str], local: set[str]) -> None:
    if len(cache) != len(set(cache)) or not public <= set(cache) or set(cache) - public - local:
        raise ValueError(f"guide package cache differs from verified inventory: "
                         f"missing={sorted(public - set(cache))}, unexpected={sorted(set(cache) - public - local)}")


def cache_inventory(cache: Path) -> list[str]:
    if cache.is_symlink() or not cache.is_dir():
        raise ValueError(f"missing or unsafe guide package cache: {cache}")
    packages = []
    for entry in cache.iterdir():
        if entry.name == "packages.ini" and entry.is_file() and not entry.is_symlink():
            continue
        if entry.is_symlink() or not entry.is_dir() or not re.fullmatch(IDENTITY, entry.name):
            raise ValueError(f"unexpected guide cache entry: {entry.name}")
        metadata_path = entry / "package/package.json"
        digest(metadata_path)
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        package_id, version = entry.name.split("#")
        if metadata.get("name") != package_id or (
                version != "dev" and metadata.get("version") != version):
            raise ValueError(f"guide cache metadata mismatch: {entry.name}")
        packages.append(entry.name)
    return sorted(packages)


def selections(log: Path, public: set[str], declared: set[str], manifest: dict, *, builds: int = 1) -> dict:
    text = ANSI.sub("", log.read_text(encoding="utf-8"))
    if builds > 1:
        # Each rebuild must independently have the complete same selection.
        ends = [match.end() for match in re.finditer(r"^Finished @ [^\n]+$", text, re.M)]
        if len(ends) != builds:
            raise ValueError("missing Publisher rebuild completion")
        results = [parse_selection_text(text[start:end], public, declared, manifest)
                   for start, end in zip([0, *ends[:-1]], ends)]
        if any(result != results[0] for result in results[1:]):
            raise ValueError("publication rebuild package selections differ")
        if re.search(r"^Sushi: .*\b(?:Resolved|Attempting to download|Downloaded|Loaded)\b|"
                     r"^Run Sushi on |^Load Package |^Core Package |^Load Template from |"
                     r"^Initialization complete|^Built\. Times:|^Sushi: .*\b\d+ Errors\s+\d+ Warnings\s*\|",
                     text[ends[-1]:], re.M):
            raise ValueError("unexpected package selection after final completion")
        return results[0]
    return parse_selection_text(text, public, declared, manifest)


def parse_selection_text(text: str, public: set[str], declared: set[str], manifest: dict) -> dict:
    if re.search(r"^Sushi: .*\b(?:Resolved|Attempting to download|Downloaded)\b.*#", text, re.M):
        raise ValueError("SUSHI resolved or downloaded a package during offline replay")
    template = manifest["toolchain"]["template"]
    expected_template = f"{template['packageId']}#{template['version']}"
    expected_core = f"hl7.fhir.r4.core#{manifest['fhirVersion']}"
    lines = text.splitlines()

    def phase(pattern: str) -> tuple[int, str]:
        matches = [(index, line) for index, line in enumerate(lines) if re.match(pattern, line)]
        if len(matches) != 1:
            raise ValueError("incomplete or duplicated build phase")
        return matches[0]

    sushi_start, _ = phase(r"^Run Sushi on ")
    sushi_end, summary = phase(r"^Sushi: .*\b\d+ Errors\s+\d+ Warnings\s*\|")
    template_index, template_line = phase(r"^Load Template from ")
    core_index, core_line = phase(r"^Core Package ")
    initialized, _ = phase(r"^Initialization complete(?=\s|$)")
    built, _ = phase(r"^Built\. Times:")
    finished, _ = phase(r"^Finished @ \S")
    if (not sushi_start < sushi_end < template_index < core_index < initialized < built < finished
            or not re.search(r"\b0 Errors\s+\d+ Warnings\s*\|", summary)
            or not re.match(rf"^Load Template from {re.escape(expected_template)}(?=\s|$)", template_line)
            or not re.match(rf"^Core Package {re.escape(expected_core)}(?=\s|$)", core_line)):
        raise ValueError("invalid build phase order or unexpected Publisher core/template selection")
    sushi = set()
    publisher = set()
    for index, line in enumerate(lines):
        if re.match(r"^Sushi: info\s+Loaded ", line) and not sushi_start < index < sushi_end:
            raise ValueError("SUSHI package load record outside SUSHI phase")
        if re.match(r"^Sushi: info\s+Loaded virtual package ", line):
            if not re.match(r"^Sushi: info\s+Loaded virtual package "
                            r"(?:sushi-r5forR4#1\.0\.0|sushi-local#LOCAL) with \d+ resources\b", line):
                raise ValueError("unrecognized SUSHI virtual package")
        elif re.match(r"^Sushi: info\s+Loaded ", line):
            match = re.match(rf"^Sushi: info\s+Loaded ({IDENTITY}) with ([1-9]\d*) resources\b", line)
            if match is None:
                raise ValueError("unrecognized SUSHI package load record")
            if match[1] in sushi:
                raise ValueError(f"duplicate SUSHI package load record: {match[1]}")
            if match[1] == TOOLS and int(match[2]) != TOOLS_RESOURCE_COUNT:
                raise ValueError("SUSHI did not load the exact pinned tools resource count")
            sushi.add(match[1])
        elif line.startswith("Load Package "):
            if not core_index < index < initialized:
                raise ValueError("Publisher package load record outside Publisher initialization")
            match = re.match(rf"^Load Package ({IDENTITY})(?=\s|$)", line)
            if match is None:
                raise ValueError("unrecognized Publisher package load record")
            publisher.add(match[1])
    expected_sushi = declared | {expected_core, TOOLS}
    if (sushi != expected_sushi
            or {item for item in sushi if item.startswith("hl7.fhir.r4.core#")} != {expected_core}
            or {item for item in sushi if item.startswith("hl7.fhir.uv.tools.r4#")} != {TOOLS}):
        raise ValueError(f"SUSHI package selection differs from declared dependencies: "
                         f"missing={sorted(expected_sushi - sushi)}, unexpected={sorted(sushi - expected_sushi)}")
    # Publisher also loads transitive public dependencies. Require every authored
    # dependency and the tools package, permitting only checksum-pinned public
    # transitive inputs. The complete observed Publisher roster is retained.
    required_publisher = declared | {TOOLS}
    if not required_publisher <= publisher or publisher - public - declared:
        raise ValueError(f"Publisher package selection differs from declared dependencies and verified inventory: "
                         f"missing={sorted(required_publisher - publisher)}, "
                         f"unexpected={sorted(publisher - public - declared)}")
    return {"sushi": sorted(sushi), "publisher": sorted(publisher),
            "publisherCore": expected_core, "publisherTemplate": expected_template,
            "sushiToolsResourceCount": TOOLS_RESOURCE_COUNT}


# Only the package-cache indexes generated by the loader/Publisher are mutable.
# They are freshly derived in each isolated cache; all other regular files are bound.
CACHE_INDEXES = {".index.db", "package/.index.db"}


def package_content(directory: Path) -> str:
    rows = []
    for entry in sorted(directory.rglob("*")):
        relative = entry.relative_to(directory).as_posix()
        if entry.is_symlink():
            raise ValueError(f"unsafe package cache member: {entry}")
        if entry.is_dir():
            continue
        if not entry.is_file():
            raise ValueError(f"unsafe package cache member: {entry}")
        if relative not in CACHE_INDEXES:
            rows.append([relative, digest(entry)])
    if not rows:
        raise ValueError(f"empty package cache: {directory}")
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def cache_content(cache: Path) -> dict[str, str]:
    return {name: package_content(cache / name) for name in cache_inventory(cache)}


def declared_dependencies(manifest: dict, guide: str) -> set[str]:
    entry = next(entry for entry in manifest["guides"] if entry["source"] == guide)
    declared = entry["directDependencies"]
    if len(declared) != len(set(declared)) or any(not re.fullmatch(IDENTITY, item) for item in declared):
        raise ValueError(f"invalid declared dependency roster: {guide}")
    return set(declared)


def local_archives(root: Path, manifest: dict, guide: str) -> dict[str, str]:
    guides = {entry["packageId"]: entry for entry in manifest["guides"]}
    entry = next(entry for entry in guides.values() if entry["source"] == guide)
    result = {}
    for identity in sorted(declared_dependencies(manifest, guide)):
        name, version = identity.split("#")
        if name in guides:
            if version != manifest["releaseVersion"] or name == entry["packageId"]:
                raise ValueError(f"unverified local dependency: {identity}")
            source = root / guides[name]["source"] / "output/package.tgz"
            staged = root / ".build/guide-packages" / guide / f"{name}-{version}.tgz"
            sha = digest(source)
            if digest(staged) != sha:
                raise ValueError(f"staged local dependency archive differs: {identity}")
            result[identity] = sha
    return result


def verify_local_payload(root: Path, manifest: dict, cache: Path, dependencies: dict[str, str]) -> None:
    # The existing cache helper extracts the archive into package/. Verify every
    # source member of that directory directly, including non-JSON package inputs.
    guides = {entry["packageId"]: entry["source"] for entry in manifest["guides"]}
    for identity, sha in dependencies.items():
        name, _ = identity.split("#")
        archive = root / guides[name] / "output/package.tgz"
        if digest(archive) != sha:
            raise ValueError(f"local dependency changed: {identity}")
        seen = set()
        package_files = set()
        with tarfile.open(archive, "r:gz") as stream:
            for member in stream:
                path = Path(member.name)
                if path.is_absolute() or ".." in path.parts or not (member.isfile() or member.isdir()):
                    raise ValueError(f"unsafe local package member: {member.name}")
                relative = path.as_posix()
                if relative in seen:
                    raise ValueError(f"duplicate local package member: {relative}")
                seen.add(relative)
                if member.isfile() and relative.startswith("package/") and relative not in CACHE_INDEXES:
                    package_files.add(relative)
                    payload = stream.extractfile(member)
                    assert payload is not None
                    if hashlib.file_digest(payload, "sha256").hexdigest() != digest(cache / identity / relative):
                        raise ValueError(f"local package cache content changed: {identity}/{relative}")
        package_directory = cache / identity / "package"
        cached_files = {entry.relative_to(cache / identity).as_posix()
                        for entry in package_directory.rglob("*") if entry.is_file()} - CACHE_INDEXES
        if "package/package.json" not in seen or cached_files != package_files:
            raise ValueError(f"local package payload roster changed: {identity}")


def source_binding(root: Path, revision: str) -> dict:
    return {"sourceRevision": revision, "releaseManifestSha256": digest(root / "catalog/release-manifest.json")}


def seed_path(root: Path) -> Path:
    return root / ".build/parallel-homes/seed.json"


def seed_cache(root: Path) -> Path:
    return root / ".build/parallel-homes/seed/.fhir/packages"


def write_record(path: Path, data: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, sort_keys=True)
        stream.write("\n")


def read_record(path: Path) -> dict:
    digest(path)
    return json.loads(path.read_text(encoding="utf-8"))


def archive_pins(manifest: dict, bootstrap: dict[str, str], tools: Path) -> dict[str, str]:
    template = manifest["toolchain"]["template"]
    expected = {**bootstrap, f"{template['packageId']}#{template['version']}": template["sha256"]}
    for identity, sha in expected.items():
        name, version = identity.split("#")
        if digest(tools / f"{name}-{version}.tgz") != sha:
            raise ValueError(f"bootstrap archive changed: {identity}")
    return expected


def archive_seed_content(root: Path, tools: Path, pins: dict[str, str]) -> dict[str, str]:
    """Independently install the verified archives using the existing package installer."""
    with tempfile.TemporaryDirectory(prefix="grove-guide-seed-") as directory:
        cache = Path(directory)
        for identity in sorted(pins):
            name, version = identity.split("#")
            archive = tools / f"{name}-{version}.tgz"
            try:
                # This is the same offline archive installer used by bootstrap,
                # including the deterministic Publisher template repairs.
                subprocess.run(["node", str(root / "Scripts/cache-fhir-package.cjs"),
                                "--cache-root", str(cache), str(archive)],
                               cwd=root, check=True, stdout=subprocess.DEVNULL)
            except subprocess.CalledProcessError as error:
                raise ValueError(f"verified package installation failed: {identity}") from error
        installed = cache_content(cache)
        if set(installed) != set(pins):
            raise ValueError("reference installation differs from verified archive roster")
        return installed


def verify_seed(root: Path, manifest: dict, bootstrap: dict[str, str], revision: str, tools: Path) -> dict:
    recorded = read_record(seed_path(root))
    actual = cache_content(seed_cache(root))
    validate_cache(list(actual), *allowed_cache(manifest, set(bootstrap), None))
    pins = archive_pins(manifest, bootstrap, tools)
    # A digest computed from the warm cache alone is circular. Compare both its
    # current bytes and the recorded baseline against one independent install.
    reference = archive_seed_content(root, tools, pins)
    if actual != reference:
        raise ValueError("verified public seed content differs from the pinned archive installation")
    expected = {**source_binding(root, revision), "content": reference, "archiveSHA256": pins}
    if recorded != expected:
        raise ValueError("verified public seed content or source changed")
    return expected


def before_path(root: Path, guide: str) -> Path:
    return root / ".build/parallel-homes" / f"{guide}.before.json"


def prepare_guide(root: Path, manifest: dict, revision: str, guide: str, cache: Path) -> dict:
    seed = read_record(seed_path(root))
    if {key: seed[key] for key in source_binding(root, revision)} != source_binding(root, revision):
        raise ValueError("public seed source changed")
    dependencies = local_archives(root, manifest, guide)
    content = cache_content(cache)
    if set(content) != set(seed["content"]) | set(dependencies):
        raise ValueError("unexpected pre-Publisher package cache roster")
    if any(content[name] != value for name, value in seed["content"].items()):
        raise ValueError("cloned public seed content changed")
    verify_local_payload(root, manifest, cache, dependencies)
    return {**source_binding(root, revision), "guide": guide, "dependencies": dependencies, "content": content,
            "seedArchiveSHA256": seed["archiveSHA256"]}


def receipt(root: Path, manifest: dict, bootstrap: set[str], revision: str, guide: str,
            before: dict, after: dict[str, str]) -> dict:
    seed = read_record(seed_path(root))
    dependencies = local_archives(root, manifest, guide)
    public, _ = allowed_cache(manifest, bootstrap, guide)
    own = next(entry["packageId"] for entry in manifest["guides"] if entry["source"] == guide) + "#dev"
    if (before != {**source_binding(root, revision), "guide": guide, "dependencies": dependencies,
                   "content": before["content"], "seedArchiveSHA256": seed["archiveSHA256"]}
            or set(before["content"]) != public | set(dependencies)
            or any(before["content"][name] != value for name, value in seed["content"].items())
            or set(after) - set(before["content"]) - {own}
            or any(after.get(name) != value for name, value in before["content"].items())):
        raise ValueError("verified pre/post cache content or local dependencies changed")
    log = root / ".build/parallel-homes" / f"{guide}.log"
    package = root / guide / "output/package.tgz"
    log_sha = digest(log)
    log_text = ANSI.sub("", log.read_text(encoding="utf-8"))
    if (f"Artifact allowlist matches exact generated SUSHI output for: {guide}" not in log_text
            or not re.search(rf"^{re.escape(guide)}: .*\bunsuppressed-errors=0\b", log_text, re.M)):
        raise ValueError("guide log lacks successful artifact and QA checks")
    declared = declared_dependencies(manifest, guide)
    if not declared <= set(before["content"]):
        raise ValueError("declared package absent from verified cache")
    selected = selections(log, public, declared, manifest)
    if not set(selected["sushi"] + selected["publisher"]) <= set(after):
        raise ValueError("observed package absent from verified cache")
    return {**before, "postContent": after, **selected, "logSHA256": log_sha,
            "packageSHA256": digest(package),
            "qaJsonSHA256": digest(package.with_name("qa.json")),
            "qaHtmlSHA256": digest(package.with_name("qa.html"))}


def verify_build_inputs(root: Path, manifest: dict, bootstrap: dict[str, str], revision: str, tools: Path) -> list[dict]:
    verify_seed(root, manifest, bootstrap, revision, tools)
    result = []
    for entry in manifest["guides"]:
        guide = entry["source"]
        path = root / ".build/parallel-homes" / f"{guide}.inputs.json"
        recorded = read_record(path)
        before = read_record(before_path(root, guide))
        expected = receipt(root, manifest, set(bootstrap), revision, guide, before, recorded["postContent"])
        if recorded != expected:
            raise ValueError(f"guide package input evidence changed: {guide}")
        result.append(expected)
    return result


def release_artifact_hashes(package_id: str, version: str, receipt: dict) -> dict[str, str]:
    stem = f"{package_id}-{version}"
    return {f"{stem}.tgz": receipt["packageSHA256"],
            f"{stem}-qa.json": receipt["qaJsonSHA256"],
            f"{stem}-qa.html": receipt["qaHtmlSHA256"]}

def apply_publication_release_label(snapshot: dict, release_label: str) -> None:
    """Predict the single ImplementationGuide parameter changed by publication staging."""
    try:
        from fhir_package_semantic_snapshot import semantic_hash
    except ModuleNotFoundError:
        from Scripts.fhir_package_semantic_snapshot import semantic_hash
    if release_label not in {"draft", "release", "trial-use"}:
        raise ValueError("unsupported publication release label")
    roots = [entry for entry in snapshot["implementationGuides"].values()
             if entry["resource"].get("resourceType") == "ImplementationGuide"
             and entry["resource"].get("packageId") == snapshot["package"]["name"]]
    if len(roots) != 1:
        raise ValueError("publication requires exactly one root ImplementationGuide")
    entry = roots[0]
    resource = entry["resource"]
    parameter_url = "http://hl7.org/fhir/tools/StructureDefinition/ig-parameter"
    labels = [extension for extension in resource["definition"].get("extension", [])
              if extension.get("url") == parameter_url
              and any(child.get("url") == "code" and child.get("valueCode") == "releaselabel"
                      for child in extension.get("extension", []))]
    expected = {"url": parameter_url, "extension": [
        {"url": "code", "valueCode": "releaselabel"},
        {"url": "value", "valueString": "ci-build"},
    ]}
    if labels != [expected]:
        raise ValueError("source ImplementationGuide requires the exact ci-build release label")
    labels[0]["extension"][1]["valueString"] = release_label
    entry["sha256"] = semantic_hash(resource)


def verify_publication_package(source: Path, published: Path, expected_sha: str, *, release_label: str) -> str:
    try:
        from fhir_package_semantic_snapshot import create_snapshot, semantic_hash
    except ModuleNotFoundError:
        from Scripts.fhir_package_semantic_snapshot import create_snapshot, semantic_hash
    if digest(source) != expected_sha:
        raise ValueError("publication source package differs from source-build evidence")
    expected = create_snapshot(source)
    apply_publication_release_label(expected, release_label)
    actual = create_snapshot(published)
    if expected != actual:
        raise ValueError(f"publication package differs semantically from source evidence: {published}")
    return semantic_hash(actual)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--guide")
    parser.add_argument("--before", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "catalog/release-manifest.json").read_text(encoding="utf-8"))
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip():
        raise ValueError("guide input evidence requires a clean source revision")
    listing = subprocess.check_output(["bash", str(ROOT / "Scripts/download-fhir-tools.sh"),
                                       "--list-bootstrap-packages"], text=True)
    bootstrap = {f"{name}#{version}": sha for name, version, sha in
                 (line.split("|") for line in listing.splitlines())}
    if args.guide is None:
        content = cache_content(args.cache)
        validate_cache(list(content), *allowed_cache(manifest, set(bootstrap), None))
        write_record(seed_path(ROOT), {**source_binding(ROOT, revision), "content": content,
                                       "archiveSHA256": archive_pins(manifest, bootstrap, ROOT / ".build/fhir-tools")})
    elif args.before:
        result = prepare_guide(ROOT, manifest, revision, args.guide, args.cache)
        write_record(before_path(ROOT, args.guide), result)
    else:
        before = read_record(before_path(ROOT, args.guide))
        result = receipt(ROOT, manifest, set(bootstrap), revision, args.guide, before, cache_content(args.cache))
        output = ROOT / ".build/parallel-homes" / f"{args.guide}.inputs.json"
        write_record(output, result)


if __name__ == "__main__":
    main()
