<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

Occurrences are calculated, never stored.
All readers get the same occurrences from the same resources, whatever their language, region or time zone is.
The calculation works on dates of the Gregorian calendar and on local times.
Wherever this guide compares points in time, it compares whole milliseconds. Further digits are cut off, not rounded.

`scheduler/fixtures/occurrences/cases.json` in the source repository contains the shared test cases, and `Scripts/calculate-occurrences.py` is a reference implementation that passes all of them.

### One version

Let `S` be the start date, or the start of the active period if there is none, and `N` the period.
`day(x)` counts the days from any fixed date, `month(x)` is year × 12 + month, and `monday(x)` is the Monday on or before `x`.

A version is due on date `D` if `D` is in its active period, `D` isn't before `S`, and this is true:

| Schedule | Condition |
|---|---|
| Once | `D = S`. A version with triggers is only due as described in [Tasks that follow others](#tasks-that-follow-others) |
| Days | `day(D) − day(S)` is divisible by `N` |
| Weeks | `(day(D) − day(monday(S))) div 7` is divisible by `N`, and the weekday of `D` is in `dayOfWeek`. Without `dayOfWeek`, it is the weekday of `S` |
| Months | `month(D) − month(S)` is divisible by `N`, and `D` is on the day of the month, or else on the day of `S`. In a shorter month, it is the last day of that month |
| Years | The same as months with `12 × N`, always with the day of `S` |

Weeks start on Monday, in every region.

A due date has one occurrence for each `timeOfDay`, or one that takes the whole day.

### All versions of a task

The active periods of the versions of a task normally don't overlap.
They can for a while, for example when a new version has arrived on a device but the end of the old one hasn't.

1. Take all versions with the same task identifier, except those with the status `entered-in-error`.
2. For each date, find the versions whose active period contains it. If there are several, use the one whose active period starts last. If these are equal, use the later `authoredOn`, compared as points in time. If these are equal too, use the `id` that comes last when compared character by character. A version whose `authoredOn` is missing or can't be read counts as later than all others.
3. Only this version creates occurrences on that date. If it is [unsupported](conformance.html#unsupported-resources), there are none on that date.

An unsupported version takes part in step 2 on purpose.
Something newer applies on these dates, and showing the older schedule instead would be wrong.
It is only left out if nobody can tell which task it belongs to or when it applies: if it doesn't have exactly one identifier with a system and a value, or if its active period can't be read.
An active period can be read if its `start` is a complete date without a time, and its `end` is missing or is one too, and not before the start.

Apart from `entered-in-error`, the status doesn't matter, because the active period already says when a version applies.

### Records

An occurrence is identified by the task identifier, the date, and the time if it has one.
All records with the same three belong to it, no matter which version they point to.
[The status of an occurrence](records.html#status-of-an-occurrence) follows from them.

- **A record without an occurrence.** A completed or skipped record can name a date and time for which no version creates an occurrence, for example because the task has moved since. It is then an occurrence of its own, which lasts until the end of its date. A `failed` record isn't shown in this case.
- **The title.** A completed occurrence is shown with the title and the instructions of the version that its completion points to, because this is what the user saw. This also applies if that version is unsupported, or has the status `entered-in-error`. If it is missing, if it [can't be assigned](#all-versions-of-a-task) to this task, or if it has no readable title, it is the version that creates the occurrence, then the one that applies on that date, and then, of all versions with a title, the one that applies on the latest date. If there is none, it is the value of the task identifier. A skipped occurrence that no version creates is shown in the same way, with the version that the record points to which [decides about it](records.html#status-of-an-occurrence).
- **Everything else,** such as the category, comes from the same version as the title. If that one is unsupported, it comes from the version that creates the occurrence.

An occurrence is *missed* if it is over and still open.
This is never stored.

### Points in time

A device needs a point in time to remind the user and to check the completion policy.
It calculates that with its current time zone and never stores it.

- A local time that doesn't exist because the clocks go forward moves forward by the length of the gap. In Berlin, 2:30 on 28 March 2027 becomes 3:30.
- A local time that exists twice because the clocks go back is the first of the two.
- An occurrence that takes the whole day, or lasts until the end of its date, ends where the next local date begins.
- An occurrence with a duration ends that much later in elapsed time.
- An occurrence never ends before it starts.

### Tasks that follow others

A task that has [triggers](schedules.html#triggers) is due after what the user has done.
Nothing is created when that happens.
Every reader calculates it from the records.

An occurrence of the other task is a trigger if at least one of its records is `completed` or `cancelled`.
Every occurrence counts once, however many records it has, and also if the other task doesn't have it in its schedule any more.
An open or `failed` occurrence is no trigger.

If an occurrence has several such records, only the earliest counts, also if the user first skipped the occurrence and completed it later.
Earliest compares `executionPeriod.end` as points in time, and then the `id`.
A record without `executionPeriod.end` uses `authoredOn`.

The record gives two dates:

- **`T`, the day on which it happened:** the local date in that field as it was written, with the offset of the user's device at that moment.
- **`C`, the day from which the follow-up counts:** the same as `T`, with two exceptions. `D` is the date of the occurrence:
  - If it was skipped before its day, `C = D`.
  - If it is an occurrence of the follow-up itself, and `T + days` isn't after `D`, `C = D`.

For example, a task that follows itself after 5 days is due on 10 January, and the user already does it on 4 January.
4 January + 5 days isn't after 10 January, so the next one is due on 15 January.
Without this exception, it would be due on 9 January, before the one that the user has just done.

A trigger leads to at most one occurrence of a task.
In the rules below, the versions of a task include those with the status `entered-in-error`, although they never apply.
An unsupported version names no trigger, also if it has the status `entered-in-error`.

Each version that names the trigger would put it on a day `P`.
This is `C + days`, or the first day of the version's active period if that is later.
The first day is only used if the task has a version that names the trigger and whose active period starts on `T` or before.
Otherwise, this version doesn't count for this trigger.

Go through these versions in the order of their priority, the lowest first.
Priority is the order of step 2 in [All versions of a task](#all-versions-of-a-task).
The first version for which one of these is true decides:

1. It is the version that applies on `P`. The occurrence is on `P`.
2. An occurrence on `P` was completed or skipped by a record that points to this version. That is the occurrence for this trigger, and there is no other one.

An example with 5 days between the two.
A new version changes that to 7 days on 10 February, and no version applies from 1 March to 31 March:

| The other task was completed on | The follow-up is on | Because |
|---|---|---|
| 20 January | 25 January | It comes from the first version |
| 4 February | 9 February | It comes from the first version. The second one would say 11 February, but there is only one |
| 8 February | 15 February | The first version doesn't apply on 13 February any more, so the second one decides |
| 26 February | 1 April | No version applies on 5 March. The next one applies from 1 April |

Two triggers that lead to the same date lead to one occurrence, because it has the same identity.
If a trigger is taken back, an open occurrence that it led to disappears, unless another trigger leads to it too.
One that was already completed or skipped stays.
