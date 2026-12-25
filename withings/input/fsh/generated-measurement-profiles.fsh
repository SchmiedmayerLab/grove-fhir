// GENERATED FILE. Edit catalog/measurement-catalog.json and run
// Scripts/render-measurement-profiles.py; do not edit by hand.
//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT

CodeSystem: WithingsMeasurementCS
Id: withings-measurement
Title: "Withings Measurement"
Description: "Measurement concepts defined by the Withings adapter for source-specific results for which no established code is sufficiently precise."
* ^experimental = false
* ^caseSensitive = true
* ^content = #complete
* #extracellular-water-mass "Extracellular water mass" "The mass of body water outside cells as estimated by bioelectrical impedance analysis."
* #intracellular-water-mass "Intracellular water mass" "The mass of body water inside cells as estimated by bioelectrical impedance analysis."
* #withings-ecg-classification "Withings ECG classification" "The result the Withings electrocardiogram algorithm gave for the recording taken at the Observation effective instant."
* #withings-nerve-health-score "Withings nerve health score" "The bounded figure Withings' proprietary nerve-health algorithm computes from electrochemical skin conductance at the feet, at the Observation effective instant."
* #withings-pulse-wave-velocity "Withings pulse wave velocity" "The aortic pulse-wave velocity Withings' proprietary scale algorithm estimates at the Observation effective instant, in metres per second."
* #withings-vascular-age "Withings vascular age" "The age-scaled figure Withings' proprietary vascular-age algorithm derives from its own pulse-wave velocity estimate, at the Observation effective instant."
* #withings-visceral-fat-index "Withings visceral fat index" "The bounded figure Withings' proprietary body-composition algorithm reports for abdominal visceral fat at the Observation effective instant."

ValueSet: WithingsMeasurementVS
Id: withings-measurement
Title: "Withings Measurement"
Description: "Measurement concepts defined by the Withings adapter for its source-specific profiles."
* ^experimental = false
* include codes from system WithingsMeasurementCS

CodeSystem: WithingsEcgClassificationCS
Id: withings-ecg-classification
Title: "Withings ECG Classification Result"
Description: "The closed result codes of the Withings ECG Classification measurement."
* ^experimental = false
* ^caseSensitive = true
* ^content = #complete
* ^copyright = "Withings originates the values and their names, which are used here only to identify source results for interoperability. The MIT license applies to Grove-authored definitions; it does not grant rights in that material."
* #0 "Negative" "The Withings atrial fibrillation result 0, which Withings documents as Negative. It concerns atrial fibrillation, not the recording as a whole."
* #1 "Positive" "The Withings atrial fibrillation result 1, which Withings documents as Positive. It concerns atrial fibrillation, not the recording as a whole."
* #2 "Inconclusive" "The Withings atrial fibrillation result 2, which Withings documents as Inconclusive."
* #3 "No signal" "The Withings atrial fibrillation result 3, which Withings documents as No signal."
* #4 "Other" "The Withings atrial fibrillation result 4, which Withings documents as Other. Withings documents no further meaning."
* #5 "Noise" "The Withings atrial fibrillation result 5, which Withings documents as Noise."
* #6 "Low Heart Rate" "The Withings atrial fibrillation result 6, which Withings documents as Low Heart Rate."
* #7 "High Heart Rate" "The Withings atrial fibrillation result 7, which Withings documents as High Heart Rate."
* #8 "Inconclusive US" "The Withings atrial fibrillation result 8, which Withings documents as Inconclusive US. Withings documents no further meaning."
* #9 "Negative normal HR" "The Withings atrial fibrillation result 9, which Withings documents as Negative normal HR."
* #10 "Negative high HR" "The Withings atrial fibrillation result 10, which Withings documents as Negative high HR."
* #11 "Positive normal HR" "The Withings atrial fibrillation result 11, which Withings documents as Positive normal HR."
* #12 "Positive high HR" "The Withings atrial fibrillation result 12, which Withings documents as Positive high HR."
* #13 "No Diagnosis" "The Withings atrial fibrillation result 13, which Withings documents as No Diagnosis. No result was calculated; it does not mean that nothing was found."

ValueSet: WithingsEcgClassificationVS
Id: withings-ecg-classification
Title: "Withings ECG Classification Result"
Description: "Every admitted result code of the Withings ECG Classification measurement."
* ^experimental = false
* include codes from system WithingsEcgClassificationCS

