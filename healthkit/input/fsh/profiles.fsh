//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Invariant: healthkit-motion-context-1
Description: "Heart-rate motion context is present only on an Observation coded with LOINC 8867-4."
Expression: "component.where(code.coding.where(system = 'https://grovealliance.org/fhir/healthkit/CodeSystem/healthkit-metadata-key' and code = 'HKMetadataKeyHeartRateMotionContext').exists()).empty() or code.coding.where(system = 'http://loinc.org' and code = '8867-4').exists()"
Severity: #error

Invariant: healthkit-opaque-identifier-value-1
Description: "A HealthKit source, output, or writer identifier is a canonical deployment-scoped Grove v0 HMAC value."
Expression: "$this.matches('^v0:[A-Za-z0-9._-]+:[1-9][0-9]*:[A-Za-z0-9_-]{43}$')"
Severity: #error

Invariant: healthkit-unmapped-source-value-1
Description: "An unmapped source value is the raw SDK integer as canonical decimal text, written without a plus sign, leading zeros, or separators, and with a minus sign only before a negative value."
Expression: "$this.matches('^(0|-?[1-9][0-9]*)$')"
Severity: #error

Invariant: healthkit-writer-record-1
Description: "HealthKit requires a sync version exactly when a sync identifier is present, so the two appear together or not at all. A sync version orders revisions of one logical sample, so it appears only with the sync identifier it versions."
Expression: "extension('https://grovealliance.org/fhir/mobile/StructureDefinition/grove-writer-record-version').exists() = identifier.where(type.coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-identifier-role' and code = 'writer-record').exists()).exists()"
Severity: #error

Invariant: healthkit-sync-identifier-1
Description: "A readable sync identifier appears only on an output that also carries the writer-record identifier derived from the same sync identifier."
Expression: "identifier.where(type.coding.where(system = 'https://grovealliance.org/fhir/healthkit/CodeSystem/healthkit-identifier-type' and code = 'healthkit-sync-id').exists()).exists() implies identifier.where(type.coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-identifier-role' and code = 'writer-record').exists()).exists()"
Severity: #error

Invariant: healthkit-sync-identifier-system-1
Description: "The namespace of a readable sync identifier ends with the healthkit-sync-identifier path segment and the writing application's bundle identifier, which consists of letters, digits, hyphens, and periods."
Expression: "$this.matches('^.+/healthkit-sync-identifier/[A-Za-z0-9.-]+$')"
Severity: #error

// Insert these two around the identifier slices this guide adds to a Mobile profile. A new slice copies its
// members from Mobile's unsliced members, which are already complete, so SUSHI would leave the slice's own
// system and value rules out of the differential. Relaxing the unsliced members first keeps those rules.
RuleSet: RelaxInheritedIdentifierPairs
* identifier.system ^min = 0
* identifier.system ^mustSupport = false
* identifier.value ^min = 0
* identifier.value ^mustSupport = false

// The published snapshot of a profile that adds a slice keeps the inherited unsliced members only when the
// differential contains them. The restored cardinality equals the parent's, so on its own SUSHI would write
// neither member. The short text differs from the parent's and makes SUSHI write both into the differential.
RuleSet: RestoreInheritedIdentifierPairs
* identifier.system 1..1 MS
* identifier.system ^short = "The namespace of the value, required for every identifier"
* identifier.value 1..1 MS
* identifier.value ^short = "The value within its namespace, required for every identifier"

RuleSet: HealthKitSyncIdentifierSlice
* obeys healthkit-sync-identifier-1
* identifier contains syncIdentifier 0..1 MS
* identifier[syncIdentifier] ^short = "Readable sync identifier, disclosed only beside the readable HealthKit object identifier"
* identifier[syncIdentifier].type 1..1 MS
* identifier[syncIdentifier].type = $healthKitIdentifierType#healthkit-sync-id
* identifier[syncIdentifier].system 1..1 MS
* identifier[syncIdentifier].system obeys healthkit-sync-identifier-system-1
* identifier[syncIdentifier].value 1..1 MS

Invariant: healthkit-clinical-fhir-content-type-1
Description: "A HealthKit clinical record declares the DSTU2 or R4 release that HKFHIRVersion reports, with the standard FHIR media-type parameter."
Expression: "content.attachment.contentType.all($this = 'application/fhir+json; fhirVersion=1.0' or $this = 'application/fhir+json; fhirVersion=4.0')"
Severity: #error

