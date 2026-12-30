<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

The Grove Scheduler guide defines how an application stores the tasks that it asks its user to do, once or repeatedly, and what the user has done.
Several devices of a user, applications on different platforms, and servers can share these resources and calculate the same due dates from them.
This package is experimental.

It uses two standard resources:

- a `ServiceRequest` is one version of a task: what the user should do, on which dates, and between which days this version applies; and
- a `Task` is a record of what happened to one occurrence: the user completed or skipped it, or a server closed it.

Open occurrences aren't stored.
Every reader calculates them from the schedules, so nothing goes out of date when a schedule changes or time passes.

Readers who are new to FHIR should begin with the [FHIR basics page](https://grovealliance.org/fhir/mobile/fhir-basics.html) in the Mobile guide.

### Profiles

| Profile | Resource | Contains |
|---|---|---|
| [Grove Scheduler Task Version](StructureDefinition-grove-scheduler-task-version.html) | `ServiceRequest` | the title, the schedule, the active period, and settings such as the reminder |
| [Grove Scheduler Occurrence Record](StructureDefinition-grove-scheduler-occurrence-record.html) | `Task` | the occurrence, what happened to it and when, and references to the results |

### Terms

| Term | Meaning |
|---|---|
| **Task** | Something the user should do, once or repeatedly. It keeps its identity when its wording or schedule changes. In code font, `Task` is the FHIR resource. |
| **Task identifier** | The `system` and `value` that all versions of a task share. |
| **Version** | One `ServiceRequest`. Every change of a task creates another one. |
| **Active period** | The dates on which a version applies, in `boundsPeriod`. This isn't the same as the status `active`. |
| **Start date** | The date from which a schedule counts, for example for every 2 weeks. |
| **Occurrence** | One date, or one date and time, on which a task is due. |
| **Record** | One `Task`, which says what happened to an occurrence. |
| **Trigger** | Another task that makes a task due when the user has completed or skipped it. |

### Resource graph

```text
ServiceRequest (one version of a task)
  identifier                         the task, the same in all versions
  occurrenceTiming.repeat            the schedule and the active period
    extension[start]                 the date from which the schedule counts
    extension[trigger] ------------> another task, by its identifier
  replaces ------------------------> ServiceRequest (the earlier version)
  subject -------------------------> Patient

Task (one record)
  extension[occurrence]              the local date and time of the occurrence
  focus.identifier                   the task
  focus.reference -----------------> ServiceRequest (the version that the user saw)
  for -----------------------------> Patient
  output.valueReference -----------> the results
```

### Scope

The guide defines the content of the resources, how occurrences are calculated from them, and what may change after they were written.
It doesn't define a REST API, how devices synchronize, how an application delivers reminders, or how a study assigns tasks.

### Relation to the Study guide

The [Study Exchange](https://grovealliance.org/fhir/study/) also uses `Task`, but for something else.
There, a Task is one assigned occurrence with its own identifier, stored before the participant performs it and final once it is completed.
Here, a Task is a record that exists only after something happened, and it can be taken back.

| | Study Exchange | This guide |
|---|---|---|
| Open occurrences | stored as `ready` | calculated, never stored |
| Identity of an occurrence | its own identifier | the task identifier with the local date and time |
| Time | a Period with offsets from UTC | a local date and time |
| Completion | one per occurrence, and final | several are possible, and each can be taken back |
| Result | names an exact version | a reference, with or without a version |
| Study context | always required | optional, in `instantiatesCanonical` |

A Task conforms to one of the two, never to both.
A guide that builds on both, for example to exchange what this format stores with a study platform, has to define the conversion.

### Examples

All examples belong to one user and one application.

| Resource | What to look for |
|---|---|
| [Ended version](ServiceRequest-5047e86f8ef0427fb4d9e1e73dd57821.html) | A version with a last day, and the revision that ended it |
| [Current version](ServiceRequest-143a3f3d88904c9034ca652a5761069a.html) | The version that replaces it, with the same start date |
| [Several times a day](ServiceRequest-9c6f4f16d3d6d3c543d9fa970227c795.html) | Two times, a duration, an end, and attached values |
| [Once on a date](ServiceRequest-b4868705ab271238199993e4e85c5714.html) | A count of 1 and a start date |
| [After another task](ServiceRequest-efe5901d0032adb865cb3c6b1816e2e6.html) | Two triggers, one of which is the task itself |
| [Completed occurrence](Task-5f0c7a52-3c0e-4b0e-9d59-0a4b1f6f7f11.html) | The occurrence, the version that the user saw, and a result |
| [Skipped occurrence](Task-c1b7a0de-52b1-4a55-8d53-6a3f0f5f9a20.html) | The status `cancelled` with a reason |
| [Completion from an earlier scheduler](Task-0a4b1f6f-7f11-4b0e-9d59-5f0c7a523c0e.html) | Where a record comes from that was moved |
| [Undone completion](Task-9a7d0f3b-1c55-4f0e-b0a1-7f1f2f0c6d42.html) | The status `entered-in-error` with a later `lastModified` |

### Guide navigation

- [Define a task](tasks.html) describes the fields of a version.
- [Schedules](schedules.html) lists the supported schedules and how they are written.
- [Calculate occurrences](occurrences.html) defines which occurrences follow from the stored resources.
- [Record what happened](records.html) describes completions, skipped occurrences and results.
- [Change a task](changes.html) defines ids, new versions, and what may change after writing.
- [Conformance](conformance.html) names the actors, the two stages of validation, and what a reader does with resources that it doesn't support.
- [Artifacts](artifacts.html) lists the profiles, extensions, terminology, and examples.
