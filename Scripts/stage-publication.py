#!/usr/bin/env python3
"""Stage all guides with the pinned HL7 Publisher's standard -go-publish process.

All mutations are confined to a fresh workspace under .build. No website, tag,
release, or upstream registry is changed by this command.
"""

# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
# SPDX-License-Identifier: MIT

from __future__ import annotations

import argparse
import html
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tarfile
import urllib.request
from datetime import date
from pathlib import Path, PurePosixPath

try:
    from guide_package_inputs import (
        cache_content, cache_inventory, declared_dependencies, normalize_packages, release_artifact_hashes, selections,
        verify_installed_packages, verify_publication_package,
    )
except ModuleNotFoundError:
    from Scripts.guide_package_inputs import (
        cache_content, cache_inventory, declared_dependencies, normalize_packages, release_artifact_hashes, selections,
        verify_installed_packages, verify_publication_package,
    )


ROOT = Path(__file__).resolve().parents[1]
HISTORY_REVISION = "8a90b35a2d839cc463eaf3d1c04a02ea60abb998"
HISTORY_SHA256 = "4ec7696b16e32334d7b33b2c96132b51da6c4b4f3b4b59eed2d2423e05237146"


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "Scripts" / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PREPARE = load_module("prepare_publication", "prepare-pages.py")
CHECK = load_module("check_publication", "check-publication.py")
PLAN = load_module("publication_plan", "guide-build-plan.py")
ARCHIVES = load_module("source_evidence_archive", "archive-source-evidence.py")
archive_site = ARCHIVES.archive_directory
verify_evidence = ARCHIVES.verify_evidence


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def checked_extract(archive: Path, target: Path, *, strip_root: bool = False) -> None:
    """Only regular files/directories; never allow archives to escape the fresh stage."""
    with tarfile.open(archive, "r:gz") as source:
        for member in source:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or not (member.isfile() or member.isdir()):
                raise ValueError(f"unsafe publication archive member: {member.name}")
            parts = path.parts[1:] if strip_root else path.parts
            if not parts:
                continue
            destination = target.joinpath(*parts)
            if member.isdir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                stream = source.extractfile(member)
                assert stream is not None
                with destination.open("xb") as output:
                    shutil.copyfileobj(stream, output)


def hosts_version_copy(version: str) -> bool:
    """Whether a release keeps a complete, permanently hosted copy of every guide.

    Only the first release of a major version from 1.0.0 does. Every other release
    replaces the current publication: its version directory holds the package, and
    the complete guide stays downloadable from that version's GitHub release.
    """
    major, minor, patch = map(int, version.split("."))
    return major >= 1 and minor == patch == 0


def select_publish_pattern(package_list: Path, version: str) -> None:
    """Tell Publisher whether this release adds a complete version directory."""
    history = json.loads(package_list.read_text())
    if hosts_version_copy(version):
        history.pop("publish-pattern", None)
    else:
        history["publish-pattern"] = "current-only"
    write_json(package_list, history)


def version_page(title: str, version: str, status: str, publication_date: str, canonical: str) -> str:
    """Entry page for a version whose complete copy is a release download."""
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(title)} {version}</title></head><body>'
            f'<h1>{html.escape(title)} {version}</h1>'
            f'<p id="publish-box">Published version {version} ({html.escape(status)}), {publication_date}. '
            'This version is not hosted as a separate copy of the guide.</p>'
            f'<ul><li><a href="{canonical}/">Current publication</a></li>'
            f'<li><a href="{canonical}/history.html">Publication history</a></li>'
            '<li><a href="package.tgz">FHIR package</a></li>'
            '<li><a href="full-ig.zip">Complete guide archive</a></li></ul></body></html>\n')


