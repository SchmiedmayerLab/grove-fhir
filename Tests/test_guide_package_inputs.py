"""Tests for exact public package selection, cache content, and receipt binding."""

# This source file is part of the Grove FHIR open-source project
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
# SPDX-License-Identifier: MIT

from pathlib import Path
from contextlib import closing
import io
import json
import shutil
import sqlite3
import tarfile
import tempfile
import unittest
from unittest import mock

from Scripts import guide_package_inputs as inputs


def write_archive(path, name, version, *, code=None, narrative=None, release_label=None,
                  clinical_value=72, minimum=0, other_parameter="true", top_level=False):
    metadata = {"name": name, "version": version, "fhirVersions": ["4.0.1"], "dependencies": {}}
    resource = {"resourceType": "CodeSystem", "id": "test", "url": "https://example.org/codes",
                "status": "active", "content": "complete", "concept": [{"code": code or "one"}]}
    if narrative:
        resource["text"] = {"status": "generated", "div": narrative}
    path.parent.mkdir(parents=True, exist_ok=True)
    resources = {"CodeSystem-test.json": resource}
    if release_label is not None:
        parameter_url = "http://hl7.org/fhir/tools/StructureDefinition/ig-parameter"
        resources[f"ImplementationGuide-{name}.json"] = {
            "resourceType": "ImplementationGuide", "id": name, "packageId": name,
            "url": f"https://example.org/fhir/ImplementationGuide/{name}", "status": "draft",
            "definition": {"extension": [
                {"url": parameter_url, "extension": [
                    {"url": "code", "valueCode": "releaselabel"},
                    {"url": "value", "valueString": release_label},
                ]},
                {"url": parameter_url, "extension": [
                    {"url": "code", "valueCode": "apply-version"},
                    {"url": "value", "valueString": other_parameter},
                ]},
            ]},
        }
        resources["StructureDefinition-observation.json"] = {
            "resourceType": "StructureDefinition", "id": "observation",
            "url": "https://example.org/fhir/StructureDefinition/observation",
            "status": "draft", "snapshot": {"element": [
                {"id": "Observation.value[x]", "path": "Observation.value[x]", "min": minimum, "max": "1"},
            ]},
        }
    index = {"index-version": 2, "files": [
        {"filename": filename, "resourceType": value["resourceType"], "id": value["id"]}
        for filename, value in resources.items()
    ]}
    members = {"package/package.json": metadata, "package/.index.json": index,
               **{f"package/{filename}": value for filename, value in resources.items()}}
    if release_label is not None:
        members["package/examples/Observation-test.json"] = {
            "resourceType": "Observation", "id": "test", "status": "final",
            "valueQuantity": {"value": clinical_value, "unit": "bpm"},
        }
    if top_level:
        members["other/auxiliary.json"] = {"resourceType": "Patient", "id": "auxiliary"}
    with tarfile.open(path, "w:gz") as archive:
        for member, value in members.items():
            data = json.dumps(value).encode()
            info = tarfile.TarInfo(member)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return inputs.digest(path)


class GuidePackageInputTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.revision = "a" * 40
        self.core = "hl7.fhir.r4.core#4.0.1"
        self.template = "template#0.1.0"
        self.term = "hl7.terminology.r4#7.5.0"
        self.extension = "hl7.fhir.uv.extensions.r4#5.4.0"
        self.declared = {self.term, self.extension}
        self.tools = self.root / "tools"
        self.bootstrap = {}
        for identity in (inputs.TOOLS, "hl7.fhir.uv.tools.r4#1.1.2", self.core, self.template, self.term, self.extension):
            name, version = identity.split("#")
            archive = self.tools / f"{name}-{version}.tgz"
            sha = write_archive(archive, name, version)
            if identity == self.template:
                template_sha = sha
            else:
                self.bootstrap[identity] = sha
            target = inputs.seed_cache(self.root) / identity
            target.mkdir(parents=True)
            # Only the test creates fixtures; the production cache uses its existing installer.
            with tarfile.open(archive) as package:
                for member in package:
                    path = target / member.name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(package.extractfile(member).read())
        self.manifest = {"releaseVersion": "0.10.0", "fhirVersion": "4.0.1",
                         "toolchain": {"template": {"packageId": "template", "version": "0.1.0", "sha256": template_sha}},
                         "guides": [{"source": "mobile", "packageId": "example.mobile", "directDependencies": sorted(self.declared)}]}
        path = self.root / "catalog/release-manifest.json"
        path.parent.mkdir()
        path.write_text(json.dumps(self.manifest))
        self.public, _ = inputs.allowed_cache(self.manifest, set(self.bootstrap), "mobile")
        self.seed = {**inputs.source_binding(self.root, self.revision),
                     "content": inputs.cache_content(inputs.seed_cache(self.root)),
                     "archiveContent": inputs.cache_content(inputs.seed_cache(self.root), raw=True),
                     "archiveSHA256": inputs.archive_pins(self.manifest, self.bootstrap, self.tools)}
        inputs.write_record(inputs.seed_path(self.root), self.seed)
        self.cache = self.root / "clone"
        shutil.copytree(inputs.seed_cache(self.root), self.cache)
        self.log = self.root / ".build/parallel-homes/mobile.log"
        self.package = self.root / "mobile/output/package.tgz"
        write_archive(self.package, "example.mobile", "0.10.0", release_label="ci-build")
        self.package.with_name("qa.json").write_text("{}")
        self.package.with_name("qa.html").write_text("<html>QA</html>")
        self.good = ("Run Sushi on /synthetic/mobile\n"
                     "Sushi: info  Loaded virtual package sushi-local#LOCAL with 0 resources\n"
                     f"Sushi: info  Loaded {inputs.TOOLS} with 128 resources\n"
                     f"Sushi: info  Loaded {self.core} with 4581 resources\n"
                     f"Sushi: info  Loaded {self.term} with 4220 resources\n"
                     f"Sushi: info  Loaded {self.extension} with 912 resources\n"
                     "Sushi: | Done. 0 Errors 7 Warnings |\n"
                     f"Load Template from {self.template}\n"
                     f"Core Package {self.core}\n"
                     "\x1b[39mLoad Package hl7.fhir.uv.tools.r4#1.1.2\n"
                     f"\x1b[0;39mLoad Package {inputs.TOOLS}\n"
                     f"Load Package {self.term}\n"
                     f"Load Package {self.extension}\n"
                     "Initialization complete\n"
                     "Built. Times: loading: 00:01.0\nFinished @ 12/20/26\n")
        self.log.write_text(self.good + "Artifact allowlist matches exact generated SUSHI output for: mobile\n"
                            "mobile: raw-errors=0 unsuppressed-errors=0\n")
        self.before = inputs.prepare_guide(self.root, self.manifest, self.revision, "mobile", self.cache)
        inputs.write_record(inputs.before_path(self.root, "mobile"), self.before)

    def receipt(self):
        return inputs.receipt(self.root, self.manifest, set(self.bootstrap), self.revision, "mobile",
                              self.before, inputs.cache_content(self.cache))

    def install_fixture_archive(self, command, *, cwd, check, stdout):
        self.assertEqual(command[:3], ["node", str(self.root / "Scripts/cache-fhir-package.cjs"), "--cache-root"])
        self.assertTrue(check)
        self.assertEqual(cwd, self.root)
        self.assertEqual(stdout, inputs.subprocess.DEVNULL)
        cache, archive = Path(command[3]), Path(command[4])
        self.assertTrue(archive.is_relative_to(self.root))
        self.assertNotEqual(cache, inputs.seed_cache(self.root))
        with tarfile.open(archive) as stream:
            metadata = json.load(stream.extractfile("package/package.json"))
            identity = f"{metadata['name']}#{metadata['version']}"
            for member in stream:
                # Model DiskBasedPackageCache.cleanCachedPackage's top-level relocation.
                relative = member.name if member.name.startswith("package/") else "package/" + member.name
                path = cache / identity / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(stream.extractfile(member).read())

    def unchanged_indexes(self, root, manifest, cache, identities, tools=None, *, expected_raw=None):
        raw = {name: inputs.package_content(cache / name, raw=True) for name in identities}
        if expected_raw is not None and raw != expected_raw:
            raise ValueError("installed package content differs from independent archive installation")
        return raw, {name: inputs.package_content(cache / name) for name in identities}

    def indexing_fixture_tools(self, command, *, cwd, check, stdout=None):
        if command[0] == "node":
            return self.install_fixture_archive(command, cwd=cwd, check=check, stdout=stdout)
        # The real normalizer is exercised with a deterministic test double for Java.
        self.assertEqual(cwd, self.root)
        self.assertTrue(check)
        start = command.index(str(self.root / "Scripts/NormalizePackageIndexes.java")) + 1
        for filename in command[start:]:
            directory = Path(filename) / "package/other"
            if directory.is_dir():
                index = {"files": ["auxiliary.json"], "sha256": inputs.digest(directory / "auxiliary.json")}
                (directory / ".index.json").write_text(json.dumps(index))

    def install_fixture(self, cache, archive):
        self.install_fixture_archive(["node", str(self.root / "Scripts/cache-fhir-package.cjs"), "--cache-root",
                                      str(cache), str(archive)], cwd=self.root, check=True, stdout=inputs.subprocess.DEVNULL)

    def add_local_dependency(self):
        identity = "example.parent#0.10.0"
        self.manifest["guides"].append({"source": "parent", "packageId": "example.parent", "directDependencies": sorted(self.declared)})
        self.manifest["guides"][0]["directDependencies"].append(identity)
        for directory in (self.tools, self.root / ".build/fhir-tools"):
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "publisher.jar").write_bytes(b"synthetic Publisher library")
        self.manifest["toolchain"]["igPublisher"] = {"sha256": inputs.digest(self.tools / "publisher.jar")}
        (self.root / "catalog/release-manifest.json").write_text(json.dumps(self.manifest))
        self.seed.update(inputs.source_binding(self.root, self.revision))
        inputs.seed_path(self.root).write_text(json.dumps(self.seed))
        package = self.root / "parent/output/package.tgz"
        sha = write_archive(package, "example.parent", "0.10.0", top_level=True)
        staged = self.root / ".build/guide-packages/mobile/example.parent-0.10.0.tgz"
        staged.parent.mkdir(parents=True)
        shutil.copy2(package, staged)
        self.install_fixture(self.cache, package)
        return identity, package, sha

    def verify(self):
        # Unit fixtures use a deterministic synthetic installer. Production
        # invokes the existing Node installer with the verified archive paths.
        with (mock.patch.object(inputs.subprocess, "run", side_effect=self.install_fixture_archive) as install,
              mock.patch.object(inputs, "normalize_packages", side_effect=self.unchanged_indexes)):
            result = inputs.verify_build_inputs(self.root, self.manifest, self.bootstrap, self.revision, self.tools)
            self.assertEqual(install.call_count, len(self.seed["archiveSHA256"]))
            self.assertEqual({Path(call.args[0][4]).name for call in install.call_args_list},
                             {name.replace("#", "-") + ".tgz" for name in self.seed["archiveSHA256"]})
            return result

    def test_actual_selection_and_old_transitive_version(self):
        result = self.receipt()
        self.assertEqual(result["sushi"], sorted(self.declared | {inputs.TOOLS, self.core}))
        self.assertEqual(result["publisher"], sorted(self.declared | {inputs.TOOLS, "hl7.fhir.uv.tools.r4#1.1.2"}))
        self.assertEqual(result["publisherTemplate"], self.template)
        self.assertEqual(result["publisherCore"], self.core)
        self.assertEqual(result["packageSHA256"], inputs.digest(self.package))
        self.assertEqual(result["sushiToolsResourceCount"], 128)
        self.assertEqual(result["qaJsonSHA256"], inputs.digest(self.package.with_name("qa.json")))
        self.assertEqual(result["qaHtmlSHA256"], inputs.digest(self.package.with_name("qa.html")))

    def test_single_sushi_warning(self):
        singular = self.good.replace("7 Warnings", "1 Warning")
        self.log.write_text(singular)
        result = inputs.selections(self.log, self.public, self.declared, self.manifest)
        self.assertEqual(result["sushi"], sorted(self.declared | {inputs.TOOLS, self.core}))

        for log, builds in (
            (singular.replace("0 Errors", "1 Error"), 1),
            (singular + "Sushi: | Repeated. 0 Errors 1 Warning |\n", 1),
            (singular * 2 + "Sushi: | Late. 0 Errors 1 Warning |\n", 2),
        ):
            with self.subTest(log=log, builds=builds), self.assertRaises(ValueError):
                self.log.write_text(log)
                inputs.selections(self.log, self.public, self.declared, self.manifest, builds=builds)

    def test_incomplete_zero_and_unpinned_selections(self):
        for log in (self.good.replace("1.3.0", "1.3.1"),
                    self.good + "Sushi: info Resolved x#latest to concrete version\n",
                    self.good + "Sushi: info Attempting to download x#1.0.0\n",
                    self.good + "Load Package other.public#1.0.0\n",
                    self.good.replace("128 resources", "0 resources"),
                    self.good.replace("128 resources", "127 resources"),
                    self.good.replace("128 resources", "129 resources"),
                    self.good.replace("Load Template from template#0.1.0", "Load Template from template#0.2.0"),
                    self.good.replace("Core Package hl7.fhir.r4.core#4.0.1", "Core Package hl7.fhir.r4.core#4.0.2"),
                    self.good.replace("0 Errors", "1 Errors"),
                    self.good.split("Built. Times:")[0], self.good.split("Finished @")[0]):
            with self.subTest(log=log), self.assertRaises(ValueError):
                self.log.write_text(log)
                inputs.selections(self.log, self.public, self.declared, self.manifest)

    def test_authored_roster_required_in_both_tools_and_sushi_is_exact(self):
        for line in (f"Sushi: info  Loaded {self.term} with 4220 resources\n",
                     f"Sushi: info  Loaded {self.extension} with 912 resources\n",
                     f"Load Package {self.term}\n", f"Load Package {self.extension}\n"):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "declared dependencies"):
                self.log.write_text(self.good.replace(line, ""))
                inputs.selections(self.log, self.public, self.declared, self.manifest)
        self.log.write_text(self.good.replace("Sushi: | Done.", f"Sushi: info Loaded {self.template} with 3 resources\nSushi: | Done."))
        with self.assertRaisesRegex(ValueError, "declared dependencies"):
            inputs.selections(self.log, self.public, self.declared, self.manifest)

    def test_package_loads_must_be_inside_their_build_phases(self):
        lines = self.good.splitlines(keepends=True)
        def move(line, destination):
            return self.good.replace(line, "").replace(destination, line + destination)
        sushi_load = f"Sushi: info  Loaded {inputs.TOOLS} with 128 resources\n"
        virtual_load = "Sushi: info  Loaded virtual package sushi-local#LOCAL with 0 resources\n"
        publisher_load = f"Load Package {self.term}\n"
        all_loads = [line for line in lines if "Loaded " in line or "Load Package " in line]
        all_after_finish = "".join(line for line in lines if line not in all_loads) + "".join(all_loads)
        for log in (
            all_after_finish,
            move(sushi_load, "Run Sushi on "),
            move(virtual_load, "Load Template from "),
            move(publisher_load, "Core Package "),
            move(publisher_load, "Built. Times:"),
            self.good.replace(sushi_load, "") + sushi_load,
            self.good.replace(publisher_load, "") + publisher_load,
        ):
            with self.subTest(log=log), self.assertRaisesRegex(ValueError, "outside"):
                self.log.write_text(log)
                inputs.selections(self.log, self.public, self.declared, self.manifest)

    def test_build_phase_markers_must_be_ordered(self):
        template = f"Load Template from {self.template}\n"
        for log in (self.good.replace(template, "") + template,
                    self.good.replace("Initialization complete\n", "").replace(
                        "Core Package ", "Initialization complete\nCore Package "),
                    self.good.replace("Finished @ 12/20/26", "Finished @ ")):
            with self.subTest(log=log), self.assertRaises(ValueError):
                self.log.write_text(log)
                inputs.selections(self.log, self.public, self.declared, self.manifest)

    def test_each_publication_rebuild_must_independently_complete(self):
        self.log.write_text(self.good * 2)
        inputs.selections(self.log, self.public, self.declared, self.manifest, builds=2)
        late = f"Load Package {self.term}\n"
        misplaced = self.good.replace(late, "") + late
        for log in (self.good + self.good.replace("128 resources", "0 resources"),
                    misplaced + self.good, self.good + misplaced):
            with self.subTest(log=log), self.assertRaises(ValueError):
                self.log.write_text(log)
                inputs.selections(self.log, self.public, self.declared, self.manifest, builds=2)

    def test_cache_payload_mutation_and_unknown_entries_refused(self):
        path = self.cache / inputs.TOOLS / "package/CodeSystem-test.json"
        original = path.read_bytes()
        path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "cache content"):
            self.receipt()
        with self.assertRaisesRegex(ValueError, "seed content"):
            inputs.prepare_guide(self.root, self.manifest, self.revision, "mobile", self.cache)
        path.write_bytes(original)
        shutil.copytree(self.cache / inputs.TOOLS, self.cache / "foreign#1.0.0")
        with self.assertRaises(ValueError):
            self.receipt()

    def test_index_database_is_bound_by_schema_and_rows(self):
        directory = self.cache / self.core / "package"
        path = directory / ".index.db"
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE ResourceList (FileName TEXT PRIMARY KEY, ResourceType TEXT NOT NULL)")
            db.execute("INSERT INTO ResourceList VALUES ('CodeSystem-test.json', 'CodeSystem')")
            db.commit()
        original = inputs.package_content(directory.parent)
        with closing(sqlite3.connect(path)) as db:
            db.execute("PRAGMA page_size=8192")
            db.execute("VACUUM")
        self.assertEqual(inputs.package_content(directory.parent), original)
        with closing(sqlite3.connect(path)) as db:
            db.execute("UPDATE ResourceList SET ResourceType='Patient'")
            db.commit()
        self.assertNotEqual(inputs.package_content(directory.parent), original)
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE unexpected (value TEXT)")
            db.commit()
        with self.assertRaisesRegex(ValueError, "schema"):
            inputs.package_content(directory.parent)

    def test_indexing_cannot_modify_payload_or_add_unknown_paths(self):
        before = {"package/resource.json": "one", "package/.index.json": "old"}
        allowed = {"package"}
        legitimate = {**before, "package/.index.json": "new", "package/.index.db": "generated"}
        inputs.verify_index_changes(before, legitimate, allowed)
        for after in (
            {"package/.index.json": "new"},
            {**legitimate, "package/resource.json": "changed"},
            {**legitimate, "package/unknown.json": "new"},
            {**legitimate, "package/unknown/.index.db": "new"},
        ):
            with self.subTest(after=after), self.assertRaises(ValueError):
                inputs.verify_index_changes(before, after, allowed)

    def test_raw_seed_index_mutation_cannot_be_normalized_away(self):
        recorded = {**self.seed, "archiveContent": {**self.seed["archiveContent"], self.core: "0" * 64}}
        inputs.seed_path(self.root).write_text(json.dumps(recorded))
        with (mock.patch.object(inputs.subprocess, "run", side_effect=self.install_fixture_archive),
              mock.patch.object(inputs, "normalize_packages", side_effect=self.unchanged_indexes)):
            with self.assertRaisesRegex(ValueError, "seed content or source changed"):
                inputs.verify_seed(self.root, self.manifest, self.bootstrap, self.revision, self.tools)

    def test_receipt_source_archive_log_and_seed_bound(self):
        record = self.log.with_suffix(".inputs.json")
        with self.assertRaises(ValueError):
            self.verify()
        original = self.receipt()
        inputs.write_record(record, original)
        self.assertEqual(self.verify(), [original])
        for path in (self.package, self.log, self.package.with_name("qa.json"), self.package.with_name("qa.html"),
                     self.tools / "template-0.1.0.tgz",
                     inputs.seed_cache(self.root) / inputs.TOOLS / "package/CodeSystem-test.json",
                     self.root / "catalog/release-manifest.json"):
            with self.subTest(path=path):
                content = path.read_bytes()
                path.write_bytes(content + b" ")
                with self.assertRaises(ValueError):
                    self.verify()
                path.write_bytes(content)

    def test_resealed_seed_payload_cannot_override_verified_archive(self):
        seed = inputs.seed_cache(self.root)
        (seed / inputs.TOOLS / "package/CodeSystem-test.json").write_bytes(b"changed content")
        # The previous circular check accepted a seed and matching self-recorded digest.
        forged = {**self.seed, "content": inputs.cache_content(seed)}
        inputs.seed_path(self.root).write_text(json.dumps(forged))
        with (mock.patch.object(inputs.subprocess, "run", side_effect=self.install_fixture_archive),
              mock.patch.object(inputs, "normalize_packages", side_effect=self.unchanged_indexes)):
            with self.assertRaisesRegex(ValueError, "differs from the pinned archive installation"):
                inputs.verify_seed(self.root, self.manifest, self.bootstrap, self.revision, self.tools)

    def test_local_cache_payload_compared_to_actual_archive(self):
        identity, package, sha = self.add_local_dependency()
        staged = self.root / ".build/guide-packages/mobile/example.parent-0.10.0.tgz"
        self.assertEqual(inputs.local_archives(self.root, self.manifest, "mobile"), {identity: sha})
        staged.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "staged local dependency archive differs"):
            inputs.local_archives(self.root, self.manifest, "mobile")
        shutil.copy2(package, staged)
        archives = inputs.local_archive_inputs(self.root, self.manifest, {identity: sha})
        installed = self.cache / identity
        relocated = installed / "package/other/auxiliary.json"
        self.assertTrue(relocated.is_file())
        raw_before = inputs.package_content(installed, raw=True)
        with mock.patch.object(inputs.subprocess, "run", side_effect=self.indexing_fixture_tools):
            raw, normalized = inputs.verify_installed_packages(self.root, self.manifest, self.cache, archives)
            self.assertEqual(raw, {identity: raw_before})
            self.assertEqual(normalized, {identity: inputs.package_content(installed)})
            self.assertNotEqual(raw, normalized)
            self.assertTrue((relocated.parent / ".index.json").is_file())
            for bad in ("foreign.json", ".index.json", "package/other/auxiliary.json", "package/.index.json"):
                with self.subTest(bad=bad):
                    shutil.rmtree(installed)
                    self.install_fixture(self.cache, package)
                    (installed / bad).write_bytes(b"tamper")
                    with self.assertRaisesRegex(ValueError, "installed package content differs"):
                        inputs.verify_installed_packages(self.root, self.manifest, self.cache, archives)

    def test_index_result_must_match_independent_local_archive(self):
        identity, package, sha = self.add_local_dependency()
        archives = {identity: (package, sha)}

        def altered_live_index(command, **kwargs):
            self.indexing_fixture_tools(command, **kwargs)
            if str((self.cache / identity).resolve()) in command:
                (self.cache / identity / "package/other/.index.json").write_text("{}")

        with mock.patch.object(inputs.subprocess, "run", side_effect=altered_live_index):
            with self.assertRaisesRegex(ValueError, "normalized package content differs"):
                inputs.verify_installed_packages(self.root, self.manifest, self.cache, archives)

    def test_reference_install_checks_each_archive_identity_and_member_safety(self):
        _, package, sha = self.add_local_dependency()
        unsafe = self.root / "unsafe.tgz"
        with tarfile.open(unsafe, "w:gz") as stream:
            member = tarfile.TarInfo("../outside.json")
            stream.addfile(member, io.BytesIO(b""))
        with mock.patch.object(inputs.subprocess, "run", side_effect=self.indexing_fixture_tools) as tools:
            with self.assertRaisesRegex(ValueError, "reference installation differs from verified archive roster"):
                inputs.archive_reference(self.root, self.manifest, {"example.wrong#0.10.0": (package, sha)})
            tools.reset_mock()
            with self.assertRaisesRegex(ValueError, "unsafe package archive member"):
                inputs.archive_reference(self.root, self.manifest, {"example.unsafe#0.10.0": (unsafe, inputs.digest(unsafe))})
            tools.assert_not_called()

    def test_reference_rejects_archive_destination_collisions_before_install(self):
        archive = self.root / "collision.tgz"
        identity = "example.collision#0.10.0"
        metadata = {"name": "example.collision", "version": "0.10.0"}
        cases = {
            "relocated file": [("package/Patient-test.json", False), ("Patient-test.json", False)],
            "file onto directory": [("package/other/resource.json", False), ("other", False)],
            "directory onto file": [("other/resource.json", False), ("package/other", False)],
            "overlapping directories": [("other/a.json", False), ("package/other/b.json", False)],
            "declared directory": [("other", True), ("package/other", True)],
            "original parent file": [("package/other", False), ("package/other/resource.json", False)],
            "original duplicate type": [("package/other", True), ("package/other", False)],
            "APFS relocated case alias": [("package/Patient-test.json", False), ("patient-test.json", False)],
            "APFS original case alias": [("package/Patient-test.json", False), ("package/patient-test.json", False)],
            "APFS Unicode relocation alias": [("package/Café.json", False), ("Cafe\u0301.json", False)],
            "Unicode original alias": [("package/Café.json", False), ("package/Cafe\u0301.json", False)],
            "implicit parent case alias": [("package/Other/a.json", False), ("package/other/b.json", False)],
            "implicit parent Unicode alias": [("package/Café/a.json", False), ("package/Cafe\u0301/b.json", False)],
            "case-folded parent file": [("package/Other", False), ("package/other/a.json", False)],
            "case-folded relocated directory": [("Other/a.json", False), ("package/other/b.json", False)],
            "Unicode relocated directory": [("Café/a.json", False), ("package/Cafe\u0301/b.json", False)],
            "package root alias": [("Package/Patient-test.json", False)],
        }

        def write(members, *, template=False):
            with tarfile.open(archive, "w:gz") as stream:
                data = json.dumps({**metadata, **({"type": "fhir.template"} if template else {})}).encode()
                member = tarfile.TarInfo("package/package.json")
                member.size = len(data)
                stream.addfile(member, io.BytesIO(data))
                for name, directory in members:
                    member = tarfile.TarInfo(name)
                    if directory:
                        member.type = tarfile.DIRTYPE
                        stream.addfile(member)
                    else:
                        data = b"{}"
                        member.size = len(data)
                        stream.addfile(member, io.BytesIO(data))

        for name, members in cases.items():
            for entries in (members, list(reversed(members))):
                with self.subTest(case=name, entries=entries):
                    write(entries)
                    with mock.patch.object(inputs.subprocess, "run") as install:
                        with self.assertRaisesRegex(ValueError, "collision|duplicate package archive member"):
                            inputs.archive_reference(self.root, self.manifest, {identity: (archive, inputs.digest(archive))})
                        install.assert_not_called()
        # An explicit parent directory and its own file describe a single original tree.
        write([("other", True), ("other/resource.json", False), ("package/Patient-test.json", False)])
        inputs.verify_archive_members(archive)
        # The Publisher template installer retains the separate root and package paths.
        write(cases["relocated file"], template=True)
        inputs.verify_archive_members(archive)
        write(cases["APFS relocated case alias"], template=True)
        inputs.verify_archive_members(archive)
        write(cases["APFS Unicode relocation alias"], template=True)
        inputs.verify_archive_members(archive)
        for name in ("APFS original case alias", "Unicode original alias", "implicit parent case alias", "case-folded parent file"):
            with self.subTest(template_case=name):
                write(cases[name], template=True)
                with self.assertRaisesRegex(ValueError, "collision"):
                    inputs.verify_archive_members(archive)

    def test_collector_reinstalls_local_dependency_once_and_refuses_invented_receipts(self):
        identity, package, sha = self.add_local_dependency()
        self.manifest["guides"].append({"source": "adapter", "packageId": "example.adapter", "directDependencies": [*sorted(self.declared), identity]})
        (self.root / "catalog/release-manifest.json").write_text(json.dumps(self.manifest))
        self.seed.update(inputs.source_binding(self.root, self.revision))
        inputs.seed_path(self.root).write_text(json.dumps(self.seed))
        adapter_staged = self.root / ".build/guide-packages/adapter/example.parent-0.10.0.tgz"
        adapter_staged.parent.mkdir(parents=True)
        shutil.copy2(package, adapter_staged)
        write_archive(self.root / "adapter/output/package.tgz", "example.adapter", "0.10.0")
        with mock.patch.object(inputs.subprocess, "run", side_effect=self.indexing_fixture_tools) as tools:
            for guide in ("parent", "mobile", "adapter"):
                cache = self.root / (guide + "-cache")
                shutil.copytree(inputs.seed_cache(self.root), cache)
                log = self.good
                if guide != "parent":
                    self.install_fixture(cache, package)
                    log = log.replace("Sushi: | Done.", f"Sushi: info Loaded {identity} with 1 resources\nSushi: | Done.")
                    log = log.replace("Initialization complete", f"Load Package {identity}\nInitialization complete")
                path = self.root / guide / "output"
                (path / "qa.json").write_text("{}")
                (path / "qa.html").write_text("<html>QA</html>")
                log_path = self.root / ".build/parallel-homes" / f"{guide}.log"
                log_path.write_text(log + f"Artifact allowlist matches exact generated SUSHI output for: {guide}\n"
                                    f"{guide}: raw-errors=0 unsuppressed-errors=0\n")
                before = inputs.prepare_guide(self.root, self.manifest, self.revision, guide, cache)
                inputs.before_path(self.root, guide).write_text(json.dumps(before))
                recorded = inputs.receipt(self.root, self.manifest, set(self.bootstrap), self.revision,
                                          guide, before, inputs.cache_content(cache))
                log_path.with_suffix(".inputs.json").write_text(json.dumps(recorded))
            tools.reset_mock()
            result = inputs.verify_build_inputs(self.root, self.manifest, self.bootstrap, self.revision, self.tools)
            self.assertEqual(len(result), 3)
            self.assertEqual(sum(call.args[0][0] == "node" and call.args[0][4] == str(package)
                                 for call in tools.call_args_list), 1)
            before_path = inputs.before_path(self.root, "mobile")
            receipt_path = self.log.with_suffix(".inputs.json")
            genuine_before = before_path.read_bytes()
            genuine_receipt = receipt_path.read_bytes()
            for field in ("localArchiveContent", "content"):
                with self.subTest(field=field):
                    before = json.loads(genuine_before)
                    forged = json.loads(genuine_receipt)
                    before[field][identity] = forged[field][identity] = "0" * 64
                    if field == "content":
                        forged["postContent"][identity] = "0" * 64
                    before_path.write_text(json.dumps(before))
                    receipt_path.write_text(json.dumps(forged))
                    with self.assertRaisesRegex(ValueError, "local dependency receipt differs"):
                        inputs.verify_build_inputs(self.root, self.manifest, self.bootstrap, self.revision, self.tools)

    def test_publication_semantics_allows_only_configured_release_label(self):
        target = self.root / "publication.tgz"
        sha = inputs.digest(self.package)
        write_archive(target, "example.mobile", "0.10.0", narrative="<div>rendered</div>", release_label="draft")
        inputs.verify_publication_package(self.package, target, sha, release_label="draft")
        for actual_label in ("ci-build", "release", "trial-use"):
            with self.subTest(actual_label=actual_label), self.assertRaisesRegex(ValueError, "differs semantically"):
                write_archive(target, "example.mobile", "0.10.0", release_label=actual_label)
                inputs.verify_publication_package(self.package, target, sha, release_label="draft")
        with self.assertRaisesRegex(ValueError, "source package differs"):
            inputs.verify_publication_package(self.package, target, "0" * 64, release_label="draft")
        with self.assertRaisesRegex(ValueError, "unsupported publication release label"):
            inputs.verify_publication_package(self.package, target, sha, release_label="arbitrary")

    def test_publication_semantics_reject_changed_clinical_and_conformance_resources(self):
        target = self.root / "publication.tgz"
        sha = inputs.digest(self.package)
        for changes in ({"code": "different"}, {"clinical_value": 73}, {"minimum": 1}, {"other_parameter": "false"}):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "differs semantically"):
                write_archive(target, "example.mobile", "0.10.0", release_label="draft", **changes)
                inputs.verify_publication_package(self.package, target, sha, release_label="draft")

    def test_publication_requires_exact_source_parameter(self):
        from Scripts.fhir_package_semantic_snapshot import create_snapshot
        for control in ("absent", "duplicate", "source-already-draft", "extra-field"):
            snapshot = create_snapshot(self.package)
            entry = next(iter(snapshot["implementationGuides"].values()))
            extensions = entry["resource"]["definition"]["extension"]
            label = extensions[0]
            if control == "absent":
                extensions.remove(label)
            elif control == "duplicate":
                extensions.append(label)
            elif control == "source-already-draft":
                label["extension"][1]["valueString"] = "draft"
            else:
                label["id"] = "unexpected"
            with self.subTest(control=control), self.assertRaisesRegex(ValueError, "exact ci-build release label"):
                inputs.apply_publication_release_label(snapshot, "draft")
