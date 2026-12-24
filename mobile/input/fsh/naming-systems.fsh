//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Instance: GroveStudyExportIdentity
InstanceOf: NamingSystem
Usage: #definition
Title: "Grove Study Export Identity"
Description: "The identifier namespace of the study-specific identifiers a study export states in place of record identifiers."
* id = "grove-study-export-identity-v0"
* name = "GroveStudyExportIdentity"
* status = #active
* kind = #identifier
* date = "2026-12-24"
* publisher = "Schmiedmayer Lab"
* description = "Holds identifiers derived from a Grove identifier and the study with that study's secret key, as studyExportIdentity in the exchange protocol catalog defines. A value names the same record in every export of one study and cannot be linked to another study without the key."
* uniqueId.type = #uri
* uniqueId.value = "https://grovealliance.org/fhir/mobile/NamingSystem/grove-study-export-identity-v0"
* uniqueId.preferred = true
