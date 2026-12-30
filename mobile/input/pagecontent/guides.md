<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

The Grove FHIR Implementation Guides are a coordinated family of thirteen packages that share one exchange model.
This guide, Mobile, is the hub: it defines the source-neutral profiles every adapter emits.
Each adapter guide binds one platform or provider API to those shared profiles and states exactly which source types convert, which do not, and why.
The Questionnaire, Study and Scheduler guides define instruments, responses, assigned study tasks, and scheduled tasks beside the measurement exchange.

### Guide responsibilities

| Guide | Defines | Applicable scenario |
|---|---|---|
| [Mobile](index.html) | The shared measurement profiles, exchange Bundle, device roles, provenance, and study context | Consuming Grove data or implementing any producer |
| [Sensor](https://grovealliance.org/fhir/sensor/) | Source-neutral time series, waveforms, and the recording DocumentReference contract | Representing a sampled series or raw recording rather than a scalar result |
| [Clinical Records](https://grovealliance.org/fhir/clinical-records/) | Source-neutral provider-issued clinical records, their declared FHIR release, and the files that accompany them | Carrying a provider-issued FHIR record or CDA document, and its PDF or other files, from any platform or importer |
| [HealthKit](https://grovealliance.org/fhir/healthkit/) | The Apple HealthKit adapter with an exhaustive source-type inventory | Converting `HKSample` records on iOS, watchOS, or visionOS |
| [Health Connect](https://grovealliance.org/fhir/health-connect/) | The Android Health Connect adapter with an exhaustive record inventory | Converting Health Connect records on Android |
| [SensorKit](https://grovealliance.org/fhir/sensorkit/) | The Apple SensorKit adapter with an exhaustive source inventory and dual-output recording pattern | Converting `SRSensor` streams from a study-entitled iOS application |
| [Providers](https://grovealliance.org/fhir/providers/) | The adapter with an exhaustive inventory for Google Health, Oura, and Withings server APIs | Converting measurements obtained from a provider cloud API |
| [Withings](https://grovealliance.org/fhir/withings/) | The Withings specialization of the provider contract | Implementing the exact Withings source surface |
| [Oura](https://grovealliance.org/fhir/oura/) | The Oura specialization of the provider contract | Implementing the exact Oura source surface |
| [Google Health](https://grovealliance.org/fhir/google-health/) | The Google Health API specialization of the provider contract | Implementing the exact Google source surface |
| [Questionnaire](https://grovealliance.org/fhir/questionnaire/) | Instrument definition, response capture, and the validated pair contract | Defining instruments or accepting questionnaire responses |
| [Study](https://grovealliance.org/fhir/study/) | Protocol and component revisions, assigned task occurrences, and their accepted results | Assigning study tasks or accepting their completions |
| [Scheduler](https://grovealliance.org/fhir/scheduler/) | Scheduled tasks, the calculation of their occurrences, and records of what the user has done | Storing tasks for several devices, or adding tasks from a server |

### Select a source route

| Source material | Read first | Then | Worked example |
|---|---|---|---|
| An `HKQuantitySample` or other HealthKit record | [HealthKit mapping](https://grovealliance.org/fhir/healthkit/mapping.html) | [Observations](observations.html) | [HealthKit walkthrough](https://grovealliance.org/fhir/healthkit/walkthrough.html) |
| A Health Connect record | [Health Connect mapping](https://grovealliance.org/fhir/health-connect/mapping.html) | [Synchronization](https://grovealliance.org/fhir/health-connect/synchronization.html) | [Status matrix](https://grovealliance.org/fhir/health-connect/status-matrix.html) |
| A SensorKit stream | [SensorKit mapping](https://grovealliance.org/fhir/sensorkit/mapping.html) | [Sensor recordings](https://grovealliance.org/fhir/sensor/waveforms.html) | [Dual-output walkthrough](https://grovealliance.org/fhir/sensorkit/walkthrough.html) |
| Data from Google Health, Oura, or Withings | [Providers mapping](https://grovealliance.org/fhir/providers/mapping.html) | [Observations](observations.html) | [Withings walkthrough](https://grovealliance.org/fhir/providers/walkthrough.html) |
| A waveform, ECG, or raw sensor recording | [Sensor time series](https://grovealliance.org/fhir/sensor/waveforms.html) | [Devices and provenance](devices.html) | [Sensor examples](https://grovealliance.org/fhir/sensor/artifacts.html) |
| An instrument or completed responses | [Questionnaire quick start](https://grovealliance.org/fhir/questionnaire/quick-start.html) | [Study context](study.html) | [Quick-start pair](https://grovealliance.org/fhir/questionnaire/quick-start.html) |

### Authoritative machine-readable catalogs

The catalogs are the authoritative machine-readable contracts; the narrative pages explain them but never override them.
Producer implementations use these files to select profiles, map source data, and enforce the exchange contract.

| Catalog | Contents |
|---|---|
| [measurement-catalog.json](https://grovealliance.org/fhir/catalog/measurement-catalog.json) | Every shared Mobile measurement, its codes, units, and per-source coverage |
| [healthkit-adapter.json](https://grovealliance.org/fhir/catalog/healthkit-adapter.json) | The exhaustive HealthKit source-type inventory and conversion status of every row |
| [health-connect-adapter.json](https://grovealliance.org/fhir/catalog/health-connect-adapter.json) | The exhaustive Health Connect record inventory and conversion statuses |
| [sensorkit-adapter.json](https://grovealliance.org/fhir/catalog/sensorkit-adapter.json) | The exhaustive SensorKit stream inventory, structured and raw output contracts |
| [providers-adapter.json](https://grovealliance.org/fhir/catalog/providers-adapter.json) | The exhaustive Google Health, Oura, and Withings element inventory |
| [sensor-catalog.json](https://grovealliance.org/fhir/catalog/sensor-catalog.json) | The source-neutral sensor recording and time-series contract |
| [profile-claims.json](https://grovealliance.org/fhir/catalog/profile-claims.json) | The exact profile sets a conformant resource must claim, per output kind |
| [package-graph.json](https://grovealliance.org/fhir/catalog/package-graph.json) | The dependency graph between the twelve guide packages |
| [exchange-protocol.json](https://grovealliance.org/fhir/catalog/exchange-protocol.json) | The normative identity, record, record-version, lifecycle, entry-key, canonical JSON, and payload contract, including language-independent conformance test vectors |
| [release-manifest.json](https://grovealliance.org/fhir/catalog/release-manifest.json) | The coordinated release version, FHIR release, package identities, exact direct dependencies, catalogs, and publication state |

### Status vocabulary

Every catalog row carries one status from a single shared vocabulary; a status never means something different in another guide.

- `supported`: the adapter defines and validates an exact conversion to every semantic profile its row lists, whether that profile is shared or adapter-owned.
- `mapped-standard`: the source is admitted only as the listed source-neutral recording contract; no scalar clinical meaning is asserted.
- `platform-exclusive`: the source is admitted only through the adapter-specific output contract or contracts listed for its row because no shared clinical mapping represents it fully.
- `unmodeled`: the source element is inventoried, but no shared or platform-scoped profile models it and no output is admitted.
- `deferred`: the source has related data, but the Grove FHIR contracts admit no output for this meaning yet, because source evidence or semantics are insufficient for a conformant conversion.
- `intentionally-unsupported`: the contract deliberately refuses the conversion because any available representation would mislead or read as diagnostic.

These definitions are the normative ones and are not restated per guide.
A guide's mapping page adds only what admission means for its own outputs.
