//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Instance: WithingsPatientExample
InstanceOf: Patient
Usage: #example
Title: "Withings Example Participant"
Description: "The Patient referenced by the Withings adapter examples."
* identifier.system = "https://study.example.org/fhir/identifiers/participant"
* identifier.value = "participant-connected-001"

Instance: WithingsApplicationExample
InstanceOf: GroveApplicationDevice
Usage: #example
Title: "Withings Converter Snapshot"
Description: "The immutable content snapshot of the application that converted one already-obtained Withings record."
* identifier[applicationSnapshot].system = "https://study.example.org/fhir/NamingSystem/grove-device-snapshot-v0/test-key/1"
* identifier[applicationSnapshot].value = "v0:test-key:1:flgbXqrmDlbQSg82DzevaW6yuu_H7vtDrcOrAHpZxRU"
* status = #active
* deviceName[applicationName].name = "Withings Provider Mapper"
* deviceName[applicationName].type = #user-friendly-name

Instance: WithingsBodyWeightExample
InstanceOf: WithingsObservation
Usage: #example
Title: "Withings Body Weight"
Description: "An already-obtained Withings weight measurement conforming to both the Withings lineage profile and the shared body-weight profile."
* meta.profile[+] = "https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-body-weight"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:L5Ek2JKC-O4DREmnMiqEqShmySy_IAbA9FAmBnZiPvs"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:o1JFl3RamhVtTNUEAxW6NaBt6DyJdnqmXWuEuZqgw8g"
* status = #final
* category = http://terminology.hl7.org/CodeSystem/observation-category#vital-signs "Vital Signs"
* code = $loinc#29463-7 "Body weight"
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-19T10:30:00-07:00"
* valueQuantity = 72.5 'kg' "kg"
* extension[providerSourceType].valueCode = #withings/getmeas:1

Instance: WithingsBloodPressureExample
InstanceOf: WithingsObservation
Usage: #example
Title: "Withings Grouped Blood Pressure"
Description: "One Withings measure group converted to one blood-pressure panel under the exact semantic and Withings lineage profiles."
* meta.profile[+] = "https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-blood-pressure"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:hLs7ljU3fw_38iQ8d8ZZYSwX0za7TE42EwXnhhf5iII"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:pQmb1oYp20fwShbyX9zldMlTaFAFcbhNbfxCnu_gL6Q"
* status = #final
* category = http://terminology.hl7.org/CodeSystem/observation-category#vital-signs "Vital Signs"
* code = http://loinc.org#85354-9 "Blood pressure panel with all children optional"
* subject = Reference(WithingsPatientExample)
* effectiveDateTime = "2026-08-20T07:45:00-07:00"
* effectiveDateTime.extension[timezone].valueCode = #America/Los_Angeles
* component[0].code = http://loinc.org#8480-6 "Systolic blood pressure"
* component[0].valueQuantity = 118 'mm[Hg]' "mmHg"
* component[1].code = http://loinc.org#8462-4 "Diastolic blood pressure"
* component[1].valueQuantity = 76 'mm[Hg]' "mmHg"
* extension[providerSourceType].valueCode = #withings/getmeas:9+10

Instance: WithingsBloodPressureProvenanceExample
InstanceOf: ProvidersConversionProvenance
Usage: #example
Title: "Withings Blood Pressure Conversion Provenance"
Description: "The one conversion Provenance of the record whose output is the grouped blood-pressure Observation."
* extension[recordVersion].valueIdentifier.type = $groveIdentifierRole#record-version "Record version"
* extension[recordVersion].valueIdentifier.system = "https://study.example.org/fhir/NamingSystem/grove-record-version-v0/test-key/1"
* extension[recordVersion].valueIdentifier.value = "v0:test-key:1:wYO3znHznprvS-u6OyI0fQs4KfIWUFDmK7Q4rTEOCaM"
* target = Reference(WithingsBloodPressureExample)
* occurredDateTime = "2026-08-20T17:00:00Z"
* recorded = "2026-08-20T17:00:01Z"
* agent[assembler].type = $provenanceParticipantType#assembler
* agent[assembler].who = Reference(WithingsApplicationExample)
* entity.role = #source
* entity.what.identifier.type = $groveIdentifierRole#source-record "Source record"
* entity.what.identifier.system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* entity.what.identifier.value = "v0:test-key:1:hLs7ljU3fw_38iQ8d8ZZYSwX0za7TE42EwXnhhf5iII"

Instance: WithingsWorkoutExample
InstanceOf: WithingsObservation
Usage: #example
Title: "Withings Workout"
Description: "An already-obtained Withings workout with the shared activity first and the exact provider type second."
* meta.profile[+] = "https://grovealliance.org/fhir/mobile/StructureDefinition/grove-mobile-workout"
* identifier[sourceRecord].system = "https://study.example.org/fhir/NamingSystem/grove-provider-record-v0/test-key/1"
* identifier[sourceRecord].value = "v0:test-key:1:rypPb_NFE1zPlHIHHGcAlpKxXoq0ADFe0-bw-2OBSE0"
* identifier[sourceOutput].system = "https://study.example.org/fhir/NamingSystem/grove-provider-output-v0/test-key/1"
* identifier[sourceOutput].value = "v0:test-key:1:6mkt561KBi-wPaHr21QcHcoQsWGYSCaPckVsiHaN8Wc"
* status = #final
* code = https://grovealliance.org/fhir/mobile/CodeSystem/grove-mobile-measurement#workout "Workout session"
* subject = Reference(WithingsPatientExample)
* effectivePeriod.start = "2026-08-20T07:00:00-07:00"
* effectivePeriod.end = "2026-08-20T07:45:00-07:00"
* valueCodeableConcept.coding[0] = https://grovealliance.org/fhir/mobile/CodeSystem/grove-workout-activity#running "Running"
* valueCodeableConcept.coding[1] = WithingsWorkoutCategoryCS#498 "Trail Running"
* extension[providerSourceType].valueCode = #withings/getworkouts:interval
