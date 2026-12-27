"""Lock the complete HealthKit source inventory and shared-coverage claims."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import re
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).parents[1]
OLD_MOBILE = {
    "grove-mobile-bmi",
    "grove-mobile-blood-glucose",
    "grove-mobile-capillary-blood-glucose",
    "grove-mobile-serum-plasma-glucose",
    "grove-mobile-interstitial-glucose",
}


def plain_decimal(value: Decimal) -> str:
    """Write a decimal in plain positional notation without trailing fractional zeros."""
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def shortest_round_trip(value: float) -> str:
    """Write a binary64 as its shortest round-trip decimal in plain positional notation."""
    # repr is the decimal with the fewest significant digits that converts back to the same
    # binary64, of several the one nearest it, and of two equally near ones the one whose last
    # digit is even; only the notation is normalized here.
    return plain_decimal(Decimal(repr(value)))


def percent_from_fraction(fraction: float) -> str:
    """Shift the fraction's shortest round-trip decimal two places exactly, then round once."""
    # scaleb moves the decimal point exactly, and float() of a decimal is correctly rounded.
    return shortest_round_trip(float(Decimal(shortest_round_trip(fraction)).scaleb(2)))


def canonical_instant(seconds_since_1970: Fraction) -> tuple[str, bool]:
    """Round exact Unix seconds half-even to a nanosecond, render them in UTC, and report a tie."""
    nanoseconds = seconds_since_1970 * 1_000_000_000
    whole, remainder = divmod(nanoseconds.numerator, nanoseconds.denominator)
    tie = 2 * remainder == nanoseconds.denominator
    if 2 * remainder > nanoseconds.denominator or (tie and whole % 2):
        whole += 1
    seconds, fraction = divmod(whole, 1_000_000_000)
    instant = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds)
    return instant.strftime("%Y-%m-%dT%H:%M:%S") + f".{fraction:09d}Z", tie


def unmapped_source_value_text() -> re.Pattern[str]:
    """The canonical decimal text that the healthkit-unmapped-source-value-1 invariant admits."""
    profiles = (ROOT / "healthkit/input/fsh/profiles.fsh").read_text(encoding="utf-8")
    invariant = profiles.split("Invariant: healthkit-unmapped-source-value-1\n", 1)[1]
    expression = invariant.split("\n\n", 1)[0].split('Expression: "', 1)[1].split('"', 1)[0]
    match = re.fullmatch(r"[$]this[.]matches[(]'\^[(](.+)[)]\$'[)]", expression)
    return re.compile(f"(?:{match.group(1)})")


class HealthKitCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = json.loads(
            (ROOT / "catalog/healthkit-adapter.json").read_text(encoding="utf-8")
        )
        cls.mobile = json.loads(
            (ROOT / "catalog/measurement-catalog.json").read_text(encoding="utf-8")
        )
        cls.protocol = json.loads(
            (ROOT / "catalog/exchange-protocol.json").read_text(encoding="utf-8")
        )
        cls.claims = json.loads(
            (ROOT / "catalog/profile-claims.json").read_text(encoding="utf-8")
        )

    def test_every_active_output_and_direct_claim_is_machine_closed(self) -> None:
        prefix = "https://grovealliance.org/fhir/healthkit/StructureDefinition/"
        generic = prefix + "healthkit-observation"
        ecg = prefix + "healthkit-ecg-observation"
        active_rows = [
            row for row in self.catalog["rows"]
            if row["status"] in {"supported", "platform-exclusive"}
        ]
        active_healthkit_profiles = {
            profile
            for row in active_rows
            for profile in row["profiles"]
            if profile.startswith(prefix)
        }
        ecg_output_profiles = {
            profile
            for output in self.catalog["sensorAdapterClaims"]["electrocardiogram"]["outputs"]
            for profile in output["profiles"]
            if profile.startswith(prefix)
        }
        active_healthkit_profiles.update(ecg_output_profiles)
        provenance = next(
            claim for claim in self.claims["adapterConversionProvenanceClaims"]
            if claim["adapter"] == "healthkit"
        )
        self.assertEqual(
            provenance["targetAdapterProfiles"], sorted(active_healthkit_profiles)
        )
        self.assertEqual(len(active_healthkit_profiles), 123)

        single_profiles = {
            profile
            for row in self.catalog["rows"]
            if row["status"] == "supported"
            for profile in row["profiles"]
            if profile.startswith(prefix) and profile not in {generic, ecg}
        }
        single_claim = self.claims["healthKitSingleProfileObservationClaims"]
        self.assertEqual(single_claim["cardinality"], 1)
        self.assertFalse(single_claim["otherProfilesAllowed"])
        self.assertEqual(single_claim["profiles"], sorted(single_profiles))
        self.assertEqual(len(single_profiles), 113)

        self.assertEqual(
            self.claims["healthKitRecordingDocumentClaim"]["profiles"],
            [
                "https://grovealliance.org/fhir/sensor/StructureDefinition/"
                "grove-sensor-recording-document",
                prefix + "healthkit-recording-document",
            ],
        )
        clinical = "https://grovealliance.org/fhir/clinical-records/StructureDefinition/"
        # A HealthKit clinical output claims the shared Clinical Records profile beside its own.
        self.assertEqual(
            self.claims["healthKitClinicalRecordDocumentClaim"]["profiles"],
            [clinical + "grove-clinical-record-document", prefix + "healthkit-clinical-record-document"],
        )
        self.assertEqual(
            self.claims["healthKitCDADocumentClaim"]["profiles"],
            [clinical + "grove-clinical-record-document", prefix + "healthkit-cda-document"],
        )
        attachment_claim = self.claims["healthKitClinicalRecordAttachmentClaim"]
        self.assertEqual(
            attachment_claim["profiles"],
            [clinical + "grove-clinical-record-attachment", prefix + "healthkit-clinical-record-attachment"],
        )
        self.assertEqual(attachment_claim["cardinality"], 2)
        self.assertEqual(
            attachment_claim["requiredIdentifierRoles"],
            ["source-record", "source-output", "source-artifact"],
        )
        self.assertEqual(
            {
                (claim["resourceType"], claim["profile"])
                for claim in self.claims["healthKitPlatformExclusiveResourceClaims"]
            },
            {
                ("VisionPrescription", prefix + "healthkit-vision-prescription"),
                ("MedicationAdministration", prefix + "healthkit-medication-dose-event"),
                ("MedicationStatement", prefix + "healthkit-user-annotated-medication"),
            },
        )

    def test_health_concept_links_use_the_shared_opaque_context_identity(self) -> None:
        kinds = {
            row["kind"]: row for row in self.protocol["opaqueIdentity"]["identityKinds"]
        }
        context = self.catalog["identity"]["sourceContext"]
        self.assertEqual(context["identityKind"], "source-context")
        self.assertEqual(context["identifierRole"], "source-context")
        self.assertEqual(context["components"], kinds["source-context"]["components"])
        self.assertIn("HKHealthConceptIdentifier", context["rule"])
        self.assertIn("HMAC", context["rule"])

    def test_clinical_release_representation_uses_standard_mime_parameters(self) -> None:
        representation = self.catalog["clinicalRecordAdmission"]["fhirRepresentation"]
        profiles = (ROOT / "healthkit/input/fsh/profiles.fsh").read_text(
            encoding="utf-8"
        )
        self.assertEqual(representation["resourceType"], "DocumentReference")
        self.assertEqual(
            representation["contentTypeByRelease"],
            {
                "dstu2": "application/fhir+json; fhirVersion=1.0",
                "r4": "application/fhir+json; fhirVersion=4.0",
            },
        )
        self.assertIn("* content.format = $payloadFormat#provider-issued-fhir-json", profiles)
        self.assertIn("* obeys healthkit-clinical-fhir-content-type-1", profiles)
        self.assertNotIn("HealthKitClinicalFHIRRelease", profiles)
        terminology = (ROOT / "healthkit/input/fsh/terminology.fsh").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("HealthKitClinicalFHIRRelease", terminology)

    def test_clinical_documents_map_onto_clinical_records_and_are_provenance_targets(self) -> None:
        profiles = (ROOT / "healthkit/input/fsh/profiles.fsh").read_text(
            encoding="utf-8"
        )
        for profile, parent in (
            ("HealthKitClinicalRecordDocument", "GroveClinicalRecordDocument"),
            ("HealthKitCDADocument", "GroveClinicalRecordDocument"),
            ("HealthKitClinicalRecordAttachment", "GroveClinicalRecordAttachment"),
        ):
            with self.subTest(profile=profile):
                self.assertIn(f"Profile: {profile}\nParent: {parent}", profiles)
        target_rule = next(
            line for line in profiles.splitlines()
            if line.startswith("* target only Reference(")
        )
        # The clinical profiles no longer derive from the recording document, so each is named.
        for profile in (
            "HealthKitRecordingDocument",
            "HealthKitClinicalRecordDocument",
            "HealthKitCDADocument",
            "HealthKitClinicalRecordAttachment",
        ):
            with self.subTest(target=profile):
                self.assertIn(f" {profile} ", target_rule)

    def test_examples_do_not_reintroduce_a_generic_metadata_channel(self) -> None:
        examples = (ROOT / "healthkit/input/fsh/examples.fsh").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("component[+].code.text", examples)
        self.assertNotIn("ThirdPartyPedometerFirmware", examples)
        self.assertNotIn("stays lossless", examples)

    def test_inventory_is_exact_closed_and_unique(self) -> None:
        rows = self.catalog["rows"]
        source = self.catalog["source"]
        self.assertEqual(
            source["sdkBaseline"],
            {
                "platform": "iPhoneOS",
                "version": "27.2",
                "xcodeVersion": "27.2",
                "xcodeBuild": "27B52",
            },
        )
        self.assertEqual(source["platform"], "Apple HealthKit")
        self.assertEqual(source["accessed"], "2026-11-14")
        self.assertEqual(source["rowCount"], len(rows))
        self.assertEqual(source["derivedAggregateCount"], 1)
        self.assertIn("derived mappings are excluded", source["rowScope"])
        identifiers = [row["sourceTypeIdentifier"] for row in rows]
        self.assertEqual(identifiers, sorted(identifiers))
        self.assertEqual(len(identifiers), len(set(identifiers)))
        self.assertFalse(any("#" in identifier for identifier in identifiers))
        for evidence in source["evidence"]:
            url, path = evidence.get("url", ""), evidence.get("path", "")
            self.assertTrue(
                url.startswith("https://developer.apple.com/") or (ROOT / path).is_file(),
                evidence,
            )
        statuses = set(self.catalog["statusVocabulary"])
        for row in rows:
            self.assertEqual(
                set(row),
                {
                    "sourceTypeIdentifier",
                    "title",
                    "symbols",
                    "documentation",
                    "status",
                    "measurementIDs",
                    "profiles",
                }
                | ({"requirement"} if "requirement" in row else set())
                | ({"outputs"} if "outputs" in row else set())
                | (
                    {"clinicalAdmissionContract"}
                    if "clinicalAdmissionContract" in row
                    else set()
                ),
            )
            self.assertIn(row["status"], statuses)
            self.assertEqual(len(row["profiles"]), len(set(row["profiles"])))
            if row["status"] == "supported":
                self.assertTrue(row["measurementIDs"])
                self.assertTrue(row["profiles"])
            elif row["status"] == "platform-exclusive":
                self.assertTrue(row["profiles"])
            else:
                self.assertIsInstance(row.get("requirement"), str)
                self.assertTrue(row["requirement"])

    def test_producer_numeric_canonicalization_reuses_the_mobile_contract(self) -> None:
        # The percent vectors are checked against the rule they pin below.
        self.assertEqual(
            {
                key: value for key, value in self.catalog["producerCanonicalization"].items()
                if key != "percentScalingVectors"
            },
            {
                "mobileEffectiveContract": "catalog/measurement-catalog.json#effectiveCanonicalization",
                "effectivePrecision": "millisecond",
                "effectiveRounding": "half-even",
                "scalarQuantityDecimal": "shortest-round-trip",
                "percentScaling": "shortest-round-trip-decimal-shift-rounded-once",
                "identityPreimages": "unmodified",
                "sensorAndEcgTiming": "excluded",
            },
        )
        self.assertEqual(
            self.mobile["effectiveCanonicalization"]["precision"], "millisecond"
        )
        self.assertEqual(
            self.mobile["effectiveCanonicalization"]["rounding"], "half-even"
        )

    def test_an_interval_under_a_date_time_only_profile_keeps_its_start(self) -> None:
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(encoding="utf-8")
        section = mapping.split("### Values, units, and time\n", 1)[1].split("\n### ", 1)[0]
        # The exception follows the interval rule it narrows, which stays as it was.
        self.assertIn(
            "Use `effectivePeriod` when HealthKit supplies a start and end that define an "
            "interval. Preserve fractional seconds and the numeric offset.\n"
            "Where the selected profile admits only `dateTime`, an interval sample states its "
            "`startDate` as `effectiveDateTime` and withholds its `endDate`.\n",
            section,
        )

    def test_percent_vectors_follow_the_rounded_decimal_shift(self) -> None:
        vectors = self.catalog["producerCanonicalization"]["percentScalingVectors"]
        for vector in vectors:
            with self.subTest(fraction=vector["fraction"]):
                # Each fraction is written as its own shortest round-trip decimal, the text step 1
                # starts from, and each percent is the result of the three steps.
                fraction = float(vector["fraction"])
                self.assertEqual(shortest_round_trip(fraction), vector["fraction"])
                self.assertEqual(percent_from_fraction(fraction), vector["percent"])

        # The vectors tell the rule apart from a binary64 product by 100 and from the shift of
        # step 2 emitted without the rounding of step 3.
        product_failures = {
            vector["fraction"] for vector in vectors
            if shortest_round_trip(float(vector["fraction"]) * 100) != vector["percent"]
        }
        unrounded_failures = {
            vector["fraction"] for vector in vectors
            if plain_decimal(Decimal(vector["fraction"]).scaleb(2)) != vector["percent"]
        }
        self.assertEqual(
            product_failures,
            {
                "0.0000001", "0.0007", "0.07", "0.14", "0.28", "0.282",
                "0.29", "0.5000076293945312", "0.55", "0.56", "0.57", "0.58",
            },
        )
        self.assertEqual(unrounded_failures, {"0.49543508709194095"})

    def test_a_percent_vector_pins_the_even_digit_of_two_equally_near_decimals(self) -> None:
        vectors = {
            vector["fraction"]: vector["percent"]
            for vector in self.catalog["producerCanonicalization"]["percentScalingVectors"]
        }
        fraction = 0.5 + 2 ** -17
        even, odd = "0.5000076293945312", "0.5000076293945313"
        # Both 16-digit decimals convert back to the fraction and lie equally near it, so only the
        # tie-break chooses step 1's decimal, and the two choices emit different percents.
        self.assertEqual(Decimal(fraction), Decimal("0.50000762939453125"))
        self.assertEqual({float(even), float(odd)}, {fraction})
        self.assertEqual(Decimal(odd) - Decimal(fraction), Decimal(fraction) - Decimal(even))
        self.assertEqual(vectors[even], "50.00076293945312")
        self.assertNotEqual(shortest_round_trip(float(Decimal(odd).scaleb(2))), vectors[even])

    def test_recording_device_maps_every_hkdevice_field_and_device_metadata_key(self) -> None:
        # Decision 4: collect every device fact HealthKit exposes by default; a disclosure policy may withhold facts.
        device = self.catalog["recordingDeviceIdentity"]
        self.assertEqual(device["status"], "snapshot-required-unit-optional")
        self.assertNotIn("fallback", device)
        self.assertIn("non-nil HKDevice", device["snapshot"])
        self.assertIn("unless a disclosure policy withholds every fact of it", device["snapshot"])
        self.assertIn("HKSource.bundleIdentifier", device["tokenScope"])
        mappings = {mapping["source"]: mapping for mapping in device["fieldMappings"]}
        self.assertEqual(len(mappings), len(device["fieldMappings"]))
        self.assertEqual(
            set(mappings),
            {
                "HKDevice.name", "HKDevice.manufacturer", "HKDevice.model", "HKDevice.hardwareVersion",
                "HKDevice.firmwareVersion", "HKDevice.softwareVersion", "HKDevice.localIdentifier",
                "HKDevice.UDIDeviceIdentifier", "HKMetadataKeyDeviceSerialNumber", "HKMetadataKeyDeviceName",
                "HKMetadataKeyDeviceManufacturerName", "HKMetadataKeyUDIDeviceIdentifier",
                "HKMetadataKeyUDIProductionIdentifier",
            },
        )
        for source, element in (
            ("HKDevice.hardwareVersion", "531974"),
            ("HKDevice.firmwareVersion", "531976"),
            ("HKDevice.softwareVersion", "531975"),
            ("HKDevice.localIdentifier", "device-local-identifier"),
            ("HKMetadataKeyDeviceSerialNumber", "Device.serialNumber"),
            ("HKMetadataKeyUDIProductionIdentifier", "Device.udiCarrier"),
        ):
            with self.subTest(source=source):
                self.assertIn(element, mappings[source]["r4Element"])
        # The HKDevice property wins; a metadata key fills only an absent field.
        for key in ("HKMetadataKeyDeviceName", "HKMetadataKeyDeviceManufacturerName", "HKMetadataKeyUDIDeviceIdentifier"):
            with self.subTest(key=key):
                self.assertIn("absent", mappings[key]["rule"])
        # Descriptive facts are snapshot data and never a unit identity.
        for prohibited in device["prohibitedIdentityInputs"]:
            with self.subTest(prohibited=prohibited):
                self.assertIn(prohibited, mappings)

    def test_application_device_separates_opaque_snapshot_from_bundle_product(self) -> None:
        contract = self.catalog["applicationDeviceIdentity"]
        self.assertEqual(
            contract["profile"],
            "https://grovealliance.org/fhir/healthkit/StructureDefinition/healthkit-application-device",
        )
        self.assertEqual(contract["snapshotIdentifierRole"], "device-snapshot")
        self.assertEqual(
            contract["bundleIdentifier"],
            {
                "system": "https://grovealliance.org/fhir/healthkit/NamingSystem/apple-bundle-id",
                "typeSystem": "https://grovealliance.org/fhir/healthkit/CodeSystem/healthkit-identifier-type",
                "typeCode": "apple-bundle-id",
                "cardinality": "1..1",
                "meaning": "Exact Apple application product bundle identifier; never an installation, host, account, or person identifier.",
            },
        )
        self.assertIn("caller explicitly classifies", contract["classificationRule"])
        profiles = (ROOT / "healthkit/input/fsh/profiles.fsh").read_text(
            encoding="utf-8"
        )
        self.assertIn("Profile: HealthKitApplicationDevice", profiles)
        self.assertIn("identifier[appleBundleId].type", profiles)

    def test_source_application_states_its_build_and_shares_only_the_same_build(self) -> None:
        # HKSourceRevision.version is the source's CFBundleVersion: a build, never a release.
        contract = self.catalog["applicationDeviceIdentity"]
        self.assertIn("CFBundleVersion", contract["sourceBuildRule"])
        self.assertIn(
            "applicationBuild slice, never into applicationVersion", contract["sourceBuildRule"]
        )
        for condition in (
            "HKSource.bundleIdentifier equals that Device's Apple bundle identifier",
            "HKSourceRevision.version is supplied and equals, character for character, "
            "the build that Device states in applicationBuild",
            "the producer never reuses a build across releases of that bundle identifier",
            "every one compared with a converting application Device that states no build",
        ):
            with self.subTest(condition=condition):
                self.assertIn(condition, contract["sameApplicationRule"])
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(encoding="utf-8")
        self.assertIn(
            "copy it unchanged into the typed application-build slice "
            "(`grove-application-version-type#build`), never into the application-version slice.",
            mapping,
        )
        self.assertNotIn("into the typed application-version slice", mapping)
        self.assertIn(
            "- `HKSource.bundleIdentifier` equals the converting application's Apple bundle "
            "identifier;\n"
            "- HealthKit supplies `HKSourceRevision.version`, and it equals, character for "
            "character, the build that the converting application's Device states in its "
            "application-build slice;\n"
            "- the producer never reuses a build across releases of that bundle identifier.\n",
            mapping,
        )
        self.assertIn("The same-application rule below is the only exception.", mapping)
        example = (ROOT / "healthkit/input/fsh/examples.fsh").read_text(encoding="utf-8")
        example = example.split("Instance: HealthKitSourceApplicationDeviceExample\n", 1)[1]
        example = example.split("\nInstance: ", 1)[0]
        self.assertIn(
            '* version[applicationBuild].type = $groveApplicationVersionType#build "Build"', example
        )
        self.assertNotIn("applicationVersion", example)
        terminology = (ROOT / "mobile/input/fsh/terminology.fsh").read_text(encoding="utf-8")
        self.assertIn(
            '#build "Build" "The build of the application the Device snapshot describes', terminology
        )

    def test_unclassified_source_revision_emits_every_fact_and_keeps_writer_identity(self) -> None:
        # A source entity without an author agent states its HKSourceRevision instead. Every
        # device fact is collected at the source and filtered downstream (decision 4).
        contract = self.catalog["sourceRevisionExtension"]
        url = "https://grovealliance.org/fhir/healthkit/StructureDefinition/healthkit-source-revision"
        self.assertEqual(contract["url"], url)
        self.assertEqual(
            [(member["url"], member["defaultDisclosure"]) for member in contract["members"]],
            [
                ("sourceName", "emitted"),
                ("sourceBundleIdentifier", "emitted"),
                ("version", "emitted"),
                ("productType", "emitted"),
                ("operatingSystemVersion", "emitted"),
            ],
        )
        self.assertIn("Every member is carried by default", contract["disclosureRule"])
        self.assertNotIn("explicit deployment authorization", contract["disclosureRule"])
        # The extension is part of the conversion Provenance, so it is part of the record content.
        self.assertIn("changes the record version", contract["identityRule"])
        self.assertNotRegex(contract["identityRule"], r"\bevent")
        extensions = (ROOT / "healthkit/input/fsh/extensions.fsh").read_text(encoding="utf-8")
        extension = extensions.split("Extension: HealthKitSourceRevision\n", 1)[1]
        extension = extension.split("\nExtension: ", 1)[0]
        self.assertIn("Id: healthkit-source-revision\n", extension)
        self.assertIn(f"Context: {contract['r4Context']}\n", extension)
        self.assertEqual(
            re.findall(r"^    (\w+) 0[.][.]1 MS", extension, re.MULTILINE),
            [member["url"] for member in contract["members"]],
        )
        for member in contract["members"]:
            with self.subTest(member=member["url"]):
                self.assertIn(
                    f'* extension[{member["url"]}] ^short = "{member["sourceField"]}"', extension
                )
                self.assertIn(f'* extension[{member["url"]}].value[x] only string', extension)
        self.assertIn("* value[x] 0..0", extension)
        self.assertIn(
            "* extension[operatingSystemVersion].valueString obeys "
            "healthkit-source-revision-os-version-1",
            extension,
        )
        profiles = (ROOT / "healthkit/input/fsh/profiles.fsh").read_text(encoding="utf-8")
        provenance = profiles.split("Profile: HealthKitConversionProvenance\n", 1)[1]
        provenance = provenance.split("\nProfile: ", 1)[0]
        self.assertIn("* obeys healthkit-source-revision-writer-1\n", provenance)
        self.assertIn(
            "* entity.extension contains HealthKitSourceRevision named sourceRevision 0..1 MS",
            provenance,
        )
        # Never beside an author agent.
        writer = profiles.split("Invariant: healthkit-source-revision-writer-1\n", 1)[1]
        writer = writer.split("\n\n", 1)[0]
        self.assertIn(
            f"Expression: \"entity.all(extension('{url}').empty() or agent.where(type.coding.where("
            "system = 'http://terminology.hl7.org/CodeSystem/provenance-participant-type' and "
            "code = 'author').exists()).empty())\"\nSeverity: #error",
            writer,
        )
        # All three components always appear: 26.5.0, never 26.5.
        version = profiles.split("Invariant: healthkit-source-revision-os-version-1\n", 1)[1]
        version = version.split("\n\n", 1)[0]
        self.assertIn("Severity: #error", version)
        expression = version.split('Expression: "', 1)[1].split('"', 1)[0]
        match = re.fullmatch(r"[$]this[.]matches[(]'\^(.+)\$'[)]", expression)
        form = re.compile(match.group(1))
        for text in ("26.5.0", "0.0.0", "17.10.3", "8.2.0", "-1.0.0"):
            with self.subTest(admitted=text):
                self.assertIsNotNone(form.fullmatch(text))
        for text in ("26.5", "26.05.0", "-0.0.0", "+26.5.0", "26.5.0.1", " 26.5.0", "26.5.x"):
            with self.subTest(rejected=text):
                self.assertIsNone(form.fullmatch(text))
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(encoding="utf-8")
        section = mapping.split("### Unclassified source revision\n", 1)[1].split("\n### ", 1)[0]
        for member in contract["members"]:
            with self.subTest(row=member["url"]):
                row = next(
                    line for line in section.splitlines() if line.startswith(f"| `{member['url']}` |")
                )
                self.assertTrue(row.endswith(f"| {member['defaultDisclosure']} |"))
        for sentence in (
            "The extension never appears beside an author agent",
            "all three always appear, so `26.5.0` is never written `26.5`",
            "for a sample from every source, whether the caller classified it as an application, as "
            "a device, or not at all, the writing-application Identifier pair from which the "
            "[revision rules](#logical-identity-and-revisions) derive the `writer-record` "
            "Identifier is the [Apple Bundle Identifier](NamingSystem-apple-bundle-id.html) "
            "namespace with `HKSource.bundleIdentifier`.",
            # An author decides nothing about the writer-record Identifier, whose carriage the
            # revision and withheld-metadata rules decide.
            "Whether a graph states an author therefore never decides whether its outputs carry "
            "the sample's `writer-record` Identifier and version; the [revision rules]"
            "(#logical-identity-and-revisions) and the [withheld-metadata rules]"
            "(#withheld-metadata) decide that, and withholding `sourceBundleIdentifier` does not "
            "withhold them.",
        ):
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, section)
        # Changed content is a new version of the source record; no identity is event-scoped.
        self.assertIn("record version", section)
        self.assertNotRegex(section, r"\bevent")
        self.assertNotIn("withheld by default", section)
        self.assertIn(
            "For a sample from every source, whatever the caller's classification, the "
            "writing-application Identifier pair of the writer-record Identifier is the Apple "
            "Bundle Identifier system with HKSource.bundleIdentifier.",
            contract["identityRule"],
        )

    def test_platform_additions_and_derived_aggregate_are_explicit(self) -> None:
        rows = {row["sourceTypeIdentifier"]: row for row in self.catalog["rows"]}
        # This was the one screening notification refused while its eleven peers
        # were supported, and the row carried no rationale for the difference; the notification
        # contract states only that the notification was raised, never a diagnosis.
        hypertension = rows["HKCategoryTypeIdentifierHypertensionEvent"]
        self.assertEqual(hypertension["status"], "supported")
        self.assertEqual(hypertension["measurementIDs"], ["hypertension-notification"])

        renamed = rows["HKCategoryTypeIdentifierAudioExposureEvent"]
        self.assertEqual(renamed["title"], "Audio Exposure Event")
        self.assertIn(
            "HKCategoryTypeIdentifierEnvironmentalAudioExposureEvent",
            renamed["symbols"],
        )

        aggregates = self.catalog["derivedAggregates"]
        self.assertEqual(len(aggregates), 1)
        self.assertEqual(
            aggregates[0],
            {
                "id": "sleep-duration-session-aggregate",
                "title": "Sleep Duration Session Aggregate",
                "sourceTypeIdentifiers": ["HKCategoryTypeIdentifierSleepAnalysis"],
                "scope": "derived-from-platform-samples",
                "status": "deferred",
                "measurementIDs": ["sleep-duration"],
                "profiles": [
                    "https://grovealliance.org/fhir/mobile/StructureDefinition/"
                    "grove-mobile-sleep-duration"
                ],
                "requirement": (
                    "This is not a HealthKit platform source identifier. The Grove "
                    "FHIR contracts do not define the session-boundary aggregation contract; "
                    "individual admitted samples map only to sleep stage."
                ),
            },
        )

    def test_profile_relocation_and_standard_bmi_claim_are_exact(self) -> None:
        self.assertEqual(
            self.catalog["sourceTypeExtension"],
            {
                "url": "https://grovealliance.org/fhir/healthkit/StructureDefinition/healthkit-source-type",
                "valueSystem": "https://grovealliance.org/fhir/healthkit/CodeSystem/healthkit-source-type",
                "valueElement": "valueCode",
                "cardinality": "exactly one",
                "contexts": [
                    "Observation",
                    "DocumentReference",
                    "VisionPrescription",
                    "MedicationAdministration",
                    "MedicationStatement",
                ],
                "rule": "Every admitted HealthKit output preserves its exact sourceTypeIdentifier in this lineage extension. Observation.code and DocumentReference.type remain clinical or document concepts; the HealthKit SDK source class is not asserted as an equivalent coding of either meaning.",
            },
        )
        self.assertEqual(
            self.catalog["conversionProvenanceProfile"],
            "https://grovealliance.org/fhir/healthkit/StructureDefinition/healthkit-conversion-provenance",
        )
        old_suffixes = tuple(f"/{profile}" for profile in OLD_MOBILE)
        for row in self.catalog["rows"]:
            self.assertFalse(any(profile.endswith(old_suffixes) for profile in row["profiles"]))
        bmi_claim = self.catalog["standardAdapterClaims"]["body-mass-index"]
        self.assertEqual(
            bmi_claim["profiles"],
            [
                "http://hl7.org/fhir/StructureDefinition/bmi",
                "https://grovealliance.org/fhir/healthkit/StructureDefinition/healthkit-observation",
            ],
        )
        bmi_row = next(
            row for row in self.catalog["rows"]
            if row["sourceTypeIdentifier"] == "HKQuantityTypeIdentifierBodyMassIndex"
        )
        self.assertEqual(bmi_row["profiles"], bmi_claim["profiles"])
        glucose = next(
            row for row in self.catalog["rows"]
            if row["sourceTypeIdentifier"] == "HKQuantityTypeIdentifierBloodGlucose"
        )
        self.assertEqual(glucose["status"], "supported")
        self.assertEqual(
            glucose["measurementIDs"], ["blood-glucose-unspecified-specimen"]
        )
        ecg = next(
            row for row in self.catalog["rows"]
            if row["sourceTypeIdentifier"] == "HKDataTypeIdentifierElectrocardiogram"
        )
        self.assertEqual(ecg["status"], "supported")
        self.assertEqual(
            ecg["profiles"],
            self.catalog["sensorAdapterClaims"]["electrocardiogram"]["profiles"],
        )
        self.assertEqual(ecg["measurementIDs"], ["electrocardiogram"])
        self.assertIn("timeSinceSampleStart", ecg["requirement"])
        self.assertIn("without fetching or resampling", ecg["requirement"])
        contract = self.catalog["sensorAdapterClaims"]["electrocardiogram"]
        self.assertIn(
            "offset[i] = offset[0] + i * SampledData.period",
            contract["admissionRule"],
        )
        self.assertIn("every voltage is present", contract["admissionRule"])
        symptom = contract["correlatedSymptomEvidence"]
        self.assertEqual(symptom["cardinality"], "0..*")
        self.assertIn("Observation.hasMember", symptom["r4Element"])
        self.assertEqual(len(symptom["sourceTypes"]), 7)
        self.assertIn("source-output Identifier", symptom["rule"])
        self.assertIn("is its own record", symptom["exchangeRule"])
        self.assertIn("may travel in the same Bundle", symptom["exchangeRule"])
        self.assertNotRegex(symptom["exchangeRule"], r"\bevent")
        self.assertIn("normal HealthKit", symptom["sourceRevisionRule"])
        self.assertEqual(
            {key: value for key, value in symptom["unreadableSymptoms"].items() if key != "rule"},
            {
                "symptomsStatus": "present",
                "r4Element": "Observation.hasMember",
                "cardinality": "1..1",
                "extension": "http://hl7.org/fhir/StructureDefinition/data-absent-reason",
                "code": "unknown",
            },
        )
        self.assertIn("keeps the present status", symptom["unreadableSymptoms"]["rule"])
        profiles = (ROOT / "healthkit/input/fsh/profiles.fsh").read_text(encoding="utf-8")
        self.assertIn(
            "* hasMember.extension[dataAbsentReason].valueCode = #unknown (exactly)", profiles
        )
        self.assertIn("extension.count() = 1 and extension(", profiles)
        self.assertNotIn("authorization", json.dumps(contract).lower())
        self.assertEqual(
            [item["outputRole"] for item in contract["outputs"]],
            ["electrocardiogram", "average-heart-rate"],
        )
        self.assertEqual(
            contract["outputs"][1]["code"],
            {"system": "http://loinc.org", "code": "8867-4", "display": "Heart rate"},
        )
        self.assertIn("validation input only", contract["wireMapping"]["samplingFrequency"])
        self.assertIn(
            "validation input only", contract["wireMapping"]["numberOfVoltageMeasurements"]
        )
        graph = self.claims["healthKitEcgGraphClaim"]
        self.assertEqual(
            graph["averageHeartRate"]["reference"],
            {
                "sourceOutput": "average-heart-rate",
                "r4Path": "Observation.derivedFrom",
                "targetOutput": "electrocardiogram",
                "targetType": "Observation",
                "referenceShape": "resolving-literal",
                "min": 1,
                "max": 1,
            },
        )
        self.assertFalse(graph["correlatedSymptoms"]["sameRecord"])
        self.assertNotIn("sameEventBundle", graph["correlatedSymptoms"])
        self.assertEqual(
            graph["correlatedSymptoms"]["statusConditionedCardinality"],
            [
                {"status": "notSet", "min": 0, "max": 0},
                {"status": "none", "min": 0, "max": 0},
                {"status": "present", "min": 1, "max": "*"},
            ],
        )
        # The claim names the one member that references no symptom as the adapter states it.
        absent = graph["correlatedSymptoms"]["dataAbsentMember"]
        unreadable = contract["correlatedSymptomEvidence"]["unreadableSymptoms"]
        self.assertEqual(
            (absent["status"], absent["extension"], absent["code"], absent["onlyMember"]),
            (unreadable["symptomsStatus"], unreadable["extension"], unreadable["code"], True),
        )
        examples = (ROOT / "healthkit/input/fsh/examples.fsh").read_text(
            encoding="utf-8"
        )
        average_example = examples.split(
            "Instance: HealthKitECGAverageHeartRateExample", 1
        )[1].split("\nInstance:", 1)[0]
        self.assertIn(
            '* category = $observationCategory#vital-signs "Vital Signs"',
            average_example,
        )
        self.assertIn(
            "* derivedFrom = Reference(HealthKitECGObservationExample)",
            average_example,
        )
        terminology = (ROOT / "healthkit/input/fsh/terminology.fsh").read_text(encoding="utf-8")
        for mapping in contract["closedValueMappings"].values():
            for value in mapping["values"]:
                self.assertIn(f"* #{value['code']} ", terminology)
        self.assertIn("startDate/endDate", contract["effectiveRule"])

    def test_sync_revision_metadata_is_an_exact_fail_closed_pair(self) -> None:
        revision = self.catalog["identity"]["writerRecord"]["revision"]
        self.assertEqual(revision["sourceIdentifier"], "HKMetadataKeySyncIdentifier")
        self.assertEqual(revision["sourceVersion"], "HKMetadataKeySyncVersion")
        self.assertEqual(revision["presenceRule"], "both-or-neither")
        self.assertEqual(revision["versionMinimum"], 0)
        self.assertNotIn("versionMaximum", revision)
        self.assertEqual(revision["invalidDisposition"], "reject-source-record")
        self.assertIn("non-empty String", revision["identifierRule"])
        self.assertIn("canonical unsigned decimal", revision["versionRule"])
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("MUST reject either half-pair", mapping)
        self.assertIn("MUST NOT fabricate version `0`", mapping)

    def test_blood_pressure_objects_supply_what_the_correlation_does_not_state(self) -> None:
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(encoding="utf-8")
        heading = "Blood-pressure correlation objects"
        headings = [line[4:] for line in mapping.splitlines() if line.startswith("### ")]
        index = headings.index(heading)
        self.assertEqual(
            headings[index - 1 : index + 2],
            ["Capture mode and performer", heading, "Device, application, and provenance"],
        )
        section = mapping.split(f"### {heading}\n", 1)[1].split("\n### ", 1)[0]
        quoted = set(section.split("`")[1::2])
        # Scope: the catalog's two correlation rows, blood pressure in and food out, because a
        # food correlation's objects convert to Observations of their own.
        correlations = {
            row["sourceTypeIdentifier"] for row in self.catalog["rows"]
            if row["sourceTypeIdentifier"].startswith("HKCorrelationTypeIdentifier")
        }
        self.assertEqual({name for name in quoted if name in correlations}, correlations)
        self.assertIn("does not apply to an `HKCorrelationTypeIdentifierFood` correlation", section)
        # Every code the section names is registered.
        registered = {row["code"] for row in self.protocol["producerDiagnostics"]}
        codes = {name for name in quoted if name.startswith("mobile-")}
        self.assertEqual(
            codes,
            {
                "mobile-omission.source-offset",
                "mobile-omission.recording-method",
                "mobile-omission.unmodeled-metadata",
            },
        )
        self.assertLessEqual(codes, registered)
        for rule in (
            "Use the correlation's `HKMetadataKeyTimeZone` when it carries one, and consult no "
            "object's.",
            "every object that carries one carries the same name, compared character for character",
            "when two objects carry different names, even a link and its target",
            "or when an object's value is neither a known IANA name nor one that gives an offset",
            "an object's name never moves there",
            "When the correlation states `HKMetadataKeyWasUserEntered`, its value decides",
            "Otherwise set `manual-entry` when there is at least one object and every object "
            "states `true`",
            "When the correlation or an object states `true` and the Observation carries no "
            "`grove-recording-method` extension, report `mobile-omission.recording-method`.",
            "report unrepresented object keys as "
            "`mobile-omission.unmodeled-metadata`, naming each key once",
            "A parent value with the same key does not represent the object's value",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, section)
        # What states the flag is defined once for every sample, so a correlation's 2 defers.
        capture = mapping.split("### Capture mode and performer\n", 1)[1].split("\n### ", 1)[0]
        self.assertIn("any other value, such as 2, states nothing", capture)

    def test_the_guide_names_every_abbreviation_that_gives_an_offset(self) -> None:
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(encoding="utf-8")
        self.assertEqual(
            self.catalog["timeZoneNames"]["abbreviations"], {"PST": "America/Los_Angeles", "CST": "America/Chicago"}
        )
        self.assertIn(
            "`PST` gives the offset of `America/Los_Angeles` and `CST` that of `America/Chicago`", mapping
        )

    def test_withheld_metadata_follows_what_the_outputs_carry(self) -> None:
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(encoding="utf-8")
        heading = "Withheld metadata"
        headings = [line[4:] for line in mapping.splitlines() if line.startswith("### ")]
        index = headings.index(heading)
        self.assertEqual(
            headings[index - 1 : index + 2],
            ["Supported HealthKit metadata", heading, "Study context"],
        )
        section = mapping.split(f"### {heading}\n", 1)[1].split("\n### ", 1)[0]
        table, constants = {}, {}
        for line in section.splitlines():
            if line.startswith("| `"):
                key, constant, source_types, _ = (
                    cell.strip() for cell in line.strip("|").split("|")
                )
                key, constant = key.strip("`"), constant.strip("`")
                self.assertNotIn(key, table)
                table[key] = ", ".join(name.strip().strip("`") for name in source_types.split(","))
                constants[key] = constant
        # A row names the key by the string the constant holds in an iOS 27.2 simulator on the SDK
        # baseline; these twelve hold another string than their constant's name.
        self.assertEqual(
            {key: constant for key, constant in constants.items() if key != constant},
            {
                "HKTimeZone": "HKMetadataKeyTimeZone",
                "HKWasUserEntered": "HKMetadataKeyWasUserEntered",
                "HKDeviceSerialNumber": "HKMetadataKeyDeviceSerialNumber",
                "HKDeviceName": "HKMetadataKeyDeviceName",
                "HKDeviceManufacturerName": "HKMetadataKeyDeviceManufacturerName",
                "HKUDIDeviceIdentifier": "HKMetadataKeyUDIDeviceIdentifier",
                "HKUDIProductionIdentifier": "HKMetadataKeyUDIProductionIdentifier",
                "HKHeartRateEventThreshold": "HKMetadataKeyHeartRateEventThreshold",
                "HKLowCardioFitnessEventThreshold": "HKMetadataKeyLowCardioFitnessEventThreshold",
                "HKInsulinDeliveryReason": "HKMetadataKeyInsulinDeliveryReason",
                "HKMenstrualCycleStart": "HKMetadataKeyMenstrualCycleStart",
                "HKSexualActivityProtectionUsed": "HKMetadataKeySexualActivityProtectionUsed",
            },
        )
        every = "every type with an Observation output"
        devices = "every type with an Observation or document output"
        self.assertEqual(
            {key: source_types for key, source_types in table.items() if source_types not in {every, devices}},
            {
                "HKTimeZone": (
                    "every type with an Observation output; heartbeat series, workout routes "
                    "and clinical records"
                ),
                "HKMetadataKeyHeartRateMotionContext": "HKQuantityTypeIdentifierHeartRate",
                "HKHeartRateEventThreshold": (
                    "HKCategoryTypeIdentifierHighHeartRateEvent, "
                    "HKCategoryTypeIdentifierLowHeartRateEvent"
                ),
                "HKLowCardioFitnessEventThreshold": "HKCategoryTypeIdentifierLowCardioFitnessEvent",
                "HKMetadataKeyAppleECGAlgorithmVersion": "HKDataTypeIdentifierElectrocardiogram",
                "HKInsulinDeliveryReason": "HKQuantityTypeIdentifierInsulinDelivery",
                "HKMenstrualCycleStart": "HKCategoryTypeIdentifierMenstrualFlow",
                "HKSexualActivityProtectionUsed": "HKCategoryTypeIdentifierSexualActivity",
            },
        )
        self.assertEqual(
            {key for key, source_types in table.items() if source_types == every},
            {"HKWasUserEntered"},
        )
        self.assertEqual(
            {key for key, source_types in table.items() if source_types == devices},
            {
                "HKMetadataKeySyncIdentifier",
                "HKMetadataKeySyncVersion",
                "HKDeviceSerialNumber",
                "HKDeviceName",
                "HKDeviceManufacturerName",
                "HKUDIDeviceIdentifier",
                "HKUDIProductionIdentifier",
            },
        )
        device_keys = {
            mapping["source"] for mapping in self.catalog["recordingDeviceIdentity"]["fieldMappings"]
            if mapping["source"].startswith("HKMetadataKey")
        }
        self.assertEqual(device_keys, {constants[key] for key in constants if key.startswith(("HKDevice", "HKUDI"))})
        # The sync pair is carried by the revision rules alone and is never a metadata entry.
        self.assertEqual(
            self.catalog["metadataExtension"]["excludedKeys"],
            ["HKMetadataKeySyncIdentifier", "HKMetadataKeySyncVersion"],
        )
        rows = {row["sourceTypeIdentifier"]: row for row in self.catalog["rows"]}
        listed = {
            source_type
            for source_types in table.values() if source_types not in {every, devices, table["HKTimeZone"]}
            for source_type in source_types.split(", ")
        }
        for source_type in listed:
            self.assertEqual(rows[source_type]["status"], "supported")
        # A notification's threshold component carries the threshold key its samples hold, so the
        # table lists that key for every supported type whose measurement has the component, and a
        # threshold that an output carries is represented rather than withheld and reported.
        measurements = {row["id"]: row for row in self.mobile["measurements"]}
        thresholds = {
            row["sourceTypeIdentifier"]
            for row in self.catalog["rows"] if row["status"] == "supported"
            for measurement in row["measurementIDs"]
            # A row may name a measurement outside the Mobile catalog, such as the electrocardiogram.
            for component in measurements.get(measurement, {}).get("components") or []
            if component["id"] == "threshold"
        }
        self.assertEqual(
            thresholds,
            {
                *table["HKHeartRateEventThreshold"].split(", "),
                table["HKLowCardioFitnessEventThreshold"],
            },
        )
        # Every key of HealthKit Metadata Keys has a row, and the supported-metadata count agrees.
        terminology = (ROOT / "healthkit/input/fsh/terminology.fsh").read_text(encoding="utf-8")
        key_system = terminology.split("CodeSystem: HealthKitMetadataKeyCS\n", 1)[1].split("\n\n", 1)[0]
        codes = {line.split()[1][1:] for line in key_system.splitlines() if line.startswith("* #")}
        self.assertEqual(len(codes), 5)
        self.assertLessEqual(codes, set(table))
        self.assertIn("Of the five keys in [HealthKit Metadata Keys]", mapping)
        self.assertNotIn("residual key", mapping)
        reasons = {row["code"]: row["reason"] for row in self.protocol["producerDiagnostics"]}
        self.assertEqual(
            reasons["mobile-omission.source-offset"],
            "The source supplies an instant without a UTC offset or a time-zone name that gives "
            "it a local date-time, so the producer serializes it in UTC and attaches no timezone extension.",
        )
        self.assertEqual(
            reasons["mobile-omission.unmodeled-metadata"],
            "The source record, or a part of it, carries metadata that neither an output of its "
            "graph nor the recording Device it references represents, so the producer withholds "
            "those fields.",
        )
        for rule in (
            "The typed source-metadata extension carries values that have no faithful representation "
            "through those mappings; do not duplicate an already represented value.",
            "The device mappings apply even when the sample states no `HKDevice`.",
            "and report those keys as `mobile-omission.unmodeled-metadata`, naming each key once by "
            "its runtime key.",
            "A runtime key is the string that a metadata dictionary holds as the key, as the table's "
            "first column gives it, not the name of the SDK constant that holds it, which can "
            "differ: `HKMetadataKeyTimeZone` holds `HKTimeZone`.",
            "A key that no SDK constant declares is named the same way.",
            "For source-sample metadata, this applies when the typed extension cannot preserve the value",
            "An intentional exclusion is reported separately",
            "the typed extension preserves that Boolean when supplied on the source sample",
            "An unsupported value remains an omission.",
            "can preserve metadata through the typed extension without inventing an Observation "
            "mapping.",
            "The typed extension never carries the sync pair: an output that cannot carry the "
            "`writer-record` Identifier and version reports both keys as withheld.",
            "This extension does not represent metadata belonging to contained parts.",
            "decide instead what a blood-pressure object's `HKMetadataKeyTimeZone` and "
            "`HKMetadataKeyWasUserEntered` contribute.",
            "a half or invalid sync pair that the record itself carries rejects the record even "
            "when no output could carry the pair.",
            "Report intentional disclosure exclusions separately from unsupported-value omissions",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, section)
        # Every in-page link of the section names a heading of this page.
        anchors = {
            "".join(c for c in name.lower() if c.isalnum() or c in " -").replace(" ", "-")
            for name in headings
        }
        links = {part.split(")", 1)[0] for part in section.split("](#")[1:]}
        self.assertEqual(len(links), 7)
        self.assertLessEqual(links, anchors)

    def test_insulin_delivery_reason_is_a_required_component_coded_by_its_key(self) -> None:
        base = "https://grovealliance.org/fhir/healthkit/"
        key_system = base + "CodeSystem/healthkit-metadata-key"
        reasons = base + "ValueSet/healthkit-insulin-delivery-reason"
        terminology = (ROOT / "healthkit/input/fsh/terminology.fsh").read_text(encoding="utf-8")
        blocks = {block.split("\n", 1)[0]: block.splitlines() for block in terminology.split("\n\n")}
        # The code is the key the constant holds, and its definition names the constant.
        concept = [
            line for line in blocks["CodeSystem: HealthKitMetadataKeyCS"]
            if line.startswith("* #HKInsulinDeliveryReason ")
        ]
        self.assertEqual(len(concept), 1)
        self.assertIn("the constant HKMetadataKeyInsulinDeliveryReason holds", concept[0])
        # The bound value set admits exactly the existing delivery-reason codes, under the name
        # the generated profile binds.
        value_set = blocks["ValueSet: HealthkitInsulinDeliveryReasonVS"]
        self.assertIn("Id: healthkit-insulin-delivery-reason", value_set)
        self.assertEqual(
            [line for line in value_set if line.startswith("* ")],
            [
                "* ^experimental = false",
                "* include codes from system HealthKitInsulinDeliveryReasonCS",
            ],
        )
        cases = {
            line.split()[1][1:]: line.split('"')[1]
            for line in blocks["CodeSystem: HealthKitInsulinDeliveryReasonCS"]
            if line.startswith("* #")
        }
        self.assertEqual(cases, {"basal": "Basal", "bolus": "Bolus"})
        measurement = next(m for m in self.mobile["measurements"] if m["id"] == "insulin-delivery")
        self.assertEqual(
            measurement["components"],
            [
                {
                    "id": "insulinDeliveryReason",
                    "system": key_system,
                    "code": "HKInsulinDeliveryReason",
                    "cardinality": "1..1",
                    "valueSet": reasons,
                }
            ],
        )
        generated = (ROOT / "healthkit/input/fsh/generated-measurement-profiles.fsh").read_text(
            encoding="utf-8"
        )
        rendered = {block.split("\n", 1)[0]: block.splitlines() for block in generated.split("\n\n")}
        coded = f"* component[insulinDeliveryReason].code = {key_system}#HKInsulinDeliveryReason"
        for rule in (
            "* component contains insulinDeliveryReason 1..1 MS",
            coded,
            "* component[insulinDeliveryReason].valueCodeableConcept 1..1 MS",
            "* component[insulinDeliveryReason].valueCodeableConcept from "
            "HealthkitInsulinDeliveryReasonVS (required)",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, rendered["Profile: HealthkitInsulinDelivery"])
        self.assertIn(coded, rendered["Instance: HealthkitInsulinDeliveryExample"])
        # The page maps each raw value to one of those codes and admits nothing else.
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(encoding="utf-8")
        section = mapping.split("### Supported HealthKit metadata\n", 1)[1].split("\n### ", 1)[0]
        opening = (
            "Another is carried as an adapter-coded component: "
            "`HKMetadataKeyInsulinDeliveryReason`.\n"
        )
        insulin = section.split(opening, 1)[1].split("#### Typed source metadata\n", 1)[0]
        rows = [
            [cell.strip().strip("`") for cell in line.strip("|").split("|")]
            for line in insulin.splitlines()
            if line.startswith("| `") and not line.startswith("| `HK")
        ]
        self.assertEqual(rows, [["1", "basal", "Basal"], ["2", "bolus", "Bolus"]])
        self.assertEqual({code: display for _, code, display in rows}, cases)
        for rule in (
            "is represented by the required `Observation.component:insulinDeliveryReason` slice",
            "The component's code is `HKInsulinDeliveryReason`, the key that the constant "
            "`HKMetadataKeyInsulinDeliveryReason` holds",
            "A sample that does not carry the key, or carries a value the table does not map, is "
            "rejected; the component is never omitted and a reason is never inferred.",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, insulin)

    def test_workout_emits_its_session_and_every_segment(self) -> None:
        generic = "https://grovealliance.org/fhir/healthkit/StructureDefinition/healthkit-observation"
        declaring = [row for row in self.catalog["rows"] if "outputs" in row]
        self.assertEqual(
            [row["sourceTypeIdentifier"] for row in declaring], ["HKWorkoutTypeIdentifier"]
        )
        row = declaring[0]
        session, segment = row["outputs"]
        # One output per measurement of the row, each claiming its Mobile profile and the adapter's.
        self.assertEqual([output["outputRole"] for output in row["outputs"]], row["measurementIDs"])
        self.assertEqual(
            [output["profiles"] for output in row["outputs"]],
            [[profile, generic] for profile in row["profiles"]],
        )
        self.assertEqual((session["outputDiscriminator"], session["cardinality"]), ("single", "1..1"))
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(encoding="utf-8")
        section = mapping.split("### Workouts\n", 1)[1].split("\n### ", 1)[0]
        # Segments are mandatory, a sole activity is still a segment, an unlisted value keeps its
        # output, and writer identity is the same on every output or on none.
        for text, rule in (
            (segment["rule"], "including the sole activity of a single-activity workout"),
            (segment["rule"], "does not convert the HKWorkout and refuses it with "
             "mobile-input.not-yet-convertible"),
            (segment["rule"], "does not refuse the HKWorkout: on a segment or on the session, that "
             "value carries grove-workout-segment-type unknown or grove-workout-activity other, no "
             "exact HealthKit coding, and the raw value, as the canonical decimal text of the "
             "discriminator's raw value, in one healthkit-unmapped-source-value extension."),
            (session["rule"], "The session and every segment carry the same writer-record "
             "Identifier and writer record version, or none of them carries either."),
            (section, "a producer that does not emit every segment this section defines does not "
             "convert the workout and refuses it with `mobile-input.not-yet-convertible`."),
            (section, "A workout with a single activity still emits that activity's segment."),
            (section, "A raw value that this guide does not list does not refuse the workout and is "
             "not lost."),
            (section, "extension, in canonical decimal text exactly as the discriminator's `raw "
             "value` below writes it, so every raw value the SDK can hold is kept."),
            (section, "The session and every segment carry the same writer-record Identifier and "
             "Grove Writer Record Version, or none of them carries either; the [revision "
             "rules](#logical-identity-and-revisions) decide whether the session carries them."),
            (section, "as the [withheld-metadata rules](#withheld-metadata) define."),
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, text)
        # The rule and the page name the same registered input rules.
        registered = {
            item["code"]: item["emittedBy"] for item in self.protocol["producerDiagnostics"]
        }
        named = set(re.findall(r"mobile-input[.][a-z-]*[a-z]", segment["rule"]))
        self.assertEqual(
            named,
            {
                "mobile-input.not-yet-convertible",
                "mobile-input.required-metadata-missing",
                "mobile-input.effective-period-invalid",
            },
        )
        self.assertEqual(set(re.findall(r"`(mobile-input[.][a-z-]+)`", section)), named)
        for code in named:
            self.assertEqual(registered[code], "client")

    def test_workout_event_table_and_unlisted_values_use_published_codes(self) -> None:
        healthkit = (ROOT / "healthkit/input/fsh/terminology.fsh").read_text(encoding="utf-8")
        mobile = (ROOT / "mobile/input/fsh/terminology.fsh").read_text(encoding="utf-8")

        def block(text: str, declaration: str) -> list[str]:
            return text.split(f"{declaration}\n", 1)[1].split("\n\n", 1)[0].splitlines()

        def codes(text: str, code_system: str) -> list[str]:
            lines = block(text, f"CodeSystem: {code_system}")
            return [line.split()[1][1:] for line in lines if line.startswith("* #")]

        event_types = block(healthkit, "CodeSystem: HealthKitWorkoutEventTypeCS")
        self.assertIn("Id: healthkit-workout-event-type", event_types)
        self.assertIn("* ^content = #complete", event_types)
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(encoding="utf-8")
        section = mapping.split("### Workouts\n", 1)[1].split("\n### ", 1)[0]
        rows = [
            [cell.strip().strip("`") for cell in line.strip("|").split("|")]
            for line in section.splitlines()
            if line.startswith("| `") and line[3].isdigit()
        ]
        # The raw values are those of the hashed HKWorkout.h, and each maps to its own case.
        self.assertEqual([raw for raw, _, _ in rows], [str(value) for value in range(1, 9)])
        self.assertEqual(
            [code for _, code, _ in rows], codes(healthkit, "HealthKitWorkoutEventTypeCS")
        )
        provenance = json.loads(
            (ROOT / "healthkit/input/data/terminology-provenance.json").read_text(encoding="utf-8")
        )
        self.assertIn(
            "HealthKit.framework/Headers/HKWorkout.h",
            [item["path"] for item in provenance["source"]["files"]],
        )
        shared = [code for _, _, code in rows]
        segment_types = codes(mobile, "GroveWorkoutSegmentTypeCS")
        self.assertEqual(len(set(shared)), len(shared))
        self.assertLessEqual(set(shared), set(segment_types))
        # An unlisted value takes the shared code that no listed value claims.
        self.assertIn("unknown", set(segment_types) - set(shared))
        self.assertIn("other", codes(mobile, "GroveWorkoutActivityCS"))
        self.assertEqual(
            [line for line in block(mobile, "ValueSet: GroveWorkoutSegmentTypeVS") if "include" in line],
            [
                "* include codes from system GroveWorkoutSegmentTypeCS",
                "* include codes from system GroveWorkoutActivityCS",
            ],
        )
        extensions = (ROOT / "healthkit/input/fsh/extensions.fsh").read_text(encoding="utf-8")
        extension = block(extensions, "Extension: HealthKitUnmappedSourceValue")
        self.assertIn("Id: healthkit-unmapped-source-value", extension)
        self.assertIn("Context: Observation.value[x]", extension)
        self.assertEqual(
            [line for line in extension if line.startswith("* ")],
            [
                "* value[x] 1..1 MS",
                "* value[x] only string",
                "* valueString obeys healthkit-unmapped-source-value-1",
            ],
        )
        # The text keeps every raw value an NSUInteger or an NSInteger holds, in one spelling.
        text = unmapped_source_value_text()
        for raw in ("0", "9", "37", str(2**31), str(2**64 - 1), str(-(2**63))):
            with self.subTest(raw=raw):
                self.assertIsNotNone(text.fullmatch(raw))
        for raw in ("", "00", "037", "-0", "+3", "3.0", "1,000", " 3"):
            with self.subTest(raw=raw):
                self.assertIsNone(text.fullmatch(raw))

    def test_workout_activity_mapping_gives_every_healthkit_code_one_shared_code(self) -> None:
        healthkit = (ROOT / "healthkit/input/fsh/terminology.fsh").read_text(encoding="utf-8")
        mobile = (ROOT / "mobile/input/fsh/terminology.fsh").read_text(encoding="utf-8")

        def codes(text: str, code_system: str) -> list[str]:
            lines = text.split(f"CodeSystem: {code_system}\n", 1)[1].split("\n\n", 1)[0].splitlines()
            return [line.split()[1][1:] for line in lines if line.startswith("* #")]

        def kebab(name: str) -> str:
            return "".join(f"-{c.lower()}" if c.isupper() else c for c in name)

        row = next(row for row in self.catalog["rows"] if "outputs" in row)
        session, segment = row["outputs"]
        activities = session["activityMapping"]
        shared = codes(mobile, "GroveWorkoutActivityCS")
        # Every HealthKit code is mapped once, in its CodeSystem's order, and every shared code is
        # reached.
        self.assertEqual(list(activities), codes(healthkit, "HealthKitWorkoutActivityCS"))
        self.assertEqual(set(activities.values()), set(shared))
        # A code the shared vocabulary names maps to it; these vectors pin every collapse onto a
        # shared activity the code is a kind of, and every other code maps to other.
        for code, activity in activities.items():
            if kebab(code) in shared:
                with self.subTest(code=code):
                    self.assertEqual(activity, kebab(code))
        self.assertEqual(
            {
                code: activity for code, activity in activities.items()
                if activity not in {kebab(code), "other"}
            },
            {
                "handCycling": "cycling",
                "coreTraining": "strength-training",
                "functionalStrengthTraining": "strength-training",
                "traditionalStrengthTraining": "strength-training",
                "stairs": "stair-climbing",
                "cardioDance": "dancing",
                "dance": "dancing",
                "socialDance": "dancing",
                "kickboxing": "martial-arts",
                "taiChi": "martial-arts",
                "wrestling": "martial-arts",
                "crossCountrySkiing": "skiing",
                "downhillSkiing": "skiing",
            },
        )
        # The page's table states the same mapping, one row per shared code, other last.
        mapping = (ROOT / "healthkit/input/pagecontent/mapping.md").read_text(encoding="utf-8")
        section = mapping.split("### Workouts\n", 1)[1].split("\n### ", 1)[0]
        table = {
            cells[0].strip("`"): cells[1]
            for cells in (
                [cell.strip() for cell in line.strip("|").split("|")]
                for line in section.splitlines()
                if re.match(r"\| `[a-z-]+` \|", line)
            )
        }
        self.assertEqual(list(table), shared)
        self.assertEqual(table.pop("other"), "every other code, `other` included")
        # A related activity that is no kind of a shared one is other, not its nearest neighbour.
        for code in (
            "waterSports", "waterFitness", "barre", "danceInspiredTraining", "wheelchairRunPace",
            "wheelchairWalkPace", "softball", "stepTraining",
        ):
            with self.subTest(code=code):
                self.assertEqual(activities[code], "other")
        for activity, cell in table.items():
            with self.subTest(activity=activity):
                self.assertEqual(
                    cell,
                    ", ".join(f"`{code}`" for code, mapped in activities.items() if mapped == activity),
                )
        # Both outputs classify their activity type through the one mapping.
        self.assertIn("the grove-workout-activity code that activityMapping gives", session["rule"])
        self.assertIn(
            "the grove-workout-activity code that the workout output's activityMapping gives its "
            "activity type", segment["rule"],
        )
        self.assertNotIn("activityMapping", segment)

    def test_workout_instant_vectors_render_the_exact_nanosecond(self) -> None:
        row = next(row for row in self.catalog["rows"] if "outputs" in row)
        vectors = row["outputs"][1]["instantVectors"]
        exact, summed = [], []
        for vector in vectors:
            lexeme = vector["timeIntervalSinceReferenceDate"]
            # Each lexeme is the exact value of the binary64 that an NSDate holds.
            self.assertEqual(Fraction(Decimal(lexeme)), Fraction(float(lexeme)))
            exact.append(canonical_instant(Fraction(float(lexeme)) + 978_307_200))
            summed.append(canonical_instant(Fraction(float(lexeme) + 978_307_200.0))[0])
        self.assertEqual([instant for instant, _ in exact], [item["canonical"] for item in vectors])
        # Two are half-nanosecond ties: 976562.5 ns rounds down and 2929687.5 ns up, each to even.
        self.assertEqual([tie for _, tie in exact], [True, True, False])
        self.assertTrue(vectors[0]["canonical"].endswith(".000976562Z"))
        self.assertTrue(vectors[1]["canonical"].endswith(".002929688Z"))
        # Only the third tells the exact addition from the binary64 sum the rule forbids.
        self.assertEqual(
            [instant == rendered for (instant, _), rendered in zip(exact, summed)],
            [True, True, False],
        )

    def test_workout_identity_vectors_use_the_declared_grammar(self) -> None:
        vectors = {
            vector["id"]: vector["components"]
            for vector in self.protocol["testVectors"]["identities"]
            if vector["id"].startswith("healthkit-workout-")
        }
        self.assertEqual(
            set(vectors),
            {
                "healthkit-workout-session-output",
                "healthkit-workout-event-segment-output",
                "healthkit-workout-activity-segment-output",
            },
        )
        self.assertEqual(len({tuple(components[:5]) for components in vectors.values()}), 1)
        self.assertEqual(vectors["healthkit-workout-session-output"][5:], ["workout", "single"])
        instant = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[.][0-9]{9}Z"
        # The raw value is written as the healthkit-unmapped-source-value extension writes it.
        raw = unmapped_source_value_text().pattern
        grammar = re.compile(
            rf"({instant})[|]({instant})[|](event|activity)[|]({raw})[|](0|[1-9][0-9]*)"
        )
        segments = {}
        for vector_id in (
            "healthkit-workout-event-segment-output",
            "healthkit-workout-activity-segment-output",
        ):
            role, discriminator = vectors[vector_id][5:]
            self.assertEqual(role, "workout-segment")
            match = grammar.fullmatch(discriminator)
            self.assertIsNotNone(match, vector_id)
            self.assertLess(match.group(1), match.group(2))
            segments[vector_id] = (match.group(3), match.group(4))
        # A lap event (raw value 3) and a running activity (HKWorkoutActivityType raw value 37).
        self.assertEqual(
            list(segments.values()), [("event", "3"), ("activity", "37")]
        )

    def test_workout_route_keeps_a_location_whose_position_is_invalid(self) -> None:
        rule = (
            "A location whose CLLocation horizontalAccuracy is negative, CoreLocation's marker "
            "for an invalid horizontal position, keeps its row, with horizontalAccuracy empty and "
            "latitude and longitude as the CLLocation states them; a negative verticalAccuracy, "
            "the marker for an invalid altitude, leaves verticalAccuracy empty."
        )
        route = next(
            row for row in self.catalog["rows"]
            if row["sourceTypeIdentifier"] == "HKWorkoutRouteTypeIdentifier"
        )
        self.assertTrue(route["requirement"].endswith(" " + rule))
        matrix = (ROOT / "healthkit/input/pagecontent/status-matrix.md").read_text(encoding="utf-8")
        self.assertIn(
            rule,
            next(line for line in matrix.splitlines() if "HKWorkoutRouteTypeIdentifier" in line),
        )
        # The shared format admits both empty cells with the meaning the rule relies on, and the
        # row still states the coordinate it was given.
        formats = json.loads((ROOT / "catalog/format-registry.json").read_text(encoding="utf-8"))
        columns = {
            column["name"]: column
            for column in formats["formats"]["location-track-samples"]["columns"]
        }
        for name, meaning in (
            ("horizontalAccuracy", "; empty when the horizontal position is invalid."),
            ("verticalAccuracy", "; empty when altitude is invalid."),
        ):
            with self.subTest(column=name):
                self.assertTrue(columns[name]["nullable"])
                self.assertTrue(columns[name]["meaning"].endswith(meaning))
        for name in ("latitude", "longitude"):
            with self.subTest(column=name):
                self.assertFalse(columns[name]["nullable"])

    def test_mobile_healthkit_coverage_is_bidirectional(self) -> None:
        supported_rows: dict[str, list[str]] = {}
        for row in self.catalog["rows"]:
            if row["status"] != "supported":
                continue
            for measurement_id in row["measurementIDs"]:
                supported_rows.setdefault(measurement_id, []).append(
                    row["sourceTypeIdentifier"]
                )
        shared = {item["id"]: item for item in self.mobile["measurements"]}
        for measurement_id, measurement in shared.items():
            if measurement["coverage"]["healthkit"] == "supported":
                self.assertIn(measurement_id, supported_rows)
        adapter_only = (
            set(self.catalog["standardAdapterClaims"])
            | set(self.catalog["sensorAdapterClaims"])
        )
        self.assertEqual(set(supported_rows) - set(shared), adapter_only)
        for measurement_id in set(supported_rows) & set(shared):
            self.assertEqual(shared[measurement_id]["coverage"]["healthkit"], "supported")


if __name__ == "__main__":
    unittest.main()