def publication_request(guide: dict, metadata: dict, configuration: dict,
                        release: dict, first: bool) -> dict:
    canonical = CHECK.canonical_for_guide(configuration, guide)
    request = {
        "package-id": metadata["name"], "version": metadata["version"],
        "path": f"{canonical}/{metadata['version']}", "mode": "milestone",
        "status": release["status"], "sequence": release["sequence"],
        "desc": release["description"], "first": first,
    }
    if first:
        request.update({
            "category": "Infrastructure", "title": metadata["title"],
            "introduction": metadata.get("description", metadata["title"]),
            "ci-build": f"{configuration['previewBaseUrl']}/{guide['canonicalPath']}/ci-build",
            "registry-description": metadata.get("description", metadata["title"]),
            "registry-country": "us", "registry-authority": "Schmiedmayer Lab",
        })
        if not hosts_version_copy(metadata["version"]):
            request["publish-pattern"] = "current-only"
    return request


def check_published_guide(web: Path, guide: dict, configuration: dict, version: str) -> Path:
    """Publisher can report an error without a failing exit code: verify its outputs."""
    canonical = CHECK.canonical_for_guide(configuration, guide)
    guide_root = web / CHECK.safe_path(guide["canonicalPath"])
    published = guide_root / version
    complete = hosts_version_copy(version)
    for path in (*((published / "index.html", published / "qa.json") if complete else ()),
                 published / "package.tgz", guide_root / "history.html",
                 guide_root / "index.html", guide_root / "package.tgz", guide_root / "qa.json"):
        if not path.is_file():
            raise ValueError(f"Publisher did not produce {path}")
    metadata = CHECK.package_metadata(published / "package.tgz")
    if (metadata.get("version") != version or metadata.get("canonical") != canonical
            or metadata.get("url") != f"{canonical}/{version}"):
        raise ValueError("published package identity does not match the release")
    current = CHECK.package_metadata(guide_root / "package.tgz")
    if any(current.get(key) != metadata.get(key) for key in ("name", "version", "canonical", "url")):
        raise ValueError("current package identity does not match the published version")
    history = json.loads((guide_root / "package-list.json").read_text())
    entries = [row for row in history["list"] if row.get("version") == version]
    if len(entries) != 1 or entries[0].get("path") != f"{canonical}/{version}" or not entries[0].get("current"):
        raise ValueError("Publisher did not register the current version at its permanent URL")
    page = ((published if complete else guide_root) / "index.html").read_text()
    if 'id="publish-box"' not in page or "Publication Build: This will be filled" in page:
        raise ValueError("Publisher did not populate the release publish box")
    return published


def sanitize_site(web: Path, source_url: str, public_urls: dict[str, str]) -> None:
    """Remove private build metadata, retaining the Publisher's package bytes."""
    for database in web.rglob("package.db"):
        database.unlink()
    for path in web.rglob("*"):
        if not path.is_file() or path.suffix not in PREPARE.TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        text = PREPARE.replace_build_locations(text, ROOT, public_urls, source_url)
        # Publication runs use nested temporary guide copies, all within this checkout.
        text = text.replace("file://" + source_url, source_url)
        PREPARE.validate_portable_text(text, str(path.relative_to(web)), path.suffix)
        path.write_text(text, encoding="utf-8")


def check_previous_publication(previous: dict | None, releases: list[dict]) -> None:
    """Never assemble a replacement website that silently drops published history."""
    published = []
    for release in releases:
        tag = release.get("tag_name", "")
        if release.get("draft") or release.get("prerelease") or not re.fullmatch(r"\d+\.\d+\.\d+", tag):
            continue
        if any(asset["name"] == f"grove-fhir-publication-{tag}.tar.gz" for asset in release.get("assets", [])):
            published.append(tag)
    latest = max(published, key=lambda v: tuple(map(int, v.split('.'))), default=None)
    if (previous or {}).get("tag") != latest:
        raise ValueError(f"previousPublication must pin the latest published website archive: {latest}")