RuleSet: HealthKitOutputIdentitySlices
* obeys healthkit-writer-record-1
* identifier 2..* MS
* identifier ^slicing.discriminator.type = #pattern
* identifier ^slicing.discriminator.path = "type"
* identifier ^slicing.rules = #open
* identifier contains sourceRecord 1..1 MS and sourceOutput 1..1 MS and writerRecord 0..1 MS
* identifier[sourceRecord].type = $groveIdentifierRole#source-record
* identifier[sourceRecord].system 1..1 MS
* identifier[sourceRecord].value 1..1 MS
* identifier[sourceRecord].value obeys healthkit-opaque-identifier-value-1
* identifier[sourceOutput].type = $groveIdentifierRole#source-output
* identifier[sourceOutput].system 1..1 MS
* identifier[sourceOutput].value 1..1 MS
* identifier[sourceOutput].value obeys healthkit-opaque-identifier-value-1
* identifier[writerRecord].type = $groveIdentifierRole#writer-record
* identifier[writerRecord].system 1..1 MS
* identifier[writerRecord].value 1..1 MS
* identifier[writerRecord].value obeys healthkit-opaque-identifier-value-1

Invariant: healthkit-sleep-stage-1
Description: "A shared sleep-stage output carries exactly one exact HealthKit sleep-analysis source coding, and no other output carries one."
Expression: "(code.coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-mobile-measurement' and code = 'sleep-stage').exists() and value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/healthkit/CodeSystem/healthkit-sleep-analysis').count() = 1) or (code.coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-mobile-measurement' and code = 'sleep-stage').empty() and value.ofType(CodeableConcept).coding.where(system = 'https://grovealliance.org/fhir/healthkit/CodeSystem/healthkit-sleep-analysis').empty())"
Severity: #error

Invariant: healthkit-ecg-symptom-state-1
Description: "A present symptoms status has at least one separately identified symptom Observation member, or, when the symptom samples could not be read, exactly one member that carries only a data-absent-reason of unknown; none and not-set have no member."
Expression: "(extension('https://grovealliance.org/fhir/healthkit/StructureDefinition/healthkit-ecg-symptoms-status').value.first() = 'present' and hasMember.exists() and hasMember.all(type.exists() and identifier.exists() and extension('http://hl7.org/fhir/StructureDefinition/data-absent-reason').empty())) or (extension('https://grovealliance.org/fhir/healthkit/StructureDefinition/healthkit-ecg-symptoms-status').value.first() = 'present' and hasMember.count() = 1 and hasMember.all(type.empty() and identifier.empty() and display.empty() and extension.count() = 1 and extension('http://hl7.org/fhir/StructureDefinition/data-absent-reason').value.first() = 'unknown')) or (extension('https://grovealliance.org/fhir/healthkit/StructureDefinition/healthkit-ecg-symptoms-status').value.first() != 'present' and hasMember.empty())"
Severity: #error

Invariant: healthkit-medication-concept-identity-1
Description: "A tracked medication has exactly one deployment-scoped opaque source-context identity in addition to its source and output identities."
Expression: "identifier.where(type.coding.where(system = 'https://grovealliance.org/fhir/mobile/CodeSystem/grove-identifier-role' and code = 'source-context').exists()).count() = 1"
Severity: #error

Invariant: healthkit-source-revision-os-version-1
Description: "An HKSourceRevision.operatingSystemVersion is its majorVersion, minorVersion, and patchVersion, each as canonical decimal integer text, joined by full stops; all three are always present."
Expression: "$this.matches('^(0|-?[1-9][0-9]*)[.](0|-?[1-9][0-9]*)[.](0|-?[1-9][0-9]*)$')"
Severity: #error

Invariant: healthkit-source-revision-writer-1
Description: "A source entity states its source through an author agent or through the HealthKit Source Revision extension, never both."
Expression: "entity.all(extension('https://grovealliance.org/fhir/healthkit/StructureDefinition/healthkit-source-revision').empty() or agent.where(type.coding.where(system = 'http://terminology.hl7.org/CodeSystem/provenance-participant-type' and code = 'author').exists()).empty())"
Severity: #error

