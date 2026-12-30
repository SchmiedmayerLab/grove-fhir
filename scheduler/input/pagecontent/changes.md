<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

The content of a version never changes.
A change of a task ends the current version and writes a new one that replaces it.
Earlier occurrences keep the schedule that they had, and every completion still points to what the user saw.

### Replacing a version

The [ended version](ServiceRequest-5047e86f8ef0427fb4d9e1e73dd57821.html) and the [current version](ServiceRequest-143a3f3d88904c9034ca652a5761069a.html) of the example task show a change on 27 December 2026.

1. The new version applies from the day of the change. The last day of the old one is the day before, or its existing end if that is earlier.
2. The old version gets this day in `boundsPeriod.end` and the status `revoked`. If it only began on the day of the change or later, it never applied. It then becomes `entered-in-error` and keeps its active period, because a period can't end before it starts.
3. The new version names the old one in `replaces` and keeps the start date, unless the schedule should count from another date.

Both changes belong together: a backend stores both or none.

A version isn't ended on a day in the future.
An ended version can't be changed again, so nobody could end the task earlier.
A change that is planned for later is written on that day.

### Status of a version

| `ServiceRequest.status` | Meaning | Written by |
|---|---|---|
| `active` | The version hasn't been ended. Its active period can be over or still in the future | devices and servers |
| `revoked` | The version was ended. It still applies on the dates in its active period | devices and servers |
| `completed` | The same as `revoked` | servers |
| `entered-in-error` | The version never applied, and creates no occurrences | devices and servers |

Other software may understand `revoked` as "no further activity".
Here, the user can still complete earlier occurrences of the version, as far as its completion policy allows this.

### What may change after writing

| Resource | Change | When |
|---|---|---|
| Version | `status` from `active` to `revoked` or `completed`, together with `boundsPeriod.end` | It is replaced, or its task ends |
| Version | `status` from `active` to `entered-in-error`, with an unchanged `boundsPeriod` | The same, if the version would end before its first day |
| Version | `ended-by` is added as the last extension, together with one of the changes above | An application ends the version |
| Record | `status` from `completed`, `cancelled` or `failed` to `entered-in-error`, with a new `lastModified` | It is taken back |

Each status changes at most once.
Everything else stays as it was written, also fields that a reader doesn't know.
The exception is `meta`, which belongs to the server that stores the resource.
Nothing is deleted, except when all data of a user is deleted.

A server that several devices write to has to refuse every other change.
If another device has already ended a version, it refuses a second end, also one on the same day.
The `change` part of [ended by](StructureDefinition-grove-scheduler-ended-by.html) tells it whether a device repeats its own change, which it accepts.

### Task sets

An application usually defines its tasks in its code and registers all of them together when it starts.
They form a task set, which has a name and a revision that increases with every change.
A task that isn't part of a newer revision any more ends.

The [registration](StructureDefinition-grove-scheduler-registration.html) extension says for which set, run and revision a version was written.
It only counts if its `version` is the `id` of the resource that carries it.
A server that copies a version under a new id therefore doesn't have a valid registration.
A device can then tell what its application has written from what a server has adapted for the user.

A `run` starts a task set again after it was ended, for example when a user leaves a study and comes back later.

Without a registration, the scheduler of an application leaves a version alone unless its next revision changes the task.

### Ids

Two devices that register the same revision of a task set must write the same version, not two.
The id of such a version is therefore calculated:

1. Take `subject.reference`, the system and the value of the task identifier, and the run and the revision as decimal numbers.
2. Join them with line feeds and encode them in UTF-8.
3. The id is the first 32 characters of the SHA-256 hash in lowercase hexadecimal digits.

For the [current version](ServiceRequest-143a3f3d88904c9034ca652a5761069a.html), these are the five lines:

```text
Patient/GroveSchedulerUserExample
https://example.org/my-app/tasks
bp-every-other-week
1
5
```

A version that a server writes, and every record, can have any valid FHIR id.
Ids are only compared, never taken apart.

### Changes by a server

A server can add a task for one user, change it, or excuse the user from an occurrence, without the application.
It follows the same rules, and leaves out the registration and `ended-by`.

- **To add a task,** it writes a version with a new task identifier.
- **To change a task,** it writes a new version with the same identifier and ends every version of the task that has the status `active`.
- **To excuse the user,** it writes a record with the status `cancelled`, and a `statusReason` if there is one.
