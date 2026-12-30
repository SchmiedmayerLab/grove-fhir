//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

RuleSet: GroveSchedulerExperimental
* ^experimental = true
* ^status = #draft
* ^extension[$standardsStatus].valueCode = #draft

Invariant: grove-scheduler-schedule-1
Description: "The task is due once, with a count of 1 and at most one time, or it repeats, with a frequency, a period and a unit of days, weeks, months or years."
Severity: #error
Expression: "(count = 1 and frequency.empty() and period.empty() and periodUnit.empty() and dayOfWeek.empty() and extension('http://hl7.org/fhir/StructureDefinition/timing-dayOfMonth').empty() and timeOfDay.count() <= 1) or (count.empty() and frequency.exists() and period.exists() and periodUnit in ('d' | 'wk' | 'mo' | 'a'))"

Invariant: grove-scheduler-schedule-2
Description: "The frequency is the number of occurrences in one period: the number of days of the week, multiplied by the number of times of day. Without days or without times, that number is 1."
Severity: #error
Expression: "frequency.empty() or frequency = iif(dayOfWeek.exists(), dayOfWeek.count(), 1) * iif(timeOfDay.exists(), timeOfDay.count(), 1)"

Invariant: grove-scheduler-schedule-3
Description: "Only a weekly schedule names days of the week, and only a monthly one a day of the month."
Severity: #error
Expression: "(dayOfWeek.empty() or periodUnit = 'wk') and (extension('http://hl7.org/fhir/StructureDefinition/timing-dayOfMonth').empty() or (periodUnit = 'mo' and extension('http://hl7.org/fhir/StructureDefinition/timing-dayOfMonth').value.first() <= 31))"

Invariant: grove-scheduler-schedule-4
Description: "No day of the week and no time of day appears twice."
Severity: #error
Expression: "dayOfWeek.isDistinct() and timeOfDay.isDistinct()"

Invariant: grove-scheduler-schedule-5
Description: "The period is a positive whole number."
Severity: #error
Expression: "period.empty() or (period >= 1 and period <= 2147483647 and period.toString().matches('^[0-9]+([.]0+)?$'))"

Invariant: grove-scheduler-schedule-6
Description: "A duration is a number of seconds, minutes or hours, at least one millisecond and below 2147483647 seconds, and only a schedule with a time of day has one."
Severity: #error
Expression: "(duration.empty() and durationUnit.empty()) or (timeOfDay.exists() and durationUnit in ('s' | 'min' | 'h') and duration * iif(durationUnit = 'h', 3600, iif(durationUnit = 'min', 60, 1)) >= 0.001 and duration * iif(durationUnit = 'h', 3600, iif(durationUnit = 'min', 60, 1)) < 2147483647)"

Invariant: grove-scheduler-schedule-7
Description: "Only a task that is due once has triggers. It then has no start date, and names every task once."
Severity: #error
Expression: "extension('https://grovealliance.org/fhir/scheduler/StructureDefinition/grove-scheduler-trigger').empty() or (count = 1 and extension('https://grovealliance.org/fhir/scheduler/StructureDefinition/grove-scheduler-start').empty() and extension('https://grovealliance.org/fhir/scheduler/StructureDefinition/grove-scheduler-trigger').extension('task').value.select(system + ' ' + value).isDistinct())"

Invariant: grove-scheduler-version-end-1
Description: "A revoked or completed version has a last day. Nobody could say until when it applied otherwise."
Severity: #error
Expression: "(status = 'revoked' or status = 'completed') implies occurrence.ofType(Timing).repeat.bounds.ofType(Period).end.exists()"

Invariant: grove-scheduler-version-trigger-1
Description: "A task that follows itself does so after at least one day."
Severity: #error
Expression: "occurrence.ofType(Timing).repeat.extension('https://grovealliance.org/fhir/scheduler/StructureDefinition/grove-scheduler-trigger').where(extension('task').value.system.first() = %resource.identifier.system.first() and extension('task').value.value.first() = %resource.identifier.value.first()).all(extension('days').value.first() > 0)"

Invariant: grove-scheduler-version-registration-1
Description: "The registration names the resource that carries it. It is ignored otherwise, as in a copy that a server has made."
Severity: #warning
Expression: "extension('https://grovealliance.org/fhir/scheduler/StructureDefinition/grove-scheduler-registration').empty() or extension('https://grovealliance.org/fhir/scheduler/StructureDefinition/grove-scheduler-registration').extension('version').value.first() = id"

