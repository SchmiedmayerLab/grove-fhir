#!/usr/bin/env python3
"""Calculate the occurrences of a user's tasks as the Grove Scheduler guide defines it.

This is the reference implementation of the guide. It takes the stored ServiceRequest and Task resources, and returns
every occurrence in a range of dates together with the resources that a reader has to report as unsupported. The
comments name the page of the guide that a rule is from. It was written from the guide alone.

It works with JSON and doesn't check whether a resource is valid FHIR R4 in the fields that the guide doesn't use.
Of a statusReason, it only returns the text, as "reason".

Usage: calculate-occurrences.py <file with a JSON list of resources> <first date> <last date>
"""

# This source file is part of the Grove FHIR open-source project
#
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
#
# SPDX-License-Identifier: MIT

import json
import re
import sys
from calendar import monthrange
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from math import floor, inf
from pathlib import Path
from typing import Any

GUIDE = "https://grovealliance.org/fhir/scheduler/StructureDefinition/grove-scheduler-"
DAY_OF_MONTH = "http://hl7.org/fhir/StructureDefinition/timing-dayOfMonth"
TRANSLATION = "http://hl7.org/fhir/StructureDefinition/translation"

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
POLICIES = ["anytime", "same-day", "after-start", "same-day-after-start", "during"]
SECONDS = {"s": 1, "min": 60, "h": 3600}
STATES = {"completed": "done", "cancelled": "skipped", "failed": "failed"}  # In the order in which they count.
WITHDRAWN = "entered-in-error"
LARGEST = 2_147_483_647

# The patterns are the ones of the invariants in the profiles, and of the data types in FHIR R4.
DATE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
TIME = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]"
OFFSET = r"([+-])(0[0-9]|1[0-3]|14(?=:00)):([0-5][0-9])"  # FHIR allows up to 14:00.
INSTANT = rf"({DATE})T([01][0-9]|2[0-3]):([0-5][0-9]):([0-5][0-9])(\.[0-9]+)?(?:Z|{OFFSET})"
URI = r"[!#-;=?-Z_a-z~]+"
KEY = r"[!-~]+"
ID = r"[A-Za-z0-9.-]{1,64}"
VERSION_REFERENCE = rf"(?:https?://[!-~]+/)?ServiceRequest/({ID})(?:/_history/{ID})?"
ANY_TEXT = r"(?s:.+)"

type Json = dict[str, Any]
type TaskIdentifier = tuple[str, str]
type Slot = tuple[date, str]  # The date and the time of an occurrence. The time is empty if it takes the whole day.


class Unsupported(Exception):
    """A resource, or the part of it that is being read, isn't as the guide defines it."""


@dataclass(frozen=True)
class Instant:
    milliseconds: int  # Since a fixed point in time. Further digits are cut off, see occurrences.md.
    local_date: date  # The date as it was written, with the offset of the device.


@dataclass(frozen=True)
class Schedule:
    first_day: date  # Of the active period.
    start: date
    unit: str  # once, d, wk or mo. A year is written as 12 months.
    period: int
    weekdays: list[int]
    day_of_month: int
    times: list[str]
    triggers: dict[TaskIdentifier, int]


@dataclass(frozen=True)
class Version:
    """What can be read of a version. An unsupported one has no schedule, and possibly no other field either."""

    id: str
    task: TaskIdentifier | None
    is_withdrawn: bool
    active_period: range  # The ordinals of the days. It is empty if the period can't be read.
    authored: Instant | None
    title: str | None
    schedule: Schedule | None


@dataclass(frozen=True)
class Record:
    id: str
    task: TaskIdentifier
    version: str
    slot: Slot
    status: str
    reason: str | None
    happened: Instant
    authored: Instant


def need(condition: bool) -> None:
    if not condition:
        raise Unsupported


def readable[T](read: Callable[[Json], T], resource: Json) -> T | None:
    try:
        return read(resource)
    except Unsupported:
        return None


def fields(value: Any) -> Json:
    if not isinstance(value, dict):
        raise Unsupported
    return value


def entries(parent: Json, name: str) -> list[Any]:
    """The entries of a repeating field. FHIR doesn't allow an empty list."""
    values = parent.get(name, [])
    if not isinstance(values, list) or (name in parent and not values):
        raise Unsupported
    return values


def groups(value: Any, pattern: str) -> tuple[Any, ...]:
    found = re.fullmatch(pattern, value) if isinstance(value, str) else None
    if not found:
        raise Unsupported
    return found.groups()


def matching(value: Any, pattern: str = ANY_TEXT) -> str:
    return str(groups(value, f"({pattern})")[0])


