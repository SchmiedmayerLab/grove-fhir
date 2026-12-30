//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

// The id of a version is calculated from the user, the task and the revision, as the page on changes describes. All versions belong to the
// same task set, whose revision 5 changes the title of the first task.

Instance: GroveSchedulerUserExample
InstanceOf: Patient
Usage: #example
Title: "User"
Description: "The user to whom all other examples belong. Every resource names them with the same text."
* active = true

Instance: GroveSchedulerEndedVersionExample
InstanceOf: GroveSchedulerTaskVersion
Usage: #example
Title: "Ended Version"
Description: "The first version of a task that is due every other Monday at 9:00. A later revision of the task set has replaced it, so its last day is the day before the next version begins."
* id = "5047e86f8ef0427fb4d9e1e73dd57821"
* identifier.system = "https://example.org/my-app/tasks"
* identifier.value = "bp-every-other-week"
* status = #revoked
* intent = #order
* subject.reference = "Patient/GroveSchedulerUserExample"
* extension[registration].extension[set].valueUri = "https://example.org/my-app/task-sets/main"
* extension[registration].extension[run].valuePositiveInt = 1
* extension[registration].extension[revision].valueUnsignedInt = 4
* extension[registration].extension[version].valueId = "5047e86f8ef0427fb4d9e1e73dd57821"
* extension[endedBy].extension[set].valueUri = "https://example.org/my-app/task-sets/main"
* extension[endedBy].extension[run].valuePositiveInt = 1
* extension[endedBy].extension[revision].valueUnsignedInt = 5
* extension[endedBy].extension[change].valueId = "0b9f4b1e-6a52-4c0d-9e57-3f1d2c8a7b64"
* extension[completionPolicy].valueCode = #same-day
* extension[reminder].valueBoolean = true
* category = GroveSchedulerTaskCategoryCS#measurement
* language = #en
* code.text = "Measure your blood pressure"
* code.text.extension[translation].extension[lang].valueCode = #de
* code.text.extension[translation].extension[content].valueString = "Blutdruck messen"
* occurrenceTiming.repeat.extension[start].valueDate = "2026-01-05"
* occurrenceTiming.repeat.boundsPeriod.start = "2026-01-05"
* occurrenceTiming.repeat.boundsPeriod.end = "2026-12-26"
* occurrenceTiming.repeat.frequency = 1
* occurrenceTiming.repeat.period = 2
* occurrenceTiming.repeat.periodUnit = #wk
* occurrenceTiming.repeat.dayOfWeek = #mon
* occurrenceTiming.repeat.timeOfDay = "09:00:00"
* authoredOn = "2026-01-05T08:12:40+01:00"
* patientInstruction = "Sit down and rest for five minutes first."

Instance: GroveSchedulerCurrentVersionExample
InstanceOf: GroveSchedulerTaskVersion
Usage: #example
Title: "Current Version"
Description: "The version that replaces the ended one. It has another title. The start date is still the one of the first version, so the task keeps its rhythm: the next occurrence is on 4 January 2027."
* id = "143a3f3d88904c9034ca652a5761069a"
* identifier.system = "https://example.org/my-app/tasks"
* identifier.value = "bp-every-other-week"
* status = #active
* intent = #order
* subject.reference = "Patient/GroveSchedulerUserExample"
* extension[registration].extension[set].valueUri = "https://example.org/my-app/task-sets/main"
* extension[registration].extension[run].valuePositiveInt = 1
* extension[registration].extension[revision].valueUnsignedInt = 5
* extension[registration].extension[version].valueId = "143a3f3d88904c9034ca652a5761069a"
* extension[completionPolicy].valueCode = #same-day
* extension[reminder].valueBoolean = true
* category = GroveSchedulerTaskCategoryCS#measurement
* language = #en
* code.text = "Measure your blood pressure twice"
* code.text.extension[translation].extension[lang].valueCode = #de
* code.text.extension[translation].extension[content].valueString = "Blutdruck zweimal messen"
* replaces.reference = "ServiceRequest/5047e86f8ef0427fb4d9e1e73dd57821"
* occurrenceTiming.repeat.extension[start].valueDate = "2026-01-05"
* occurrenceTiming.repeat.boundsPeriod.start = "2026-12-27"
* occurrenceTiming.repeat.frequency = 1
* occurrenceTiming.repeat.period = 2
* occurrenceTiming.repeat.periodUnit = #wk
* occurrenceTiming.repeat.dayOfWeek = #mon
* occurrenceTiming.repeat.timeOfDay = "09:00:00"
* authoredOn = "2026-12-27T17:30:00+01:00"
* patientInstruction = "Sit down and rest for five minutes first."