Profile: HealthKitApplicationDevice
Parent: GroveApplicationDevice
Id: healthkit-application-device
Title: "HealthKit Application Device"
Description: "An immutable Grove application snapshot with exactly one typed Apple bundle identifier for either the converting application or a producer-classified HKSourceRevision application. The bundle identifier names an application product, never an installation or host."
* insert RelaxInheritedIdentifierPairs
* identifier contains appleBundleId 1..1 MS
* identifier[appleBundleId].type 1..1 MS
* identifier[appleBundleId].type = $healthKitIdentifierType#apple-bundle-id
* identifier[appleBundleId].system 1..1 MS
* identifier[appleBundleId].system = $appleBundleId (exactly)
* identifier[appleBundleId].value 1..1 MS
* insert RestoreInheritedIdentifierPairs

Profile: HealthKitObservation
Parent: GroveMobileObservation
Id: healthkit-observation
Title: "HealthKit Observation"
Description: "The source identity and allowlisted HealthKit context for an Observation that also conforms to an appropriate clinical or research profile."
* extension contains HealthKitSourceMetadata named sourceMetadata 0..1 MS
* obeys healthkit-motion-context-1 and healthkit-sleep-stage-1 and healthkit-writer-record-1 and healthkit-source-type-1
* insert RelaxInheritedIdentifierPairs
* insert HealthKitSyncIdentifierSlice
* insert RestoreInheritedIdentifierPairs
* issued 0..0
* extension contains HealthKitSourceType named healthKitSourceType 1..1 MS
* component ^slicing.discriminator.type = #pattern
* component ^slicing.discriminator.path = "code"
* component ^slicing.rules = #open
* component contains heartRateMotionContext 0..1 MS
* component[heartRateMotionContext].code = $healthKitMetadataKey#HKMetadataKeyHeartRateMotionContext
* component[heartRateMotionContext].value[x] 1..1 MS
* component[heartRateMotionContext].value[x] only CodeableConcept
* component[heartRateMotionContext].valueCodeableConcept from HealthKitHeartRateMotionContextVS (required)
* component[heartRateMotionContext].dataAbsentReason 0..0

Profile: HealthKitECGObservation
Parent: HealthKitObservation
Id: healthkit-ecg-observation
Title: "HealthKit ECG Observation"
Description: "A HealthKit Lead-I-like waveform that directly claims the source-neutral Grove Sensor ECG profile. Native R4 elements carry classification, classification method, and references to separately exchanged symptom Observations, or the reason they are absent; validation inputs such as reported count and sampling frequency are not duplicated on the wire."
* obeys healthkit-ecg-symptom-state-1
* extension[healthKitSourceType].valueCode = #HKDataTypeIdentifierElectrocardiogram
* extension contains
    HealthKitECGSymptomsStatus named healthKitECGSymptomsStatus 1..1 MS and
    HealthKitECGSourcePeriod named healthKitECGSourcePeriod 1..1 MS
* code = $loinc#11524-6
* interpretation 1..1 MS
* interpretation.coding 1..1 MS
* interpretation.coding.system = $healthKitECGClassification (exactly)
* interpretation from HealthKitECGClassificationVS (required)
* method 0..1 MS
* method.coding 1..1 MS
* method.coding.system = $healthKitECGAlgorithmVersion (exactly)
* method from HealthKitECGAlgorithmVersionVS (required)
* effective[x] 1..1 MS
* effective[x] only Period
* value[x] 0..0
* dataAbsentReason 0..0
* hasMember 0..* MS
* hasMember only Reference(Observation)
* hasMember.extension contains $dataAbsentReason named dataAbsentReason 0..1 MS
* hasMember.extension[dataAbsentReason] ^short = "Why the symptom members are absent"
* hasMember.extension[dataAbsentReason] ^definition = "Present only as the single member of a present symptoms status whose symptom samples could not be read, for example because their read authorization is missing; the member then carries no type, identifier or display."
* hasMember.extension[dataAbsentReason].valueCode = #unknown (exactly)
* hasMember.reference 0..0
* hasMember.type 0..1 MS
* hasMember.type = "Observation" (exactly)
* hasMember.identifier 0..1 MS
* hasMember.identifier.type 1..1 MS
* hasMember.identifier.type = $groveIdentifierRole#source-output
* hasMember.identifier.system 1..1 MS
* hasMember.identifier.value 1..1 MS
* hasMember.identifier.value obeys healthkit-opaque-identifier-value-1
* component 1..1 MS
* component contains voltage 1..1 MS
* component[voltage].code = $mdc#131329
* component[voltage].value[x] 1..1 MS
* component[voltage].value[x] only SampledData
* component[voltage].dataAbsentReason 0..0

