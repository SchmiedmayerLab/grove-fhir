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
- Withings type 130, the atrial fibrillation result, is carried as one of the 14 values Withings documents, in [Withings ECG Classification](https://grovealliance.org/fhir/withings/StructureDefinition-withings-ecg-classification.html).
  It is read as the result of an electrocardiogram, because the Heart v2 service documents the same values for its electrocardiogram recordings, and type 139 is the result from the optical sensor.
  Its `method` names the Withings algorithm, so the result is not read as the HealthKit classification or as a diagnosis.
  A value that Withings does not document has no output, and the producer reports `mobile-input.unsupported-source-value`.
- Withings type 139, the atrial fibrillation result from the optical sensor, has no output, because Withings documents no values for it.
- A Withings measure group or workout with `attrib` `1` has no output, because Withings documents that it may belong to other users as well.
  The producer reports `mobile-input.unsupported-source-value`.
  Every other `attrib` value, and a workout without `attrib`, is converted.
- A Withings measure group with `category` `2` is a goal the user set and not a measurement, so it has no output, and the producer reports `mobile-input.unsupported-source-value`.
  Only a measure group with `category` `1` is converted.
- Withings body-segment fat and muscle masses stay refused: the consumed shape does not recover which segment a value belongs to.
- Withings systolic and diastolic values become one blood-pressure panel only when both occur in the same provider measure group.

See [`catalog/providers-adapter.json`](https://grovealliance.org/fhir/catalog/providers-adapter.json) for every exact source token, element, unit conversion, grouping rule, semantic profile, and definitive status.
The [authoritative status matrix](status-matrix.html) lists every provider field and the atomic Withings grouped mapping in that contract.
The [Withings walkthrough](walkthrough.html) shows the grouped blood-pressure mapping end to end, from measure-group JSON to the emitted exchange Bundle.

### Capture mode

A record that the provider documents as entered manually states `manual-entry` in the [Grove Recording Method](https://grovealliance.org/fhir/mobile/StructureDefinition-grove-recording-method.html) extension of every Observation derived from it.

| Provider | Source field | Values | Records |
|---|---|---|---|
| Withings | `attrib` | `2`, `4` | measure groups and workouts |
| Oura | `source` | `manual` | workouts |
| Google Health | `dataSource.recordingMethod` | `MANUAL` | data points of every converted type |

Every other value, and a record without the field, states no recording method.
Oura does not define its workout sources, and Google does not document whether a person started a measurement that a device took, so no provider value states `actively-recorded` or `automatically-recorded`.
Fields that describe a part of a record or a later edit, such as the Withings `manual_distance` or the Google `manuallyEdited`, state no recording method either.

The extensions of a provider Observation stand in this order: recording method, gateway Device, research studies, provider, provider source type.

### Coding displays

A display is part of an output's content, so two producers derive the same record version only if both state the same displays.
The code of a measurement or component carries the `display` that the measurement catalog states for it, or none if the catalog states none.
`Observation.category` carries exactly the coding that the measurement catalog states for the measurement, with its `display`, and is absent if the catalog states none.
The codings of a result, including the provider's exact workout type, carry no `display`.
A method that the measurement fixes carries the `display` that the measurement catalog states for it.
A method that the adapter selects from several carries no `display`.
The recording method carries the `display` `Manual entry`.
The Withings, Google Health and Oura examples follow these rules; examples of the other guides are not provider outputs and may state other displays.
The producer check enforces these rules; the official Validator does not.

### Workout activities

A workout Observation states a code of the shared [Grove Workout Activity](https://grovealliance.org/fhir/mobile/CodeSystem-grove-workout-activity.html) vocabulary.
Withings states the activity in the workout's `category`, and Google Health in `exercise.exerciseType`.
The value carries the shared coding first and the provider's exact type second, from [Withings Workout Category](https://grovealliance.org/fhir/withings/CodeSystem-withings-workout-category.html) or [Google Health Exercise Type](https://grovealliance.org/fhir/google-health/CodeSystem-google-health-exercise-type.html).
The classification follows the [HealthKit adapter](https://grovealliance.org/fhir/healthkit/mapping.html#workouts): a value that the shared vocabulary names, or whose activities are all a kind of one shared activity, maps to that activity.
Every other value maps to `other`.
A value that the provider adds later is not in the code system: it carries only the shared code `other`, and its exact text in `valueCodeableConcept.text`.
A related activity that is not such a kind also maps to `other`: water aerobics is not swimming, and a treadmill session can be running or walking.
Withings `22` Football maps to `other`, because Withings does not say which kind of football it means.
Google Health `KYUDO` is archery and `HEMA` is mostly fencing with historical weapons.
The shared vocabulary has neither archery nor fencing, so both map to `other`, as the types `ARCHERY` and `FENCING` do.
Withings `578` Qigong maps to `other`, because the shared vocabulary has no activity for it.

| Grove workout-activity code | Withings `category` | Google Health `exerciseType` |
| --- | --- | --- |
| `running` | `2` Run, `307` Indoor running, `498` Trail Running | `CANICROSS`, `INCLINE_RUN`, `RUNNING`, `SKYRUNNING`, `STROLLER_RUN`, `TRACK_RUN`, `TRAIL_RUN`, `ULTRA_RUNNING` |
| `walking` | `1` Walk, `306` Indoor walk, `542` Walk With Walker, `543` Walk With Cane, `559` Dog Walking, `566` Nordic Walking, `594` Rucking | `DOG_WALKING`, `INCLINE_WALK`, `NORDIC_WALKING`, `POWER_WALKING`, `RACE_WALKING`, `RUCKING`, `STROLLER_WALK`, `TREADMILL_WALK`, `WALKING`, `WALK_WITH_WEIGHTS` |
| `cycling` | `5` BMX, `6` Bicycling, `308` Indoor cycling, `518` Track Cycling, `523` Mountain Biking, `524` Gravel Biking, `525` E-Biking, `526` E-Mountain Biking, `527` Handcycling, `528` Velomobile, `547` Spinclass | `ASSAULT_BIKE`, `BIKEPACKING`, `BIKING`, `BMX`, `CYCLOCROSS`, `ELECTRIC_BIKE`, `GRAVEL_BIKING`, `HAND_CYCLING`, `MOUNTAIN_BIKE`, `OUTDOOR_BIKE`, `SOULCYCLE`, `SPINNING`, `STATIONARY_BIKE`, `TRACK_CYCLING` |
| `hiking` | `3` Hiking | `BACKPACKING`, `HIKING` |
| `swimming` | `7` Swimming | `SWIMMING`, `SWIMMING_OPEN_WATER`, `SWIMMING_POOL` |
| `strength-training` | `16` Lift weights, `540` Seated Strenght, `571` Calisthenics, `596` Resistance Band Training | `BODY_WEIGHT`, `CALISTHENICS`, `CORE_TRAINING`, `FREE_WEIGHTS`, `FUNCTIONAL_STRENGTH_TRAINING`, `ISOMETRIC_TRAINING`, `OLYMPIC_WEIGHTLIFTING`, `POWERLIFTING`, `RESISTANCE_BANDS`, `SANDBAG_TRAINING`, `STRENGTH_TRAINING`, `TRX`, `WEIGHTLIFTING`, `WEIGHTS`, `WEIGHT_MACHINES` |
| `high-intensity-interval-training` | `550` HIIT | `HIIT`, `TABATA_WORKOUT` |
| `yoga` | `28` Yoga | `COREPOWER_YOGA`, `Y7_STUDIO`, `YOGA`, `YOGA_ACRO`, `YOGA_AERIAL`, `YOGA_ASHTANGA`, `YOGA_BIKRAM`, `YOGA_HATHA`, `YOGA_KUNDALINI`, `YOGA_POWER`, `YOGA_RESTORATIVE`, `YOGA_VINYASA`, `YOGA_YIN` |
| `pilates` | `19` Pilates | `CLUB_PILATES`, `MAT_PILATES`, `PILATES`, `PILATES_REFORMER` |
| `rowing` | `187` Rowing, `595` Indoor Rowing | `ROWING`, `ROWING_MACHINE`, `ROW_HOUSE` |
| `elliptical` | `18` Elliptical | `ELLIPTICAL` |
| `stair-climbing` | `491` Stair Stepper | `STAIRCLIMBER` |
| `dancing` | `29` Dancing, `188` Zumba, `534` Hip Hop, `544` Breaking, `549` Flamenco Dancing | `AFROBEATS`, `BACHATA`, `BALLET`, `BALLROOM_DANCE`, `BELLY_DANCE`, `BHANGRA`, `BOLLYWOOD_DANCE`, `BOLLYX`, `BREAKDANCING`, `CLOGGING`, `CONTEMPORARY_DANCE`, `COUNTRY_TWO_STEP`, `DANCEHALL_DANCE`, `DANCE_CARDIO`, `DANCING`, `FLAMENCO`, `HEELS_DANCE`, `HIP_HOP`, `HOUSE_DANCE`, `JAZZ_DANCE`, `KIZOMBA`, `KRUMPING`, `LATIN_BALLROOM`, `LINE_DANCING`, `LYRICAL_DANCE`, `MERENGUE`, `MODERN_DANCE`, `MUSICAL_THEATRE_DANCE`, `POPPING_AND_LOCKING`, `SALSA`, `SHUFFLE_DANCE`, `SWING_DANCE`, `TANGO`, `TAP_DANCE`, `VOGUING`, `ZUMBA` |
| `tennis` | `12` Tennis | `TENNIS`, `WHEELCHAIR_TENNIS` |
| `table-tennis` | `13` Table tennis | `TABLE_TENNIS` |
| `badminton` | `15` Badminton | `BADMINTON` |
| `squash` | `14` Squash | `SQUASH` |
| `basketball` | `20` Basket-ball | `BASKETBALL`, `WHEELCHAIR_BASKETBALL` |
| `soccer` | `21` Soccer, `585` Futsal | `BLIND_FOOTBALL`, `FUTSAL`, `SOCCER` |
| `american-football` | none | `FOOTBALL_AMERICAN` |
| `baseball` | `191` Baseball | `BASEBALL` |
| `volleyball` | `24` Volley-ball, `490` Beach volleyball | `VOLLEYBALL`, `VOLLEYBALL_BEACH` |
| `golf` | `27` Golf | `GOLF` |
| `boxing` | `30` Boxing | `BOXING`, `RUMBLE_BOXING`, `TITLE_BOXING_CLUB` |
| `martial-arts` | `32` Wrestling, `33` Martial arts, `535` Muaythai, `536` Taekwondo, `537` Judo, `567` Sumo Wrestling, `577` Tai Chi, `581` Karate, `582` Kickboxing | `AIKIDO`, `CAPOEIRA`, `CATCH_WRESTLING`, `JIU_JITSU`, `JUDO`, `KARATE`, `KENDO`, `KICKBOXING`, `KRAV_MAGA`, `KUNG_FU`, `LETHWEI`, `MARTIAL_ARTS`, `MIXED_MARTIAL_ARTS`, `MUAY_THAI`, `SAMBO`, `SAVATE`, `SUMO_WRESTLING`, `TAEKWONDO`, `TAI_CHI`, `WING_CHUN`, `WRESTLING` |
| `skiing` | `34` Skiing, `529` Backcountry Skiing, `530` Nordic Skiing | `BACKCOUNTRY_SKIING`, `CROSS_COUNTRY_SKI`, `DOWNHILL_SKI`, `SKIING` |
| `snowboarding` | `35` Snowboarding | `SNOWBOARDING`, `SPLITBOARDING` |
| `other` | every other value | every other value |
| no output | `128` No activity | `EXERCISE_TYPE_UNSPECIFIED` |

Oura documents `activity` as text without a list of values, so there is no table and no code system for it.
Every Oura workout carries the shared code `other` as its only coding and the exact `activity` text in `valueCodeableConcept.text`.
A producer does not derive a shared activity from the text, also when the text reads like one.
The machine-readable table is `activityMapping`, with every documented type in `activityTypes` and the values that have no output in `activityExclusions`, in [`catalog/providers-adapter.json`](https://grovealliance.org/fhir/catalog/providers-adapter.json).

### Scaled values

Withings and Google Health send some values in another unit than the profile fixes.
Convert in decimal arithmetic, never in binary floating point.

- An integer scales exactly by a power of ten, as Withings `value` and `unit` do.
- A source member that the provider defines as a `double` follows the [HealthKit scaling procedure](https://grovealliance.org/fhir/healthkit/mapping.html#percentages): write the shortest round-trip decimal, move its decimal point, convert the result once to the nearest binary64, and write that binary64 as its shortest round-trip decimal.
  A `double` that the conversion does not scale keeps its shortest round-trip decimal.
- A duration that the conversion divides by 60 or 3600 is rounded half to even to four decimal places.

Write every value in plain decimal notation, without an exponent and without trailing zeros after the decimal point: 70000 g is `70` kg, and 420 minutes are `7` h.
For example, a Google Health weight of `36468.826548000005` g becomes `36.468826548` kg.
Producers in different languages then write the same value and derive the same record version.
The weight row of [`catalog/providers-adapter.json`](https://grovealliance.org/fhir/catalog/providers-adapter.json) states test values for the scaling in `scalingVectors`.

### Measurement time

Provider `effectiveDateTime` values and both `effectivePeriod` endpoints retain the exact source instant, including its fractional seconds.
Preserve each endpoint's supplied numeric UTC offset independently; a session may cross a daylight-saving transition.
Do not pass source timestamp strings through a floating-point date representation or round them to milliseconds before serialization or collection-window comparison.
Write the fraction digits as the source states them, including trailing zeros.
Compare the represented endpoints at their full written fractional precision on the UTC timeline.
The end must be at or after the start, with positive duration where the selected profile requires it.
Refuse a pair of full dateTime bounds if exact comparison cannot be established, including unsupported leap-second values.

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
