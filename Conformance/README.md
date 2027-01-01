# Producer conformance kit

Grove FHIR validates its own R4 packages, examples, and negative corpora.
A producer repository validates the resources emitted by its real public API.
The dependency is one-way: this repository never checks out, patches, or executes producer code.
Tests of conversion behavior belong in the producer's own test target, not in optional
source scans of a sibling checkout. For example, Grove's `GroveHealthKitFHIRTests`
checks typed metadata, withheld unmodeled values, and writer-scoped sync identity
using actual conversions and serialized Bundles. The IG checks the corresponding
catalogs, profiles and emitted conformance resources independently.

A producer manifest binds emitted files to the Grove FHIR package identities and profiles they claim.
During development, build or download all required packages from one exact Grove FHIR source revision and keep the manifest package versions synchronized.
Release evidence binds package checksums to that revision; implementations should pin the exact source revision or published release from which their packages were built.

The fastest first green run needs no downloads at all: the structural layer runs against the example producer in seconds.

```sh
python3 Scripts/validate-producer.py \
  --manifest Conformance/example-producer/manifest.json \
  --structural-only
```

`npm run producer-kit:check` is the same command.
Structural success is not FHIR conformance; it reports only that the graph, identity, and profile-claim rules hold.

The full lane needs the pinned Validator and the exact packages, and both come from this repository.
`Scripts/download-fhir-tools.sh .build/fhir-tools` seeds `.build/fhir-home` with the checksum-pinned Validator the release manifest names, and `Scripts/build-guides.sh mobile questionnaire` writes each `<guide>/output/package.tgz`.

```sh
python3 Scripts/validate-producer.py \
  --manifest Conformance/example-producer/manifest.json \
  --validator .build/fhir-tools/validator_cli.jar \
  --package mobile=mobile/output/package.tgz \
  --package questionnaire=questionnaire/output/package.tgz \
  --allow-example-urls
```

Use the exact Validator version `toolchain.fhirValidator` pins in `catalog/release-manifest.json`; a different build can pass or fail where the release evidence does not.

Real producer output fails official validation when it uses reserved example.org URLs.
Demonstration fixtures may opt in explicitly with `--allow-example-urls`, which is why the command above carries it and why CI does too; a real producer omits it and the default remains fail closed.

The command verifies the manifest and package metadata, ensures each emitted resource declares its required profiles, and invokes the official HL7 FHIR Validator offline.
The producer remains responsible for generating the files before this command runs.

`Conformance/example-producer` is an executable example of the format.
The JSON Schema is useful for editor integration; `validate-producer.py` applies the same fail-closed rules without requiring a third-party Python package.

`Conformance/corpora/mobile-exchange/official-validator-manifest.json` is the release lane manifest.
It sends the three normative positive bases—the active Bundle of two records that share their nodes, and the retraction Bundle in its exact-target and source-record-target forms—through the exact Mobile package and official Validator.

## Every committed fixture

`Conformance/fixture-validator-manifest.json` is the all-fixtures lane.
A guide's own worked examples are validated by the IG Publisher during its build and audited by `Scripts/check-guide-qa.py`; the fixtures under `Conformance/`, `questionnaire/fixtures/`, and `study/fixtures/` are the ones no guide build ever sees.
The QA audit requires explicit nonnegative integer error, warning and hint counts; missing or malformed counts are not evidence of a clean build.

```sh
python3 Scripts/validate-fixtures.py \
  --validator .build/fhir-tools/validator_cli.jar \
  --package mobile=mobile/output/package.tgz \
  --package questionnaire=questionnaire/output/package.tgz \
  --package sensor=sensor/output/package.tgz \
  --package clinical-records=clinical-records/output/package.tgz \
  --package healthkit=healthkit/output/package.tgz \
  --package health-connect=health-connect/output/package.tgz \
  --package sensorkit=sensorkit/output/package.tgz \
  --package providers=providers/output/package.tgz \
  --package withings=withings/output/package.tgz \
  --package oura=oura/output/package.tgz \
  --package google-health=google-health/output/package.tgz \
  --package study=study/output/package.tgz
```

