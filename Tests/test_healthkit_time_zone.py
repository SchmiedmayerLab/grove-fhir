"""Where the HKTimeZone of a HealthKit record belongs: on its time, or in source metadata where that cannot state it."""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
# SPDX-License-Identifier: MIT

from __future__ import annotations

import copy
import json
import unittest
from typing import Any
from unittest import mock

from Scripts.producer_validation import exchange_bundle, healthkit_metadata
from Scripts.producer_validation.diagnostics import ProducerValidationError
from Tests.producer_validation_test_support import ROOT, rekey_records

CATALOG = json.loads((ROOT / "catalog/healthkit-adapter.json").read_text(encoding="utf-8"))
SUBJECT = ("https://study.example.org/fhir/identifiers/participant", "participant-001")
DOWNLOAD = "2026-08-18T16:41:07.000Z"
LOCAL_TIMES = (
    ("PST", "2026-08-18T09:41:07.000-07:00", None),
    ("PST", "2026-12-18T08:41:07.000-08:00", None),
    ("PST", "2026-11-01T01:59:59.999-07:00", "2026-11-01T01:00:00.000-08:00"),
    ("PST", "2026-03-08T01:59:59.999-08:00", "2026-03-08T03:00:00.000-07:00"),
    ("CST", "2026-08-18T11:41:07.000-05:00", None),
    ("CST", "2026-12-18T10:41:07.000-06:00", None),
    ("GMT-0700", "2026-08-18T09:41:07.000-07:00", "2026-12-18T09:41:07.000-07:00"),
    ("GMT+0530", "2026-08-18T22:11:07.000+05:30", None),
    ("GMT-7", "2026-08-18T09:41:07.000-07:00", None),
    ("UTC-7", "2026-08-18T09:41:07.000-07:00", None),
    ("UTC+5:30", "2026-08-18T22:11:07.000+05:30", None),
    ("GMT-03:30", "2026-08-18T13:11:07.000-03:30", None),
    ("GMT+14:00", "2026-08-19T06:41:07.000+14:00", None),
    ("UTC+00", DOWNLOAD, None),
    ("GMT-1", "9999-12-31T23:30:00.000-01:00", None),
    ("GMT+1", "0001-01-01T00:15:00.000+01:00", None),
)
LOS_ANGELES = {"valueString": "America/Los_Angeles"}


def load(name: str) -> dict[str, Any]:
    return json.loads((ROOT / "Conformance/corpora" / f"{name}.json").read_text(encoding="utf-8"))


def bundle(metadata: dict[str, Any] | None, start: str | None, end: str | None = None, zone: str | None = None) -> dict[str, Any]:
    """One clinical record with an HKTimeZone metadata value and a source document time, each optional."""
    result = load("mobile-exchange-graph/healthkit-record")
    document = load("healthkit-clinical-attachment/document")
    entries = {entry["resource"]["resourceType"]: entry for entry in result["entry"]}
    observation = entries["Observation"]["resource"]
    del document["context"]
    document["subject"] = observation["subject"]
    document["author"] = [observation["device"]]
    document["identifier"] = [*observation["identifier"][:2], document["identifier"][2]]
    if metadata is not None:
        document["extension"].append({"url": CATALOG["metadataExtension"]["url"], "extension": [{
            "url": "entry",
            "extension": [{"url": "key", "valueString": "HKTimeZone"}, {"url": "value", **metadata}],
        }]})
    entries["Observation"]["resource"] = document
    if start is not None:
        period: dict[str, Any] = {"start": start, "end": end or start}
        if zone is not None:
            stated = {"extension": [{"url": "http://hl7.org/fhir/StructureDefinition/timezone", "valueCode": zone}]}
            period |= {"_start": stated, "_end": copy.deepcopy(stated)}
        entries["Provenance"]["resource"]["entity"][0]["extension"] = [{
            "url": CATALOG["sourceDocumentTimeExtension"]["url"],
            "extension": [{"url": "basis", "valueCode": "clinical-record-download"}, {"url": "period", "valuePeriod": period}],
        }]
    return rekey_records(result, subject=SUBJECT)


