<!--

This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT

-->

# Grove FHIR

[![Build and Test](https://github.com/SchmiedmayerLab/grove-fhir/actions/workflows/build-and-test.yml/badge.svg)](https://github.com/SchmiedmayerLab/grove-fhir/actions/workflows/build-and-test.yml)
[![Deployment](https://github.com/SchmiedmayerLab/grove-fhir/actions/workflows/pages.yml/badge.svg)](https://github.com/SchmiedmayerLab/grove-fhir/actions/workflows/pages.yml)
[![CodeQL](https://github.com/SchmiedmayerLab/grove-fhir/actions/workflows/codeql.yml/badge.svg)](https://github.com/SchmiedmayerLab/grove-fhir/actions/workflows/codeql.yml)
[![REUSE status](https://api.reuse.software/badge/github.com/SchmiedmayerLab/grove-fhir)](https://api.reuse.software/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.md)

The Grove FHIR Implementation Guides define international, reusable FHIR R4 contracts for mobile health data.
The Grove FHIR Mobile guide describes source-neutral Observations, recording and application Device roles, immutable conversion and retraction records packed into exchange Bundles, record versions, study context, and conversion provenance.
Platform adapters add source-specific mappings and deployment-scoped typed identifiers without changing shared resource semantics.
Swift, TypeScript, Kotlin, and other implementations produce FHIR resources conforming to these contracts.
This repository owns the guides, examples, negative corpora, and a producer-neutral validation kit; it never clones or executes an implementation repository.

The canonical namespace is `https://grovealliance.org/fhir`, where the published guides are hosted.
Every successful `main` build prepares a development preview with a clear development banner and source commit. The Pages workflow deploys that verified artifact and reports its expanded size; see the [hosting considerations](PUBLICATION.md#website-hosting).
Legacy Mobile HTML URLs redirect to `/mobile/ci-build/`. Bulk ZIP and Validator downloads live in the matching `fhir-bulk-downloads` Actions artifact; each guide links to download instructions. FHIR packages and individual resources remain on Pages.
Versioned publications are prepared separately with the standard FHIR Publisher; see the [release workflow](PUBLICATION.md#standard-fhir-publication).

## Documentation

Start with the [Grove FHIR Mobile guide](https://schmiedmayerlab.github.io/grove-fhir/) to understand the common resource model and copy a complete example.
The package graph is:

| Package | Layer and dependency |
|---|---|
| `org.grovealliance.fhir.mobile` | Source-neutral mobile measurements, exchange graphs, Devices, conversion provenance, and the payload format registry; foundation package |
| `org.grovealliance.fhir.questionnaire` | International Questionnaire and QuestionnaireResponse exchange; independent of the measurement graph and based on SDC R4 |
| `org.grovealliance.fhir.sensor` | Source-neutral SampledData, ECG, immutable raw Recording Documents, and Sensor conversion provenance; depends on Mobile |
| `org.grovealliance.fhir.clinical-records` | Source-neutral provider-issued clinical records and their accompanying files; depends on Mobile |
| `org.grovealliance.fhir.healthkit` | Apple HealthKit adapter; depends on Mobile, Sensor, and Clinical Records |
| `org.grovealliance.fhir.health-connect` | Android Health Connect 1.1 adapter; depends on Mobile |
| `org.grovealliance.fhir.sensorkit` | Apple SensorKit adapter; depends on Mobile and Sensor |
| `org.grovealliance.fhir.providers` | Google Health API, Oura, and Withings mappings; depends on Mobile and Sensor |
| `org.grovealliance.fhir.withings` | Withings-exclusive mappings; depends on Mobile, Sensor, and the Connected Provider Adapter |
| `org.grovealliance.fhir.oura` | Oura-exclusive mappings; depends on Mobile, Sensor, and the Connected Provider Adapter |
| `org.grovealliance.fhir.google-health` | Google Health API-exclusive mappings; depends on Mobile, Sensor, and the Connected Provider Adapter |
| `org.grovealliance.fhir.study` | Study protocols, assigned task occurrences, and their accepted questionnaire results; depends on Questionnaire |
| `org.grovealliance.fhir.scheduler` | Scheduled tasks, how their occurrences are calculated, and records of what the user has done; independent of the other packages |

Use the [HealthKit adapter](https://schmiedmayerlab.github.io/grove-fhir/healthkit/), [Health Connect adapter](https://schmiedmayerlab.github.io/grove-fhir/health-connect/), [Sensor and waveform guide](https://schmiedmayerlab.github.io/grove-fhir/sensor/), [Clinical Records guide](https://schmiedmayerlab.github.io/grove-fhir/clinical-records/), [SensorKit adapter](https://schmiedmayerlab.github.io/grove-fhir/sensorkit/), or [connected-provider adapter](https://schmiedmayerlab.github.io/grove-fhir/providers/) for the applicable already-obtained source data.
Use the [Questionnaire Exchange guide](https://schmiedmayerlab.github.io/grove-fhir/questionnaire/) to publish instruments and exchange their responses.
Use the [Study Exchange guide](https://schmiedmayerlab.github.io/grove-fhir/study/) to exchange the task occurrences a study assigns and the responses that complete them.
Use the [Scheduler guide](https://schmiedmayerlab.github.io/grove-fhir/scheduler/) to store the tasks of an application and what its user has done, for several devices and platforms.
Adapter packages define mappings and conformance; they do not fetch provider or platform data, authenticate to provider APIs, or prescribe persistence behavior.

## Development

Use a current Node.js LTS release, Ruby 3.3 to 4.0, a current Python 3 release, and Java 21 or newer. CI uses Java 25 LTS.
It uses lockfile-pinned SUSHI and Jekyll dependencies and downloads checksum-pinned FHIR Publisher and Validator releases.
Run `npm run dependencies:update` to refresh the build toolchain and external FHIR packages locally. The [dependency update guide](publication/dependency-compatibility.md) explains the workflow and validation.

```sh
npm ci
npm test
npm run pages:build
```

`pages:build` builds and validates the guides in dependency order, rejects Publisher QA errors or warnings, and assembles a guide-only local preview under `.build/pages`.
[Conformance/README.md](Conformance/README.md) documents how a producer validates emitted resources against packages built from the same Grove FHIR revision.

The [publication model](PUBLICATION.md) documents canonical routes, package checksums, and the release process.
The [naming and versioning conventions](CONVENTIONS.md) state when a persisted identifier may still change and how a client is expected to pin a release.

## Contributing

Contributions to this project are welcome.
Please make sure to read the [contribution guidelines](https://github.com/SchmiedmayerLab/.github/blob/main/CONTRIBUTING.md) and the [contributor covenant code of conduct](https://github.com/SchmiedmayerLab/.github/blob/main/CODE_OF_CONDUCT.md) first.
You can find a list of contributors in the [CONTRIBUTORS.md](CONTRIBUTORS.md) file.

## License

This project is licensed under the MIT License.
See [LICENSE.md](LICENSE.md) for more information.

## Citation

If you use this software, please cite it using the metadata in [CITATION.cff](CITATION.cff), which GitHub surfaces through the [*Cite this repository*](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-citation-files) button.

## Our Research

For more information, visit the [Schmiedmayer Lab GitHub organization](https://github.com/SchmiedmayerLab).

![Schmiedmayer Lab](https://raw.githubusercontent.com/SchmiedmayerLab/.github/main/assets/footer-light.png#gh-light-mode-only)
![Schmiedmayer Lab](https://raw.githubusercontent.com/SchmiedmayerLab/.github/main/assets/footer-dark.png#gh-dark-mode-only)