Invariant: grove-scheduler-version-value-1
Description: "Every key of an attached value appears once."
Severity: #error
Expression: "extension('https://grovealliance.org/fhir/scheduler/StructureDefinition/grove-scheduler-value').extension('key').value.isDistinct()"

Invariant: grove-scheduler-record-focus-1
Description: "The focus names one task version by its literal reference, which can have an address and an exact resource version."
Severity: #error
Expression: "reference.matches('^(https?://[!-~]+/)?ServiceRequest/[A-Za-z0-9.-]{1,64}(/_history/[A-Za-z0-9.-]{1,64})?$')"

Invariant: grove-scheduler-record-completion-1
Description: "A completed record says when the user completed the occurrence."
Severity: #error
Expression: "status = 'completed' implies executionPeriod.end.exists()"

Profile: GroveSchedulerTaskVersion
Parent: ServiceRequest
Id: grove-scheduler-task-version
Title: "Grove Scheduler Task Version"
Description: "One version of a task for one user: what they should do, on which dates, and between which days this version applies. Every change of a task creates another version, and its content never changes afterwards."
* insert GroveSchedulerExperimental
* obeys grove-scheduler-version-end-1 and grove-scheduler-version-trigger-1 and grove-scheduler-version-registration-1 and grove-scheduler-version-value-1
* id 1..1 MS
* id ^short = "Identifies this version"
* implicitRules 0..0
* modifierExtension 0..0
* language MS
* language ^short = "The language of the title and the instructions, without their translations"
* extension contains
    GroveSchedulerRegistration named registration 0..1 MS and
    GroveSchedulerEndedBy named endedBy 0..* MS and
    GroveSchedulerCompletionPolicy named completionPolicy 0..1 MS and
    GroveSchedulerReminder named reminder 0..1 MS and
    GroveSchedulerValue named value 0..* MS
* identifier 1..1 MS
* identifier ^short = "The task, which is the same in all of its versions"
* identifier.system 1..1 MS
* identifier.system obeys grove-scheduler-uri-1
* identifier.value 1..1 MS
* identifier.value obeys grove-scheduler-key-1
* instantiatesCanonical 0..1 MS
* instantiatesCanonical ^short = "The definition that the task comes from, for example a component of a study"
* replaces 0..1 MS
* replaces only Reference(GroveSchedulerTaskVersion)
* replaces ^short = "The version that this one replaces"
* status 1..1 MS
* status from GroveSchedulerVersionStatusVS (required)
* status ^short = "active | revoked | completed | entered-in-error"
* intent 1..1 MS
* intent = #order (exactly)
* category MS
* category ^short = "What kind of task this is, for example to show an icon"
* category from GroveSchedulerTaskCategoryVS (preferred)
* doNotPerform = false
* code 1..1 MS
* code.text 1..1 MS
* code.text ^short = "The title, with its translations"
* code.text.extension contains $translation named translation 0..* MS
* subject 1..1 MS
* subject only Reference(Patient)
* subject.reference 1..1 MS
* subject ^short = "The user, with the same text in every resource of the user"
* occurrence[x] 1..1 MS
* occurrence[x] only Timing
* occurrenceTiming.extension 0..0
* occurrenceTiming.modifierExtension 0..0
* occurrenceTiming.event 0..0
* occurrenceTiming.code 0..0
* occurrenceTiming.repeat 1..1 MS
* occurrenceTiming.repeat ^short = "The schedule and the active period"
* occurrenceTiming.repeat obeys grove-scheduler-schedule-1 and grove-scheduler-schedule-2 and grove-scheduler-schedule-3 and grove-scheduler-schedule-4 and grove-scheduler-schedule-5 and grove-scheduler-schedule-6 and grove-scheduler-schedule-7
* occurrenceTiming.repeat.extension contains
    GroveSchedulerStart named start 0..1 MS and
    GroveSchedulerTrigger named trigger 0..* MS and
    $dayOfMonth named dayOfMonth 0..1 MS
