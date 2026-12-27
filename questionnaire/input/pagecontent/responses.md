<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

A [Grove Questionnaire Response](StructureDefinition-grove-questionnaire-response.html) records one administration of one exact Questionnaire version.

### Response identity and instrument resolution

`QuestionnaireResponse.identifier` is the stable business identifier for the submission.
Compare the complete `(system, value)` pair.
`Resource.id` identifies a resource within its exchange or persistence context, and `meta.versionId` identifies a stored revision where versioning is used; neither replaces the business identifier.

`QuestionnaireResponse.questionnaire` contains the exact `Questionnaire.url|version`.
The value has one `|` separator and no fragment.
Resolve the instrument before processing any answer.

### Response language

`QuestionnaireResponse.language` is required and names the language the participant saw.
It is the instrument's base language or a language it [offers](instruments.html#languages-and-translations): one that a participant-visible string is translated into with content, compared case-insensitively.
A translation of `purpose`, `useContext`, or a code display alone offers no language.
A filler that renders the `es` translation for an `es-US` participant records `es`, the language it actually showed; `es-US` would name a translation the instrument does not offer.
The paired validator reports a language the instrument does not offer as `pair-response-language`.

### Lifecycle and participation metadata

The response status determines how completeness rules and answer data are interpreted:

| Status | Interpretation |
|---|---|
| `in-progress` | Required answers may be absent, and population work may remain incomplete. |
| `completed`, `amended` | Enabled, required, and validation rules must be satisfied. |
| `stopped` | The resource may preserve a deliberately incomplete administration. |
| `entered-in-error` | The response is no longer usable answer data: it asserts that the answers were recorded in error. Preserve it when audit requirements apply, but do not treat its answers as valid for analysis or submission. |