def whole_number(value: Any, smallest: int, largest: int = LARGEST) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not smallest <= value <= largest:
        raise Unsupported
    return value


def number(value: Any) -> Fraction:
    """The exact value of a number that parse_json() has read."""
    need(isinstance(value, int | Decimal) and not isinstance(value, bool))
    return Fraction(value)


def exact_number(text: str) -> int | Decimal | None:
    """A number with all of its digits, or None if it is too large or too small for any field.

    No field allows None, so only the resource that contains it is unsupported.
    """
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError):  # Some builds of Python only convert up to 4300 digits.
        return None
    if not value.is_finite() or abs(value.adjusted()) > 100:
        return None
    return int(value) if text.removeprefix("-").isdigit() else value


def parse_json(text: str) -> Any:
    """Parses JSON without rounding its numbers, as conformance.md requires."""
    return json.loads(text, parse_float=exact_number, parse_int=exact_number, parse_constant=exact_number)


def read_date(value: Any) -> date:
    try:
        return date.fromisoformat(matching(value, DATE))
    except ValueError as error:
        raise Unsupported from error


def read_instant(value: Any) -> Instant:
    day, hours, minutes, seconds, fraction, sign, offset_hours, offset_minutes = groups(value, INSTANT)
    local_date = read_date(day)
    offset = (int(offset_hours or 0) * 60 + int(offset_minutes or 0)) * (-1 if sign == "-" else 1)
    minute = (local_date.toordinal() * 24 + int(hours)) * 60 + int(minutes) - offset
    return Instant(floor((minute * 60 + int(seconds) + Fraction("0" + (fraction or ""))) * 1000), local_date)


def read_identifier(value: Any) -> TaskIdentifier:
    """tasks.md, "Texts that are compared"."""
    identifier = fields(value)
    return matching(identifier.get("system"), URI), matching(identifier.get("value"), KEY)


def extensions(parent: Json, url: str) -> list[Json]:
    return [extension for extension in map(fields, entries(parent, "extension")) if extension.get("url") == url]


def one_extension(parent: Json, url: str) -> Json | None:
    found = extensions(parent, url)
    need(len(found) <= 1)
    return found[0] if found else None


def part(extension: Json, name: str, value: str, default: Any = None) -> Any:
    """The value of one part of an extension, or the default without this part."""
    found = one_extension(extension, name)
    need(found is None or found.get(value) is not None)
    return found[value] if found else default


def read_repeat(version: Json) -> Json:
    return fields(fields(version.get("occurrenceTiming")).get("repeat"))


def read_active_period(version: Json) -> range:
    period = fields(read_repeat(version).get("boundsPeriod"))
    last = read_date(period["end"]) if "end" in period else date.max
    return range(read_date(period.get("start")).toordinal(), last.toordinal() + 1)


def read_task(version: Json) -> TaskIdentifier:
    identifiers = entries(version, "identifier")
    need(len(identifiers) == 1)
    return read_identifier(identifiers[0])


def read_title(version: Json) -> str:
    return matching(fields(version.get("code")).get("text"))


def read_triggers(repeat: Json, task: TaskIdentifier) -> dict[TaskIdentifier, int]:
    """schedules.md, "Triggers"."""
    triggers: dict[TaskIdentifier, int] = {}
    for trigger in extensions(repeat, GUIDE + "trigger"):
        parts = entries(trigger, "extension")
        need(set(trigger) == {"url", "extension"} and len(parts) == 2)
        need(all(len(fields(entry)) == 2 for entry in parts))
        identifier = fields(part(trigger, "task", "valueIdentifier"))
        other = read_identifier(identifier)
        need(len(identifier) == 2 and other not in triggers)
        triggers[other] = whole_number(part(trigger, "days", "valueUnsignedInt"), 1 if other == task else 0)
    return triggers


def read_distinct(repeat: Json, name: str, pattern: str) -> list[str]:
    values = [matching(value, pattern) for value in entries(repeat, name)]
    need(len(set(values)) == len(values))
    return sorted(values)


def check_duration(repeat: Json) -> None:
    need(("duration" in repeat) == ("durationUnit" in repeat))
    if "duration" in repeat:
        need("timeOfDay" in repeat and matching(repeat["durationUnit"]) in SECONDS)
        need(Fraction(1, 1000) <= number(repeat["duration"]) * SECONDS[repeat["durationUnit"]] < LARGEST)


