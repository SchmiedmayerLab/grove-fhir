<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

Provider conversion begins with an exact source element in the published adapter contract.
Its status determines whether the element admits a shared Observation, a provider-specific Observation, a Recording Document, or no output.

### What each status admits here

The normative status-vocabulary definitions live on the [guide family page](https://grovealliance.org/fhir/mobile/guides.html#status-vocabulary) and mean the same thing in every guide.
What follows is only what admission produces for a provider element.

`supported` rows may produce the exact listed shared or provider-owned semantic Observation.
A `platform-exclusive` row produces the provider-owned semantic profile its catalog entry names, which states the vendor and exact nature of the value so nothing reads as a comparable shared measurement.
Every such Observation directly claims that semantic profile together with the reporting provider's exact adapter envelope; neither profile substitutes for the other. `mapped-standard` rows may produce only the listed two-profile Recording Document contract.
The other statuses do not authorize a FHIR output under this adapter profile.

Important fail-closed boundaries include:

- Google Health `blood-glucose` maps to the specimen-neutral glucose profile only when `bloodGlucose.specimen` is absent or `SPECIMEN_UNSPECIFIED`, because that profile states that the source supplies no specimen evidence.
  A data point that names a specimen has no output: the four specimen-specific glucose profiles belong to Health Connect.
- daily and sleep-session averages are not relabeled as point-in-time vital signs.
- sleep-stage duration summaries are not relabeled as stage intervals when the source does not provide their boundaries.
- proprietary vendor scores are carried only under provider-scoped profiles that name the vendor.
  Withings vascular age and Oura cardiovascular age are separate measurements, because they are undisclosed algorithms over different inputs and are not comparable.
- Withings types 196 (Nerve Response Score) and 229 (Electrochemical Skin Conductance) have no output: Withings documents no scale for the score and no unit for the conductance.
- a Withings atrial-fibrillation screening result is carried as a notification and never as a rhythm finding, on the same basis as the HealthKit irregular-heart-rhythm notification.
- Withings body-segment fat and muscle masses stay refused: the consumed shape does not recover which segment a value belongs to.
- Withings systolic and diastolic values become one blood-pressure panel only when both occur in the same provider measure group.

See [`catalog/providers-adapter.json`](https://grovealliance.org/fhir/catalog/providers-adapter.json) for every exact source token, element, unit conversion, grouping rule, semantic profile, and definitive status.
The [authoritative status matrix](status-matrix.html) lists every provider field and the atomic Withings grouped mapping in that contract.
The [Withings walkthrough](walkthrough.html) shows the grouped blood-pressure mapping end to end, from measure-group JSON to the emitted exchange Bundle.

### Scaled values

Withings and Google Health send some values in another unit than the profile fixes.
Convert in decimal arithmetic, never in binary floating point.

- An integer scales exactly by a power of ten, as Withings `value` and `unit` do.
- A source member that the provider defines as a `double` follows the [HealthKit scaling procedure](https://grovealliance.org/fhir/healthkit/mapping.html#percentages): write the shortest round-trip decimal, move its decimal point, and convert the result once to the nearest binary64.
  A `double` that the conversion does not scale keeps its shortest round-trip decimal.
- A duration that the conversion divides by 60 or 3600 is rounded half to even to four decimal places.

Write every value in plain decimal notation, without an exponent and without trailing zeros after the decimal point: 70000 g is `70` kg, and 420 minutes are `7` h.
For example, a Google Health weight of `36468.826548000005` g becomes `36.468826548` kg.
Producers in different languages then write the same value and derive the same record version.

### Measurement time

Provider `effectiveDateTime` values and both `effectivePeriod` endpoints retain the exact source instant, including its fractional seconds.
Preserve each endpoint's supplied numeric UTC offset independently; a session may cross a daylight-saving transition.
Do not pass source timestamp strings through a floating-point date representation or round them to milliseconds before serialization or collection-window comparison.
Write the fraction digits as the source states them, including trailing zeros.

A date-only aggregate needs the source's defined day boundary and a source-evidenced time zone before it can become an exact interval.
A retrieval clock, server time zone or participant's current location does not supply that evidence.
An offset on a timestamp identifies that instant's displacement from UTC; it does not establish an IANA time-zone name or the offset at another endpoint.

The source-precision override applies to measurement time.
Conversion Provenance retains its own conversion instant, and it never substitutes for a missing measurement timestamp.
These rules do not change the native adapters' millisecond canonicalization or Sensor `SampledData` timing.

### Google Health times

Google Health states an instant in UTC and the participant's offset in a separate member: `physicalTime` with `utcOffset` for a sample, and `startTime` and `endTime` with `startUtcOffset` and `endUtcOffset` for an interval.
Compose each FHIR `dateTime` from its own pair:

- Write the instant as local time at the offset, followed by the offset as `+hh:mm` or `-hh:mm`, or `Z` when the offset is zero.
  `Z` states the same offset as `+00:00`, and the output does not say whether the participant was in a place whose local time is UTC.
- Keep the fraction digits of the source instant as they are.
- Read the offset as a number of seconds, with fraction digits only if they are all zero, such as `-25200.000s`.
- Refuse the data point when the offset is absent, is not a whole number of minutes, or is larger than 14 hours in either direction.

For example, `2026-08-20T15:30:00.250Z` with `-25200s` becomes `2026-08-20T08:30:00.250-07:00`.
The `civilTime` members repeat the local time without an offset and are not used.
An offset names no time zone, so a Google Health output carries no `timezone` extension from it.