def refusal(candidate: dict[str, Any]) -> str | None:
    try:
        exchange_bundle.validate_exchange_bundle(candidate, "clinical")
    except ProducerValidationError as error:
        return str(error)
    return None


class HealthKitClinicalTimeZoneTests(unittest.TestCase):
    def test_a_stated_zone_is_not_repeated(self) -> None:
        local = "2026-08-18T09:41:07.000-07:00"
        self.assertIsNone(refusal(bundle(None, local, zone="America/Los_Angeles")))
        self.assertIsNone(refusal(bundle(None, DOWNLOAD)))
        for metadata in (LOS_ANGELES, {"valueString": "Mars/Olympus"}):
            with self.subTest(metadata=metadata):
                self.assertRegex(
                    refusal(bundle(metadata, local, zone="America/Los_Angeles")) or "", "must not repeat the time zone"
                )

    def test_a_stated_zone_is_a_known_iana_name(self) -> None:
        for zone in ("Mars/Olympus", "GMT+0100", "PST"):
            with self.subTest(zone=zone):
                self.assertRegex(refusal(bundle(None, DOWNLOAD, zone=zone)) or "", "known IANA time zone")

    def test_a_zone_that_can_be_stated_is_not_left_in_metadata(self) -> None:
        cases = {
            "current": (LOS_ANGELES, DOWNLOAD, None),
            "link": ({"valueString": "US/Pacific"}, DOWNLOAD, None),
            "largest offset": ({"valueString": "Pacific/Kiritimati"}, DOWNLOAD, None),
            "rounded to the start of standard time": (LOS_ANGELES, "1883-11-18T19:59:59.9996Z", None),
            "start of standard time": (LOS_ANGELES, "1883-11-18T20:00:00.000Z", None),
            "last statable local time": (LOS_ANGELES, "9999-12-31T23:59:59.000Z", None),
        }
        for name, (metadata, start, end) in cases.items():
            with self.subTest(name):
                self.assertRegex(refusal(bundle(metadata, start, end)) or "", "can state")

    def test_a_zone_that_cannot_be_stated_stays_metadata_beside_utc(self) -> None:
        cases = {
            "unknown name": ({"valueString": "Mars/Olympus"}, DOWNLOAD, None),
            "path": ({"valueString": "../UTC"}, DOWNLOAD, None),
            "no text": ({"valueBoolean": True}, DOWNLOAD, None),
            "offset with seconds": (LOS_ANGELES, "1874-01-01T00:00:00.000Z", None),
            "offset with seconds at one endpoint": (LOS_ANGELES, "1883-11-18T00:00:00.000Z", "1883-11-19T00:00:00.000Z"),
            "last millisecond before standard time began": (LOS_ANGELES, "1883-11-18T19:59:59.999Z", None),
            "local year 10000 at the end": ({"valueString": "Asia/Tokyo"}, "9999-12-31T14:59:59.000Z", "9999-12-31T15:00:00.000Z"),
        }
        for name, (metadata, start, end) in cases.items():
            with self.subTest(name):
                self.assertIsNone(refusal(bundle(metadata, start, end)))

    def test_a_kept_zone_stands_beside_utc(self) -> None:
        candidate = bundle({"valueString": "Mars/Olympus"}, "2026-08-18T09:41:07.000-07:00")
        self.assertRegex(refusal(candidate) or "", "must be in UTC")

    def test_a_name_that_gives_an_offset_stays_metadata_beside_local_time(self) -> None:
        for name, start, end in LOCAL_TIMES:
            with self.subTest(name=name, start=start):
                self.assertIsNone(refusal(bundle({"valueString": name}, start, end)))
        self.assertRegex(refusal(bundle({"valueString": "PST"}, DOWNLOAD)) or "", "another offset")

    def test_a_record_without_source_document_time_keeps_the_zone(self) -> None:
        # The dates that no Period could state are gone, so the check takes the producer's word for it.
        for metadata in (None, LOS_ANGELES, {"valueString": "Mars/Olympus"}):
            with self.subTest(metadata=metadata):
                self.assertIsNone(refusal(bundle(metadata, None)))