`entered-in-error` is not the same act as a Grove [retraction](https://grovealliance.org/fhir/mobile/observations.html#retraction-bundles).
Retraction says a source record is no longer exposed and deliberately asserts nothing about whether the prior statement was erroneous; `entered-in-error` asserts exactly that it was.
When a response has been projected into exchange records, its outputs are withdrawn by a retraction of the response's source record, which suppresses every output of every version of that record, independently of the response's own status; typed source-output targets naming those outputs are informative.

`authored` is when the answers were gathered or authored, not necessarily when the resource was transmitted or stored.
`subject` identifies who the answers concern and is a required reference to a Patient; `author` identifies who recorded the answers; and `source` identifies who supplied them.
These roles may identify different actors and must not be inferred from one another.

The instrument declares `Patient` as its subject type, and the response subject matches it.
The paired validator checks this cross-resource rule after resolving the exact instrument and rejects a `Reference.type` that contradicts a type visible in the literal or contained target.
A declared type is either the relative R4 resource code (for example, `Patient`) or its exact core canonical (`http://hl7.org/fhir/StructureDefinition/Patient`); an arbitrary URI is not accepted merely because its last path segment resembles a resource type.
The official FHIR Validator remains authoritative for the base `author` and `source` target constraints.

The standard `questionnaireresponse-completionMode` extension contains exactly one Coding with ParticipationMode system and code `ELECTRONIC`.
Its display is descriptive and is not constrained.

### Response item structure

Every response item repeats the matching Questionnaire `linkId`.
Response item `text` is optional.
When present, it equals the base `Questionnaire.item.text` of the exact instrument, character for character, which is also what the HL7 FHIR Validator requires.
The [R5 comment on the element](https://hl7.org/fhir/R5/questionnaireresponse-definitions.html#QuestionnaireResponse.item.text) says the text SHOULD be identical to the Questionnaire item's text and gives one reason it cannot be strictly enforced, a Questionnaire updated after the response; an exact `url|version` removes that reason.
A producer that rendered a translation therefore omits `text`; `language` records what the participant read, and the instrument's translation into that language recovers the wording.
Omitted text is never an issue, and text that differs from the base is reported as `pair-item-text`.
Resolve the exact instrument to obtain authoritative prompts, choices, conditions, and constraints.

Coded answers follow the same rule.
When `QuestionnaireResponse.language` differs from the instrument's base language, an answer `Coding` carries `system` and `code` and omits `display`, because those two identify the answer.
In the base language, a display that is present equals the option's base display.
The paired validator compares `system` and `code` only and never checks a display.

The Questionnaire hierarchy determines where child response items are represented:

| Questionnaire relationship | QuestionnaireResponse location |
|---|---|
| Child of a group | Directly in the group's `item` array |
| Child of a question | In `answer.item` for the particular parent answer that established its context |

Moving an answer-context child beside its parent question changes its meaning and is not conformant.

### Answer datatypes

Use the answer field dictated by the Questionnaire item type:

| Questionnaire `item.type` | QuestionnaireResponse answer |
|---|---|
| boolean | `valueBoolean` |
| decimal | `valueDecimal` |
| integer | `valueInteger` |
| date | `valueDate` |
| dateTime | `valueDateTime` |
| time | `valueTime` |
| string, text | `valueString` |
| url | `valueUri` |
| choice | `valueCoding`, or the type of its `answerOption` values |
| open-choice | `valueCoding`, or the type of its `answerOption` values, for a listed choice; `valueString` for other text |
| quantity | `valueQuantity` |
| attachment | `valueAttachment` |
| group, display | no answer value |

Reference answers are not accepted by this contract.
Preserve the full Coding, Quantity, or Attachment instead of flattening it to display text; a response in a translation omits the Coding's display, as [response item structure](#response-item-structure) explains.

### Comparison semantics

Temporal answers retain their R4 datatype and lexical precision.
Comparisons normalize a `dateTime` offset to the represented instant but do not invent a missing month, day, or fractional-second precision.
Every stated fractional digit counts: two times with the same number of fraction digits are equal only when every digit is.
Core `enableWhen` and FHIRPath differ here: FHIRPath treats seconds and their fraction as one precision, so `12:00:00` equals `12:00:00.0` in an `enableWhenExpression` and the same comparison is indeterminate in core `enableWhen`.
A `dateTime` without a time names no instant, so it compares with the calendar day the other value states in its own offset: `2026-12-03T00:30:00+01:00` is after `2026-12-02` and equal to `2026-12-03`, and its order against `2026-12` is indeterminate.
When two precision ranges overlap without denoting the same value, the comparison is indeterminate; completion fails closed when the enablement of an item stays unknown because of it.
The Grove FHIR contracts admit leap-second values only at whole-second precision and reject fractional leap seconds.

For quantities with coded units, equality compares the numeric `value` and the coded unit identity (`system` and `code`).
The `unit` element is presentation text in that case, so `kg` and `kilogram` remain equal when both carry the same UCUM code.
When both quantities omit coded unit identity, equality instead compares the numeric value and `unit` text; a coded and an uncoded Quantity are not equal.
Order compares numeric values only when both quantities carry the same coded unit; quantities that differ in coded unit or carry only `unit` text have no determinate order, and the guide does not convert units.
`Quantity.comparator` is a modifier element: a Quantity with one states a bound, not a value.
A comparison with an answer that has a `comparator` is therefore indeterminate, also against a `minQuantity` or `maxQuantity` bound, which such an answer does not satisfy.
Unit-option membership is a separate Coding comparison against the Quantity's `system` and `code`; it is not equality with the complete Quantity.
When `sdc-questionnaire-unitOpen` is `optionsOrType`, an answer may have another coded unit, and when it is `optionsOrString`, a unit text without a `code`.
The guide does not restrict the other coded units to a `sdc-questionnaire-unitSupplementalSystem`.

An importer, an editor's publication, and a validator SHALL refuse a Questionnaire with an `enableWhen` condition whose answer:

- has a type that does not fit the question, such as a code for a date question;
- is a boolean, a string, or a Coding while the operator is `>`, `<`, `>=`, or `<=`;
- is a Coding without a `code` or a Quantity without a `value`;
- is a Quantity with a unit `code` and no `system`, or with a `comparator`;
- is a Quantity without a unit `code` while the operator is `>`, `<`, `>=`, or `<=`;
- is a Quantity with such an operator in a unit that is not among the `questionnaire-unitOption` units, when the question lists any and its `sdc-questionnaire-unitOpen` is not `optionsOrType`; or
- is a date or time that does not exist, such as `2026-02-29`, or has a fractional leap second.

Such a condition never has an outcome, whatever the answers are.
When some of the permitted answers have no order to the condition because of their unit or type, the Questionnaire is accepted with a warning.
The warning `qg-enable-condition-unit-1` applies to a Quantity condition with `>`, `<`, `>=`, or `<=` unless its unit is the only `questionnaire-unitOption` unit of the question and `sdc-questionnaire-unitOpen` allows no others.
With the condition "more than 70 kg", for example, a participant who answers in g cannot complete the response.
The warning `qg-enable-condition-type-1` applies to any other accepted condition with such an operator on an `open-choice` question, whose free text has no order, and on a `choice` question whose options have several types.
An answer type fits when `enableWhenAnswerTypes` in `catalog/questionnaire-authoring.json` lists it for the item type; `exists` takes a boolean on every question.
For a `choice` or `open-choice` question with `answerOption`, the types of the options take the place of the Coding; a decimal does not fit integer options.
An importer and an editor name the item and the reason in their error.

### Enablement, required items, and repetition

In a completed or amended response, every enabled item marked `required=true` is present, and every enabled required question has an answer.
Disabled items are omitted.
Core `enableWhen` is evaluated against the response; expression-based enablement requires a conforming FHIRPath engine.
Comparisons inside an `enableWhenExpression` follow FHIRPath instead of the rules on this page, also for repeated and omitted questions, and its final result decides as [Conditions, expressions, and evaluation context](instruments.html#conditions-expressions-and-evaluation-context) states.
Time-dependent FHIRPath functions (`now()`, `today()`, `timeOfDay()`) are evaluated at an explicit instant in an explicit zone, never at whatever the evaluating device happens to use.
While a participant answers, that is the current instant in the participant's zone; a stored response is evaluated at `authored`, in the UTC offset `authored` carries.
Calculated answers are recomputed at `authored` before a completed or amended response is exported, so re-evaluating it later on any device yields the same values and the same enablement.

When `repeats` is false or absent, a question has at most one answer and a group has at most one response occurrence in its parent context.
A repeating question carries multiple answers in one response item.
A repeating group is represented by multiple group-item occurrences.
When the question an `enableWhen` refers to occurs more than once, the condition reads the nearest occurrence reachable by tracing first the ancestor axis, then the preceding axis, then the following axis, as the [R4 definition of `enableWhen.question`](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.enableWhen.question) specifies.
Every item has an occurrence in every repetition of its enclosing groups and beneath every answer of its enclosing question, also where the response omits it; an omitted question is an occurrence without answers.
A question that precedes the item in the same repetition is therefore read from that repetition, also when the response omits it there.
A question that follows the item in a repeating group is read from the previous repetition, and in the first repetition from that repetition.
A condition of an item beneath an answer that refers to the enclosing question reads every answer of that question.
A question or group beneath a question belongs to one of its answers and is disabled while the question has no answer.
A `display` item beneath a question annotates the question itself, such as help text or slider labels: it is enabled whenever its question is enabled and its own conditions hold, also before the question is answered.
An answer without a value still counts as an answer here.
A core `enableWhen` condition of an item after a repeating group that refers to a question inside the group reads the last repetition.
The answers of a disabled question count as absent, also when an earlier occurrence of the question is enabled.
A core `enableWhen` condition with `!=` is true when no answer of the question equals the condition's answer, also when the question has no answer; a condition with `=`, `>`, `<`, `>=`, or `<=` is true when at least one answer satisfies it.
In an `open-choice` question, free text is not equal to a code, and a code is not equal to free text.
An integer and a decimal compare by their exact value: the integer `80` equals the decimal `80.0` and is less than `80.5`.
A condition the guide [refuses](#comparison-semantics) cannot be evaluated, whether or not the question has an answer.
An item whose enablement depends on itself, through its conditions or its enclosing items, cannot be evaluated; a condition that cannot be evaluated creates no such dependency.
For enabled items, `questionnaire-maxOccurs` always limits occurrences; `questionnaire-minOccurs` is enforced when the response is `completed` or `amended`.
An option marked exclusive cannot be combined with another answer.

When an item declares `answerOption`, a response value matches one inline option.
An `open-choice` item may instead contain unlisted free text in `valueString`.
For `answerValueSet`, the Coding belongs to the resolved ValueSet version.
A display string alone never proves membership.

The [completed example](QuestionnaireResponse-GroveWeeklySymptomCheckInResponseExample.html) shows group wrapping, a boolean answer, and a coded follow-up nested in `answer.item`.
The [Spanish example](QuestionnaireResponse-GroveWeeklySymptomCheckInSpanishResponseExample.html) answers the same instrument from its Spanish translation: it names `es` and carries neither item text nor an answer display.
