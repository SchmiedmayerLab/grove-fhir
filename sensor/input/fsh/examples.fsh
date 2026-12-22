//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Instance: GroveSensorPatientExample
InstanceOf: Patient
Usage: #example
Title: "Grove Sensor Example Participant"
Description: "The participant referenced by the waveform examples."
* identifier.system = "https://study.example.org/fhir/identifiers/participant"
* identifier.value = "sensor-participant-001"

Instance: GroveSensorDeviceExample
InstanceOf: GroveRecordingDevice
Usage: #example
Title: "Grove Sensor Example Device"
Description: "A content snapshot of the physical sensor that captured the examples. Its device-snapshot identifier is its content key; a governed stable per-unit token also gives it a recording-device unit key."
* identifier[physicalUnit].system = "https://study.example.org/fhir/NamingSystem/grove-recording-device-v0/test-key/1"
* identifier[physicalUnit].value = "v0:test-key:1:3u6TBfv_KXfH_RaTMEOB2UOz_CkQ-sDZOSkdPN9O2Lc"
* identifier[snapshot].system = "https://study.example.org/fhir/NamingSystem/grove-device-snapshot-v0/test-key/1"
* identifier[snapshot].value = "v0:test-key:1:Ycdj8UUClQZew0ENaWl68eoDQfmbcaKnSbLvdkkX08Y"
* status = #active
* manufacturer = "Example Devices"
* modelNumber = "Wave 2"
* type.text = "Wearable sensor"

Instance: GroveSensorConverterExample
InstanceOf: GroveApplicationDevice
Usage: #example
Title: "Grove Sensor Example Converter"
Description: "The already-running application that transformed an already-obtained sensor recording into FHIR resources."
* status = #active
* identifier[applicationSnapshot].system = "https://study.example.org/fhir/NamingSystem/grove-device-snapshot-v0/test-key/1"
* identifier[applicationSnapshot].value = "v0:test-key:1:Mfy_0SdEAySPEcPEPoOrsiZHZRVVK_hU4KNm6J_Qblc"
* deviceName[applicationName].name = "Sensor Converter"
* deviceName[applicationName].type = #user-friendly-name

Instance: GroveSensorSampledDataExample
InstanceOf: GroveSensorSampledDataObservation
Usage: #example
Title: "Grove Sensor Sampled Plethysmogram"
Description: "A single-channel uniformly sampled waveform represented inline with typed source and output identities."
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-source-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:04vTNIPMpGMi4a1YXLaYvyXdqDeDdrpZZS5VeOJ_kfc"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-source-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:Gdb2GLAXza5bR3ahsrdqVHyCvtBCa_l3Qxt8WbvY4S0"
* status = #final
* code = $mdc#150452 "MDC_PULS_OXIM_PLETH"
* subject = Reference(GroveSensorPatientExample)
* effectivePeriod.start = "2026-08-20T10:30:00-07:00"
* effectivePeriod.end = "2026-08-20T10:30:00.050-07:00"
* valueSampledData.origin.value = 0
* valueSampledData.origin.system = $ucum
* valueSampledData.origin.code = #1
* valueSampledData.period = 10
* valueSampledData.dimensions = 1
* valueSampledData.data = "1 3 5 4 2 1"
* device = Reference(GroveSensorDeviceExample)

Instance: GroveSensorECGExample
InstanceOf: GroveSensorECGObservation
Usage: #example
Title: "Grove Sensor Lead I ECG"
Description: "A Lead I ECG channel using the ISO/IEEE 11073 MDC lead code, UCUM millivolts, and the same logical source-record identity as its native artifact."
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-source-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:LoDxoZVC20IZs7vodESEapjYVyoFVvimBgDvQJEbsn4"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-source-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:2CsQrfS-JuC6DoGFIUevA9SEvVf1cvWbxhqkxnf7tu4"
* status = #final
* subject = Reference(GroveSensorPatientExample)
* effectivePeriod.start = "2026-08-20T10:31:00-07:00"
* effectivePeriod.end = "2026-08-20T10:31:00.020-07:00"
* component[0].code = $mdc#131329 "MDC_ECG_ELEC_POTL_I"
* component[0].valueSampledData.origin.value = 0
* component[0].valueSampledData.origin.system = $ucum
* component[0].valueSampledData.origin.code = #mV
* component[0].valueSampledData.period = 5
* component[0].valueSampledData.dimensions = 1
* component[0].valueSampledData.data = "0.01 0.04 0.12 0.03 -0.01"
* device = Reference(GroveSensorDeviceExample)