Profile: HealthKitECGAverageHeartRateObservation
Parent: HealthKitObservation
Id: healthkit-ecg-average-heart-rate-observation
Title: "HealthKit ECG Average Heart Rate Observation"
Description: "The user's average heart rate during one HealthKit ECG, represented as an independently identifiable LOINC Observation over the exact ECG waveform Period."
* code.coding 1..1 MS
* code.coding.system 1..1 MS
* code.coding.system = $loinc (exactly)
* code.coding.code 1..1 MS
* code.coding.code = #8867-4 (exactly)
* extension[healthKitSourceType].valueCode = #HKDataTypeIdentifierElectrocardiogram
* category 1..1 MS
* category.coding 1..1 MS
* category.coding.system 1..1 MS
* category.coding.system = $observationCategory (exactly)
* category.coding.code 1..1 MS
* category.coding.code = #vital-signs (exactly)
* effective[x] 1..1 MS
* effective[x] only Period
* value[x] 1..1 MS
* value[x] only Quantity
* valueQuantity.value 1..1 MS
* valueQuantity.system 1..1 MS
* valueQuantity.system = $ucum (exactly)
* valueQuantity.code 1..1 MS
* valueQuantity.code = #/min (exactly)
* dataAbsentReason 0..0
* derivedFrom 1..1 MS
* derivedFrom only Reference(HealthKitECGObservation)
* derivedFrom.reference 1..1 MS
* derivedFrom.identifier 0..0

Profile: HealthKitConversionProvenance
Parent: GroveMobileConversionProvenance
Id: healthkit-conversion-provenance
Title: "HealthKit Conversion Provenance"
Description: "Provenance for transforming or byte-preserving one HealthKit object into every admitted HealthKit adapter output without fetching source data."
* obeys healthkit-source-revision-writer-1
* target 1..* MS
* target only Reference(HealthKitObservation or HealthKitRecordingDocument or HealthKitClinicalRecordDocument or HealthKitCDADocument or HealthKitClinicalRecordAttachment or HealthKitVisionPrescription or HealthKitMedicationDoseEvent or HealthKitUserAnnotatedMedication)
* entity 1..1 MS
* entity.role = #source
* entity.what.reference 0..0
* entity.what.identifier 1..1 MS
* entity.what.identifier.type = $groveIdentifierRole#source-record
* entity.what.identifier.system 1..1 MS
* entity.what.identifier.value 1..1 MS
* entity.extension contains HealthKitSourceRevision named sourceRevision 0..1 MS
* entity.extension contains HealthKitSourceDocumentTime named sourceDocumentTime 0..1 MS

RuleSet: HealthKitDocumentLineage
* extension contains HealthKitSourceMetadata named sourceMetadata 0..1 MS
* obeys healthkit-writer-record-1
* extension contains GroveWriterRecordVersion named writerRecordVersion 0..1 MS
* extension[writerRecordVersion] ^short = "Writer's version of the logical record this document came from"
* insert HealthKitSyncIdentifierSlice
// The SDK source class is lineage, not a document-type coding.
* extension contains HealthKitSourceType named healthKitSourceType 1..1 MS

Profile: HealthKitRecordingDocument
Parent: GroveSensorRecordingDocument
Id: healthkit-recording-document
Title: "HealthKit Recording Document"
Description: "A byte-preserved HealthKit source series whose native representation is not a scalar result. Beat-to-beat intervals and workout routes use registered column schemas. Provider-issued clinical records and CDA documents are not recordings: they use the HealthKit profiles derived from the Clinical Records guide."
* insert HealthKitDocumentLineage
* type 1..1 MS