def read_schedule(version: Json, task: TaskIdentifier) -> Schedule:
    """schedules.md, "Supported schedules": anything that the page doesn't list makes the version unsupported."""
    repeat = read_repeat(version)
    active_period = read_active_period(version)
    need(set(version["occurrenceTiming"]) == {"repeat"} and set(repeat["boundsPeriod"]) <= {"start", "end"})
    need(len(active_period) > 0)
    need("end" in repeat["boundsPeriod"] or version.get("status") not in ["revoked", "completed"])
    check_duration(repeat)

    start = one_extension(repeat, GUIDE + "start")
    day_of_month = one_extension(repeat, DAY_OF_MONTH)
    triggers = read_triggers(repeat, task)
    need(start is None or set(start) == {"url", "valueDate"})
    need(day_of_month is None or set(day_of_month) == {"url", "valuePositiveInt"})
    need(len(entries(repeat, "extension")) == len(triggers) + (start is not None) + (day_of_month is not None))

    first = date.fromordinal(active_period.start)
    start_date = read_date(start["valueDate"]) if start else first
    weekdays = [WEEKDAYS.index(name) for name in read_distinct(repeat, "dayOfWeek", "|".join(WEEKDAYS))]
    times = read_distinct(repeat, "timeOfDay", TIME)
    names = set(repeat) - {"boundsPeriod", "timeOfDay", "duration", "durationUnit", "extension"}
    if names == {"count"}:
        whole_number(repeat["count"], 1, 1)
        need(len(times) <= 1 and day_of_month is None and not (triggers and start))
        return Schedule(first, start_date, "once", 1, [], 1, times or [""], triggers)

    need(names - {"dayOfWeek"} == {"frequency", "period", "periodUnit"} and not triggers)
    unit = matching(repeat["periodUnit"])
    need(unit in ["d", "wk", "mo", "a"] and (not weekdays or unit == "wk") and (day_of_month is None or unit == "mo"))
    period = number(repeat["period"])
    need(period.denominator == 1 and 1 <= period <= LARGEST)
    frequency = max(len(weekdays), 1) * max(len(times), 1)
    whole_number(repeat["frequency"], frequency, frequency)
    return Schedule(
        first_day=first,
        start=start_date,
        unit="mo" if unit == "a" else unit,
        period=int(period) * (12 if unit == "a" else 1),
        weekdays=weekdays or [start_date.weekday()],
        day_of_month=whole_number(day_of_month["valuePositiveInt"], 1, 31) if day_of_month else start_date.day,
        times=times or [""],
        triggers={},
    )


def check_translations(parent: Json, name: str) -> None:
    """tasks.md, "Title and instructions"."""
    for translation in extensions(fields(parent.get("_" + name, {})), TRANSLATION):
        matching(part(translation, "lang", "valueCode"))
        matching(part(translation, "content", "valueString"))


def check_task_set(extension: Json) -> None:
    matching(part(extension, "set", "valueUri"), URI)
    whole_number(part(extension, "run", "valuePositiveInt"), 1)


def check_version_extensions(version: Json) -> None:
    """tasks.md, "Fields". Attached values are left out, because a reader ignores one that it doesn't understand."""
    if policy := one_extension(version, GUIDE + "completion-policy"):
        need(policy.get("valueCode") in POLICIES)
    if reminder := one_extension(version, GUIDE + "reminder"):
        need(reminder.get("valueBoolean") is True or matching(reminder.get("valueTime"), TIME) != "")
    if registration := one_extension(version, GUIDE + "registration"):
        check_task_set(registration)
        whole_number(part(registration, "revision", "valueUnsignedInt"), 0)
        matching(part(registration, "version", "valueId"), ID)
    for ended_by in extensions(version, GUIDE + "ended-by"):
        check_task_set(ended_by)
        whole_number(part(ended_by, "revision", "valueUnsignedInt", 0), 0)
        matching(part(ended_by, "change", "valueId", "none"), ID)  # conformance.md accepts one without a change.


def check_resource(resource: Json) -> None:
    """What the guide requires of versions and records alike."""
    need(not {"modifierExtension", "implicitRules", "_implicitRules"} & set(resource))
    matching(resource.get("id"), ID)
    need(resource.get("intent") == "order")


def read_supported_schedule(version: Json) -> Schedule:
    """conformance.md, "Unsupported resources", with the fields of tasks.md and of the profile."""
    check_resource(version)
    need(version.get("status") in ["active", "revoked", "completed", WITHDRAWN])
    need(version.get("doNotPerform", False) is False)
    need(not any(name.lstrip("_").startswith("asNeeded") for name in version))
    read_title(version)
    read_instant(version.get("authoredOn"))
    matching(fields(version.get("subject")).get("reference"))
    check_translations(fields(version["code"]), "text")
    matching(version.get("patientInstruction", "none"))
    check_translations(version, "patientInstruction")
    matching(version.get("language", "none"))
    for category in entries(version, "category"):
        for coding in entries(fields(category), "coding"):
            matching(fields(coding).get("system", "none"), URI)
    check_version_extensions(version)
    return read_schedule(version, read_task(version))