Instance: GroveSensorECGPartsExample
InstanceOf: GroveSensorECGObservation
Usage: #example
Title: "Grove Sensor Lead I ECG in Parts"
Description: "A Lead I ECG whose sampling interval changes from 5 to 2 milliseconds while it runs. Each of its two parts is one component with its own period, and the effective Period runs from the first part's start to the last part's end."
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-source-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:BNYxMQqP2eQdNFcwV2dGW1Waf9CxnVZs8krKom8iDt8"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-source-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:gro-i9J7qLzV1wS6fOReRx8cm5UD4-Yv4uBzJTQb_-I"
* status = #final
* subject = Reference(GroveSensorPatientExample)
* effectivePeriod.start = "2026-08-20T10:32:00-07:00"
* effectivePeriod.end = "2026-08-20T10:32:00.024-07:00"
* component[0].modifierExtension[partPeriod].valuePeriod.start = "2026-08-20T10:32:00-07:00"
* component[0].modifierExtension[partPeriod].valuePeriod.end = "2026-08-20T10:32:00.015-07:00"
* component[0].code = $mdc#131329 "MDC_ECG_ELEC_POTL_I"
* component[0].valueSampledData.origin.value = 0
* component[0].valueSampledData.origin.system = $ucum
* component[0].valueSampledData.origin.code = #mV
* component[0].valueSampledData.period = 5
* component[0].valueSampledData.dimensions = 1
* component[0].valueSampledData.data = "0.01 0.04 0.12 0.03"
* component[1].modifierExtension[partPeriod].valuePeriod.start = "2026-08-20T10:32:00.020-07:00"
* component[1].modifierExtension[partPeriod].valuePeriod.end = "2026-08-20T10:32:00.024-07:00"
* component[1].code = $mdc#131329 "MDC_ECG_ELEC_POTL_I"
* component[1].valueSampledData.origin.value = 0
* component[1].valueSampledData.origin.system = $ucum
* component[1].valueSampledData.origin.code = #mV
* component[1].valueSampledData.period = 2
* component[1].valueSampledData.dimensions = 1
* component[1].valueSampledData.data = "-0.01 0.02 0.01"
* device = Reference(GroveSensorDeviceExample)

Instance: GroveSensorRecordingDocumentExample
InstanceOf: GroveSensorRecordingDocument
Usage: #example
Title: "Grove Native Sensor Recording"
Description: "A compact embedded native recording linked to the parsed ECG Observation and sharing its logical source-record identity."
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-source-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:LoDxoZVC20IZs7vodESEapjYVyoFVvimBgDvQJEbsn4"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-source-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:Jed7SZ6XUTODp1fmIy-w_D6ftt-jECzQwscAzOYCU3I"
* identifier[sourceArtifact].system = "https://study.example.org/fhir/NamingSystem/grove-source-artifact-v0/test-key/1"
* identifier[sourceArtifact].value = "v0:test-key:1:GoQCxPhPOHCKLE1stomWyG911JO0i1JzohK7Dy9nE4s"
* status = #current
* type = $loinc#11524-6 "EKG study"
* subject = Reference(GroveSensorPatientExample)
* date = "2026-08-20T17:31:01Z"
* author = Reference(GroveSensorDeviceExample)
* content.attachment.contentType = #application/json
* content.attachment.title = "Native ECG recording"
* content.attachment.data = "eyJsZWFkIjoiSSIsInVuaXQiOiJ1ViIsInNhbXBsZXMiOlsxMCw0MCwxMjAsMzAsLTEwXX0="
* content.attachment.size = 53
* content.attachment.hash = "oXwMobBXGCGxZ9coBgjYXhY29Dc="
* content.format = $payloadFormat#native-recording-json "Native Recording JSON"
* context.related = Reference(GroveSensorECGExample)

Instance: GroveSensorConversionProvenanceExample
InstanceOf: GroveSensorConversionProvenance
Usage: #example
Title: "Grove Sensor Conversion Provenance"
Description: "The source-neutral conversion Provenance of one record: it targets both the structured ECG and its native Recording Document, and repeats its record-version key in grove-record-version."
* extension[recordVersion].valueIdentifier.type = $groveIdentifierRole#record-version "Record version"
* extension[recordVersion].valueIdentifier.system = "https://study.example.org/fhir/NamingSystem/grove-record-version-v0/test-key/1"
* extension[recordVersion].valueIdentifier.value = "v0:test-key:1:N_va5_IaE-mWPMJUYZJLaVND5hr0op5k2TqddLdGUUg"
* target[0] = Reference(GroveSensorECGExample)
* target[0].display = "Lead I ECG"
* target[1] = Reference(GroveSensorRecordingDocumentExample)
* target[1].display = "Native ECG recording"
* occurredDateTime = "2026-08-20T17:31:00Z"
* recorded = "2026-08-20T17:31:01Z"
* activity = $recordLifecycleEvent#transform "Transform/Translate Record Lifecycle Event"
* agent[assembler].type = $provenanceParticipantType#assembler
* agent[assembler].who = Reference(GroveSensorConverterExample)
* entity.role = #source
* entity.what.identifier.type = $groveIdentifierRole#source-record "Source record"
* entity.what.identifier.system = "https://study.example.org/fhir/NamingSystem/grove-source-record-v0/test-key/1"
* entity.what.identifier.value = "v0:test-key:1:LoDxoZVC20IZs7vodESEapjYVyoFVvimBgDvQJEbsn4"