Invariant: withings-body-fat-mass-value-domain-1
Description: "A populated Body Fat Mass value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: WithingsBodyFatMass
Parent: GroveMobileObservation
Id: withings-body-fat-mass
Title: "Body Fat Mass"
Description: "Absolute fat mass computed by a body-composition scale, normalized to UCUM kilograms. Distinct from body-fat percentage; only Withings evidences an absolute fat-mass output, so the profile is provider-scoped."
* obeys withings-body-fat-mass-value-domain-1
* code = $loinc#73708-0
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #kg (exactly)
* valueQuantity.value ^minValueDecimal = 0

Invariant: withings-corrected-qt-interval-value-domain-1
Description: "A populated Corrected QT Interval value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: WithingsCorrectedQtInterval
Parent: GroveMobileObservation
Id: withings-corrected-qt-interval
Title: "Corrected QT Interval"
Description: "The rate-corrected QT interval a Withings device reports alongside its own electrocardiogram, normalized to UCUM milliseconds. Only Withings reports the correction as a discrete measure, so the profile is provider-scoped. The interval is the vendor algorithm's reading of its own recording; no rhythm interpretation, repolarization finding, or diagnosis is asserted, and the correction formula the vendor applied is not published, so the value is not interchangeable with a QTc read from a clinical twelve-lead electrocardiogram."
* obeys withings-corrected-qt-interval-value-domain-1
* code = $loinc#8636-3
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #ms (exactly)
* valueQuantity.value ^minValueDecimal = 0

Invariant: withings-extracellular-water-mass-value-domain-1
Description: "A populated Extracellular Water Mass value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: WithingsExtracellularWaterMass
Parent: GroveMobileObservation
Id: withings-extracellular-water-mass
Title: "Extracellular Water Mass"
Description: "Mass of extracellular body water estimated by bioelectrical impedance, normalized to UCUM kilograms. Only Withings evidences the compartmentalized value, so the profile is provider-scoped and is distinct from total body-water mass."
* obeys withings-extracellular-water-mass-value-domain-1
* code = WithingsMeasurementCS#extracellular-water-mass
* code from WithingsMeasurementVS (required)
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #kg (exactly)
* valueQuantity.value ^minValueDecimal = 0

Invariant: withings-intracellular-water-mass-value-domain-1
Description: "A populated Intracellular Water Mass value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: WithingsIntracellularWaterMass
Parent: GroveMobileObservation
Id: withings-intracellular-water-mass
Title: "Intracellular Water Mass"
Description: "Mass of intracellular body water estimated by bioelectrical impedance, normalized to UCUM kilograms. Only Withings evidences the compartmentalized value, so the profile is provider-scoped and is distinct from total body-water mass."
* obeys withings-intracellular-water-mass-value-domain-1
* code = WithingsMeasurementCS#intracellular-water-mass
* code from WithingsMeasurementVS (required)
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #kg (exactly)
* valueQuantity.value ^minValueDecimal = 0

Invariant: withings-muscle-mass-value-domain-1
Description: "A populated Muscle Mass value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: WithingsMuscleMass
Parent: GroveMobileObservation
Id: withings-muscle-mass
Title: "Muscle Mass"
Description: "A Withings-specific whole-body muscle mass calculated by bioimpedance analysis, normalized to UCUM kilograms. It is distinct from lean body mass (which additionally includes bone, water, and organ mass) and is not folded into that shared measurement."
* obeys withings-muscle-mass-value-domain-1
* code = $loinc#73964-9
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #kg (exactly)
* valueQuantity.value ^minValueDecimal = 0

Invariant: withings-pr-interval-value-domain-1
Description: "A populated PR Interval value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: WithingsPrInterval
Parent: GroveMobileObservation
Id: withings-pr-interval
Title: "PR Interval"
Description: "The PR interval a Withings device measures from its own electrocardiogram, normalized to UCUM milliseconds. Only Withings reports it as a discrete measure, so the profile is provider-scoped. The interval is the vendor algorithm's reading of its own recording; no conduction finding, rhythm interpretation, or diagnosis is asserted."
* obeys withings-pr-interval-value-domain-1
* code = $loinc#8625-6
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #ms (exactly)
* valueQuantity.value ^minValueDecimal = 0