* occurrenceTiming.repeat.extension ^slicing.rules = #closed
* occurrenceTiming.repeat.bounds[x] 1..1 MS
* occurrenceTiming.repeat.bounds[x] only Period
* occurrenceTiming.repeat.boundsPeriod ^short = "The active period: the first and the last day on which this version applies"
* occurrenceTiming.repeat.boundsPeriod.start 1..1 MS
* occurrenceTiming.repeat.boundsPeriod.start obeys grove-scheduler-date-1
* occurrenceTiming.repeat.boundsPeriod.end MS
* occurrenceTiming.repeat.boundsPeriod.end obeys grove-scheduler-date-1
* occurrenceTiming.repeat.boundsPeriod.end ^short = "The last day. While the version is active, it is the end of the schedule, if there is one"
* occurrenceTiming.repeat.count MS
* occurrenceTiming.repeat.count ^short = "1 for a task that is due once"
* occurrenceTiming.repeat.countMax 0..0
* occurrenceTiming.repeat.duration MS
* occurrenceTiming.repeat.duration ^short = "How long an occurrence lasts. Without it, it lasts until the end of its date"
* occurrenceTiming.repeat.durationMax 0..0
* occurrenceTiming.repeat.durationUnit MS
* occurrenceTiming.repeat.frequency MS
* occurrenceTiming.repeat.frequency ^short = "The number of occurrences in one period"
* occurrenceTiming.repeat.frequencyMax 0..0
* occurrenceTiming.repeat.period MS
* occurrenceTiming.repeat.periodMax 0..0
* occurrenceTiming.repeat.periodUnit MS
* occurrenceTiming.repeat.periodUnit ^short = "d | wk | mo | a"
* occurrenceTiming.repeat.dayOfWeek MS
* occurrenceTiming.repeat.timeOfDay MS
* occurrenceTiming.repeat.timeOfDay obeys grove-scheduler-time-1
* occurrenceTiming.repeat.timeOfDay ^short = "The local times on each due date. Without any, an occurrence takes the whole day"
* occurrenceTiming.repeat.when 0..0
* occurrenceTiming.repeat.offset 0..0
* asNeeded[x] 0..0
* authoredOn 1..1 MS
* authoredOn obeys grove-scheduler-instant-1
* authoredOn ^short = "When this version was written"
* patientInstruction MS
* patientInstruction ^short = "The instructions, with their translations"
* patientInstruction.extension contains $translation named translation 0..* MS

Profile: GroveSchedulerOccurrenceRecord
Parent: Task
Id: grove-scheduler-occurrence-record
Title: "Grove Scheduler Occurrence Record"
Description: "What happened to one occurrence of a task: the user completed or skipped it, or a server closed it. An occurrence can have several records. An open occurrence has none, because it is calculated and never stored."
* insert GroveSchedulerExperimental
* obeys grove-scheduler-record-completion-1
* id 1..1 MS
* id ^short = "Identifies this record"
* implicitRules 0..0
* modifierExtension 0..0
* extension contains
    GroveSchedulerOccurrence named occurrence 1..1 MS and
    GroveSchedulerMigratedFrom named migratedFrom 0..1
* status 1..1 MS
* status from GroveSchedulerRecordStatusVS (required)
* status ^short = "completed | cancelled | failed | entered-in-error"
* statusReason MS
* statusReason ^short = "Why the occurrence was skipped or closed"
* intent 1..1 MS
* intent = #order (exactly)
* focus 1..1 MS
* focus only Reference(GroveSchedulerTaskVersion)
* focus obeys grove-scheduler-record-focus-1
* focus ^short = "The version that the user saw, and the task that the record belongs to"
* focus.reference 1..1 MS
* focus.identifier 1..1 MS
* focus.identifier ^short = "The identifier of the task, which alone decides to which task the record belongs"
* focus.identifier.system 1..1 MS
* focus.identifier.system obeys grove-scheduler-uri-1
* focus.identifier.value 1..1 MS
* focus.identifier.value obeys grove-scheduler-key-1
* for 1..1 MS
* for only Reference(Patient)
* for.reference 1..1 MS
* for ^short = "The user, with the same text as in the task version"
* executionPeriod MS
* executionPeriod.end MS
* executionPeriod.end obeys grove-scheduler-instant-1
* executionPeriod.end ^short = "When the user completed or skipped the occurrence, with the offset of their device at that moment"
* authoredOn 1..1 MS
* authoredOn obeys grove-scheduler-instant-1
* authoredOn ^short = "When the record was written"
* lastModified 1..1 MS
* lastModified obeys grove-scheduler-instant-1
* lastModified ^short = "When the record last changed"
* output MS
* output.modifierExtension 0..0
* output ^short = "References to the results, such as questionnaire answers"
