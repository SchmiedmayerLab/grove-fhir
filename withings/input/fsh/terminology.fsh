//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

CodeSystem: WithingsAlgorithmCS
Id: withings-algorithm
Title: "Withings Algorithm"
Description: "The Withings algorithms whose results the Withings guide carries, stated in Observation.method."
* ^experimental = false
* ^caseSensitive = true
* ^content = #complete
* #ecg-atrial-fibrillation "Withings ECG atrial fibrillation algorithm" "The proprietary Withings algorithm that checks an electrocardiogram recorded on a Withings device for atrial fibrillation. Withings does not state its version with the result."