def restore_history(web: Path, previous_web: Path, guides: list[dict]) -> None:
    # Upstream refreshes historical banners. Restore sealed version directories
    # after all publication and sanitation steps to preserve their exact bytes.
    for guide in guides:
        old_root = previous_web / CHECK.safe_path(guide["canonicalPath"])
        if not (old_root / "package-list.json").exists():
            continue
        for entry in json.loads((old_root / "package-list.json").read_text())["list"]:
            old_version = entry.get("version", "")
            if old_version == "current":
                continue
            if not re.fullmatch(r"\d+\.\d+\.\d+", old_version):
                raise ValueError("unsupported historical version path")
            destination = web / CHECK.safe_path(guide["canonicalPath"]) / old_version
            if destination.exists():
                shutil.rmtree(destination)
            shutil.copytree(old_root / old_version, destination)


def check_package_portability(package: Path) -> None:
    with tarfile.open(package, "r:gz") as archive:
        for member in archive:
            if member.isfile() and PurePosixPath(member.name).suffix in PREPARE.TEXT_SUFFIXES:
                content = archive.extractfile(member)
                assert content is not None
                try:
                    text = content.read().decode("utf-8")
                except UnicodeDecodeError:
                    continue
                PREPARE.validate_portable_text(text, f"{package}:{member.name}", PurePosixPath(member.name).suffix)