Every JSON file beneath the declared roots is either validated here or excluded with a stated reason, so a fixture cannot be added without being classified.
`python3 Scripts/validate-fixtures.py --coverage-only` checks that classification alone and needs neither Java nor a built package.
`Conformance/corpora/mobile-profile-invariants` is the negative corpus of that lane: one heart-rate Observation per way a Mobile Observation can breach a `GroveMobileObservationRules` invariant or the `dataAbsentReason` binding, named in the manifest's `negativeCorpora`.
The lane requires the control to pass and each case to fail for exactly the invariant key or value set its `corpus.json` declares, so a rule dropped from the base profile fails here instead of only in a guide build.
`Conformance/corpora/healthkit-insulin-delivery` is its second negative corpus: an Insulin Delivery Observation whose delivery-reason component stands without the dose it qualifies, which the lane requires the Validator to reject for exactly the missing `Observation.value[x]`, so a component never substitutes for the root result.
`Conformance/corpora/healthkit-audiogram` is its third: an audiogram panel whose text-only components name frequencies the catalog does not code, two of them less than 1 mHz apart; the lane requires the Validator to accept that control and to reject, through `healthkit-audiogram-panel-1`, a component without a catalog coding at a catalog frequency (text-only, written as `250.0`, or coded in another code system), a second component for the same ear and frequency, and a component without a catalog coding whose sensitivity is text, in another unit or absent. It also rejects a coded component whose sensitivity test names another ear or frequency than its code, and a component without its sensitivity test.
`Conformance/corpora/healthkit-source-document-time` is its fourth: a HealthKit conversion Provenance whose source document time has complete bounds and the same `timezone` extension on both; the lane requires the Validator to accept that control and to reject, through `healthkit-source-document-time-1`, a date-only start, a zone on one bound only, and two different zones.
`Conformance/corpora/healthkit-ecg-symptoms` is its fifth: a HealthKit ECG with a present symptoms status whose symptom samples could not be read, stated as exactly one `hasMember` entry with only the `data-absent-reason` extension, code `unknown`; the lane requires the Validator to accept that control and to reject, through `healthkit-ecg-symptom-state-1`, the reason on a `none` status, beside a symptom member, on a member that also identifies a symptom, as a second data-absent member, with a `display`, and with any other code.
`study/fixtures/structural/questionnaire-task` is its sixth: a completed questionnaire occurrence Task whose cases each break the Grove Study Questionnaire Task profile, or the Grove Study Task profile it derives from, for one named reason, including a pending status, a result link that disagrees with the status, a reversed or date-only performance window, and unpinned canonicals.
`study/fixtures/structural/task` is its seventh: an assigned welcome occurrence Task that claims only the Grove Study Task profile, whose cases break that profile with an output on a ready Task, a missing participant, and a Period input without an end that is not the performance window.
`Conformance/corpora/healthkit-application-device` is its eighth: a HealthKit Application Device whose cases each drop the `system` or `value` of one Identifier: the `device-snapshot` slice inherited from Mobile, the Apple bundle identifier slice HealthKit adds, or an untyped Identifier outside the slices. The lane requires the Validator to reject each case for exactly the missing member; a slice case also declares the same requirement on the unsliced element.
`Conformance/corpora/healthkit-state-of-mind` is its ninth: a State of Mind Observation with a valence of -0.75; the lane requires the Validator to accept that control and the values -1, 0 and 1, and to reject -1.01 and 1.01 through `healthkit-state-of-mind-value-domain-1`, and a source type other than `HKDataTypeStateOfMind`.
`Conformance/corpora/healthkit-workout-effort-score` is its tenth: a Workout Effort Score, for which the lane requires the Validator to accept either of its two source types and to reject the source type of another measurement.
`Conformance/corpora/mobile-exchange-graph` is its eleventh: one record with its application, host and recording Devices, whose cases name a Device in the wrong role, name a Device the Bundle does not carry, carry a Device nothing references, add a second source or sync Identifier, or carry the source marker of an adapter without a profile of that adapter, on an Observation for each adapter and on a recording document, or pair a source type with a measurement the adapter catalog does not admit for it. The lane also requires the Validator to accept the conforming neighbours: a logical recording Device, no recording Device, a HealthKit record with a source Identifier and with a sync Identifier beside it, a Withings record and blood pressure, and a provider recording document.
`Conformance/corpora/mobile-retraction-graph` is its twelfth: one retraction whose cases name the host as assembler, name an assembler the Bundle does not carry, name the assembler only by its Identifier, and carry a Device nothing references.
`Conformance/corpora/provider-workout-activity` is its thirteenth: a Withings workout with the shared activity and the exact category. Its cases omit the provider type, repeat it, take it from another provider, pair it with another shared activity, keep a listed or excluded type as text, or state the category for no activity, and an Oura workout omits the activity text or derives an activity from it. The lane also requires the Validator to accept a Google Health workout, an Oura workout with its activity as text, an activity that maps to `other`, a type outside the published list, kept as text, and one workout of each provider that states `manual-entry` as its recording method.
`Conformance/corpora/withings-ecg-classification` is its fourteenth: a Withings ECG Classification whose cases state an undocumented result or omit the algorithm. The lane also requires the Validator to accept the last documented result, 13.
`Conformance/corpora/measurement-value-domains` is its fifteenth: measurements whose value, or the value of a component, is outside the range the measurement catalog states. The lane also requires the Validator to accept values on a boundary, such as 0 and -273.15 Cel, a count that is not a whole number, and an elevation gained that is negative.
`Conformance/corpora/workout-segment` is its sixteenth: an activity segment of a HealthKit workout, and a case whose value has only the exact HealthKit code. The lane also requires the Validator to accept an event segment.

