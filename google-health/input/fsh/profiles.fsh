//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Invariant: google-health-workout-1
Description: "A workout carries exactly one Google Health Exercise Type coding beside the shared activity. A exercise type that system does not list has the shared activity other and its exact value in the text. No other output carries the system."
Severity: #error
Expression: "iif(code.coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-mobile-measurement' and code = 'workout').exists(), iif(value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/google-health/CodeSystem/google-health-exercise-type').exists(), value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/google-health/CodeSystem/google-health-exercise-type').count() = 1 and value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/google-health/CodeSystem/google-health-exercise-type').memberOf('https://grovealliance.org/fhir/google-health/ValueSet/google-health-exercise-type'), value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-workout-activity' and code = 'other').exists() and value.ofType(CodeableConcept).text.exists()), value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/google-health/CodeSystem/google-health-exercise-type').empty())"

Profile: GoogleHealthObservation
Parent: ProvidersObservation
Id: google-health-observation
Title: "Google Health Observation"
Description: "The connected-provider lineage and identity envelope narrowed to the Google Health API. It is directly paired with either a shared semantic profile or a Google Health-owned semantic profile; it does not replace that clinical claim. The adapter does not authorize or fetch Google Health API data."
* obeys google-health-source-type-1 and google-health-workout-1
* extension[provider].valueCode = #google-health-api (exactly)