Instance: GroveSchedulerMedicationExample
InstanceOf: GroveSchedulerTaskVersion
Usage: #example
Title: "Several Times a Day"
Description: "A task that is due twice a day for an hour each, until the end of January. The user can only complete an occurrence during that hour. The application has attached a dose and a plan."
* id = "9c6f4f16d3d6d3c543d9fa970227c795"
* identifier.system = "https://example.org/my-app/tasks"
* identifier.value = "medication"
* status = #active
* intent = #order
* subject.reference = "Patient/GroveSchedulerUserExample"
* extension[registration].extension[set].valueUri = "https://example.org/my-app/task-sets/main"
* extension[registration].extension[run].valuePositiveInt = 1
* extension[registration].extension[revision].valueUnsignedInt = 5
* extension[registration].extension[version].valueId = "9c6f4f16d3d6d3c543d9fa970227c795"
* extension[completionPolicy].valueCode = #during
* extension[reminder].valueBoolean = true
* extension[value][0].extension[key].valueString = "dose"
* extension[value][0].extension[value].valueDecimal = 2.5
* extension[value][1].extension[key].valueString = "plan"
* extension[value][1].extension[json].valueString = "{\"units\":[\"mg\"]}"
* category = GroveSchedulerTaskCategoryCS#medication
* code.text = "Take your medication"
* occurrenceTiming.repeat.extension[start].valueDate = "2026-12-27"
* occurrenceTiming.repeat.boundsPeriod.start = "2026-12-27"
* occurrenceTiming.repeat.boundsPeriod.end = "2027-01-31"
* occurrenceTiming.repeat.duration = 1
* occurrenceTiming.repeat.durationUnit = #h
* occurrenceTiming.repeat.frequency = 2
* occurrenceTiming.repeat.period = 1
* occurrenceTiming.repeat.periodUnit = #d
* occurrenceTiming.repeat.timeOfDay[0] = "08:00:00"
* occurrenceTiming.repeat.timeOfDay[1] = "20:00:00"
* authoredOn = "2026-12-27T17:30:00+01:00"

Instance: GroveSchedulerWalkExample
InstanceOf: GroveSchedulerTaskVersion
Usage: #example
Title: "Once on a Date"
Description: "A task that is due once and takes the whole day. The user can do it on any later day, too."
* id = "b4868705ab271238199993e4e85c5714"
* identifier.system = "https://example.org/my-app/tasks"
* identifier.value = "walk"
* status = #active
* intent = #order
* subject.reference = "Patient/GroveSchedulerUserExample"
* extension[registration].extension[set].valueUri = "https://example.org/my-app/task-sets/main"
* extension[registration].extension[run].valuePositiveInt = 1
* extension[registration].extension[revision].valueUnsignedInt = 5
* extension[registration].extension[version].valueId = "b4868705ab271238199993e4e85c5714"
* extension[completionPolicy].valueCode = #after-start
* category = GroveSchedulerTaskCategoryCS#walking-test
* code.text = "Walk for six minutes"
* occurrenceTiming.repeat.extension[start].valueDate = "2027-01-07"
* occurrenceTiming.repeat.boundsPeriod.start = "2026-12-27"
* occurrenceTiming.repeat.count = 1
* authoredOn = "2026-12-27T17:30:00+01:00"

Instance: GroveSchedulerFollowUpExample
InstanceOf: GroveSchedulerTaskVersion
Usage: #example
Title: "After Another Task"
Description: "A task that is due 3 days after every walk, and 5 days after the user has done this task itself."
* id = "efe5901d0032adb865cb3c6b1816e2e6"
* identifier.system = "https://example.org/my-app/tasks"
* identifier.value = "ecg"
* status = #active
* intent = #order
* subject.reference = "Patient/GroveSchedulerUserExample"
* extension[registration].extension[set].valueUri = "https://example.org/my-app/task-sets/main"
* extension[registration].extension[run].valuePositiveInt = 1
* extension[registration].extension[revision].valueUnsignedInt = 5
* extension[registration].extension[version].valueId = "efe5901d0032adb865cb3c6b1816e2e6"
* extension[completionPolicy].valueCode = #after-start
* extension[reminder].valueTime = "18:30:00"
* category = GroveSchedulerTaskCategoryCS#measurement
* code.text = "Record an ECG"
* occurrenceTiming.repeat.extension[trigger][0].extension[task].valueIdentifier.system = "https://example.org/my-app/tasks"
* occurrenceTiming.repeat.extension[trigger][0].extension[task].valueIdentifier.value = "walk"
* occurrenceTiming.repeat.extension[trigger][0].extension[days].valueUnsignedInt = 3
* occurrenceTiming.repeat.extension[trigger][1].extension[task].valueIdentifier.system = "https://example.org/my-app/tasks"
* occurrenceTiming.repeat.extension[trigger][1].extension[task].valueIdentifier.value = "ecg"
* occurrenceTiming.repeat.extension[trigger][1].extension[days].valueUnsignedInt = 5
* occurrenceTiming.repeat.boundsPeriod.start = "2026-12-27"
* occurrenceTiming.repeat.count = 1
* authoredOn = "2026-12-27T17:30:00+01:00"

