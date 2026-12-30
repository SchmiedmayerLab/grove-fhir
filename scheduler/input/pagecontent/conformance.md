<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

This guide names two actors:

| Actor | Responsibility |
|---|---|
| **Writer** | Writes versions and records, ends versions, and takes records back. |
| **Reader** | Calculates the occurrences and their status, and shows, counts or exchanges them. |

An application is usually both.
So is a server that adapts tasks for a user.

### Must Support obligations

A writer populates a Must Support element when it applies and the information is known; it does not invent data to satisfy the flag.
A reader processes Must Support elements according to this guide and preserves them when it stores or forwards the resource.
Must Support does not change cardinality.

### Two validation stages

#### Structural validation

Run the official FHIR Validator against each resource with this package.
It checks each version and each record on its own, including:

- that the schedule is one of the [supported ones](schedules.html#supported-schedules) (`grove-scheduler-schedule-1` to `grove-scheduler-schedule-7`);
- that dates are complete, local times have no fractions, and points in time have an offset and no leap second (`grove-scheduler-date-1`, `grove-scheduler-time-1`, `grove-scheduler-instant-1`);
- that identifiers only contain characters that all platforms compare in the same way (`grove-scheduler-uri-1`, `grove-scheduler-key-1`);
- that an ended version has a last day (`grove-scheduler-version-end-1`), and that a task follows itself after at least one day (`grove-scheduler-version-trigger-1`);
- that a completed record says when (`grove-scheduler-record-completion-1`) and names a version (`grove-scheduler-record-focus-1`).

It reports a warning, not an error, if a registration names another resource (`grove-scheduler-version-registration-1`), because a server may copy it.

FHIR libraries often drop fields that FHIR doesn't define.
In a schedule, this could go unnoticed and show a task on wrong days, for example if a server writes `daysOfWeek` instead of `dayOfWeek`.
A reader compares the schedule that its library has read with the stored one, and parses decimals without rounding them.

The Validator accepts an `id` or an extension on a single field of a schedule, such as `_timeOfDay`, also inside the start and the triggers.
A writer never writes one, and for a reader, the version is [unsupported](#unsupported-resources).

#### Validation of a user's resources

Structural validation sees one resource at a time.
These rules need all resources of a user:

- A status changes at most once, and nothing else changes after writing, as [What may change after writing](changes.html#what-may-change-after-writing) lists.
- All resources of a user name them with the same text.
- A version that an application has registered has the [calculated id](changes.html#ids).
- The occurrences and their status are those that [Calculate occurrences](occurrences.html) defines. The shared test cases check this.

### Unsupported resources

A reader meets resources that don't conform, for example because a newer application or a server wrote them.
It reports them and leaves them as they are.
It never guesses, rewrites or deletes them.

- **A version** belongs to the scheduler if the backend delivers it. A backend that also stores other ServiceRequests, such as lab orders, leaves them out.
- **A Task** belongs to the scheduler if it has the occurrence extension. All others are ignored.
- **A resource is unsupported** if
  - it isn't valid FHIR R4,
  - a required field is missing, or a field or one of this guide's extensions has a value that the guide doesn't allow,
  - the schedule contains anything that the guide doesn't list, or
  - it has `implicitRules`, or a `modifierExtension` on itself or on an `output`. One on an element that this guide doesn't use, such as an `input`, doesn't matter.
- **An unsupported version** creates no occurrences. It still [replaces older versions](occurrences.html#all-versions-of-a-task) on the dates in its active period.
- **An unsupported record** doesn't change its occurrence.
- **A resource with the status `entered-in-error`** is never reported, so that a mistake can be taken back.

Unknown fields and extensions elsewhere are ignored when reading and kept when writing.
A reader is more tolerant than the profiles in a few places. It ignores an attached value that it doesn't understand or whose key appears twice, more than one entry in `replaces` or `instantiatesCanonical`, and the content of `migrated-from`. It accepts an `ended-by` without `change`, and any reference to the user, also one to something other than a Patient.

### What other FHIR software sees

The resources are standard FHIR, so other software can read them.
Without this guide, it misunderstands them in some places:

- Without the start date, it counts from the start of the active period and gets the wrong weeks.
- Without the triggers, a task that follows others looks as if it were due once at any time in its active period.
- Without the occurrence extension, it can't tell which occurrence a record is about.

FHIR has `modifierExtension` for extensions that change the meaning of an element.
R4 doesn't allow one on `Timing.repeat`, where the start and the triggers are.

### What conformance does not establish

Conformance doesn't establish that a device has all resources of the user, that a server accepted a completion, or that a result exists.

### Package dependencies

{% include dependency-table-nontech.xhtml %}

{% include ip-statements.xhtml %}
