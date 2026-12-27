<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

A conforming instrument is a [Grove Questionnaire](StructureDefinition-grove-questionnaire.html), derived from the SDC Base Questionnaire.
Treat it as a durable data definition rather than a sequence of screens.

### Identity and versioning

`Questionnaire.url` identifies the instrument across systems. It is required to be one absolute HTTP(S) canonical URL without `|` or a fragment.
`Questionnaire.version` identifies one immutable definition of that instrument.
This profile requires a valid Semantic Versioning 2.0.0 value and the standard `artifact-versionAlgorithm` extension fixed to `semver`.

Increment the version whenever an interpretation-relevant property changes: item meaning, datatype, answer choices, required state, condition, constraint, or hierarchy.
Translations are content too: adding, removing, or changing one needs a new version.
Never publish different content with the same `url|version`.

For `answerValueSet` and `unitValueSet`, use a versioned canonical whenever the ValueSet publisher supplies stable versions.
A response can then be checked against the same terminology content that the respondent saw.

### Languages and translations

`Questionnaire.language` is required and names the BCP 47 language of every base string in the instrument.
Every other language lives in the same resource, in the standard [`translation` extension](https://hl7.org/fhir/extensions/StructureDefinition-translation.html): `lang` names the language and `content` holds the translated string.
This is the mechanism [FHIR language support](https://hl7.org/fhir/R4/languages.html) defines for any string, and the one [SDC rendering](https://hl7.org/fhir/uv/sdc/STU4/rendering.html#language) points form fillers to.

Translate every string a participant sees: `title`, `description`, `item.text` with its `rendering-markdown` equivalent, `item.prefix`, the answer option displays and string values with their `questionnaire-optionPrefix`, the concept displays of a contained ValueSet an item names in `answerValueSet` (from its expansion, nested levels included, when it has one, otherwise from its compose), the unit displays of `questionnaire-unit`, `questionnaire-unitOption`, and a contained `questionnaire-unitValueSet`, the `human` message of a `targetConstraint`, the title of an `itemMedia` attachment, the label of a `questionnaire-supportHyperlink`, and the values of the short-text, `entryFormat`, and open-label extensions.
`purpose`, `useContext`, item codes and observation-extraction categories are not shown to participants and need no translation.
The release lists these texts as data in `catalog/questionnaire-translatable-texts.json`, and `questionnaire/fixtures/translation/cases.json` holds the shared cases that every implementation checks.
The texts of an item marked `questionnaire-hidden`, and of everything beneath it, are not listed, because a participant never sees them.
The display of a coding from UCUM (`http://unitsofmeasure.org`) is its code, which is the same in every language, so it is not listed.
`qg-ucum-display-1` warns about a UCUM code with another display.
A language is offered when at least one listed string has a translation with content into it, and complete when every listed string with content has one; tags compare without regard to case.
A translation never repeats the base language, and one string carries at most one translation per language; `qg-translation-1` checks both.
A `valueString` answer option is data, not display.
Its base value is what a response stores; a translation attached to it only changes what the participant reads.

One `url|version` names exactly one Questionnaire, and all of its languages live in that resource.
Never publish a separate resource per language under a shared `url|version`, because a response naming it could no longer be resolved to one content.
Per-locale Questionnaire files may remain an authoring format, provided the published study content merges each instrument into one multilingual Questionnaire.
Articles, images, and other study content that is not a FHIR Questionnaire stay per-locale files.

A filler selects the rendering language in three steps, comparing tags case-insensitively:

1. a translation whose `lang` equals the participant's language tag, for example `es-US`;
2. otherwise a translation in that tag's primary language, for example `es`;
3. otherwise the base strings.

The [Weekly Symptom Check-In](Questionnaire-GroveWeeklySymptomCheckInExample.html) is written in English and carries a Spanish translation of its title, prompts, prefixes, and answer displays.

### Item identity and hierarchy

`Questionnaire.item.linkId` is the join key between the instrument and every response.
It is not display text and should not encode the item's current position.
Use concise, durable values such as `pain-present` and `pain-severity`; do not reuse a `linkId` within one Questionnaire.

Groups organize related items. Questions nested beneath another question are answered in the context of one parent answer.
Item order is meaningful and should be preserved.
Every question and display item has text; a structural group may omit a heading.

### Answer types and choices

For answer-bearing questions, use the standard R4 item types boolean, decimal, integer, date, dateTime, time, string, text, url, choice, open-choice, quantity, and attachment.
Use `group` and `display` for structural content.
Reference questions and reference-valued answer options are outside this exchange contract.

For a small fixed list, place allowed values in `answerOption`.
For a maintained code set, use `answerValueSet`.
Scoring weights are supported only on inline answer options: `itemWeight` sits on the `answerOption` or its `valueCoding`.
`qg-weight-1` refuses an item weight in a contained ValueSet, so an option from `answerValueSet` carries no weight.
A canonical names exactly one contained ValueSet: a contained ValueSet without a version is the only one with its url, and `qg-contained-value-set-1` refuses two that share a url and version.
A code that an expansion lists only as `abstract` is a heading: it cannot be an answer, an initial value, or a unit, even if the `compose` of the ValueSet includes it.
When `sdc-questionnaire-unitOpen` is `optionsOrType`, an answer and an initial Quantity take any coded unit without a check of the unit ValueSet, including one marked `abstract`.
A `choice` question takes the types its `answerOption` values use, and a `Coding` when it has an `answerValueSet` or no options.
This is the guide's reading of FHIR: R4 and SDC describe the answer of a `choice` question as a Coding, while R4 also allows integer, date, time, and string options, and the FHIR Validator accepts such answers.
An `open-choice` question also takes a free `string`.
Answers and `enableWhen` conditions follow the same rule: a `choice` question with the options `valueInteger` 1 and 2 takes `valueInteger` 2 as an answer and `answerInteger` 2 in a condition, and an `open-choice` question with coded options takes one of its Codings or a text such as `Teal`.
Preserve system and code, not only display.

An integer, date, time, or string question can also list `answerOption` values, which have the type of the question (`qg-option-type-1`, `answerOptionTypes` in `catalog/questionnaire-authoring.json`).
Other item types take no options, also decimal, dateTime, and quantity, for which R4 defines no option type.
The options state the allowed answers, so `minValue`, `maxValue`, `minLength`, and `regex` are not used beside them, and no option is longer than `maxLength` (`qg-option-limits-1`).
On an `open-choice` question, `minLength` and `regex` remain allowed and apply to the free text only.
Like `qg-length-1` and `qg-regex-1`, this departs from SDC, which uses no such limit on a question with options; the same holds for `maxLength` beside options.

An `initial` value has the answer type of its item, without conversion: a decimal question starts with a `valueDecimal`, not a `valueInteger` (`qg-initial-type-1`).
A form stores an unchanged initial value as the answer, so an initial code is in the `answerValueSet`, and the unit of an initial Quantity is one of the `questionnaire-unitOption` units (`qg-initial-unit-1`) or in the `questionnaire-unitValueSet`, unless `sdc-questionnaire-unitOpen` allows others.
The reference validator checks the ValueSet when it is contained or supplied (`qg-initial-value-set`).
An initial Quantity without a `value` states the default unit.
A question with `answerOption` preselects an option with `initialSelected` instead of `initial`, and only a repeating question starts with several values or preselected options (`qg-initial-selected-1`).

When `repeats=true` on a question, the corresponding response item may contain multiple answers of the question's declared type.
When `repeats=true` on a group, the response represents each repetition as a separate group-item occurrence.
When the question an `enableWhen` refers to occurs more than once, the condition reads its nearest occurrence, as [Responses](responses.html#enablement-required-items-and-repetition) describes.

### Portable constraints

Constraints are exchange semantics.
Put each extension only on the item types for which it is defined:

| Constraint | Item types and relationship |
|---|---|
| `minLength`, `maxLength` | string, text, url, open-choice; minimum cannot exceed maximum |
| `minValue`, `maxValue` | integer, decimal, date, dateTime, time; bound datatype matches item datatype |
| `maxDecimalPlaces` | decimal only; non-negative |
| SDC `minQuantity`, `maxQuantity` | quantity only; bounds use the same non-empty UCUM system and code and no comparator, and minimum is no greater than maximum |
| `questionnaire-unit` | fixed computable unit for integer or decimal |
| `questionnaire-unitOption`, `questionnaire-unitValueSet` | selectable units for quantity; use inline options or one ValueSet, not both |
| `sdc-questionnaire-unitOpen` | whether a quantity takes other units than the selectable ones: `optionsOnly` (the default), `optionsOrType`, or `optionsOrString` |
| `questionnaire-minOccurs` | required, repeating question or group (`required=true` and `repeats=true`); counts answers for a question and occurrences for a group |
| `questionnaire-maxOccurs` | repeating question or group (`repeats=true`); counts answers for a question and occurrences for a group; when both bounds are present, the minimum is no greater than the maximum |
| `mimeType`, `maxSize` | attachment only; positive maximum size |

`minLength` and `maxLength` count the Unicode code points of the text as it is stored, without normalization: `👍` is one, while `👍🏽`, `🇦🇹`, and an `é` written as `e` with a combining accent are two each.
The FHIR Validator counts UTF-16 units in an answer, so for characters outside the Basic Multilingual Plane it is stricter at `maxLength` and more lenient at `minLength`.

The Questionnaire profile enforces relationships evaluable from that resource alone.
The release states these limits as data in `catalog/questionnaire-authoring.json`, together with every named extension slice of the two profiles with its location, cardinality, and value types, the item and answer types, the `enableWhen` operators, the `observationExtract` values, and every profile invariant.
The catalog is rendered from this guide's FSH and pinned packages.
The Grove paired validator additionally checks datatype-specific comparisons, exact UCUM system-and-code identity, variable scope, and other pair-level rules.
Bounds in different units require a UCUM-capable validation service; the paired validator does not convert them.

### Conditions, expressions, and evaluation context

Use core `enableWhen` for comparisons against another answer.
Set `enableBehavior` when more than one condition is present.
Use SDC `enableWhenExpression` only when core `enableWhen` cannot express the rule; an item never carries both.
An `enableWhenExpression` that yields an empty result, for example because it reads an unanswered question, is not true, and the item is disabled.
When an `enableWhenExpression` cannot be evaluated, its evaluation fails, or its final result is neither empty nor exactly one `true` or `false`, the enablement of the item is unknown and the [failure handling](conformance.html#failure-handling) applies.
This does not concern an item that is disabled for another reason, such as a disabled enclosing item; it stays disabled even when its own expression fails.

The profile supports the following expression extensions with `text/fhirpath` and a non-empty expression:

- `variable` at the Questionnaire or item level; every variable has a unique, non-reserved name within that scope;
- `enableWhenExpression`;
- `initialExpression` or a literal `initial`, never both;
- `calculatedExpression`; and
- `targetConstraint` at the Questionnaire root or an item.

The important SDC expression context is:

- `%resource` is the QuestionnaireResponse being populated or evaluated;
- `%context` is the current response focus for the expression;
- `%questionnaire` is the Questionnaire resolved from the response canonical;
- `%qitem` is the Questionnaire item corresponding to the current response item;
- `answers()` collects descendant response answers beneath the focus; and
- `weight()` returns the standard ordinal weight attached to a coded answer, or an empty result when none is defined.

The standard `targetConstraint` extension also defines `%target` as the instantiated resource and `%definition` as the definition from which it was created.
In an SDC form workflow, `%resource` remains the current QuestionnaireResponse.

Earlier SDC material called the analogous scoring function `ordinal()`.
This guide targets SDC 4.0.0, where the function is `weight()`; do not copy an `ordinal()` expression without confirming that the evaluator supports the older function.
Do not replace the standard function with a private scoring function or treat `$this` as though it always refers to an answer.
The expression's documented context determines its focus.

A standard item-level `targetConstraint` communicates four parts:

| Part | Purpose | Example |
|---|---|---|
| `key` | Stable identifier for the constraint | `comment-not-blank` |
| `severity` | Whether failure is an error or warning | `error` |
| `expression` | Executable `text/fhirpath` rule | Select the `comments` answer and require every supplied string to be non-blank |
| `human` | Message suitable for presentation | `Enter a comment or leave the item unanswered.` |

For that example, the FHIRPath expression is:

```text
%resource.repeat(item | answer.item).where(linkId = 'comments').answer.value.ofType(string).all($this.trim().length() > 0)
```

The rendered [Grove Questionnaire profile](StructureDefinition-grove-questionnaire.html) shows the permitted extension locations and inherited cardinalities.

An expression is executable behavior.
A form filler must not silently ignore an expression that can change enablement, calculated content, or validity.

### Hidden items and presentation extensions

The inherited `questionnaire-hidden` extension is Must Support. `hidden=true` means the item is not shown to the respondent; it may still carry populated or calculated data and remains part of the instrument's behavior and validation.
A required question that is hidden during capture, by `questionnaire-hidden` or by a `questionnaire-usageMode` of `display` or `display-non-empty`, or that lies beneath such an item, carries an `initial` value, an `initialExpression`, or a `calculatedExpression`, because no participant can answer it; `qg-hidden-required-1` checks this.

The profile names the presentation extensions a form filler may honor, without Must Support:

| Extension | Location | Presentation |
|---|---|---|
| SDC `entryMode` | Questionnaire | whether earlier answers can be revisited |
| `questionnaire-itemControl` | item | the control, such as `slider`, `drop-down` or `help` |
| `questionnaire-sliderStepValue` | integer item | the step of a slider |
| `questionnaire-choiceOrientation` | boolean, choice, or open-choice item | horizontal or vertical options |
| SDC `keyboard` | item | the keyboard for text entry |
| SDC `itemMedia` | item | an image or other media shown with the item |
| SDC `openLabel` | open-choice item | the label of the free-text entry |
| SDC `shortText` | item | a short title for constrained displays |
| `questionnaire-supportHyperlink` | item | a labeled link to further information |
| `questionnaire-usageMode` | item | whether the item is shown during capture |
| `entryFormat` | item | placeholder text for an answer |
| `questionnaire-optionPrefix` | item.answerOption | a prefix such as `A.` shown before an option |
| `rendering-markdown` | item.text | a Markdown equivalent of the text |

They must not change the meaning or allowed answers; `qg-presentation-1` keeps a slider step, a choice orientation, and an open label on the item types they are defined for.
The profile also names `regex` on string, text, url, and open-choice items (`qg-regex-1`), a pattern a form filler may check a text answer against during entry, the free text of an open-choice item included.
FHIR does not fix the pattern dialect, so the pattern is not part of the exchanged constraints, and a response is not refused for an answer that does not match it.
The pinned extensions package marks `regex` as retired in favor of `targetConstraint`; the profile keeps `regex` because a `targetConstraint` needs a FHIRPath engine on the participant's device.
`rendering-styleSensitive` states that styling is necessary to interpret the content; that cannot be processed safely by this contract and a conforming filler rejects such an instrument before administration.
