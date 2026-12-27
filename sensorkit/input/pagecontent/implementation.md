<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

A SensorKit-facing producer must match an exact source token in the published adapter contract and fail closed unless that row admits the requested representation.

For a source-neutral Observation it declares exactly two direct `meta.profile` values: the listed Sensor profile and `sensorkit-observation`.
For a native payload it declares exactly the Sensor Recording Document and `sensorkit-recording-document`.
Platform-specific on-wrist, device-usage, and visit summaries declare only their exact SensorKit profile, which inherits the adapter envelope.

### Durable source identity

Every output carries one complete SensorKit record business Identifier and one exact source-type extension whose URL and code system are fixed by the published adapter contract.
Because SensorKit publishes no durable sample identifier, the producer maintains a durable acquisition ledger per authorized SensorKit stream.
Before conversion it atomically assigns an opaque record key to `[reset generation, monotonic delivery ordinal]`.
The generation changes only for an explicit cursor reset after the prior generation has no unresolved delivery; the ordinal increases across callback batches and never restarts for equal timestamps.
Before yielding records, persist the exact pending start ordinal and count, ordered keys and verification evidence, source bytes, and pre-yield cursor boundary.
The cursor advances only after the whole pending delivery is handed off durably.
Retrying that delivery reuses the same coordinates even if SensorKit splits or combines callback batches differently; a different acquisition receives a different key even when its bytes and source timestamp are identical.
A producer that starts a source cursor without persisted acquisition state, such as after a fresh installation or cleared storage, starts a new opaque stream partition, random and persisted with the cursor, so its coordinates never repeat an earlier cursor's in the same repository scope.

Measured values, serialized-content hashes, and sorting by measured timestamps are prohibited as identity inputs.
Callback order and multiplicity are preserved: no `Set`, payload-based deduplication, or `compactMap` may collapse byte-equal records.
A payload digest may verify retry consistency for an existing coordinate, but a mismatch fails closed and never selects a different identity.
The opaque key is not copied into `Resource.id`, and it does not assert equality across independent producers.

### Recording payload admission

