//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

CodeSystem: GroveSchedulerTaskCategoryCS
Id: grove-scheduler-task-category
Title: "Grove Scheduler Task Category"
Description: "What kind of thing a task asks the user to do, for example to show an icon. An application uses a code system of its own for other kinds."
* insert GroveSchedulerExperimental
* ^caseSensitive = true
* ^content = #complete
* #questionnaire "Questionnaire" "The user answers a questionnaire."
* #measurement "Measurement" "The user measures something, such as their blood pressure."
* #medication "Medication" "The user takes a medication."
* #article "Article" "The user reads a text or watches a video."
* #walking-test "Walking test" "The user walks for a certain time or distance while the device measures it."
* #running-test "Running test" "The user runs for a certain time or distance while the device measures it."

ValueSet: GroveSchedulerTaskCategoryVS
Id: grove-scheduler-task-category
Title: "Grove Scheduler Task Category"
Description: "The task categories that this guide defines."
* insert GroveSchedulerExperimental
* include codes from system GroveSchedulerTaskCategoryCS

CodeSystem: GroveSchedulerCompletionPolicyCS
Id: grove-scheduler-completion-policy
Title: "Grove Scheduler Completion Policy"
Description: "When the user may complete an occurrence. Today is the current local date on the user's device."
* insert GroveSchedulerExperimental
* ^caseSensitive = true
* ^content = #complete
* #anytime "Anytime" "Always, also before the occurrence starts."
* #same-day "Same day" "When today is the date of the occurrence."
* #after-start "After start" "From the start of the occurrence on, without an end."
* #same-day-after-start "Same day after start" "From the start of the occurrence until the end of its date."
* #during "During" "From the start of the occurrence until its end."

ValueSet: GroveSchedulerCompletionPolicyVS
Id: grove-scheduler-completion-policy
Title: "Grove Scheduler Completion Policy"
Description: "Every completion policy that a task can have."
* insert GroveSchedulerExperimental
* include codes from system GroveSchedulerCompletionPolicyCS

ValueSet: GroveSchedulerVersionStatusVS
Id: grove-scheduler-version-status
Title: "Grove Scheduler Version Status"
Description: "The statuses of a task version: active until it is ended, revoked or completed once it has a last day, and entered-in-error if it never applied."
* insert GroveSchedulerExperimental
* $requestStatus#active
* $requestStatus#revoked
* $requestStatus#completed
* $requestStatus#entered-in-error

ValueSet: GroveSchedulerRecordStatusVS
Id: grove-scheduler-record-status
Title: "Grove Scheduler Record Status"
Description: "The statuses of an occurrence record: completed, cancelled if the occurrence was skipped, failed if a server closed it without a completion, and entered-in-error once the record was taken back."
* insert GroveSchedulerExperimental
* $taskStatus#completed
* $taskStatus#cancelled
* $taskStatus#failed
* $taskStatus#entered-in-error
