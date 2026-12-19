<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

`Task.status` records the state of the assignment of an occurrence of any component kind.
Completion states such as missed and excused are derived from the status, the status reason, and the performance window by the completion projection below, without additional R4 status codes or extensions.

### Status mapping

| Assignment state | `Task.status` | Output |
|---|---|---|
| Assigned | `ready` | none |
| Accepted completion | `completed` | the result the component kind defines: exactly one result link for a questionnaire occurrence, none for a component without a result |
| Failed attempt | `failed` | none |
| Stopped assignment | `cancelled` | none |

The [Grove Study Task Status](ValueSet-grove-study-task-status.html) value set binds these four codes; every other R4 Task status is rejected.
A local pending completion is not an accepted transition: an occurrence whose work is in progress, such as a response being answered, or whose completion awaits acceptance, stays `ready`.

The allowed transitions are:

| From | To | Meaning |
|---|---|---|
| `ready` | `completed` | The completion, with the result its component kind defines, was accepted |
| `ready` | `failed` | The participant attempted the occurrence and it could not be completed |
| `ready` | `cancelled` | The assignment was stopped |
| `completed` | `completed` | A correction changed the result link of a questionnaire occurrence to a new version of the same response |

A `completed`, `failed` or `cancelled` occurrence never returns to `ready`, and a `failed` or `cancelled` occurrence is final.
A first transmission may already carry `completed`, `failed` or `cancelled`.
A failed Task's `lastModified` lies within its performance window: an occurrence that lapsed is missed, not failed.

A questionnaire occurrence is completed within its window when its response is authored within it, as [Link the result](results.html) states.
An occurrence of a component without a result is completed within its window when the participant finished it within it: its `executionPeriod.end` lies within the performance window, however late the Task was accepted.
A Task that does not state when the participant finished is judged by its `lastModified`.

### Status reason

Only a cancelled Task carries `statusReason`.
Its coding comes from the [Grove Study Task Status Reason](ValueSet-grove-study-task-status-reason.html) value set, which has one code:

| Code | Meaning |
|---|---|
| `excused` | The study released the participant from this occurrence |

A cancelled Task without a status reason is a cancelled occurrence.

An occurrence may be stopped while its window is open or before it opens.
A cancelled Task's `lastModified` is at or before the end of its performance window when an end is present, so cancelling an occurrence that already lapsed cannot remove it from the missed count.

### Completion projection

A consumer that reports completion evaluates each Task at one stated projection instant `T`:

| Completion state | Task |
|---|---|
| completed | `status` is `completed` |
| failed | `status` is `failed` |
| excused | `status` is `cancelled` and `statusReason` is `excused` |
| cancelled | `status` is `cancelled` without a status reason |
| missed | `status` is `ready` and the performance window ended at or before `T` |
| open | `status` is `ready` and the performance window has no end or ends after `T` |

Each occurrence has exactly one completion state at `T`.
Comparisons use the instants the window's time-zone offsets denote.
A report states `T` beside its completion states, because a `ready` occurrence moves from open to missed as `T` passes its window end.

The [excused occurrence](Task-GroveStudyExcusedTaskExample.html) was cancelled with the `excused` reason before its window opened.
