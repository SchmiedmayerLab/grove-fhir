<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

A [Grove Scheduler Occurrence Record](StructureDefinition-grove-scheduler-occurrence-record.html) is a `Task` that says what happened to one occurrence.
An open occurrence has no record.

### Fields

| Field | Required | Content |
|---|---|---|
| `id` | yes | Identifies this record. A device writes a random UUID in lowercase |
| [Occurrence](StructureDefinition-grove-scheduler-occurrence.html) extension | yes | The local date, and the local time if the occurrence has one |
| `focus.identifier` | yes | The task identifier. It alone decides to which task the record belongs |
| `focus.reference` | yes | The version that the user saw, as `ServiceRequest/<id>`. A server can add its address and `/_history/<version>` |
| `status` | yes | See below |
| `statusReason` | no | Why the occurrence was skipped or closed |
| `intent` | yes | `order` |
| `for` | yes | The user, with the same reference as in the version |
| `executionPeriod.end` | if `completed` | When the user completed or skipped the occurrence, with the offset of their device at that moment. A server that doesn't know when an occurrence was skipped leaves it out |
| `authoredOn` | yes | When the record was written, with a time and an offset from UTC |
| `lastModified` | yes | When the record last changed. It isn't before `authoredOn` |
| `output` | no | References to the results |

A point in time never has a leap second, such as 23:59:60, because many platforms can't read it.

The occurrence needs an extension because a FHIR `dateTime` with a time also needs an offset from UTC, and an occurrence has none.

### Status of an occurrence

| `Task.status` | The occurrence is | Written by |
|---|---|---|
| `completed` | done | devices and servers |
| `cancelled` | skipped by the user, or by a study that excused them | devices and servers |
| `failed` | closed without being done | servers |
| `entered-in-error` | as if this record didn't exist | whoever takes a record back |

If an occurrence has several records, `completed` counts before `cancelled`, and `cancelled` before `failed`.
Without any of them, the occurrence is open.

If several records have the status that counts, these decide wherever only one can be used:

- for a completion, the one with the earliest `executionPeriod.end`, compared as points in time, and then the `id` that comes first when compared character by character; and
- for a skipped or closed occurrence, the one with the earliest `authoredOn`, and then the `id` that comes first. Its `statusReason` is the one of the occurrence. If it has none, neither has the occurrence.

### Several completions

Two devices of a user can complete the same occurrence while they are offline.
Both records stay, with their results, and the occurrence is done once.
A server that counts progress has to count occurrences, not records.

### Results

Each `output` refers to a result, such as a QuestionnaireResponse.
FHIR requires a `type`; a reader doesn't need it.
Outputs that aren't references are ignored.

The guide doesn't say what happens to a result when its completion is taken back.
The record keeps the reference.

### Skipping

A skipped occurrence is a record with the status `cancelled`.
Only an open occurrence can be skipped, and the completion policy doesn't matter.
Tasks that [follow it](occurrences.html#tasks-that-follow-others) are due as if the user had done it.
A server that doesn't want this uses `failed` instead.
For a task that follows itself, this means that it never comes again.

The user can still complete an occurrence that was skipped or closed.
It is then done.

### Taking a record back

The status of a record changes to `entered-in-error`, with a new `lastModified`.
Everything else stays, and the record never changes again.
To take a completion back, a device does this with every completion of the occurrence that it knows.
Completing the occurrence again writes a new record.

### Records from another scheduler

An application that moves to this format can store where a record comes from in the [migrated from](StructureDefinition-grove-scheduler-migrated-from.html) extension.
A reader doesn't need it.
