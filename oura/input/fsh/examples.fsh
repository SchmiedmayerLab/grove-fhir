//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Instance: OuraPatientExample
InstanceOf: Patient
Usage: #example
Title: "Oura Example Participant"
Description: "The Patient referenced by the Oura adapter examples."
* identifier.system = "https://study.example.org/fhir/identifiers/participant"
* identifier.value = "participant-connected-001"

Instance: OuraStepCountExample
InstanceOf: OuraObservation
Usage: #example
Title: "Oura Step Count"
Description: "An already-obtained Oura daily activity step total conforming to both the Oura lineage profile and the shared step-count profile."
* meta.profile[+] = "https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-step-count"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:E6qkZS4jiAXyLaFtKUR15u-HP_aYFfyA4JA5hDEunrU"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:Sb7djXcgOyzv7kDd5unYPxQKj8VR3Z6jYbbSFY8H2j4"
* status = #final
* category = http://terminology.hl7.org/CodeSystem/observation-category#activity
* code = https://grovealliance.org/fhir/mobile/CodeSystem/grove-mobile-measurement#step-count-total "Step count total"
* subject = Reference(OuraPatientExample)
* effectivePeriod.start = "2026-08-20T04:00:00-07:00"
* effectivePeriod.end = "2026-08-21T04:00:00-07:00"
* valueQuantity = 8241 '{steps}' "steps"
* extension[providerSourceType].valueCode = #oura/daily_activity

Instance: OuraWorkoutExample
InstanceOf: OuraObservation
Usage: #example
Title: "Oura Workout"
Description: "An already-obtained Oura workout with the shared activity other and Oura's exact activity text, because Oura documents no list of activities."
* meta.profile[+] = "https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-workout"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:tk9PToHWW__ntESeichF9EQCezxp0UZIzk9buPjEsy0"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:CWdNvaEZ6cj-csKkDTtkn9pZpW4hHcxrRl2hzaciVLM"
* status = #final
* code = https://grovealliance.org/fhir/mobile/CodeSystem/grove-mobile-measurement#workout "Workout session"
* subject = Reference(OuraPatientExample)
* effectivePeriod.start = "2026-08-20T07:00:00-07:00"
* effectivePeriod.end = "2026-08-20T07:45:00-07:00"
* valueCodeableConcept = https://grovealliance.org/fhir/mobile/CodeSystem/grove-workout-activity#other "Other activity"
* valueCodeableConcept.text = "walking"
* extension[providerSourceType].valueCode = #oura/workout
