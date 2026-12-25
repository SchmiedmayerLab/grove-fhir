"""Record the public package selections from each isolated guide build."""

# This source file is part of the Grove FHIR open-source project
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
# SPDX-License-Identifier: MIT

from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sqlite3
import subprocess
import tarfile
import tempfile
import unicodedata


ROOT = Path(__file__).resolve().parents[1]
TOOLS = "hl7.fhir.uv.tools.r4#1.3.0"
# Exact resource count of the checksum-pinned tools 1.3.0 package's root JSON index.
TOOLS_RESOURCE_COUNT = 128
ANSI = re.compile(r"\x1b\[[0-9;]*m")
IDENTITY = r"[a-z0-9][a-z0-9.-]*#[A-Za-z0-9][A-Za-z0-9.+-]*"
SUSHI_SUMMARY = r"^Sushi: .*\b(?P<errors>\d+) Errors?\s+\d+ Warnings?\s*\|"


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
                     r"^Initialization complete|^Built\. Times:|" + SUSHI_SUMMARY,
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
    sushi_end, summary_line = phase(SUSHI_SUMMARY)
    summary = re.match(SUSHI_SUMMARY, summary_line)
    template_index, template_line = phase(r"^Load Template from ")
    core_index, core_line = phase(r"^Core Package ")
    initialized, _ = phase(r"^Initialization complete(?=\s|$)")
    built, _ = phase(r"^Built\. Times:")
    finished, _ = phase(r"^Finished @ \S")
    if (not sushi_start < sushi_end < template_index < core_index < initialized < built < finished
            or summary is None or summary["errors"] != "0"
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


INDEX_NAMES = {".index.json", ".index.db"}


def index_database_digest(path: Path) -> str:
    """Bind SQLite index schema and logical rows, independent of page layout."""
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            schema = db.execute("SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name").fetchall()
            if ([(kind, name, table) for kind, name, table, _ in schema] != [
                    ("index", "sqlite_autoindex_ResourceList_1", "ResourceList"),
                    ("table", "ResourceList", "ResourceList")]
                    or db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]):
                raise ValueError(f"unexpected package index database schema or integrity: {path}")
            rows = db.execute("SELECT * FROM ResourceList ORDER BY FileName COLLATE BINARY").fetchall()
            if any(value is not None and not isinstance(value, str) for row in rows for value in row):
                raise ValueError(f"unexpected package index database value: {path}")
            metadata = [db.execute(f"PRAGMA {key}").fetchone() for key in ("user_version", "application_id")]
            return hashlib.sha256(json.dumps([schema, metadata, rows], separators=(",", ":")).encode()).hexdigest()
    except sqlite3.Error as error:
        raise ValueError(f"invalid package index database: {path}") from error


def package_files(directory: Path) -> dict[str, str]:
    rows = {}
    for entry in sorted(directory.rglob("*")):
        if entry.is_symlink():
            raise ValueError(f"unsafe package cache member: {entry}")
        if entry.is_dir():
            continue
        if not entry.is_file():
            raise ValueError(f"unsafe package cache member: {entry}")
        rows[entry.relative_to(directory).as_posix()] = digest(entry)
    if not rows:
        raise ValueError(f"empty package cache: {directory}")
    return rows


def content_digest(directory: Path, rows: dict[str, str], *, raw: bool = False) -> str:
    # Every path remains in the digest. Only the SQLite representation is
    # canonicalized, and its full archive bytes are also recorded before indexing.
    values = [[name, index_database_digest(directory / name) if not raw and Path(name).name == ".index.db" else sha]
              for name, sha in sorted(rows.items())]
    return hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


def package_content(directory: Path, *, raw: bool = False) -> str:
    return content_digest(directory, package_files(directory), raw=raw)


def cache_content(cache: Path, *, raw: bool = False) -> dict[str, str]:
    return {name: package_content(cache / name, raw=raw) for name in cache_inventory(cache)}


def verify_index_changes(before: dict[str, str], after: dict[str, str], directories: set[str]) -> None:
    if before.keys() - after.keys():
        raise ValueError("Publisher indexing removed package payload")
    for name, sha in after.items():
        path = Path(name)
        if before.get(name) != sha and (path.name not in INDEX_NAMES or path.parent.as_posix() not in directories):
            raise ValueError(f"Publisher indexing altered package payload: {name}")