HEALTHKIT = "https://grovealliance.org/fhir/healthkit/StructureDefinition/"


def output(kind: str, metadata: dict[str, Any] | None, start: str, end: str | None = None, zone: str | None = None) -> dict[str, Any]:
    """An Observation at one instant or over a period, or a recording, reduced to its time and its metadata."""
    stated = {"extension": [{"url": "http://hl7.org/fhir/StructureDefinition/timezone", "valueCode": zone}]}
    period = {"start": start, "end": end or start} | ({"_start": stated, "_end": stated} if zone else {})
    extensions = [] if metadata is None else [{"url": CATALOG["metadataExtension"]["url"], "extension": [{
        "url": "entry", "extension": [{"url": "key", "valueString": "HKTimeZone"}, {"url": "value", **metadata}],
    }]}]
    if kind == "recording":
        return {
            "resourceType": "DocumentReference", "meta": {"profile": [HEALTHKIT + "healthkit-recording-document"]},
            "extension": [*extensions, {"url": CATALOG["sourceTypeExtension"]["url"], "valueCode": "HKWorkoutRouteTypeIdentifier"}],
            "context": {"period": period},
        }
    instant = {"effectiveDateTime": start} | ({"_effectiveDateTime": stated} if zone else {})
    return {
        "resourceType": "Observation", "meta": {"profile": [HEALTHKIT + "healthkit-observation"]},
        "extension": extensions, **(instant if kind == "instant" else {"effectivePeriod": period}),
    }


