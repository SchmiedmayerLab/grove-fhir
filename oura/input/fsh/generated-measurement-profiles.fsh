// GENERATED FILE. Edit catalog/measurement-catalog.json and run
// Scripts/render-measurement-profiles.py; do not edit by hand.
//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT

CodeSystem: OuraMeasurementCS
Id: oura-measurement
Title: "Oura Measurement"
Description: "Measurement concepts defined by the Oura adapter for source-specific results for which no established code is sufficiently precise."
* ^experimental = false
* ^caseSensitive = true
* ^content = #complete
* #oura-cardiovascular-age "Oura cardiovascular age" "The age-scaled figure Oura's proprietary cardiovascular-age algorithm derives from its own photoplethysmography features over the exact civil-day effective Period."
* #oura-readiness-score "Oura readiness score" "The bounded composite figure Oura's proprietary readiness algorithm reports for the exact civil-day effective Period."

ValueSet: OuraMeasurementVS
Id: oura-measurement
Title: "Oura Measurement"
Description: "Measurement concepts defined by the Oura adapter for its source-specific profiles."
* ^experimental = false
* include codes from system OuraMeasurementCS

Invariant: oura-cardiovascular-age-value-domain-1
Description: "A populated Oura Cardiovascular Age value is >= 18, <= 100."
Expression: "value.empty() or (value.ofType(Quantity).value >= 18 and value.ofType(Quantity).value <= 100)"
Severity: #error

Profile: OuraCardiovascularAge
Parent: GroveMobileObservation
Id: oura-cardiovascular-age
Title: "Oura Cardiovascular Age"
Description: "Oura's proprietary cardiovascular-age figure over a civil-day effective Period, reported on an age scale in UCUM years. It is a vendor score expressed in years, not a chronological age and not a vascular assessment. It is deliberately a separate measurement from the Withings vascular age: the two are undisclosed algorithms over different inputs, so a shared code would fabricate a comparability neither vendor defines."
* obeys oura-cardiovascular-age-value-domain-1
* code = OuraMeasurementCS#oura-cardiovascular-age
* code from OuraMeasurementVS (required)
* effective[x] only Period
* effectivePeriod.end 1..1 MS
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #a (exactly)
* valueQuantity.value ^minValueDecimal = 18
* valueQuantity.value ^maxValueDecimal = 100

Profile: OuraReadinessScore
Parent: GroveMobileObservation
Id: oura-readiness-score
Title: "Oura Readiness Score"
Description: "Oura's proprietary daily readiness figure over a civil-day effective Period. The vendor publishes no physical unit for it and it measures no observable quantity, so it carries the dimensionless UCUM {score} annotation rather than an invented unit, and the profile description is the only statement of its scale. It is a vendor composite, not a physiological measurement, and nothing about the inputs, weighting, or comparability across people or firmware versions is asserted."
* code = OuraMeasurementCS#oura-readiness-score
* code from OuraMeasurementVS (required)
* effective[x] only Period
* effectivePeriod.end 1..1 MS
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #{score} (exactly)

Instance: OuraCardiovascularAgeExample
InstanceOf: OuraCardiovascularAge
Usage: #example
Title: "Oura Cardiovascular Age Example"
Description: "A conformant Oura Cardiovascular Age instance."
* meta.profile[+] = "https://grovealliance.org/fhir/oura/StructureDefinition/oura-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:8sShnFJZdY3lig52cRyVwGQLRYrAzEnFYBdZvsebuhA"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:fWfV53Bqz3Gw7mN6Mxkwzyv2Kfxvc5BHhAAdtLV8YH0"
* status = #final
* code = OuraMeasurementCS#oura-cardiovascular-age "Oura cardiovascular age"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #oura
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #oura/daily_cardiovascular_age
* subject = Reference(OuraPatientExample)
* effectivePeriod.start = "2026-08-19T00:00:00-07:00"
* effectivePeriod.end = "2026-08-20T00:00:00-07:00"
* valueQuantity = 38 'a' "years"

Instance: OuraReadinessScoreExample
InstanceOf: OuraReadinessScore
Usage: #example
Title: "Oura Readiness Score Example"
Description: "A conformant Oura Readiness Score instance."
* meta.profile[+] = "https://grovealliance.org/fhir/oura/StructureDefinition/oura-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:zFkZ_zsR-fbM6WdA58PerSheKlt8y9OnlsBikBxoZv4"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:5cNHOnzOZ-VCvKdCI9KjJmvcxgaQBTrRZQQD3620k40"
* status = #final
* code = OuraMeasurementCS#oura-readiness-score "Oura readiness score"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #oura
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #oura/daily_readiness
* subject = Reference(OuraPatientExample)
* effectivePeriod.start = "2026-08-19T00:00:00-07:00"
* effectivePeriod.end = "2026-08-20T00:00:00-07:00"
* valueQuantity = 78 '{score}' "score"

Invariant: oura-source-type-1
Description: "The Oura source type and one claimed semantic profile are a pair the adapter catalog admits."
Severity: #error
Expression: "meta.profile.exists((%resource.extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.ofType(code) & ' ' & replace('https://grovealliance.org/fhir/', '')) in ('oura/daily_activity mobile/StructureDefinition/grove-mobile-active-energy' | 'oura/sleep mobile/StructureDefinition/grove-mobile-deep-sleep-duration' | 'oura/daily_activity mobile/StructureDefinition/grove-mobile-distance' | 'oura/sleep mobile/StructureDefinition/grove-mobile-light-sleep-duration' | 'oura/daily_spo2 mobile/StructureDefinition/grove-mobile-oxygen-saturation-daily-average' | 'oura/sleep mobile/StructureDefinition/grove-mobile-rem-sleep-duration' | 'oura/sleep mobile/StructureDefinition/grove-mobile-respiratory-rate-average' | 'oura/sleep mobile/StructureDefinition/grove-mobile-sleep-awake-duration' | 'oura/sleep mobile/StructureDefinition/grove-mobile-sleep-duration' | 'oura/sleep mobile/StructureDefinition/grove-mobile-sleep-heart-rate' | 'oura/daily_activity mobile/StructureDefinition/grove-mobile-step-count' | 'oura/vO2_max mobile/StructureDefinition/grove-mobile-vo2-max' | 'oura/workout mobile/StructureDefinition/grove-mobile-workout' | 'oura/daily_cardiovascular_age oura/StructureDefinition/oura-cardiovascular-age' | 'oura/daily_readiness oura/StructureDefinition/oura-readiness-score'))"
