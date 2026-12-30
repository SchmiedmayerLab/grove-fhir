//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Invariant: grove-scheduler-date-1
Description: "The date is complete: it names a year, a month and a day."
Severity: #error
Expression: "toString().matches('^[0-9]{4}-[0-9]{2}-[0-9]{2}$')"

Invariant: grove-scheduler-time-1
Description: "The local time has the form 09:00:00, from 00:00:00 to 23:59:59, without fractions of a second."
Severity: #error
Expression: "toString().matches('^([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$')"

Invariant: grove-scheduler-instant-1
Description: "The point in time has a time and an offset from UTC, and no leap second."
Severity: #error
Expression: "toString().matches('T[0-9]{2}:[0-9]{2}:[0-5][0-9]([.][0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})$')"

Invariant: grove-scheduler-uri-1
Description: "The URI only contains ASCII characters that need no escaping. Some platforms escape others when they read them, and two devices would then see different URIs."
Severity: #error
Expression: "toString().matches('^[!#-;=?-Z_a-z~]+$')"

Invariant: grove-scheduler-key-1
Description: "The text only contains ASCII characters without spaces, because platforms compare other characters differently."
Severity: #error
Expression: "toString().matches('^[!-~]+$')"

Extension: GroveSchedulerStart
Id: grove-scheduler-start
Title: "Grove Scheduler Start"
Description: "The date from which a schedule counts, for example for every 2 weeks. It stays the same in later versions of the task, although their active periods begin later. Without it, the schedule counts from the start of the active period."
Context: Timing.repeat
* insert GroveSchedulerExperimental
* value[x] 1..1 MS
* value[x] only date
* valueDate obeys grove-scheduler-date-1

Extension: GroveSchedulerTrigger
Id: grove-scheduler-trigger
Title: "Grove Scheduler Trigger"
Description: "Another task that makes this one due. The occurrence is due a number of days after the user has completed or skipped an occurrence of the other task. A task can also name itself, and then leads to its own next occurrence."
Context: Timing.repeat
* insert GroveSchedulerExperimental
* extension contains
    task 1..1 MS and
    days 1..1 MS
* extension[task] ^short = "The task that this one follows"
* extension[task].value[x] only Identifier
* extension[task].valueIdentifier.system 1..1 MS
* extension[task].valueIdentifier.system obeys grove-scheduler-uri-1
* extension[task].valueIdentifier.value 1..1 MS
* extension[task].valueIdentifier.value obeys grove-scheduler-key-1
* extension[task].valueIdentifier.id 0..0
* extension[task].valueIdentifier.extension 0..0
* extension[task].valueIdentifier.use 0..0
* extension[task].valueIdentifier.type 0..0
* extension[task].valueIdentifier.period 0..0
* extension[task].valueIdentifier.assigner 0..0
* extension[days] ^short = "The number of days in between"
* extension[days].value[x] only unsignedInt

Extension: GroveSchedulerRegistration
Id: grove-scheduler-registration
Title: "Grove Scheduler Registration"
Description: "Says that a scheduler wrote this version on behalf of an application, and for which revision of which task set. It only counts if it names the resource that carries it. A version without it was written by someone else, for example by a server that adapted a task for one person."
Context: ServiceRequest
* insert GroveSchedulerExperimental
* insert GroveSchedulerTaskSet
* extension contains
    revision 1..1 MS and
    version 1..1 MS
* extension[revision] ^short = "The revision of the task set, which increases with every change"
* extension[revision].value[x] only unsignedInt
* extension[version] ^short = "The id of the resource that carries this extension"
* extension[version].value[x] only id

Extension: GroveSchedulerEndedBy
Id: grove-scheduler-ended-by
Title: "Grove Scheduler Ended By"
Description: "Says which task set ended this version, and in which revision. Without a revision, the whole run of the task set was ended. If a version has several of these, for example because a server copied an ended one, the last one counts."
Context: ServiceRequest
* insert GroveSchedulerExperimental
* insert GroveSchedulerTaskSet
* extension contains
    revision 0..1 MS and
    change 1..1 MS
* extension[revision] ^short = "The revision that ended the version"
* extension[revision].value[x] only unsignedInt
* extension[change] ^short = "A new id for every change, so that a server can tell two devices apart"
* extension[change].value[x] only id