The Recording Document represents exact bytes already supplied by the caller and exposes them either inline or at an immutable, resolvable attachment URL.
The [Sensor guide](https://grovealliance.org/fhir/sensor/waveforms.html#recording-documents) states the payload preconditions and the exact scope of Grove format validation; both apply here unchanged.
The mapper does not fetch attachment URLs, semantically reinterpret, sanitize, rewrite, or reserialize SensorKit data.
Two SensorKit-specific limits apply on top of that scope: the CSV checks are structural and lexical and do not enforce the per-column source-domain ranges stated in column meanings, and nothing parses the PPG binary grammar.

`native-recording-json` is strict UTF-8 JSON with an object or array root.
Byte-order marks, duplicate object member names, non-finite numeric values, scalar roots, malformed UTF-8, and malformed JSON are rejected.
Validation checks only this strict envelope; it does not reinterpret, sanitize, rewrite, or reserialize the bytes.
The carrying SensorKit source type supplies the source category and meaning; it does not select a per-stream JSON field schema in this guide, and a generic receiver treats payload members as opaque producer-defined data.

### ECG sessions

An ECG record is one uniform recording: consecutive voltage samples of one session with the same session state, frequency, lead and guidance.
A session in which none of these changes is one record.
Where one of them changes, the session is split there and becomes several records, one for each longest run of samples without a change, so every record states only facts that hold for all of its samples.
No voltage sample is left out, and none is resampled to join two parts.

Each part is a source record of its own: it has its own coordinate in the [acquisition ledger](#durable-source-identity) and therefore its own source-record Identifier, ECG Observation, Recording Document and conversion Provenance.
The Observation of a part covers the time from its first to its last voltage sample.
The admission rule of the ECG row applies to each part by itself, and a part with a single voltage sample is refused because it has no series.
The Recording Document of each part retains the identifier and all states of the whole session, so the session identifier is what the parts have in common.
No element of the Observation, DocumentReference or Provenance relates one part to another or states how many parts a session has.

### Structured summaries with native recordings

The document preserves heterogeneous detail omitted from a structured summary.
A structured device-usage result retains total unlock duration, screen wakes, and unlocks; the required Recording Document retains the complete application, notification, web-usage, and text-input-session representation.
The Observation has exactly one internal UUID `derivedFrom` reference to that document; both resources carry the same source-record identifier and distinct deterministic output identifiers.

Every SensorKit hybrid graph is bidirectional: the Observation's `derivedFrom` points to the Recording Document, the document's `context.related` points back, and both resources share one source-record identity.
The accelerometer, PPG, and wrist-temperature contracts additionally require caller-supplied acquisition or session bounds in `Observation.effectivePeriod` to contain every instant encoded in the accepted payload.
The same fail-closed containment check applies to a raw-only Recording Document's `context.period` whenever its registered inline payload grammar yields instant bounds; formats without derived bounds retain the producer's exact source-coverage assertion.
For those three registered-schema graphs, every summary count is derived by parsing that same payload; a separate caller-supplied count is never an authoritative input.
Generic `native-recording-json` links, such as keyboard metrics, define graph coherence without defining a per-stream JSON member schema or a generic summary algorithm.
The machine-readable `graphContract` on each catalog row states the exact resource pair, links, and, where applicable, coverage and derivation rules.

The linked Observation and DocumentReference examples illustrate individual resources rather than a complete exchange Bundle.
The catalog's `graphContract` defines the required resource pair, bidirectional references, coverage bounds, and derivation rules.
When those resources are assembled into a Mobile exchange Bundle, each record includes exactly one `sensorkit-conversion-provenance` for its source-record identifier.
Its sole source entity is that complete SensorKit record Identifier, and its internal UUID targets cover every structured and native output for the record.
A device-usage conversion uses one Provenance with both the structured summary and required native document as targets; omitting either target is nonconformant.

### Sensitive source context

SensorKit raw, visit, per-application, communication, face, and speech streams can be highly identifying even when participant and account identifiers are pseudonymous.
Profiles, canonicals, business identifiers, and Attachment hashes never grant access, express consent, or authorize disclosure.
The deployment separately governs consent and authorization, access control, pseudonym scope and linkability, data minimization, retention and deletion, and authorization for immutable attachment URLs.
A visit summary preserves a supplied `locationId` in `Observation.focus` as an identifier-only logical Location reference.
Its absolute Identifier system is owned by the deployment or exact source-store scope; the value is source context for recurrence analysis, not a Grove graph key, entry key, or retraction address.
It must not be incidentally copied into logs or object names.
The R4 SHA-1 Attachment hash is change detection only, not a signature, credential, or authorization token.

### Exchange Bundles

When resources are exchanged as a graph, the [Mobile exchange graph](https://grovealliance.org/fhir/mobile/observations.html#exchange-graph) contract applies unchanged.
A SensorKit record is one acquisition-ledger record: every output derived from it, including a device-usage summary together with its required native document, and its one conversion Provenance.
One Bundle carries one or more such records; a producer that uploads a delivery of many records as one object packs them into one Bundle, where they share their recording, application, and host Devices and their study context.
No receiver capacity, authentication, storage, retention, or transport rule is defined here.

### Retracting a source record

Emit a source-record-retracted Provenance in a Grove Mobile Retraction Bundle when the producer can establish that a prior SensorKit source record is no longer exposed; the [Mobile retraction contract](https://grovealliance.org/fhir/mobile/observations.html#retraction-bundles) governs its shape, target roles, and meaning.
The SensorKit trigger is the acquisition-ledger record: one retraction addresses that whole source record, so a receiver suppresses every structured output and source artifact of every version of it; its targets are informative, and Devices are never retracted.

### Sleep-session native identity

`SRSleepSession.identifier` is the native identifier of a sleep session.
It is optional and governed like every other source-native identifier.
A deployment that has opted in to the [governed source identifier](https://grovealliance.org/fhir/mobile/observations.html#identity-and-deduplication) carries it exactly in one additional `Observation.identifier`, under an absolute deployment-governed namespace scoped to the source repository; a deployment that has not opted in omits it.
The native identifier has no Grove identifier-role coding.
It does not replace the acquisition-derived source-record or source-output identifier, change their preimages, or establish cross-install deduplication.
Its namespace must remain stable across retries.
Do not normalize the native string.

`effectivePeriod.start` is `startDate`, `effectivePeriod.end` is `startDate + duration`, and the duration quantity is the exact source duration in seconds. A zero duration remains zero; it does not justify inventing an end event, sleep stage, efficiency, or quality.

### Dependencies and terminology notices

The tables below list this guide's package dependencies and the notices for terminology used by its artifacts and examples.

{% include dependency-table-nontech.xhtml %}

{% include ip-statements.xhtml %}
