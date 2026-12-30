<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

A [Grove Scheduler Task Version](StructureDefinition-grove-scheduler-task-version.html) is a `ServiceRequest` that describes one version of a task for one user.
This page describes its fields, except for the schedule, which has [its own page](schedules.html).

### Fields

| Field | Required | Content |
|---|---|---|
| `id` | yes | Identifies this version, see [Ids](changes.html#ids) |
| `identifier` | exactly one | The task identifier, with `system` and `value`. It is the same in all versions of the task |
| `status` | yes | `active`, `revoked`, `completed` or `entered-in-error`, see [Status of a version](changes.html#status-of-a-version) |
| `intent` | yes | `order` |
| `code.text` | yes | The title |
| `patientInstruction` | no | The instructions |
| `language` | no | The language of the title and the instructions, without their translations |
| `category` | no | What kind of task this is, for example to show an icon. If there are several, the first one that has both a system and a code counts. |
| `subject` | yes | The user, by a literal reference |
| `occurrenceTiming` | yes | The [schedule](schedules.html) and the active period |
| `replaces` | when there is one | The version that this one replaces |
| `instantiatesCanonical` | no | The definition that the task comes from, for example a component of a study |
| `authoredOn` | yes | When this version was written, with a time and an offset from UTC |

A version can't be `doNotPerform` or `asNeeded`.

These extensions belong to a version:

| Extension | Content | Without it |
|---|---|---|
| [Completion policy](StructureDefinition-grove-scheduler-completion-policy.html) | When the user may complete an occurrence | `anytime` |
| [Reminder](StructureDefinition-grove-scheduler-reminder.html) | When the user is reminded | No reminder |
| [Value](StructureDefinition-grove-scheduler-value.html), once for each value | Something that the application has attached | Nothing is attached |
| [Registration](StructureDefinition-grove-scheduler-registration.html) | Which application wrote the version, see [Task sets](changes.html#task-sets) | Someone else wrote it |
| [Ended by](StructureDefinition-grove-scheduler-ended-by.html) | Which application ended the version | It wasn't ended, or by someone else |

### Texts that are compared

Platforms compare identifiers character by character, and some escape characters when they read a URI.
Two devices would then see different identifiers.

- The `system` of an identifier, the `system` of a category, and the name of a task set only contain ASCII characters that need no escaping in a URI.
- The `value` of an identifier and the key of an attached value only contain ASCII characters without spaces.
- `subject.reference` is the same text in every resource of a user, because the [ids of versions](changes.html#ids) are calculated from it. An application without accounts uses one fixed reference.

### Title and instructions

A title and instructions carry their translations in the standard `translation` extension, and `language` names the language of the text itself.
No text and no translation is empty.

```json
"language": "en",
"code": {
  "text": "Measure your blood pressure",
  "_text": {
    "extension": [
      {
        "url": "http://hl7.org/fhir/StructureDefinition/translation",
        "extension": [
          { "url": "lang", "valueCode": "de" },
          { "url": "content", "valueString": "Blutdruck messen" }
        ]
      }
    ]
  }
}
```

Every device shows the translation that fits its user best.
Which one that is depends on the platform.

### Completion policy

The policy limits when the user may complete an occurrence.
*Today* is the current local date on the device.

| Code | The occurrence can be completed |
|---|---|
| `anytime` | always, also before it starts |
| `same-day` | when today is the date of the occurrence |
| `after-start` | from its start on, without an end |
| `same-day-after-start` | from its start until the end of that date |
| `during` | from its start until its end |

An application checks the policy when the user completes something.
It never uses the policy to reject or hide a completion that is already stored, because the user might have completed it on another device, or before the policy changed.
The policy doesn't limit skipping.

### Reminder

`valueBoolean` with `true` means that the user is reminded when the occurrence starts.
For an occurrence that takes the whole day, the application chooses the time.
`valueTime` names a local time on the date of the occurrence instead.

A reminder is only for open occurrences.

### Attached values

An application can attach values to a task, for example what it does when the user starts it.
Every value has a key, and either a simple value or JSON:

| The value is | Part |
|---|---|
| a text that isn't empty and that FHIR allows as a `string` | `value` as `valueString` |
| a whole number that fits into 32 bits, also if it was written as 3.0 | `value` as `valueInteger` |
| another number with up to 15 digits | `value` as `valueDecimal` |
| `true` or `false` | `value` as `valueBoolean` |
| anything else, such as an object, a list, an empty text, or a number with more digits | `json`: the JSON as a `valueString`, without spaces, and with the names of each object sorted by their UTF-8 bytes |

- Two values are the same if they mean the same. The order of the names in an object doesn't matter, and neither does how a number is written. Texts are compared character by character.
- An application must not attach numbers beyond about 10^100, or closer to 0 than 10^-100, because platforms store them differently.
- The values are written after all other extensions, sorted by their keys, so that all devices write the same resource.
- A value never changes when a task is due. A reader therefore leaves out a value that it doesn't understand, and still uses the version.
