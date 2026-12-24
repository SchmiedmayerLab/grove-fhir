//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Invariant: withings-workout-1
Description: "A workout carries exactly one Withings Workout Category coding beside the shared activity. A category that system does not list has the shared activity other and its exact value in the text. No other output carries the system."
Severity: #error
Expression: "iif(code.coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-mobile-measurement' and code = 'workout').exists(), iif(value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/withings/CodeSystem/withings-workout-category').exists(), value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/withings/CodeSystem/withings-workout-category').count() = 1 and value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/withings/CodeSystem/withings-workout-category').memberOf('https://grovealliance.org/fhir/withings/ValueSet/withings-workout-category'), value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-workout-activity' and code = 'other').exists() and value.ofType(CodeableConcept).text.exists()), value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/withings/CodeSystem/withings-workout-category').empty())"

Profile: WithingsObservation
Parent: ProvidersObservation
Id: withings-observation
Title: "Withings Observation"
Description: "The connected-provider lineage and identity envelope narrowed to Withings. It is directly paired with either a shared semantic profile or a Withings-owned semantic profile; it does not replace that clinical claim. The adapter does not authorize or fetch Withings data."
* obeys withings-source-type-1 and withings-workout-1
* extension[provider].valueCode = #withings (exactly)