Invariant: withings-qrs-duration-value-domain-1
Description: "A populated QRS Duration value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: WithingsQrsDuration
Parent: GroveMobileObservation
Id: withings-qrs-duration
Title: "QRS Duration"
Description: "The QRS complex duration a Withings device measures from its own electrocardiogram, normalized to UCUM milliseconds. Only Withings reports it as a discrete measure, so the profile is provider-scoped. The interval is the vendor algorithm's reading of its own recording; no conduction finding, rhythm interpretation, or diagnosis is asserted."
* obeys withings-qrs-duration-value-domain-1
* code = $loinc#8633-0
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #ms (exactly)
* valueQuantity.value ^minValueDecimal = 0

Invariant: withings-qt-interval-value-domain-1
Description: "A populated QT Interval value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: WithingsQtInterval
Parent: GroveMobileObservation
Id: withings-qt-interval
Title: "QT Interval"
Description: "The uncorrected QT interval a Withings device measures from its own electrocardiogram, normalized to UCUM milliseconds. Only Withings reports it as a discrete measure, so the profile is provider-scoped. The interval is the vendor algorithm's reading of its own recording; no repolarization finding, rhythm interpretation, or diagnosis is asserted, and the rate correction is a separate measurement."
* obeys withings-qt-interval-value-domain-1
* code = $loinc#8634-8
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #ms (exactly)
* valueQuantity.value ^minValueDecimal = 0

Profile: WithingsEcgClassification
Parent: GroveMobileObservation
Id: withings-ecg-classification
Title: "Withings ECG Classification"
Description: "The result of the Withings algorithm that checks an electrocardiogram for atrial fibrillation, as Withings measure type 130 reports it. The Withings reference names type 130 the atrial fibrillation result. It is read as an electrocardiogram result, because the Heart v2 service documents the same values for its electrocardiogram recordings. Withings delivers the result without the recording, so the Observation stands alone. The value is the exact Withings result, and the method names the Withings algorithm: it is not the HealthKit ECG classification and not a diagnosis."
* code = WithingsMeasurementCS#withings-ecg-classification
* code from WithingsMeasurementVS (required)
* effective[x] only dateTime
* method 1..1 MS
* method = https://grovealliance.org/fhir/withings/CodeSystem/withings-algorithm#ecg-atrial-fibrillation
* value[x] only CodeableConcept
* valueCodeableConcept 1..1 MS
* valueCodeableConcept from WithingsEcgClassificationVS (required)

Profile: WithingsNerveHealthScore
Parent: GroveMobileObservation
Id: withings-nerve-health-score
Title: "Withings Nerve Health Score"
Description: "Withings meastype 167: the vendor's nerve-health figure, computed by an undisclosed algorithm from electrochemical skin conductance measured at the feet. The vendor publishes no physical unit for it, so it carries the dimensionless UCUM {score} annotation rather than an invented unit or the conductance it derives from, and the profile description is the only statement of its scale. Withings positions the figure as small-fiber-neuropathy screening, so it is deliberately coded from the providers code system: it is a vendor screening figure and never a neuropathy finding or a diagnosis."
* code = WithingsMeasurementCS#withings-nerve-health-score
* code from WithingsMeasurementVS (required)
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #{score} (exactly)

Invariant: withings-pulse-wave-velocity-value-domain-1
Description: "A populated Withings Pulse Wave Velocity value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: WithingsPulseWaveVelocity
Parent: GroveMobileObservation
Id: withings-pulse-wave-velocity
Title: "Withings Pulse Wave Velocity"
Description: "Withings meastype 91: the vendor's aortic pulse-wave velocity estimate, produced by an undisclosed single-vendor scale algorithm and normalized to UCUM metres per second. It is deliberately coded from the providers code system rather than a shared arterial-stiffness code, because no second source evidences it and the estimate is not interchangeable with a tonometric pulse-wave velocity measured in clinic. It is a wellness estimate and never an arterial-stiffness diagnosis."
* obeys withings-pulse-wave-velocity-value-domain-1
* code = WithingsMeasurementCS#withings-pulse-wave-velocity
* code from WithingsMeasurementVS (required)
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #m/s (exactly)
* valueQuantity.value ^minValueDecimal = 0

Invariant: withings-vascular-age-value-domain-1
Description: "A populated Withings Vascular Age value is >= 0."
Expression: "value.empty() or (value.ofType(Quantity).value >= 0)"
Severity: #error