Profile: HealthKitClinicalRecordDocument
Parent: GroveClinicalRecordDocument
Id: healthkit-clinical-record-document
Title: "HealthKit Clinical Record Document"
Description: "The HealthKit adapter's mapping of one HKClinicalRecord onto the Grove Clinical Record Document. The provider-issued payload is byte-preserved in the source FHIR release that HKFHIRVersion reports, DSTU2 or R4; Grove asserts identity and provenance, never conformance over the issuer's resource. HealthKit's record class, source type, and metadata stay in this adapter profile."
* insert HealthKitDocumentLineage
* type from HealthKitClinicalRecordTypeVS (required)
* content.format = $payloadFormat#provider-issued-fhir-json
* obeys healthkit-clinical-fhir-content-type-1

Profile: HealthKitCDADocument
Parent: GroveClinicalRecordDocument
Id: healthkit-cda-document
Title: "HealthKit CDA Document"
Description: "The HealthKit adapter's mapping of one HKCDADocumentSample onto the Grove Clinical Record Document: its CDA R2 XML document byte-preserved exactly as HealthKit stores it. Grove never asserts conformance over another issuer's document."
* insert HealthKitDocumentLineage
* content.format = $payloadFormat#cda-document

Profile: HealthKitClinicalRecordAttachment
Parent: GroveClinicalRecordAttachment
Id: healthkit-clinical-record-attachment
Title: "HealthKit Clinical Record Attachment"
Description: "The HealthKit adapter's mapping of one HKAttachment, read through HKAttachmentStore for an admitted clinical record, onto the Grove Clinical Record Attachment: one file, such as a clinical note's PDF, carried exactly as HealthKit stored it. It appends to the record's HealthKit Clinical Record Document, whose source type it also carries. Attachment ordering and the HKAttachment identifier stay in this adapter."
* extension contains HealthKitSourceMetadata named sourceMetadata 0..1 MS
* extension[sourceMetadata] ^short = "The attachment's own HKAttachment.metadata"
* extension contains HealthKitSourceType named healthKitSourceType 1..1 MS
* identifier[sourceRecord].value obeys healthkit-opaque-identifier-value-1
* identifier[sourceOutput].value obeys healthkit-opaque-identifier-value-1
* identifier[sourceArtifact].value obeys healthkit-opaque-identifier-value-1
* type from HealthKitClinicalRecordTypeVS (required)
* relatesTo.target only Reference(HealthKitClinicalRecordDocument)
* content.attachment.title ^short = "HKAttachment.name"
* content.attachment.creation ^short = "HKAttachment.creationDate"

Profile: HealthKitVisionPrescription
Parent: VisionPrescription
Id: healthkit-vision-prescription
Title: "HealthKit Vision Prescription"
Description: "A glasses or contacts prescription a person entered in Health, carried as the structured lens specification HealthKit publishes rather than as an opaque document. HealthKit exposes no separate record-creation instant, so `created` and `dateWritten` both carry HKVisionPrescription.dateIssued. It exposes no prescriber either, and R4 makes that reference mandatory, so the reference is stated absent rather than invented."
* extension contains HealthKitSourceMetadata named sourceMetadata 0..1 MS
* insert HealthKitOutputIdentitySlices
// No classifying element exists on this resource, and a tag may be ignored when a resource is
// interpreted, so the source type is stated as an extension.
* extension contains HealthKitSourceType named healthKitSourceType 1..1 MS
* extension contains HealthKitVisionPrescriptionExpiration named expiration 0..1 MS
* status = #active (exactly)
* created 1..1 MS
* patient 1..1 MS
* patient only Reference(Patient)
* dateWritten 1..1 MS
* prescriber.reference 0..0
* prescriber.identifier 0..0
* prescriber.display 0..0
* prescriber.extension contains $dataAbsentReason named dataAbsentReason 1..1 MS
* prescriber.extension[dataAbsentReason].valueCode = #unknown (exactly)
* lensSpecification 1..2 MS
* lensSpecification.extension contains
    HealthKitLensVertexDistance named vertexDistance 0..1 MS and
    HealthKitLensFarPupillaryDistance named farPupillaryDistance 0..1 MS and
    HealthKitLensNearPupillaryDistance named nearPupillaryDistance 0..1 MS
* lensSpecification.product 1..1 MS
* lensSpecification.eye 1..1 MS
* lensSpecification.sphere 1..1 MS
// One HKVisionPrism resolves into its vertical and horizontal components, each an R4 prism entry.
* lensSpecification.prism 0..2 MS
// HealthKit reports one sphere for glasses and contacts alike; `power` would state it twice.
* lensSpecification.power 0..0
* lensSpecification.duration 0..0
* lensSpecification.color 0..0
* lensSpecification.note 0..0

