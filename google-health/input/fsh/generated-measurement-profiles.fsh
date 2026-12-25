// GENERATED FILE. Edit catalog/measurement-catalog.json and run
// Scripts/render-measurement-profiles.py; do not edit by hand.
//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT

CodeSystem: GoogleHealthMeasurementCS
Id: google-health-measurement
Title: "Google Health Measurement"
Description: "Measurement concepts defined by the Google Health adapter for source-specific results for which no established code is sufficiently precise."
* ^experimental = false
* ^caseSensitive = true
* ^content = #complete
* #resting-heart-rate-daily-average "Resting heart rate daily average" "The mean resting heart-rate estimate reported for the exact civil-day Period."

ValueSet: GoogleHealthMeasurementVS
Id: google-health-measurement
Title: "Google Health Measurement"
Description: "Measurement concepts defined by the Google Health adapter for its source-specific profiles."
* ^experimental = false
* include codes from system GoogleHealthMeasurementCS

Invariant: google-health-daily-resting-heart-rate-value-domain-1
Description: "A populated Resting Heart Rate Daily Average value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: GoogleHealthDailyRestingHeartRate
Parent: GroveMobileObservation
Id: google-health-daily-resting-heart-rate
Title: "Resting Heart Rate Daily Average"
Description: "A source-supplied mean resting heart rate over an exact civil-day Period, normalized to UCUM beats per minute. It is an aggregate estimate and is never substituted for a point RestingHeartRateRecord or HealthKit resting-heart-rate sample."
* obeys google-health-daily-resting-heart-rate-value-domain-1
* code = GoogleHealthMeasurementCS#resting-heart-rate-daily-average
* code from GoogleHealthMeasurementVS (required)
* effective[x] only Period
* effectivePeriod.end 1..1 MS
* method 1..1 MS
* method = https://grovealliance.org/fhir/mobile/CodeSystem/grove-aggregation-method#daily-mean
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #/min (exactly)
* valueQuantity.value ^minValueDecimal = 0

Instance: GoogleHealthDailyRestingHeartRateExample
InstanceOf: GoogleHealthDailyRestingHeartRate
Usage: #example
Title: "Resting Heart Rate Daily Average Example"
Description: "A conformant Resting Heart Rate Daily Average instance."
* meta.profile[+] = "https://grovealliance.org/fhir/google-health/StructureDefinition/google-health-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:1I4v57KhXYGzWzHX6u0GYnukIfxEbIfPwISdhS-Amro"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:qNO8qqvIfYQJKubQUImEfhtCCmhck9yd9FKNf7T0RLM"
* status = #final
* code = GoogleHealthMeasurementCS#resting-heart-rate-daily-average "Resting heart rate daily average"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #google-health-api
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #google-health-api/daily-resting-heart-rate
* subject = Reference(GoogleHealthPatientExample)
* effectivePeriod.start = "2026-08-19T00:00:00-07:00"
* effectivePeriod.end = "2026-08-20T00:00:00-07:00"
* method = https://grovealliance.org/fhir/mobile/CodeSystem/grove-aggregation-method#daily-mean "Daily mean"
* valueQuantity = 58 '/min' "beats/minute"

Invariant: google-health-source-type-1
Description: "The Google Health source type and one claimed semantic profile are a pair the adapter catalog admits."
Severity: #error
Expression: "meta.profile.exists((%resource.extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.ofType(code) & ' ' & replace('https://grovealliance.org/fhir/', '')) in ('google-health-api/daily-resting-heart-rate google-health/StructureDefinition/google-health-daily-resting-heart-rate' | 'google-health-api/active-energy-burned mobile/StructureDefinition/grove-mobile-active-energy' | 'google-health-api/basal-energy-burned mobile/StructureDefinition/grove-mobile-basal-energy' | 'google-health-api/blood-glucose mobile/StructureDefinition/grove-mobile-blood-glucose-unspecified-specimen' | 'google-health-api/body-fat mobile/StructureDefinition/grove-mobile-body-fat-percentage' | 'google-health-api/height mobile/StructureDefinition/grove-mobile-body-height' | 'google-health-api/core-body-temperature mobile/StructureDefinition/grove-mobile-body-temperature' | 'google-health-api/weight mobile/StructureDefinition/grove-mobile-body-weight' | 'google-health-api/sleep mobile/StructureDefinition/grove-mobile-deep-sleep-duration' | 'google-health-api/distance mobile/StructureDefinition/grove-mobile-distance' | 'google-health-api/floors mobile/StructureDefinition/grove-mobile-flights-climbed' | 'google-health-api/heart-rate-variability mobile/StructureDefinition/grove-mobile-heart-rate-variability-rmssd' | 'google-health-api/heart-rate-variability mobile/StructureDefinition/grove-mobile-heart-rate-variability-sdnn' | 'google-health-api/sleep mobile/StructureDefinition/grove-mobile-light-sleep-duration' | 'google-health-api/daily-oxygen-saturation mobile/StructureDefinition/grove-mobile-oxygen-saturation-daily-average' | 'google-health-api/sleep mobile/StructureDefinition/grove-mobile-rem-sleep-duration' | 'google-health-api/daily-respiratory-rate mobile/StructureDefinition/grove-mobile-respiratory-rate-average' | 'google-health-api/sleep mobile/StructureDefinition/grove-mobile-sleep-awake-duration' | 'google-health-api/sleep mobile/StructureDefinition/grove-mobile-sleep-duration' | 'google-health-api/steps mobile/StructureDefinition/grove-mobile-step-count' | 'google-health-api/vo2-max mobile/StructureDefinition/grove-mobile-vo2-max' | 'google-health-api/exercise mobile/StructureDefinition/grove-mobile-workout'))"