Profile: WithingsVascularAge
Parent: GroveMobileObservation
Id: withings-vascular-age
Title: "Withings Vascular Age"
Description: "Withings meastype 155: the vendor's vascular-age figure, derived by an undisclosed algorithm from the pulse-wave velocity the same scale estimates, and reported on an age scale in UCUM years. It is a vendor score expressed in years, not a chronological age and not a vascular assessment. It is deliberately a separate measurement from the Oura cardiovascular age: the two are undisclosed algorithms over different inputs, so a shared code would fabricate a comparability neither vendor defines."
* obeys withings-vascular-age-value-domain-1
* code = WithingsMeasurementCS#withings-vascular-age
* code from WithingsMeasurementVS (required)
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #a (exactly)
* valueQuantity.value ^minValueDecimal = 0

Profile: WithingsVisceralFatIndex
Parent: GroveMobileObservation
Id: withings-visceral-fat-index
Title: "Withings Visceral Fat Index"
Description: "Withings meastype 170: the vendor's visceral-fat figure, which the API returns without a unit. It is a bounded rating on the vendor's own scale rather than a mass or an area, so it carries the dimensionless UCUM {score} annotation instead of an invented mass or area unit, and it is kept apart from every shared body-composition measurement. The profile description is the only statement of its scale, and no comparability with another vendor's visceral-fat figure is asserted."
* code = WithingsMeasurementCS#withings-visceral-fat-index
* code from WithingsMeasurementVS (required)
* effective[x] only dateTime
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.comparator 0..0
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #{score} (exactly)

Instance: WithingsBodyFatMassExample
InstanceOf: WithingsBodyFatMass
Usage: #example
Title: "Body Fat Mass Example"
Description: "A conformant Body Fat Mass instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:TkyNES3JU58CXdkFv3g052Ptk9f0y2vh7SoNNMJTc3Q"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:fFBR5DVlmkm7Sjxf3P4rl8RCb8tlzMUaIkVo5rSMm-s"
* status = #final
* code = $loinc#73708-0 "Body fat [Mass] Calculated"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:8
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 16.4 'kg'

Instance: WithingsCorrectedQtIntervalExample
InstanceOf: WithingsCorrectedQtInterval
Usage: #example
Title: "Corrected QT Interval Example"
Description: "A conformant Corrected QT Interval instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:WMaSKgHnId5UOQJuFIxSazsVElJSVmu72UEfiYGe8gI"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:XOxGI-xcUMM5voPowZTkx2PX1A4y2ifVv-_8YwTf47A"
* status = #final
* code = $loinc#8636-3 "Q-T interval corrected"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:138
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 410 'ms'

Instance: WithingsExtracellularWaterMassExample
InstanceOf: WithingsExtracellularWaterMass
Usage: #example
Title: "Extracellular Water Mass Example"
Description: "A conformant Extracellular Water Mass instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:Nhn8CU_e1Zer_6zoXTOAgEUCebbn_ov9fwBjmpztQY8"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:w0KTlDF0JiuXoE_2M_5kP6nAIpVfvzxyhXyjvb_lX_M"
* status = #final
* code = WithingsMeasurementCS#extracellular-water-mass "Extracellular water mass"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:168
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 17 'kg'

Instance: WithingsIntracellularWaterMassExample
InstanceOf: WithingsIntracellularWaterMass
Usage: #example
Title: "Intracellular Water Mass Example"
Description: "A conformant Intracellular Water Mass instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:gavUzjBX9hmpNAB5SMDBn7XyvciSOxAz26EAbulJgL4"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:AKI8XqcOMDf0ncUr0bgBCLyt6kEq6ljJKGRrOQpfZNU"
* status = #final
* code = WithingsMeasurementCS#intracellular-water-mass "Intracellular water mass"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:169
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 25 'kg'

Instance: WithingsMuscleMassExample
InstanceOf: WithingsMuscleMass
Usage: #example
Title: "Muscle Mass Example"
Description: "A conformant Muscle Mass instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:YLdklFxeyq_NLhrm6ZVP6nEsuMjBvmu5hLFqr7WH0Yo"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:MgrmyEZm5ldDMaECHjbeceFz4l1Y3aLvr4P5Pajlvcg"
* status = #final
* code = $loinc#73964-9 "Body muscle mass Calculated"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:76
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 31.5 'kg'