Instance: GroveSchedulerCompletedRecordExample
InstanceOf: GroveSchedulerOccurrenceRecord
Usage: #example
Title: "Completed Occurrence"
Description: "The user has completed the occurrence on 4 January 2027 at 9:00, twelve minutes after it began."
* id = "5f0c7a52-3c0e-4b0e-9d59-0a4b1f6f7f11"
* extension[occurrence].extension[date].valueDate = "2027-01-04"
* extension[occurrence].extension[time].valueTime = "09:00:00"
* status = #completed
* intent = #order
* focus.reference = "ServiceRequest/143a3f3d88904c9034ca652a5761069a"
* focus.identifier.system = "https://example.org/my-app/tasks"
* focus.identifier.value = "bp-every-other-week"
* for.reference = "Patient/GroveSchedulerUserExample"
* executionPeriod.end = "2027-01-04T09:12:05.120+01:00"
* authoredOn = "2027-01-04T09:12:05.120+01:00"
* lastModified = "2027-01-04T09:12:05.120+01:00"
* output.type.text = "Result"
* output.valueReference.reference = "https://example.org/fhir/Observation/blood-pressure-1"

Instance: GroveSchedulerSkippedRecordExample
InstanceOf: GroveSchedulerOccurrenceRecord
Usage: #example
Title: "Skipped Occurrence"
Description: "The user has skipped the walk two days after it was due. The follow-up comes anyway, 3 days after the skip."
* id = "c1b7a0de-52b1-4a55-8d53-6a3f0f5f9a20"
* extension[occurrence].extension[date].valueDate = "2027-01-07"
* status = #cancelled
* statusReason.text = "Not feeling well"
* intent = #order
* focus.reference = "ServiceRequest/b4868705ab271238199993e4e85c5714"
* focus.identifier.system = "https://example.org/my-app/tasks"
* focus.identifier.value = "walk"
* for.reference = "Patient/GroveSchedulerUserExample"
* executionPeriod.end = "2027-01-09T10:00:00.000+01:00"
* authoredOn = "2027-01-09T10:00:00.000+01:00"
* lastModified = "2027-01-09T10:00:00.000+01:00"

Instance: GroveSchedulerMigratedRecordExample
InstanceOf: GroveSchedulerOccurrenceRecord
Usage: #example
Title: "Completion From an Earlier Scheduler"
Description: "The application has moved from another scheduler, which had stored that the user completed the occurrence on 21 December 2026."
* id = "0a4b1f6f-7f11-4b0e-9d59-5f0c7a523c0e"
* extension[occurrence].extension[date].valueDate = "2026-12-21"
* extension[occurrence].extension[time].valueTime = "09:00:00"
* extension[migratedFrom].extension[task].valueString = "blood-pressure"
* extension[migratedFrom].extension[effectiveFrom].valueDateTime = "2026-01-05T08:12:40+01:00"
* extension[migratedFrom].extension[start].valueDateTime = "2026-12-21T09:00:00+01:00"
* status = #completed
* intent = #order
* focus.reference = "ServiceRequest/5047e86f8ef0427fb4d9e1e73dd57821"
* focus.identifier.system = "https://example.org/my-app/tasks"
* focus.identifier.value = "bp-every-other-week"
* for.reference = "Patient/GroveSchedulerUserExample"
* executionPeriod.end = "2026-12-21T19:40:00.000+01:00"
* authoredOn = "2026-12-21T19:40:00.000+01:00"
* lastModified = "2026-12-21T19:40:00.000+01:00"

Instance: GroveSchedulerUndoneRecordExample
InstanceOf: GroveSchedulerOccurrenceRecord
Usage: #example
Title: "Undone Completion"
Description: "The user has completed the occurrence of the medication on 28 December 2026 at 8:00, and has taken that back a minute later. The occurrence is open again."
* id = "9a7d0f3b-1c55-4f0e-b0a1-7f1f2f0c6d42"
* extension[occurrence].extension[date].valueDate = "2026-12-28"
* extension[occurrence].extension[time].valueTime = "08:00:00"
* status = #entered-in-error
* intent = #order
* focus.reference = "ServiceRequest/9c6f4f16d3d6d3c543d9fa970227c795"
* focus.identifier.system = "https://example.org/my-app/tasks"
* focus.identifier.value = "medication"
* for.reference = "Patient/GroveSchedulerUserExample"
* executionPeriod.end = "2026-12-28T08:03:11.000+01:00"
* authoredOn = "2026-12-28T08:03:11.000+01:00"
* lastModified = "2026-12-28T08:04:02.000+01:00"