## Positive and negative corpus

`Conformance/corpora/receiver-lifecycle` adds delivery sequences over pinned, immutable record versions, each keyed by its record-version Identifier.
It covers exact, reformatted, and altered replay, a decimal lexeme as a new version, writer-ordered corrections and re-conversions in both delivery orders, versions without writer evidence ordered by `Provenance.recorded`, the tie-break between equal instants, per-record admission within one Bundle, logical-reference resolution, and record-level retraction before and after its target.
Every expectation follows `lifecycle.active.versionSelection` in `catalog/exchange-protocol.json`.
Its declared receiver policy and step-by-step expectations are separate from FHIR validity; receiver implementations must prove their own authorization, transaction and restart behavior.
See [Receiver Lifecycle Sequences](corpora/receiver-lifecycle/README.md) for the harness contract and validation boundaries.

The [multi-study attribution corpus](corpora/study-attribution/README.md) complements those sequences with exact protocol references, late receiver-owned association and isolated withdrawal.
Its derived exports deliberately have new identities and omit the other study's membership; profile-valid policy counterexamples remain in the official fixture lane.

`study/fixtures/graph` holds the study task delivery sequences: a single-arm daily check-in with its definitions and, per case, the deliveries a receiver applies in order with the outcome or graph rules expected for each.
It covers assignment and completion, exact replay, conflicting reuse of an occurrence identifier, same-time occurrences, re-enrollment, a corrected result, a second completion, and responses that are profile-valid but name another participant, another instrument version, a pending status, a time outside the window, or a version the result link does not reach.
Every delivery is in the official fixture lane; `Scripts/validate-study-graph.py` applies the cases and `Tests/test_study_graph.py` checks every expectation.