def normalize_packages(
    root: Path, manifest: dict, cache: Path, identities: set[str],
    tools: Path | None = None, *, expected_raw: dict[str, str] | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    """Index installed archives with the same pinned library before package consumption."""
    if not identities:
        return {}, {}
    inventory = set(cache_inventory(cache))
    if not identities <= inventory:
        raise ValueError("missing package to normalize")
    template = manifest["toolchain"]["template"]
    template_identity = f"{template['packageId']}#{template['version']}"
    before = {identity: package_files(cache / identity) for identity in sorted(identities)}
    raw = {identity: content_digest(cache / identity, files, raw=True) for identity, files in before.items()}
    if expected_raw is not None and raw != expected_raw:
        raise ValueError("installed package content differs from independent archive installation")
    directories = {identity: {".", *(path.relative_to(cache / identity).as_posix()
                                     for path in (cache / identity).rglob("*") if path.is_dir())}
                   for identity in before}
    packages = sorted(identities - {template_identity})
    if packages:
        publisher = (tools or root / ".build/fhir-tools") / "publisher.jar"
        if digest(publisher) != manifest["toolchain"]["igPublisher"]["sha256"]:
            raise ValueError("Publisher index library checksum mismatch")
        java = root / ".build/jdk21/Contents/Home/bin/java"
        command = str(java) if java.is_file() else "java"
        # The direct library entry point reads only the supplied cache folders.
        with tempfile.TemporaryDirectory(prefix="grove-index-java-") as temporary:
            subprocess.run([command, "-Xmx1g", f"-Djava.io.tmpdir={temporary}", "-cp", str(publisher.resolve()),
                            str(root / "Scripts/NormalizePackageIndexes.java"),
                            *(str((cache / identity).resolve()) for identity in packages)],
                           cwd=root, check=True)
    if set(cache_inventory(cache)) != inventory:
        raise ValueError("Publisher indexing altered package roster")
    normalized = {}
    for identity, original in before.items():
        directory = cache / identity
        after = package_files(directory)
        verify_index_changes(original, after, directories[identity])
        normalized[identity] = content_digest(directory, after)
    return raw, normalized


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


def local_archive_inputs(root: Path, manifest: dict, dependencies: dict[str, str]) -> dict[str, tuple[Path, str]]:
    guides = {entry["packageId"]: entry["source"] for entry in manifest["guides"]}
    return {identity: (root / guides[identity.split("#")[0]] / "output/package.tgz", sha)
            for identity, sha in dependencies.items()}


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


def archive_component_key(component: str) -> str:
    """Conservative canonical caseless comparison across filesystem platforms."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", component).casefold())


def verify_archive_members(archive: Path) -> None:
    members = set()
    files = set()
    directories = set()
    spellings: dict[tuple[str, ...], PurePosixPath] = {}
    template = False

    def register(path: PurePosixPath) -> tuple[str, ...]:
        key = tuple(archive_component_key(component) for component in path.parts)
        previous = spellings.setdefault(key, path)
        if previous != path:
            raise ValueError(f"package archive spelling collision: {previous} and {path}")
        return key

    with tarfile.open(archive, "r:gz") as stream:
        for member in stream:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or not (member.isfile() or member.isdir()):
                raise ValueError(f"unsafe package archive member: {member.name}")
            key = register(path)
            if key in members:
                raise ValueError(f"duplicate package archive member: {path}")
            members.add(key)
            directories.update(register(parent) for parent in path.parents)
            if member.isdir():
                directories.add(key)
            else:
                files.add(key)
            if member.name == "package/package.json" and member.isfile():
                # Match cache-fhir-package.cjs's metadata reading limit and template branch.
                if member.size > 1024 * 1024:
                    raise ValueError("package/package.json exceeds the size limit")
                metadata = json.load(stream.extractfile(member))
                if not isinstance(metadata, dict):
                    raise ValueError("invalid package metadata")
                template = metadata.get("type") == "fhir.template"
    if collisions := files & directories:
        raise ValueError(f"package archive file/directory collision: {spellings[min(collisions)]}")
    if not template:
        # DiskBasedPackageCache moves whole root entries into package/ with rename,
        # which can replace an existing destination instead of merging resources.
        # Compare destinations with the same canonical component keys.
        paths = files | directories
        root = {parts[0] for parts in paths if parts and parts[0] != "package"}
        nested = {parts[1] for parts in paths if len(parts) > 1 and parts[0] == "package"}
        if collisions := root & nested:
            raise ValueError(f"package archive relocation collision: package/{min(collisions)}")


def archive_reference(root: Path, manifest: dict, archives: dict[str, tuple[Path, str]],
                      tools: Path | None = None) -> tuple[dict[str, str], dict[str, str]]:
    """Independently install and index the exact archives with the production tools."""
    if not archives:
        return {}, {}
    with tempfile.TemporaryDirectory(prefix="grove-package-reference-") as directory:
        cache = Path(directory)
        installed = set()
        for identity, (archive, sha) in sorted(archives.items()):
            if digest(archive) != sha:
                raise ValueError(f"package archive changed: {identity}")
            verify_archive_members(archive)
            try:
                # This is the same offline archive installer used by bootstrap,
                # including the deterministic Publisher template repairs.
                subprocess.run(["node", str(root / "Scripts/cache-fhir-package.cjs"),
                                "--cache-root", str(cache), str(archive)],
                               cwd=root, check=True, stdout=subprocess.DEVNULL)
            except subprocess.CalledProcessError as error:
                raise ValueError(f"verified package installation failed: {identity}") from error
            if digest(archive) != sha:
                raise ValueError(f"package archive changed during installation: {identity}")
            installed.add(identity)
            if set(cache_inventory(cache)) != installed:
                raise ValueError(f"reference installation differs from verified archive roster: {identity}")
        return normalize_packages(root, manifest, cache, set(archives), tools)


def archive_seed_content(root: Path, manifest: dict, tools: Path, pins: dict[str, str]) -> tuple[dict, dict]:
    archives = {identity: (tools / (identity.replace("#", "-") + ".tgz"), sha) for identity, sha in pins.items()}
    return archive_reference(root, manifest, archives, tools)


def verify_installed_packages(root: Path, manifest: dict, cache: Path, archives: dict[str, tuple[Path, str]],
                              tools: Path | None = None) -> tuple[dict[str, str], dict[str, str]]:
    """Bind the complete installation before indexing and the independently derived result after it."""
    raw, expected = archive_reference(root, manifest, archives, tools)
    actual_raw, actual = normalize_packages(root, manifest, cache, set(archives), tools, expected_raw=raw)
    if actual_raw != raw or actual != expected:
        raise ValueError("normalized package content differs from independent archive installation")
    return raw, expected


def verify_seed(root: Path, manifest: dict, bootstrap: dict[str, str], revision: str, tools: Path) -> dict:
    recorded = read_record(seed_path(root))
    actual = cache_content(seed_cache(root))
    validate_cache(list(actual), *allowed_cache(manifest, set(bootstrap), None))
    pins = archive_pins(manifest, bootstrap, tools)
    # A digest computed from the warm cache alone is circular. Compare both its
    # current bytes and the recorded baseline against one independent install.
    raw, reference = archive_seed_content(root, manifest, tools, pins)
    if actual != reference:
        raise ValueError("verified public seed content differs from the pinned archive installation")
    expected = {**source_binding(root, revision), "content": reference, "archiveContent": raw, "archiveSHA256": pins}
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
    if set(cache_inventory(cache)) != set(seed["content"]) | set(dependencies):
        raise ValueError("unexpected pre-Publisher package cache roster")
    if any(package_content(cache / name) != value for name, value in seed["content"].items()):
        raise ValueError("cloned public seed content changed")
    local_raw, local = verify_installed_packages(root, manifest, cache, local_archive_inputs(root, manifest, dependencies))
    content = {**seed["content"], **local}
    return {**source_binding(root, revision), "guide": guide, "dependencies": dependencies, "content": content,
            "seedArchiveSHA256": seed["archiveSHA256"], "seedArchiveContent": seed["archiveContent"],
            "localArchiveContent": local_raw}


def receipt(root: Path, manifest: dict, bootstrap: set[str], revision: str, guide: str,
            before: dict, after: dict[str, str]) -> dict:
    seed = read_record(seed_path(root))
    dependencies = local_archives(root, manifest, guide)
    public, _ = allowed_cache(manifest, bootstrap, guide)
    own = next(entry["packageId"] for entry in manifest["guides"] if entry["source"] == guide) + "#dev"
    if (before != {**source_binding(root, revision), "guide": guide, "dependencies": dependencies,
                   "content": before["content"], "seedArchiveSHA256": seed["archiveSHA256"],
                   "seedArchiveContent": seed["archiveContent"], "localArchiveContent": before["localArchiveContent"]}
            or set(before["content"]) != public | set(dependencies)
            or set(before["localArchiveContent"]) != set(dependencies)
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
    dependencies = {entry["source"]: local_archives(root, manifest, entry["source"]) for entry in manifest["guides"]}
    all_local = {}
    for guide_dependencies in dependencies.values():
        for identity, sha in guide_dependencies.items():
            if all_local.setdefault(identity, sha) != sha:
                raise ValueError(f"inconsistent local dependency archive: {identity}")
    # Reinstall each unique local dependency once, even if several receipts use it.
    raw, normalized = archive_reference(root, manifest, local_archive_inputs(root, manifest, all_local), tools)
    result = []
    for entry in manifest["guides"]:
        guide = entry["source"]
        path = root / ".build/parallel-homes" / f"{guide}.inputs.json"
        recorded = read_record(path)
        before = read_record(before_path(root, guide))
        if (before.get("localArchiveContent") != {name: raw[name] for name in dependencies[guide]}
                or any(before["content"].get(name) != normalized[name] for name in dependencies[guide])):
            raise ValueError(f"local dependency receipt differs from independent archive installation: {guide}")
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
        inventory = cache_inventory(args.cache)
        validate_cache(inventory, *allowed_cache(manifest, set(bootstrap), None))
        pins = archive_pins(manifest, bootstrap, ROOT / ".build/fhir-tools")
        raw, content = normalize_packages(ROOT, manifest, args.cache, set(pins))
        write_record(seed_path(ROOT), {**source_binding(ROOT, revision), "content": content,
                                       "archiveContent": raw, "archiveSHA256": pins})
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
