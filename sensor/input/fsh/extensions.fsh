//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Extension: GroveSensorECGPartPeriod
Id: grove-sensor-ecg-part-period
Title: "Grove Sensor ECG Part Period"
Description: "The exact first and last sample instants of the one part of an ECG recording that this component states. A component without it is a lead sampled over the whole effective Period, at the same time as the other components."
Context: Observation.component
* . ?!
* . ^isModifierReason = "The component states one part of the recording, sampled only during this period. A receiver that ignores the period would show the part as a lead recorded at the same time as the other components."
* value[x] 1..1 MS
* value[x] only Period
* valuePeriod.start 1..1 MS
* valuePeriod.end 1..1 MS