`Conformance/corpora/mobile-exchange` is the normative producer corpus for the Mobile exchange graph.
Its positive bases cover one active Bundle of two records that share their content-addressed nodes, each record one conversion Provenance, keyed by its record version, with the outputs it targets; and one dedicated retraction Bundle in each target form: one names the prior primary output through an exact typed target, and one names the whole source record through its sole, untyped source-record target.
Either way a retraction addresses its whole source record and is keyed by that record's `record-retraction` Identifier.
The retraction base also carries the optional native record identifier on its target, so a producer can see the exact shape of the disclosure the addition path's governed-source-identifier policy also governs.
The active Bundle is byte-for-byte equal to the example producer Bundle.
Every negative case applies exactly one RFC 6902 JSON Patch operation and names the one rule it is intended to violate.
Under the published test key the kit recomputes every content-snapshot, record-version, and record-retraction key, so a changed output under a kept key fails; a producer's own key cannot be recomputed, and only the key shape is checked. One exception: a retraction Bundle's Device snapshots are minted over the subject of the records they retract, which no element of a retraction states, so the kit checks only their shape. An active Bundle always states its subject, and the kit refuses one whose test-key snapshots it cannot recompute.
Byte-level canonical-JSON refusals, such as a byte order mark or a repeated member name, cannot be expressed as JSON Patch operations; `Tests/test_canonical_json.py` holds them against `Scripts/canonical_json.py`, the reference implementation of `grove-canonical-json-v0`.

`Conformance/corpora/mobile-semantics/corpus.json` is the implementation-neutral clinical projection corpus.
It contains exactly one vector for every shared Mobile measurement and binds the exact profile, code, unit, effective shape, result shape, edge rules, and admitted adapter context to `catalog/measurement-catalog.json`.
A producer manifest binds one generated Observation to every shared Mobile meaning present in its submitted resources through `semanticVectors`.
The producer validator resolves the declared JSON Pointer and compares the exact normalized clinical projection to the versioned vector.
A vector whose sources report over different windows, such as a civil-date average beside a sleep-session one, states the differing source's window in `sourceEffective`; the validator compares an Observation claiming that source's adapter profile with it.
The adapter context a vector admits for each source is its closed `sourceContextRules` entry: what the source's mapping requires or allows beyond the clinical projection, including an aggregation method that varies by source.
The validator does not enforce those rules; they state what a producer may add.
Equal offset-bearing FHIR instants are normalized without losing fractional precision before comparison, so a producer retains a real source offset when available and uses UTC when its source API supplies only an instant; it never invents an offset to match a fixture.
Swift, Kotlin, and TypeScript repositories therefore generate these fixtures in their own CI; Grove FHIR still never executes their implementations.

A response-sourced producer binds vectors through the same mechanism.
An Observation projected from a QuestionnaireResponse carries no adapter context, so it binds the bare source-neutral clinical projection the `comparisonRule` already accepts; its admitted additions are the `questionnaire.default` source-context rule, which the measurement catalog projects onto every measurement whose questionnaire coverage is `supported`.

`producerDiagnostics` in `catalog/exchange-protocol.json` is the shared rule-code registry, and the two sides of the contract do not raise the same subset.
Each entry says which side does: an `emittedBy` of `conformance-kit` means this repository's validator raises it, and `client` means the rule is stated here but enforced in the producer SDKs, whose own source fixtures can see what an output-only manifest cannot.
A code is never registered without an owner, so an unimplemented rule cannot pass for an enforced one.
Namespaces ending in `-input` register the reasons a producer refuses a source record before any graph exists; every refusal a producer reports carries exactly one of them, with `mobile-input.unclassified` as the fallback for a reason no more specific rule names.
One code stands for one countable reason, and the producer's typed failure carries the detail; a deployment fault such as an invalid converter application or identity scope is not a rule, because no record can cause it.
Namespaces ending in `-omission` register what a producer left out of a record it accepted: every such row carries `severity: warning`, the graph stays valid, and an omission a disclosure policy chose is never reported.
A row without `severity` is an error.