def read_version(resource: Json) -> Version:
    return Version(
        id=readable(lambda version: matching(version.get("id"), ID), resource) or "",
        task=readable(read_task, resource),
        is_withdrawn=resource.get("status") == WITHDRAWN,
        active_period=readable(read_active_period, resource) or range(0),
        authored=readable(lambda version: read_instant(version.get("authoredOn")), resource),
        title=readable(read_title, resource),
        schedule=readable(read_supported_schedule, resource),
    )


def is_record(resource: Json) -> bool:
    """conformance.md, "Unsupported resources": every other Task is ignored."""
    found = resource.get("extension")
    if resource.get("resourceType") != "Task" or not isinstance(found, list):
        return False
    return any(isinstance(extension, dict) and extension.get("url") == GUIDE + "occurrence" for extension in found)


def read_record(resource: Json) -> Record:
    """records.md, "Fields"."""
    check_resource(resource)
    occurrence = fields(one_extension(resource, GUIDE + "occurrence"))
    time = part(occurrence, "time", "valueTime")
    focus, period = fields(resource.get("focus")), fields(resource.get("executionPeriod", {}))
    reason = fields(resource.get("statusReason", {}))
    end = read_instant(period["end"]) if "end" in period else None
    authored = read_instant(resource.get("authoredOn"))
    record = Record(
        id=resource["id"],
        task=read_identifier(focus.get("identifier")),
        version=groups(focus.get("reference"), VERSION_REFERENCE)[0],
        slot=(read_date(part(occurrence, "date", "valueDate")), "" if time is None else matching(time, TIME)),
        status=matching(resource.get("status")),
        reason=matching(reason["text"]) if "text" in reason else None,
        happened=end or authored,  # occurrences.md, "Tasks that follow others"
        authored=authored,
    )
    need(record.status in STATES and (record.status != "completed" or end is not None))
    need(read_instant(resource.get("lastModified")).milliseconds >= authored.milliseconds)
    matching(fields(resource.get("for")).get("reference"))
    need(all("modifierExtension" not in fields(output) for output in entries(resource, "output")))
    return record


def is_due(schedule: Schedule, day: date) -> bool:
    """occurrences.md, "One version"."""
    start = schedule.start
    if day < start:
        return False
    match schedule.unit:
        case "once":
            return day == start and not schedule.triggers
        case "d":
            return (day - start).days % schedule.period == 0
        case "wk":
            monday = start.toordinal() - start.weekday()
            return (day.toordinal() - monday) // 7 % schedule.period == 0 and day.weekday() in schedule.weekdays
        case _:
            months = (day.year - start.year) * 12 + day.month - start.month
            last_day = monthrange(day.year, day.month)[1]
            return months % schedule.period == 0 and day.day == min(schedule.day_of_month, last_day)


def priority(version: Version) -> tuple[int, float, str]:
    """occurrences.md, "All versions of a task", step 2."""
    return version.active_period.start, version.authored.milliseconds if version.authored else inf, version.id


def applying_version(versions: list[Version], day: date) -> Version | None:
    applying = [
        version for version in versions if day.toordinal() in version.active_period and not version.is_withdrawn
    ]
    return max(applying, key=priority, default=None)


def latest_version(versions: list[Version]) -> Version | None:
    """The version that applies on the latest date."""
    applying = [version for version in versions if version.active_period and not version.is_withdrawn]
    last_day = max((version.active_period[-1] for version in applying), default=None)
    return applying_version(applying, date.fromordinal(last_day)) if last_day else None


def add_days(day: date, days: int) -> date:
    """Python has no dates after the year 9999, and neither has FHIR."""
    return date.fromordinal(min(day.toordinal() + days, date.max.toordinal()))