Instance: WithingsPrIntervalExample
InstanceOf: WithingsPrInterval
Usage: #example
Title: "PR Interval Example"
Description: "A conformant PR Interval instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:lnppWuFmJBhgjq0DUXp5KM6ilIa4sdDPoUz8kv2vrQY"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:AjGshlBD8Qri6p8fvHxVSrrOyY3SjFVmR5gYqsYV3NI"
* status = #final
* code = $loinc#8625-6 "P-R Interval"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:136
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 160 'ms'

Instance: WithingsQrsDurationExample
InstanceOf: WithingsQrsDuration
Usage: #example
Title: "QRS Duration Example"
Description: "A conformant QRS Duration instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:9bkUpbLtSsgsZrANfMMk_rVckr6HgSxSZL8zoYUuTjo"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:If8ncupWsxxjP-74b9qh6uOhhx9w79ZNNuPi1aicoJs"
* status = #final
* code = $loinc#8633-0 "QRS duration"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:135
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 92 'ms'

Instance: WithingsQtIntervalExample
InstanceOf: WithingsQtInterval
Usage: #example
Title: "QT Interval Example"
Description: "A conformant QT Interval instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:TMTHUBbcT3uGtf0ZSN8S-KpYSS6yHnVYeg3_z6mzfV8"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:vyos6VSIj0RWwHDfY4EaNgynRDFgQ5QypHYodq-pyNc"
* status = #final
* code = $loinc#8634-8 "Q-T interval"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:137
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 390 'ms'

Instance: WithingsEcgClassificationExample
InstanceOf: WithingsEcgClassification
Usage: #example
Title: "Withings ECG Classification Example"
Description: "A conformant Withings ECG Classification instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:1q01YtK6NJo6dkbhP2iC1ofO3Gj6wsi563uH4Iop28c"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:BWJACtqAE8WEPTZlOY3-_Dfu1NFUFMQfbuY7BDki29w"
* status = #final
* code = WithingsMeasurementCS#withings-ecg-classification "Withings ECG classification"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:130
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* method = https://grovealliance.org/fhir/withings/CodeSystem/withings-algorithm#ecg-atrial-fibrillation "Withings ECG atrial fibrillation algorithm"
* valueCodeableConcept = WithingsEcgClassificationCS#0

Instance: WithingsNerveHealthScoreExample
InstanceOf: WithingsNerveHealthScore
Usage: #example
Title: "Withings Nerve Health Score Example"
Description: "A conformant Withings Nerve Health Score instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:Rsi77UelojdX6DczUGLUC8E4ROLEFpTos7su57pd6x4"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:2K_AIRAzgaGivadqS4eIypzpp_UtfxKbvIrJ-DkJSLA"
* status = #final
* code = WithingsMeasurementCS#withings-nerve-health-score "Withings nerve health score"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:167
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 80 '{score}' "score"

Instance: WithingsPulseWaveVelocityExample
InstanceOf: WithingsPulseWaveVelocity
Usage: #example
Title: "Withings Pulse Wave Velocity Example"
Description: "A conformant Withings Pulse Wave Velocity instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:tthXDXIsGvTRnoIEQKhRXtmvKV1fFFL4H748Iuk7go8"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:V1wm33rLbeJ4OmqplItZNu3lqj5PWY3FfYvjXb3O24U"
* status = #final
* code = WithingsMeasurementCS#withings-pulse-wave-velocity "Withings pulse wave velocity"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:91
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 7.5 'm/s'

Instance: WithingsVascularAgeExample
InstanceOf: WithingsVascularAge
Usage: #example
Title: "Withings Vascular Age Example"
Description: "A conformant Withings Vascular Age instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:rQQgVI9MRynajmjVuAM61ZOh8wZSP1t3LmTNSw5yMu0"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:NS29R6m0YYpIT7dj-dPs1o1VNhGGOhBWaqVrrjXkpjE"
* status = #final
* code = WithingsMeasurementCS#withings-vascular-age "Withings vascular age"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:155
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 45 'a' "years"