The structural conformance kit rejects graph, closed-reference, deterministic-identity, exact summary-cardinality, and adapter source-context failures without needing an implementation guide build.
FHIR element cardinality and terminology validation remain the official HL7 FHIR Validator's responsibility with the exact packages selected by the producer manifest.
Completeness of a source-dependent one-per-sample/stage/delta/present-field projection cannot be proved from an output-only manifest; the producer's source-fixture tests own that comparison.
A producer test suite must run all three layers; structural-only success is not FHIR conformance.

Closed-reference validation permits only addressable Bundle entries.
Active and retraction Bundles reject every contained resource and `#id` reference, so all SDKs share one entry-key, identity, and reference-closure model.
A literal reference resolves to an output of the referring resource's own record or to a shared node; a reference to another record's output is identifier-only.

The active graph is also closed by resource class and direct profile claim.
Observation, DocumentReference, Specimen, VisionPrescription, MedicationAdministration, and MedicationStatement are outputs; Patient, Device, ResearchStudy, ResearchSubject, PlanDefinition, and Grove QuestionnaireResponse are supporting entries; each record has exactly one Provenance as its lifecycle assertion, and every output is targeted by exactly one Provenance.
The kit splits a Bundle into record units by directed reachability from each Provenance and its targets, and every supporting entry must lie in at least one record unit.
`DeviceMetric` and every other unlisted R4 type fail closed under the Grove FHIR contracts.

Every adapter output uses one of the permitted direct Grove profile-claim sets in `catalog/profile-claims.json`:

- A shared Mobile or Sensor Observation claims exactly the applicable shared semantic profile and its adapter profile.
  Inherited generic or core profiles are not repeated.
- A HealthKit shared Observation claims exactly one shared semantic profile and the generic HealthKit Observation profile.
  Body-mass index uses the authoritative R4 BMI profile in that pair.
  A HealthKit-specific Observation child instead claims exactly that child; a HealthKit ECG Observation claims exactly the Sensor ECG and HealthKit ECG profiles.
- A Health Connect specimen-specific glucose Observation or a SensorKit-only Observation claims exactly its adapter-specific child profile.
- A SensorKit ECG Observation claims exactly the source-neutral Sensor ECG profile and the SensorKit ECG profile, and includes its required linked native Recording Document in the same graph.
- A source-neutral Sensor Recording Document claims exactly its Sensor profile.
  A raw HealthKit, SensorKit, or Provider DocumentReference claims exactly that source-neutral profile and its adapter Recording Document profile.
  A clinical-record envelope or CDA document claims the shared `grove-clinical-record-document` profile, and a clinical-record attachment the shared `grove-clinical-record-attachment` profile, alone from a source-neutral producer or beside its one HealthKit child profile; the attachment's media type is the one its source declares; HealthKit VisionPrescription, MedicationAdministration, and MedicationStatement outputs likewise claim only their exact adapter child.
- Adapter conversion Provenance claims exactly its adapter conversion profile.
  Its targets close over every active output profile for that adapter, including child-only and non-Observation HealthKit outputs.

`Specimen`, `VisionPrescription`, `MedicationAdministration`, and `MedicationStatement` are adapter-only active output types.
The first must claim exactly the Health Connect Specimen profile; the other three must claim their exact HealthKit child.
A base Mobile conversion Provenance never makes an unprofiled instance of these types admissible.

A manifest's package list declares the packages available to validate the complete producer fixture; it does not assert that every Observation was emitted by every listed adapter.
A source-neutral Observation with no adapter marker therefore claims only its shared semantic profile.
Once an adapter source marker is present, the exact adapter claim mode above is mandatory, and any claimed adapter profile requires its exact package in the manifest.

The structural conformance kit enforces these modes for standalone resources and Bundle entries.
A producer manifest's `requiredProfiles` must equal the resource's complete direct Grove profile set, so a producer-authored manifest cannot hide an extra claim.