RuleSet: GroveSchedulerTaskSet
* extension contains
    set 1..1 MS and
    run 1..1 MS
* extension[set] ^short = "The name of the task set"
* extension[set].value[x] only uri
* extension[set].valueUri obeys grove-scheduler-uri-1
* extension[run] ^short = "How often the task set was started, beginning with 1"
* extension[run].value[x] only positiveInt

Extension: GroveSchedulerCompletionPolicy
Id: grove-scheduler-completion-policy
Title: "Grove Scheduler Completion Policy"
Description: "When the user may complete an occurrence. Without it, this is always possible. It is checked when the user completes something, and never hides a completion that is already stored."
Context: ServiceRequest
* insert GroveSchedulerExperimental
* value[x] 1..1 MS
* value[x] only code
* value[x] from GroveSchedulerCompletionPolicyVS (required)

Invariant: grove-scheduler-reminder-1
Description: "The reminder is either true or a local time."
Severity: #error
Expression: "value.ofType(boolean).all($this = true) and value.ofType(time).all(toString().matches('^([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$'))"

Extension: GroveSchedulerReminder
Id: grove-scheduler-reminder
Title: "Grove Scheduler Reminder"
Description: "When the user is reminded of an open occurrence: true for the start of the occurrence, or a local time on its date. Without it, there is no reminder. For an occurrence that takes the whole day, true stands for a time that the application chooses."
Context: ServiceRequest
* insert GroveSchedulerExperimental
* obeys grove-scheduler-reminder-1
* value[x] 1..1 MS
* value[x] only boolean or time

Invariant: grove-scheduler-value-1
Description: "The entry has either a simple value or JSON."
Severity: #error
Expression: "extension('value').exists() xor extension('json').exists()"

Extension: GroveSchedulerValue
Id: grove-scheduler-value
Title: "Grove Scheduler Value"
Description: "Something that the application has attached to the task, for example what it does when the user starts it. It never changes when a task is due. A reader leaves out a value that it doesn't understand."
Context: ServiceRequest
* insert GroveSchedulerExperimental
* obeys grove-scheduler-value-1
* extension contains
    key 1..1 MS and
    value 0..1 MS and
    json 0..1 MS
* extension[key] ^short = "The name of the value, which appears once per version"
* extension[key].value[x] only string
* extension[key].valueString obeys grove-scheduler-key-1
* extension[value] ^short = "A text, a number or a truth value"
* extension[value].value[x] only string or integer or decimal or boolean
* extension[json] ^short = "Anything else, as JSON"
* extension[json].value[x] only string

Extension: GroveSchedulerOccurrence
Id: grove-scheduler-occurrence
Title: "Grove Scheduler Occurrence"
Description: "The occurrence that a record is about, by its local date, and by its local time if it has one. FHIR has no other place for this, because a dateTime with a time also needs an offset from UTC."
Context: Task
* insert GroveSchedulerExperimental
* extension contains
    date 1..1 MS and
    time 0..1 MS
* extension[date] ^short = "The local date"
* extension[date].value[x] only date
* extension[date].valueDate obeys grove-scheduler-date-1
* extension[time] ^short = "The local time, unless the occurrence takes the whole day"
* extension[time].value[x] only time
* extension[time].valueTime obeys grove-scheduler-time-1

Extension: GroveSchedulerMigratedFrom
Id: grove-scheduler-migrated-from
Title: "Grove Scheduler Migrated From"
Description: "Where a record comes from if it was moved from a scheduler that doesn't use this format. This is only information, and keeps a second migration from adding the same record again."
Context: Task
* insert GroveSchedulerExperimental
* extension contains
    task 1..1 MS and
    effectiveFrom 0..1 and
    start 0..1 and
    restored 0..1
* extension[task] ^short = "The id of the task in the earlier scheduler"
* extension[task].value[x] only string
* extension[effectiveFrom] ^short = "When the version of the task in the earlier scheduler began to apply"
* extension[effectiveFrom].value[x] only dateTime
* extension[start] ^short = "The start of the occurrence in the earlier scheduler"
* extension[start].value[x] only dateTime
* extension[restored] ^short = "Whether the earlier scheduler had deleted the completion"
* extension[restored].value[x] only boolean