Instance: WithingsVisceralFatIndexExample
InstanceOf: WithingsVisceralFatIndex
Usage: #example
Title: "Withings Visceral Fat Index Example"
Description: "A conformant Withings Visceral Fat Index instance."
* meta.profile[+] = "https://grovealliance.org/fhir/withings/StructureDefinition/withings-observation"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:eZBJKERP7XdZInsisD3unE3bkvn6MGFE31A6IspAGOQ"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:EcP-qvAGOeY0D3w9W2yncTSiGMNZ9MXTM9ixqjEwOaA"
* status = #final
* code = WithingsMeasurementCS#withings-visceral-fat-index "Withings visceral fat index"
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider"
* extension[=].valueCode = #withings
* extension[+].url = "https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type"
* extension[=].valueCode = #withings/getmeas:170
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 8 '{score}' "score"

Invariant: withings-source-type-1
Description: "The Withings source type and one claimed semantic profile are a pair the adapter catalog admits."
Severity: #error
Expression: "meta.profile.exists((%resource.extension('https://grovealliance.org/fhir/providers/StructureDefinition/provider-source-type').value.ofType(code) & ' ' & replace('https://grovealliance.org/fhir/', '')) in ('withings/getactivity:calories mobile/StructureDefinition/grove-mobile-active-energy' | 'withings/getmeas:9+10 mobile/StructureDefinition/grove-mobile-blood-pressure' | 'withings/getmeas:6 mobile/StructureDefinition/grove-mobile-body-fat-percentage' | 'withings/getmeas:4 mobile/StructureDefinition/grove-mobile-body-height' | 'withings/getmeas:71 mobile/StructureDefinition/grove-mobile-body-temperature' | 'withings/getmeas:77 mobile/StructureDefinition/grove-mobile-body-water-mass' | 'withings/getmeas:1 mobile/StructureDefinition/grove-mobile-body-weight' | 'withings/getmeas:88 mobile/StructureDefinition/grove-mobile-bone-mass' | 'withings/getsummary:deepsleepduration mobile/StructureDefinition/grove-mobile-deep-sleep-duration' | 'withings/getactivity:distance mobile/StructureDefinition/grove-mobile-distance' | 'withings/getmeas:11 mobile/StructureDefinition/grove-mobile-heart-rate' | 'withings/getmeas:5 mobile/StructureDefinition/grove-mobile-lean-body-mass' | 'withings/getsummary:lightsleepduration mobile/StructureDefinition/grove-mobile-light-sleep-duration' | 'withings/getmeas:54 mobile/StructureDefinition/grove-mobile-oxygen-saturation' | 'withings/getsummary:remsleepduration mobile/StructureDefinition/grove-mobile-rem-sleep-duration' | 'withings/getsummary:rr_average mobile/StructureDefinition/grove-mobile-respiratory-rate-average' | 'withings/getmeas:73 mobile/StructureDefinition/grove-mobile-skin-temperature' | 'withings/getsummary:wakeupduration mobile/StructureDefinition/grove-mobile-sleep-awake-duration' | 'withings/getsummary:hr_average mobile/StructureDefinition/grove-mobile-sleep-heart-rate' | 'withings/getactivity:steps mobile/StructureDefinition/grove-mobile-step-count' | 'withings/getmeas:123 mobile/StructureDefinition/grove-mobile-vo2-max' | 'withings/getworkouts:interval mobile/StructureDefinition/grove-mobile-workout' | 'withings/getmeas:8 withings/StructureDefinition/withings-body-fat-mass' | 'withings/getmeas:138 withings/StructureDefinition/withings-corrected-qt-interval' | 'withings/getmeas:130 withings/StructureDefinition/withings-ecg-classification' | 'withings/getmeas:168 withings/StructureDefinition/withings-extracellular-water-mass' | 'withings/getmeas:169 withings/StructureDefinition/withings-intracellular-water-mass' | 'withings/getmeas:76 withings/StructureDefinition/withings-muscle-mass' | 'withings/getmeas:167 withings/StructureDefinition/withings-nerve-health-score' | 'withings/getmeas:136 withings/StructureDefinition/withings-pr-interval' | 'withings/getmeas:91 withings/StructureDefinition/withings-pulse-wave-velocity' | 'withings/getmeas:135 withings/StructureDefinition/withings-qrs-duration' | 'withings/getmeas:137 withings/StructureDefinition/withings-qt-interval' | 'withings/getmeas:155 withings/StructureDefinition/withings-vascular-age' | 'withings/getmeas:170 withings/StructureDefinition/withings-visceral-fat-index'))"