class HealthKitOwnTimeZoneTests(unittest.TestCase):
    def check(self, pattern: str | None, *arguments: Any, **options: Any) -> None:
        for kind in ("instant", "period", "recording"):
            with self.subTest(kind=kind, arguments=arguments):
                resource = output(kind, *arguments, **options)
                if pattern is None:
                    healthkit_metadata.validate_healthkit_own_time_zone(resource, kind)
                else:
                    with self.assertRaisesRegex(ProducerValidationError, pattern):
                        healthkit_metadata.validate_healthkit_own_time_zone(resource, kind)

    def test_a_readable_zone_is_stated_and_not_repeated(self) -> None:
        local = "2026-08-18T09:41:07.000-07:00"
        self.check(None, None, local, zone="America/Los_Angeles")
        self.check(None, None, DOWNLOAD)
        self.check("must not repeat", LOS_ANGELES, local, zone="America/Los_Angeles")
        self.check("can state", LOS_ANGELES, DOWNLOAD)
        for zone in ("Mars/Olympus", "GMT+0100"):
            self.check("known IANA", None, DOWNLOAD, zone=zone)

    def test_an_unreadable_zone_keeps_the_record_in_utc(self) -> None:
        for metadata in ({"valueString": "Mars/Olympus"}, {"valueBoolean": True}):
            self.check(None, metadata, DOWNLOAD)
        self.check(None, LOS_ANGELES, "1874-01-01T00:00:00.000Z")
        self.check("must be in UTC", {"valueString": "Mars/Olympus"}, "2026-08-18T09:41:07.000-07:00")

    def test_a_name_that_gives_an_offset_is_kept_beside_that_offset(self) -> None:
        for name, start, end in LOCAL_TIMES:
            self.check(None, {"valueString": name}, start, end)
        for name, start, end in (
            ("PST", DOWNLOAD, None),
            ("PST", "2026-03-08T02:59:59.9996-07:00", None),
            ("PST", "2026-03-08T01:59:59.9996-08:00", None),
            ("PST", "2026-08-18T08:41:07.000-08:00", None),
            ("PST", "2026-11-01T01:59:59.999-07:00", "2026-11-01T02:00:00.000-07:00"),
            ("CST", "2026-08-19T00:41:07.000+08:00", None),
            ("GMT-0700", DOWNLOAD, None),
            ("GMT-0700", "2026-08-18T23:41:07.000+07:00", None),
        ):
            for kind in ("period", "recording"):
                with self.subTest(kind=kind, name=name, start=start), self.assertRaisesRegex(
                    ProducerValidationError, "another offset"
                ):
                    healthkit_metadata.validate_healthkit_own_time_zone(output(kind, {"valueString": name}, start, end), kind)

    def test_an_offset_that_no_fhir_date_time_writes_is_refused(self) -> None:
        for offset in ("+04:90", "+14:01", "-15:00"):
            self.check("not an exact offset-bearing dateTime", {"valueString": "GMT+0530"}, "2026-08-18T22:11:07.000" + offset)

    def test_an_ecg_waveform_keeps_its_side_of_a_clock_change(self) -> None:
        waveform = output("period", {"valueString": "PST"}, "2026-03-08T01:59:59.9999999999999999999-08:00")
        waveform["meta"]["profile"] = [HEALTHKIT + "healthkit-ecg-observation"]
        healthkit_metadata.validate_healthkit_own_time_zone(waveform, "waveform")

    def test_a_database_without_the_zone_of_an_abbreviation_admits_nothing(self) -> None:
        with mock.patch.object(healthkit_metadata.zoneinfo, "ZoneInfo", side_effect=healthkit_metadata.zoneinfo.ZoneInfoNotFoundError):
            self.check("has no America/Los_Angeles", {"valueString": "PST"}, DOWNLOAD)

    def test_a_link_is_known_on_a_system_that_lacks_it(self) -> None:
        real = healthkit_metadata.zoneinfo.ZoneInfo

        def without_links(name: str) -> Any:
            if name in ("US/Pacific", "GMT+0", "EST"):
                raise healthkit_metadata.zoneinfo.ZoneInfoNotFoundError(name)
            return real(name)

        with (
            mock.patch.object(healthkit_metadata.zoneinfo, "ZoneInfo", side_effect=without_links),
            mock.patch.object(healthkit_metadata.zoneinfo, "available_timezones", return_value={"UTC", "Mars/Olympus"}),
        ):
            self.check(None, {"valueString": "Mars/Olympus"}, DOWNLOAD)
            self.check("known IANA", None, DOWNLOAD, zone="Mars/Olympus")
            for name, local in (("US/Pacific", "2026-08-18T09:41:07.000-07:00"), ("GMT+0", DOWNLOAD), ("EST", "2026-08-18T11:41:07.000-05:00")):
                self.check(None, None, local, zone=name)
                self.check("can state", {"valueString": name}, local)

    def test_other_names_give_no_offset(self) -> None:
        # Foundation reads BST as Bangladesh and AST as Alaska, and knows no identifier EDT.
        names = (
            "BST", "AST", "IST", "SST", "EDT", "PDT", "pst", "gmt-7", "GMT+530", "GMT+5:3", "GMT+0560", "GMT-07:00:00",
            "GMT+14:01", "GMT+1401", "GMT+15", "UT-7", "-0700", "GMT\N{MINUS SIGN}7", "GMT-7\n", "GMT-\N{ARABIC-INDIC DIGIT SEVEN}",
        )
        for name in names:
            self.check(None, {"valueString": name}, DOWNLOAD)
            self.check("must be in UTC", {"valueString": name}, "2026-08-18T17:41:07.000+01:00")
        # Pacific time had an offset with seconds, and the local time would fall in the year 10000.
        self.check(None, {"valueString": "PST"}, "1874-01-01T00:00:00.000Z")
        self.check(None, {"valueString": "GMT+1"}, "9999-12-31T23:30:00.000Z")

    def test_an_iana_name_decides_before_the_offset_names(self) -> None:
        for name, local in (("EST", "2026-08-18T11:41:07.000-05:00"), ("GMT+0", DOWNLOAD), ("Etc/GMT+7", "2026-08-18T09:41:07.000-07:00")):
            self.check(None, None, local, zone=name)
            self.check("can state", {"valueString": name}, local)

    def test_every_output_is_judged_at_its_own_time(self) -> None:
        # Los Angeles leaves its offset with seconds at 20:00:00Z, so a session can lack a zone its later segment states.
        before, after = "1883-11-18T19:00:00.000Z", "1883-11-18T20:00:00.000Z"
        for kind in ("period", "recording"):
            with self.subTest(kind):
                healthkit_metadata.validate_healthkit_own_time_zone(output(kind, LOS_ANGELES, before, after), kind)
                with self.assertRaisesRegex(ProducerValidationError, "can state"):
                    healthkit_metadata.validate_healthkit_own_time_zone(output(kind, LOS_ANGELES, after, after), kind)

    def test_only_an_ecg_is_judged_below_a_millisecond(self) -> None:
        start, end = "1883-11-18T19:59:59.9996Z", "1883-11-18T20:00:00.0056Z"
        for profile in ("healthkit-ecg-observation", "healthkit-ecg-average-heart-rate-observation"):
            resource = output("period", LOS_ANGELES, start, end)
            resource["meta"]["profile"] = [HEALTHKIT + profile]
            with self.subTest(profile):
                healthkit_metadata.validate_healthkit_own_time_zone(resource, profile)
        for kind in ("period", "recording"):
            with self.subTest(kind), self.assertRaisesRegex(ProducerValidationError, "can state"):
                healthkit_metadata.validate_healthkit_own_time_zone(output(kind, LOS_ANGELES, start, end), kind)

    def test_heartbeat_series_and_routes_follow_the_same_rule(self) -> None:
        for source_type in CATALOG["recordingPeriod"]["sourceTypes"]:
            for metadata, refused in (({"valueString": "Mars/Olympus"}, False), (LOS_ANGELES, True)):
                resource = output("recording", metadata, DOWNLOAD)
                resource["extension"][-1]["valueCode"] = source_type
                with self.subTest(source_type=source_type, metadata=metadata):
                    if refused:
                        with self.assertRaisesRegex(ProducerValidationError, "can state"):
                            healthkit_metadata.validate_healthkit_own_time_zone(resource, source_type)
                    else:
                        healthkit_metadata.validate_healthkit_own_time_zone(resource, source_type)

    def test_a_period_names_one_zone_on_both_endpoints(self) -> None:
        for kind in ("period", "recording"):
            for change in ("absent", "different", "repeated"):
                resource = output(kind, None, DOWNLOAD, zone="America/Los_Angeles")
                period = resource["effectivePeriod"] if kind == "period" else resource["context"]["period"]
                period["_end"] = copy.deepcopy(period["_end"])
                if change != "different":
                    del period["_end"]
                    if change == "repeated":
                        period["_start"] = {"extension": period["_start"]["extension"] * 2}
                else:
                    period["_end"]["extension"][0]["valueCode"] = "America/Vancouver"
                with self.subTest(kind=kind, change=change), self.assertRaisesRegex(ProducerValidationError, "every endpoint"):
                    healthkit_metadata.validate_healthkit_own_time_zone(resource, kind)

    def test_a_malformed_time_is_a_validation_error(self) -> None:
        for value in (147, False, None, "2026-08-18", "0000-01-01T00:00:00Z"):
            for kind in ("instant", "period", "recording"):
                resource = output(kind, {"valueString": "Mars/Olympus"}, DOWNLOAD)
                if kind == "instant":
                    resource["effectiveDateTime"] = value
                else:
                    (resource["effectivePeriod"] if kind == "period" else resource["context"]["period"])["end"] = value
                with self.subTest(kind=kind, value=value), self.assertRaises(ProducerValidationError):
                    healthkit_metadata.validate_healthkit_own_time_zone(resource, kind)

    def test_the_exchange_check_applies_the_rule_to_an_observation(self) -> None:
        candidate = load("mobile-exchange-graph/healthkit-record")
        observation = next(entry["resource"] for entry in candidate["entry"] if entry["resource"]["resourceType"] == "Observation")
        observation["effectiveDateTime"] = DOWNLOAD
        observation["extension"].append(output("instant", {"valueString": "Mars/Olympus"}, DOWNLOAD)["extension"][0])
        self.assertIsNone(refusal(rekey_records(candidate, subject=SUBJECT)))
        observation["extension"][-1] = output("instant", LOS_ANGELES, DOWNLOAD)["extension"][0]
        self.assertRegex(refusal(rekey_records(candidate, subject=SUBJECT)) or "", "can state")


if __name__ == "__main__":
    unittest.main()