def stage(*, output: Path, evidence: Path, publication_date: str) -> Path:
    date.fromisoformat(publication_date)
    configuration = PREPARE.load_configuration(ROOT / "publication/config.json")
    release = json.loads((ROOT / "publication/release.json").read_text())
    if release["status"] not in {"draft", "release", "trial-use"}:
        raise ValueError("publication status must be draft, release, or trial-use")
    for key in ("sequence", "description"):
        if not isinstance(release[key], str) or not release[key].strip():
            raise ValueError(f"publication {key} is required")
    version = json.loads((ROOT / "catalog/release-manifest.json").read_text())["releaseVersion"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("publication requires a stable numeric version")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip():
        raise ValueError("publication requires a clean source revision")
    workspace = ROOT / ".build" / f"publication-{version}"
    if workspace.exists():
        raise ValueError(f"publication workspace already exists: {workspace}")
    if (not output.resolve().is_relative_to((ROOT / ".build").resolve())
            or output.exists() or output.is_symlink()):
        raise ValueError("output must be a fresh directory under .build")
    verify_evidence(evidence)
    provenance = json.loads((evidence / f"build-provenance-{version}.json").read_text())
    if (provenance.get("sourceRevision") != revision or provenance.get("releaseVersion") != version
            or provenance.get("releaseManifestSha256") != CHECK.digest(ROOT / "catalog/release-manifest.json")):
        raise ValueError("source evidence must match this revision and release manifest")
    input_evidence = provenance["dependencyBootstrap"]["guidePackageInputs"]
    guide_inputs = {row["guide"]: row for row in input_evidence}
    manifest = json.loads((ROOT / "catalog/release-manifest.json").read_text())
    if len(guide_inputs) != len(input_evidence) or set(guide_inputs) != {entry["source"] for entry in manifest["guides"]}:
        raise ValueError("source evidence lacks exact guide input receipts")
    if any(row["sourceRevision"] != revision or row["releaseManifestSha256"] != provenance["releaseManifestSha256"]
           for row in input_evidence):
        raise ValueError("publication guide input receipts do not identify this source")
    # verify_evidence already hashed these files. Cross-check the verified
    # checksum ledger against the source-bound package and both QA digests.
    evidence_checksums = {name: sha for sha, name in
                          (line.split("  ", 1) for line in (evidence / "SHA256SUMS").read_text().splitlines())}
    for entry in manifest["guides"]:
        row = guide_inputs[entry["source"]]
        if any(evidence_checksums.get(name) != sha for name, sha in
               release_artifact_hashes(entry["packageId"], version, row).items()):
            raise ValueError(f"source guide package or QA evidence differs from receipt: {entry['source']}")
    archive_path = output / f"grove-fhir-publication-{version}.tar.gz"
    workspace.mkdir(parents=True)
    home = workspace / "fhir-home"
    subprocess.run([str(ROOT / "Scripts/download-fhir-tools.sh"), "--offline"], cwd=ROOT, check=True,
                   env=dict(os.environ, GROVE_FHIR_HOME_OVERRIDE=str(home)))
    cache = home / ".fhir/packages"
    public_identities = set(input_evidence[0]["seedArchiveSHA256"])
    if set(cache_inventory(cache)) != public_identities:
        raise ValueError("publication public cache roster differs from verified source-build seed")
    raw, public_content = normalize_packages(ROOT, manifest, cache, public_identities)
    for row in input_evidence:
        if (raw != row["seedArchiveContent"]
                or public_content != {name: sha for name, sha in row["content"].items() if name not in row["dependencies"]}):
            raise ValueError("publication public cache differs from verified source-build seed")
    web = workspace / "web"
    web.mkdir()
    previous = release.get("previousPublication")
    release_pages = json.loads(subprocess.check_output([
        "gh", "api", "--paginate", "--slurp", "repos/SchmiedmayerLab/grove-fhir/releases?per_page=100",
    ], text=True))
    check_previous_publication(previous, [item for page in release_pages for item in page])
    if previous:
        tag, checksum = previous["tag"], previous["sha256"]
        if not re.fullmatch(r"\d+\.\d+\.\d+", tag) or not re.fullmatch(r"[0-9a-f]{64}", checksum):
            raise ValueError("previous publication must pin a release tag and SHA-256")
        if tuple(map(int, tag.split('.'))) >= tuple(map(int, version.split('.'))):
            raise ValueError("previous publication must precede the new version")
        asset = f"grove-fhir-publication-{tag}.tar.gz"
        subprocess.run(["gh", "release", "download", tag, "--repo", "SchmiedmayerLab/grove-fhir",
                        "--pattern", asset, "--dir", str(workspace)], check=True)
        if CHECK.digest(workspace / asset) != checksum:
            raise ValueError("previous publication archive checksum mismatch")
        checked_extract(workspace / asset, web)
        previous_manifest = json.loads((web / "publication-manifest.json").read_text())
        if (previous_manifest.get("releaseVersion") != tag
                or previous_manifest.get("canonicalBaseUrl") != configuration["canonicalBaseUrl"]):
            raise ValueError("previous publication manifest does not match its tag and canonical host")
    previous_web = workspace / "previous"
    shutil.copytree(web, previous_web)
    setup = json.loads((ROOT / "publication/publish-setup.json").read_text())
    if setup["website"]["url"] != configuration["canonicalBaseUrl"]:
        raise ValueError("publication website and canonical base disagree")
    write_json(web / "publish-setup.json", setup)
    registry = workspace / "ig-registry.json"
    write_json(registry, {"guides": []})  # Local only; no upstream registry writes.
    feed_date = date.fromisoformat(publication_date).strftime("%a, %d %b %Y 00:00:00 GMT")
    for name in ("package-feed.xml", "publication-feed.xml"):
        if not (web / name).exists():
            (web / name).write_text(
                '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:fhir="http://hl7.org/fhir/feed"><channel>'
                '<title>Grove FHIR</title><description>Grove FHIR publications</description>'
                f'<link>{configuration["canonicalBaseUrl"]}</link>'
                f'<lastBuildDate>{feed_date}</lastBuildDate><pubDate>{feed_date}</pubDate></channel></rss>'
            )
    tools = ROOT / ".build/publication-tools"
    tools.mkdir(parents=True, exist_ok=True)
    history_archive = tools / f"history-{HISTORY_REVISION}.tar.gz"
    if not history_archive.exists():
        urllib.request.urlretrieve(
            f"https://api.github.com/repos/HL7/fhir-ig-history-template/tarball/{HISTORY_REVISION}",
            history_archive,
        )
    if CHECK.digest(history_archive) != HISTORY_SHA256:
        raise ValueError("history template checksum mismatch")
    history = workspace / "history"
    checked_extract(history_archive, history, strip_root=True)
    java = str(ROOT / ".build/jdk21/Contents/Home/bin/java")
    if not Path(java).is_file():
        java = "java"
    publisher = [java, "-Xmx4g", "-Djava.awt.headless=true", f"-Duser.home={home}",
                 "-jar", str(ROOT / ".build/fhir-tools/publisher.jar")]
    env = dict(os.environ, GROVE_FHIR_TOOL_HOME=str(home),
               NODE_OPTIONS=f"--require={ROOT / 'Scripts/sushi-cache-home.cjs'}")
    env["PATH"] = f"{ROOT / 'node_modules/.bin'}:{ROOT / '.build/bin'}:{env['PATH']}"
    subprocess.run([*publisher, "-generate-package-registry", str(web)], env=env, check=True)
    by_source = {g["source"]: g for g in configuration["guides"]}
    packages = {}
    published_content = {}
    for source_name in [name for wave in PLAN.waves() for name in wave]:
        guide = by_source[source_name]
        source = workspace / "sources" / source_name
        shutil.copytree(ROOT / source_name, source,
                        ignore=shutil.ignore_patterns("temp", "template", "translations"))
        row = guide_inputs[source_name]
        if CHECK.digest(source / "output/package.tgz") != row["packageSHA256"]:
            raise ValueError(f"publication input differs from source receipt: {source_name}")
        metadata = CHECK.package_metadata(source / "output/package.tgz")
        if metadata["version"] != version:
            raise ValueError(f"{source_name} has not been built at {version}")
        guide_root = web / CHECK.safe_path(guide["canonicalPath"])
        if (guide_root / version).exists():
            raise ValueError(f"publication version already exists: {guide_root / version}")
        first = not (guide_root / "package-list.json").exists()
        if not first:
            select_publish_pattern(guide_root / "package-list.json", version)
        request = publication_request(guide, metadata, configuration, release, first)
        write_json(source / "publication-request.json", request)
        sushi = source / "sushi-config.yaml"
        text = re.sub(r"(?m)^releaseLabel:.*$", f"releaseLabel: {release['status']}", sushi.read_text())
        sushi.write_text(text)
        # -go-publish rebuilds twice and only forwards -tx, not -no-network.
        # This is publication rendering, not the offline structural evidence lane.
        temp = workspace / "temp" / source_name
        temp.mkdir(parents=True)
        current_content = cache_content(cache)
        if any(current_content.get(name) != sha for name, sha in {**public_content, **published_content}.items()):
            raise ValueError("publication altered verified public or local package inputs")
        publication_log = workspace / f"{source_name}.publisher.log"
        with publication_log.open("xb") as log:
            subprocess.run([*publisher, "-go-publish", "-source", str(source), "-web", str(web),
                        "-registry", str(registry), "-history", str(history),
                        "-templates", str(ROOT / "publication/templates"),
                        "-temp", str(temp), "-zips", str(workspace / "build-zips"),
                        "-date", publication_date, "-tx", "n/a"], cwd=ROOT, env=env, check=True,
                           stdout=log, stderr=subprocess.STDOUT)
        current_content = cache_content(cache)
        if any(current_content.get(name) != sha for name, sha in {**public_content, **published_content}.items()):
            raise ValueError("publication altered verified public or local package inputs")
        public = set(row["content"]) - set(row["dependencies"])
        selected = selections(publication_log, public, declared_dependencies(manifest, source_name), manifest, builds=2)
        if any(selected[key] != row[key] for key in selected):
            raise ValueError(f"publication rebuild selected different package inputs: {source_name}")
        published = check_published_guide(web, guide, configuration, version)
        published_archive = published / "package.tgz"
        published_sha = CHECK.digest(published_archive)
        check_package_portability(published_archive)
        source_archive = evidence / f"{metadata['name']}-{version}.tgz"
        published_semantics = verify_publication_package(
            source_archive, published_archive, row["packageSHA256"], release_label=release["status"],
        )
        verify_publication_package(
            source_archive, guide_root / "package.tgz", row["packageSHA256"], release_label=release["status"],
        )
        # Audit the actual release output, not only the earlier development build.
        qa_root = workspace / "qa" / source_name
        qa_root.mkdir(parents=True)
        complete = hosts_version_copy(version)
        if complete:
            shutil.copytree(published, qa_root / "output")
        else:
            shutil.copytree(guide_root, qa_root / "output", ignore=lambda directory, names: [
                name for name in names
                if Path(directory) == guide_root and re.fullmatch(r"\d+\.\d+\.\d+", name)])
        shutil.copytree(ROOT / source_name / "input", qa_root / "input")
        built_source = temp / "ig-builds" / f"{metadata['name']}#{version}"
        shutil.copytree(built_source / "fsh-generated", qa_root / "fsh-generated")
        shutil.copy2(source / "sushi-config.yaml", qa_root / "sushi-config.yaml")
        subprocess.run(["python3", str(ROOT / "Scripts/check-guide-qa.py"),
                        "--offline-terminology", str(qa_root)], check=True)
        # Published dependencies must be used by subsequent adapter publication builds.
        if CHECK.digest(published_archive) != published_sha:
            raise ValueError(f"published dependency changed after semantic validation: {source_name}")
        subprocess.run(["node", str(ROOT / "Scripts/cache-fhir-package.cjs"),
                        "--cache-root", str(home / ".fhir/packages"), str(published_archive)], check=True)
        identity = f"{metadata['name']}#{version}"
        _, normalized = verify_installed_packages(ROOT, manifest, cache, {identity: (published_archive, published_sha)})
        published_content[identity] = normalized[identity]
        packages[metadata["name"]] = {
            "version": version, "path": f"{guide['canonicalPath']}/{version}/package.tgz",
            "sha256": published_sha,
            "sourcePackageSha256": row["packageSHA256"], "semanticSha256": published_semantics,
            "publisherLogSha256": CHECK.digest(publication_log),
        }
        canonical = CHECK.canonical_for_guide(configuration, guide)
        if not complete:
            (published / "index.html").write_text(version_page(
                metadata["title"], version, release["status"], publication_date, canonical), encoding="utf-8")
            continue
        # Freeze a version-specific notice before sealing the archive. It never claims
        # that an old version is still current, and requires no historical HTML edits.
        notice = ('<!--ReleaseHeader--><p id="publish-box">'
                  f'Published version {version} ({html.escape(release["status"])}), {publication_date}. '
                  f'<a href="{canonical}/">Current publication</a> · '
                  f'<a href="{canonical}/history.html">Publication history</a>.'
                  '</p><!--EndReleaseHeader-->')
        for page in published.rglob("*.html"):
            text = page.read_text(encoding="utf-8")
            page.write_text(re.sub(r"<!--ReleaseHeader-->.*?<!--EndReleaseHeader-->",
                                  lambda _: notice, text, flags=re.S), encoding="utf-8")
    # Validate producer corpora against the final published packages too.
    package_args = []
    for name in ("mobile", "questionnaire", "sensor", "clinical-records", "healthkit", "study"):
        package_args += ["--package", f"{name}={web / by_source[name]['canonicalPath'] / version / 'package.tgz'}"]
    subprocess.run(["python3", "Scripts/validate-fixtures.py", "--validator",
                    ".build/fhir-tools/validator_cli.jar", *package_args], cwd=ROOT, check=True)
    subprocess.run(["python3", "Scripts/validate-producer.py", "--manifest",
                    "Conformance/corpora/mobile-exchange/official-validator-manifest.json",
                    "--validator", ".build/fhir-tools/validator_cli.jar", *package_args[:4],
                    "--allow-example-urls"], cwd=ROOT, check=True)
    subprocess.run(["python3", "Scripts/validate-questionnaire-fhir.py", "--package",
                    str(web / by_source['questionnaire']['canonicalPath'] / version / 'package.tgz')],
                   cwd=ROOT, check=True)
    links = "".join(f'<li><a href="{html.escape(g["canonicalPath"])}/">{html.escape(g["source"])}</a></li>'
                    for g in configuration["guides"])
    (web / "index.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8">'
                                  '<title>Grove FHIR</title><body><h1>Grove FHIR guides</h1>'
                                  f'<ul>{links}</ul></body></html>')
    shutil.copytree(ROOT / "catalog", web / "catalog", dirs_exist_ok=True)
    (web / ".nojekyll").touch()
    public_urls = {}
    for guide in configuration["guides"]:
        name = guide["source"]
        public_url = f"{CHECK.canonical_for_guide(configuration, guide)}/{version}"
        package_id = CHECK.package_metadata(ROOT / name / "output/package.tgz")["name"]
        for source in (ROOT / name, workspace / "sources" / name,
                       workspace / "temp" / name / "ig-builds" / f"{package_id}#{version}"):
            public_urls[source.relative_to(ROOT).as_posix()] = public_url
    sanitize_site(web, f"{configuration['sourceRepository']}/tree/{revision}", public_urls)
    restore_history(web, previous_web, configuration["guides"])
    write_json(web / "publication-manifest.json", {
        "schemaVersion": 1, "releaseVersion": version, "sourceRevision": revision,
        "canonicalBaseUrl": configuration["canonicalBaseUrl"], "publicationDate": publication_date,
        "status": release["status"], "previousPublication": previous,
        "publisherVersion": json.loads((ROOT / "catalog/release-manifest.json").read_text())["toolchain"]["igPublisher"]["version"], "historyTemplateRevision": HISTORY_REVISION,
        "packages": packages,
        "terminologyValidation": "offline-structural; no online terminology attestation",
    })
    output.mkdir(parents=True)
    # Offload only the new version and current copy. Sealed historical versions
    # remain byte-for-byte intact, including their original download locations.
    release_url = f"{configuration['sourceRepository']}/releases/download/{version}"
    for guide in configuration["guides"]:
        guide_root = web / guide["canonicalPath"]
        canonical = CHECK.canonical_for_guide(configuration, guide)
        PREPARE.offload_downloads(
            guide_root / version, output, public_url=f"{canonical}/{version}",
            asset_prefix=f"grove-{guide['source']}-{version}-", release_url=release_url)
        # The native current build can have different bundle bytes from the
        # versioned build, so preserve both under distinct release asset names.
        PREPARE.offload_downloads(
            guide_root, output, public_url=canonical,
            asset_prefix=f"grove-{guide['source']}-{version}-current-", release_url=release_url,
            excluded_directories={p.name for p in guide_root.iterdir()
                                  if p.is_dir() and re.fullmatch(r"\d+\.\d+\.\d+", p.name)})
    # Keep source-build evidence separate: -go-publish has rebuilt the packages,
    # and the primary release assets must be the bytes served by the website.
    ARCHIVES.archive_source_evidence(evidence, output / f"grove-fhir-source-evidence-{version}.tar.gz")
    for name in (f"grove-fhir-machine-contracts-{version}.tar.gz", f"machine-contract-index-{version}.json",
                 f"release-manifest-{version}.json"):
        shutil.copy2(evidence / name, output / name)
    subprocess.run(["python3", "Scripts/fhir_package_semantic_snapshot.py",
                    str(web / by_source['mobile']['canonicalPath'] / version / 'package.tgz'),
                    "--output", str(output / f"mobile-semantic-snapshot-{version}.json")],
                   cwd=ROOT, check=True)
    for package_id, details in packages.items():
        published = web / details["path"]
        shutil.copy2(published, output / f"{package_id}-{version}.tgz")
        qa = published.parent if hosts_version_copy(version) else published.parent.parent
        for suffix in ("json", "html"):
            shutil.copy2(qa / f"qa.{suffix}", output / f"{package_id}-{version}-qa.{suffix}")
    shutil.copy2(web / "publication-manifest.json", output / f"publication-manifest-{version}.json")
    archive_site(web, archive_path)
    with (output / "SHA256SUMS").open("x") as checksums:
        for asset in sorted(output.iterdir()):
            if asset.name != "SHA256SUMS":
                checksums.write(f"{CHECK.digest(asset)}  {asset.name}\n")
    return archive_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--date", required=True, help="Publication date (YYYY-MM-DD)")
    args = parser.parse_args()
    print(stage(output=args.output, evidence=args.evidence, publication_date=args.date))


if __name__ == "__main__":
    main()