Profile: HealthKitMedicationDoseEvent
Parent: MedicationAdministration
Id: healthkit-medication-dose-event
Title: "HealthKit Medication Dose Event"
Description: "One dose a person logged against a medication they track in Health. The R4 administration status is coarser than the source, and this contract states no mapping from it, so the exact HKMedicationDoseEvent.LogStatus is retained beside it together with the schedule the dose was logged against; a consumer reads the log status, not the R4 status, to learn what the person did. HealthKit publishes no medication record, so the medication is named by the same HKHealthConceptIdentifier the tracked-medication statement carries and by nothing else."
* extension contains HealthKitSourceMetadata named sourceMetadata 0..1 MS
* insert HealthKitOutputIdentitySlices
// No classifying element exists on this resource, and a tag may be ignored when a resource is
// interpreted, so the source type is stated as an extension.
* extension contains
    HealthKitSourceType named healthKitSourceType 1..1 MS and
    HealthKitMedicationDoseLogStatus named logStatus 1..1 MS and
    HealthKitMedicationDoseSchedule named schedule 1..1 MS
* status MS
* medication[x] 1..1 MS
* medication[x] only Reference
* medicationReference.reference 0..0
* medicationReference.identifier 1..1 MS
* medicationReference.identifier.type 1..1 MS
* medicationReference.identifier.type = $groveIdentifierRole#source-context
* medicationReference.identifier.system 1..1 MS
* medicationReference.identifier.value 1..1 MS
* medicationReference.identifier.value obeys healthkit-opaque-identifier-value-1
* subject 1..1 MS
* subject only Reference(Patient)
* effective[x] 1..1 MS
* effective[x] only Period
* effectivePeriod.start 1..1 MS
* effectivePeriod.end 1..1 MS
* dosage 0..1 MS
* dosage.dose 1..1 MS
* dosage.dose.value 1..1 MS
* dosage.dose.system 1..1 MS
* dosage.dose.system = $ucum (exactly)
* dosage.dose.code 1..1 MS
* dosage.rate[x] 0..0
// HealthKit reports the amount and its unit and nothing about how the dose was given.
* dosage.site 0..0
* dosage.route 0..0
* dosage.method 0..0
* dosage.text 0..0
* performer 0..0
* request 0..0

Profile: HealthKitUserAnnotatedMedication
Parent: MedicationStatement
Id: healthkit-user-annotated-medication
Title: "HealthKit User Annotated Medication"
Description: "A non-archived medication a person tracks in Health, with the annotations they added while adding it. HealthKit publishes no sample identity for a tracked medication, so the HKHealthConceptIdentifier of the underlying concept is the identity a dose event refers to. The status is active; archived entries are not admitted because archival alone does not establish that medication use was completed or stopped."
* extension contains HealthKitSourceMetadata named sourceMetadata 0..1 MS
* insert HealthKitOutputIdentitySlices
* identifier 3..* MS
* identifier contains healthConcept 1..1 MS
* identifier[healthConcept].type = $groveIdentifierRole#source-context
* identifier[healthConcept].system 1..1 MS
* identifier[healthConcept].value 1..1 MS
* identifier[healthConcept].value obeys healthkit-opaque-identifier-value-1
* obeys healthkit-medication-concept-identity-1
// No classifying element exists on this resource, and a tag may be ignored when a resource is
// interpreted, so the source type is stated as an extension.
* extension contains
    HealthKitSourceType named healthKitSourceType 1..1 MS and
    HealthKitMedicationNickname named nickname 0..1 MS and
    HealthKitMedicationHasSchedule named hasSchedule 1..1 MS and
    HealthKitMedicationGeneralForm named generalForm 1..1 MS
* status = #active (exactly)
* medication[x] only CodeableConcept
* medicationCodeableConcept 1..1 MS
* medicationCodeableConcept.text 1..1 MS
* medicationCodeableConcept.coding 0..* MS
* subject 1..1 MS
* subject only Reference(Patient)
// HealthKit states that a schedule exists, never its times or amounts.
* dosage 0..0
