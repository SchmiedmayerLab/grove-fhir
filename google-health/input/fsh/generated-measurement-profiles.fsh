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

Profile: GoogleHealthDailyRestingHeartRate
Parent: GroveMobileObservation
Id: google-health-daily-resting-heart-rate
Title: "Resting Heart Rate Daily Average"
Description: "A source-supplied mean resting heart rate over an exact civil-day Period, normalized to UCUM beats per minute. It is an aggregate estimate and is never substituted for a point RestingHeartRateRecord or HealthKit resting-heart-rate sample."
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
* code = GoogleHealthMeasurementCS#resting-heart-rate-daily-average
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #google-health-api
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #google-health-api/daily-resting-heart-rate
* subject = Reference(GoogleHealthPatientExample)
* effectivePeriod.start = "2026-08-19T00:00:00-07:00"
* effectivePeriod.end = "2026-08-20T00:00:00-07:00"
* valueQuantity = 58 '/min' "beats/minute"

Invariant: google-health-source-type-1
Description: "The Google Health source type is one the adapter catalog admits for the claimed semantic profile."
Severity: #error
Expression: "(meta.profile.where($this = 'https://grovealliance.org/fhir/google-health/StructureDefinition/google-health-daily-resting-heart-rate').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/daily-resting-heart-rate').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-active-energy').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/active-energy-burned').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-basal-energy').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/basal-energy-burned').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-blood-glucose-unspecified-specimen').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/blood-glucose').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-body-fat-percentage').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/body-fat').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-body-height').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/height').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-body-temperature').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/core-body-temperature').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-body-weight').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/weight').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-deep-sleep-duration').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/sleep').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-distance').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/distance').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-flights-climbed').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/floors').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-heart-rate-variability-rmssd').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/heart-rate-variability').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-heart-rate-variability-sdnn').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/heart-rate-variability').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-light-sleep-duration').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/sleep').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-oxygen-saturation-daily-average').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/daily-oxygen-saturation').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-rem-sleep-duration').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/sleep').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-respiratory-rate-average').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/daily-respiratory-rate').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-sleep-awake-duration').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/sleep').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-sleep-duration').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/sleep').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-step-count').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/steps').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-vo2-max').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/vo2-max').exists()) and (meta.profile.where($this = 'https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-workout').exists() implies extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.where($this = 'google-health-api/exercise').exists())"
