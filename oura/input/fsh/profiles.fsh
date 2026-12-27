//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Invariant: oura-workout-1
Description: "A workout carries the shared activity other as its only coding and Oura's exact activity text, because Oura documents no list of activities. No other output carries a provider's workout type."
Severity: #error
Expression: "iif(code.coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-mobile-measurement' and code = 'workout').exists(), value.ofType(CodeableConcept).coding.count() = 1 and value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-workout-activity' and code = 'other').exists() and value.ofType(CodeableConcept).text.exists(), value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/withings/CodeSystem/withings-workout-category' or system = 'https://grovealliance.org/fhir/google-health/CodeSystem/google-health-exercise-type').empty())"

Profile: OuraObservation
Parent: ProvidersObservation
Id: oura-observation
Title: "Oura Observation"
Description: "The connected-provider lineage and identity envelope narrowed to Oura. It is directly paired with either a shared semantic profile or an Oura-owned semantic profile; it does not replace that clinical claim. The adapter does not authorize or fetch Oura data."
* obeys oura-source-type-1 and oura-workout-1
* extension[provider].valueCode = #oura (exactly)