def follow_up_day(versions: list[Version], own_records: list[Record], trigger: Record) -> date | None:
    """occurrences.md, "Tasks that follow others": the day on which one trigger makes the task due."""
    naming = [
        (version, version.schedule)
        for version in sorted(versions, key=priority)
        if version.schedule and trigger.task in version.schedule.triggers
    ]
    happened, occurrence_day = trigger.happened.local_date, trigger.slot[0]
    was_skipped_early = trigger.status == "cancelled" and happened < occurrence_day
    has_past = any(schedule.first_day <= happened for _, schedule in naming)
    for version, schedule in naming:
        days = schedule.triggers[trigger.task]
        follows_itself_early = trigger.task == version.task and add_days(happened, days) <= occurrence_day
        day = add_days(occurrence_day if was_skipped_early or follows_itself_early else happened, days)
        if day < schedule.first_day and not has_past:
            continue
        day = max(day, schedule.first_day)
        if applying_version(versions, day) is version:
            return day
        if any(record.slot[0] == day and record.version == version.id for record in own_records):
            return None
    return None


def follow_up_days(task: TaskIdentifier, versions: list[Version], records: list[Record]) -> set[date]:
    """The days on which a task is due because of what the user has done."""
    finished = [record for record in records if record.status in ("completed", "cancelled")]
    triggers: dict[tuple[TaskIdentifier, Slot], Record] = {}
    for record in sorted(finished, key=lambda record: (record.happened.milliseconds, record.id)):
        triggers.setdefault((record.task, record.slot), record)
    own_records = [record for record in finished if record.task == task]
    days = [follow_up_day(versions, own_records, trigger) for trigger in triggers.values()]
    return {day for day in days if day is not None}


def deciding_record(records: list[Record]) -> Record | None:
    """records.md, "Status of an occurrence"."""

    def order(record: Record) -> tuple[int, int, str]:
        counts = record.happened if record.status == "completed" else record.authored
        return list(STATES).index(record.status), counts.milliseconds, record.id

    return min(records, key=order, default=None)


def occurrences_of_task(
    task: TaskIdentifier, all_versions: list[Version], all_records: list[Record], first: date, last: date
) -> list[Json]:
    versions = [version for version in all_versions if version.task == task]
    latest_with_title = latest_version([version for version in versions if version.title])
    created: dict[Slot, Version] = {}
    follow_ups = follow_up_days(task, versions, all_records)
    for day in (first + timedelta(days=offset) for offset in range((last - first).days + 1)):
        version = applying_version(versions, day)
        if version and version.schedule and (is_due(version.schedule, day) or day in follow_ups):
            created |= {(day, time): version for time in version.schedule.times}

    records: dict[Slot, list[Record]] = defaultdict(list)
    for stored in all_records:
        if stored.task == task and first <= stored.slot[0] <= last:
            records[stored.slot].append(stored)

    occurrences = []
    for slot in created.keys() | records.keys():
        creating, record = created.get(slot), deciding_record(records.get(slot, []))
        state = STATES[record.status] if record else "open"
        if creating is None and state not in ("done", "skipped"):
            continue
        shown = creating
        if record and (state == "done" or creating is None):
            # occurrences.md, "Records": the order in which the versions are considered for the title.
            seen = next((version for version in versions if version.id == record.version), None)
            candidates = [seen, creating, applying_version(versions, slot[0]), latest_with_title]
            shown = next((version for version in candidates if version and version.title), creating)
        supported = shown if shown and shown.schedule else creating
        occurrence = {
            "date": slot[0].isoformat(),
            "time": slot[1],
            "state": state,
            "version": supported.id if supported else "",
            "title": (shown.title if shown else None) or task[1],
            "reason": record.reason if record and state != "done" else None,
        }
        occurrences.append({name: value for name, value in occurrence.items() if value})
    return occurrences


def calculate(resources: list[Any], first: str, last: str) -> Json:
    """Calculates the occurrences from the first to the last date, both included, and the unsupported resources."""
    versions: list[Version] = []
    records: list[Record] = []
    reported: list[str] = []
    for resource in resources:
        if not isinstance(resource, dict):
            continue
        if resource.get("resourceType") == "ServiceRequest":
            versions.append(read_version(resource))
            is_supported = versions[-1].schedule is not None
        elif is_record(resource):
            record = readable(read_record, resource)
            records += [record] if record else []
            is_supported = record is not None
        else:
            continue
        if not is_supported and resource.get("status") != WITHDRAWN:
            reported.append(f"{resource['resourceType']}/{resource.get('id', '')}")

    occurrences: list[Json] = []
    for task in sorted({version.task for version in versions if version.task} | {record.task for record in records}):
        occurrences += occurrences_of_task(task, versions, records, date.fromisoformat(first), date.fromisoformat(last))
    occurrences.sort(key=lambda occurrence: (occurrence["date"], occurrence.get("time", "")))
    return {"occurrences": occurrences, "reported": reported}


def main() -> None:
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    resources = parse_json(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(calculate(resources, sys.argv[2], sys.argv[3]), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
