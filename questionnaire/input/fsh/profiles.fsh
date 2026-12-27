//
// This source file is part of the Grove FHIR open-source project
//
// SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
//
// SPDX-License-Identifier: MIT
//

Invariant: qg-canonical-1
Description: "Questionnaire.url is one absolute HTTP(S) canonical URL without a version separator or fragment."
Severity: #error
Expression: "url.matches('^https?://[^\\\\s/?#|]+[^\\\\s|#]*$')"

Invariant: qg-version-1
Description: "Questionnaire.version is a valid Semantic Versioning 2.0.0 version."
Severity: #error
Expression: "version.matches('^(0|[1-9][0-9]*)[.](0|[1-9][0-9]*)[.](0|[1-9][0-9]*)(-((0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)([.](0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*))?([+]([0-9A-Za-z-]+)([.][0-9A-Za-z-]+)*)?$')"

Invariant: qg-version-algorithm-1
Description: "The instrument declares Semantic Versioning as its one version comparison algorithm."
Severity: #error
Expression: "extension('http://hl7.org/fhir/StructureDefinition/artifact-versionAlgorithm').count() = 1 and extension('http://hl7.org/fhir/StructureDefinition/artifact-versionAlgorithm').value.ofType(Coding).where(system = 'http://hl7.org/fhir/version-algorithm' and code = 'semver').count() = 1"

Invariant: qg-item-text-1
Description: "Every question and display item has text; structural groups may use text as an optional heading."
Severity: #error
Expression: "repeat(item).where(type != 'group').all(text.exists())"

Invariant: qg-reference-1
Description: "Reference questions and reference-valued answer options are outside this exchange contract."
Severity: #error
Expression: "repeat(item).where(type = 'reference').empty() and repeat(item).answerOption.value.ofType(Reference).empty()"

Invariant: qg-enable-1
Description: "An item does not combine core enableWhen rules with an enableWhenExpression."
Severity: #error
Expression: "repeat(item).where(enableWhen.exists() and extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-enableWhenExpression').exists()).empty()"

Invariant: qg-enable-condition-1
Description: "The answer of an enableWhen condition fits the question's type, or is a boolean for exists; it is no boolean, string, or Coding for an order operator; a Coding has a code; a Quantity has a value, no comparator, no unit code without a system, and for an order operator a unit code its question can offer; a date exists; and a time has no fractional leap second."
Severity: #error
Expression: "repeat(item).enableWhen.answer.ofType(Quantity).all(value.exists() and comparator.empty() and (code.empty() or system.exists())) and repeat(item).enableWhen.answer.ofType(Coding).all(code.exists()) and repeat(item).enableWhen.answer.select(ofType(time).toString() | ofType(dateTime).toString()).all(matches('^.*:60[.].*$').not()) and repeat(item).enableWhen.answer.select(ofType(date).toString() | ofType(dateTime).toString()).all(matches('^[0-9]{4}-(02-3|(04|06|09|11)-31).*$').not() and (matches('^[0-9]{4}-02-29.*$').not() or matches('^([0-9]{2}(0[48]|[2468][048]|[13579][26])|([02468][048]|[13579][26])00)-02-29.*$'))) and repeat(item).enableWhen.where(operator = 'exists').all(answer.ofType(boolean).exists()) and repeat(item).enableWhen.where(operator = '>' or operator = '<' or operator = '>=' or operator = '<=').all(answer.ofType(boolean).empty() and answer.ofType(string).empty() and answer.ofType(Coding).empty()) and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(boolean).empty()).question.intersect(repeat(item).where(type = 'boolean').linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(integer).empty() and answer.ofType(decimal).empty()).question.intersect(repeat(item).where(type = 'integer' or type = 'decimal').linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(date).empty()).question.intersect(repeat(item).where(type = 'date').linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(dateTime).empty()).question.intersect(repeat(item).where(type = 'dateTime').linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(time).empty()).question.intersect(repeat(item).where(type = 'time').linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(string).empty()).question.intersect(repeat(item).where(type = 'string' or type = 'text').linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(Coding).empty() and answer.ofType(string).empty() and answer.ofType(integer).empty() and answer.ofType(date).empty() and answer.ofType(time).empty()).question.intersect(repeat(item).where(type = 'choice' or type = 'open-choice').linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(Coding).exists()).question.intersect(repeat(item).where((type = 'choice' or type = 'open-choice') and answerOption.exists() and answerOption.value.ofType(Coding).empty()).linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(string).exists()).question.intersect(repeat(item).where(type = 'choice' and answerOption.value.ofType(string).empty()).linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(integer).exists()).question.intersect(repeat(item).where((type = 'choice' or type = 'open-choice') and answerOption.value.ofType(integer).empty()).linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(date).exists()).question.intersect(repeat(item).where((type = 'choice' or type = 'open-choice') and answerOption.value.ofType(date).empty()).linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(time).exists()).question.intersect(repeat(item).where((type = 'choice' or type = 'open-choice') and answerOption.value.ofType(time).empty()).linkId).empty() and repeat(item).enableWhen.where(operator != 'exists' and answer.ofType(Quantity).empty()).question.intersect(repeat(item).where(type = 'quantity').linkId).empty() and repeat(item).enableWhen.where(operator != 'exists').question.intersect(repeat(item).where(type = 'url' or type = 'attachment').linkId).empty() and repeat(item).enableWhen.where((operator = '>' or operator = '<' or operator = '>=' or operator = '<=') and answer.ofType(Quantity).exists()).all(answer.ofType(Quantity).code.exists()) and repeat(item).enableWhen.where((operator = '>' or operator = '<' or operator = '>=' or operator = '<=') and answer.ofType(Quantity).where(system.exists() and code.exists()).exists() and question in %resource.repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').exists() and extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-unitOpen').value.where($this = 'optionsOrType').empty()).linkId).select(question & '|' & answer.ofType(Quantity).select(system & '|' & code)).subsetOf(%resource.repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').exists()).select(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').value.ofType(Coding).select('\\u001f' & system & '|' & code).join('').replace('\\u001f', '\\u001f' & $this.linkId & '|').split('\\u001f')))"

Invariant: qg-enable-condition-unit-1
Description: "An enableWhen condition that orders a quantity is in the only unitOption unit of its question, so every answer has an order to it."
Severity: #warning
Expression: "repeat(item).enableWhen.where((operator = '>' or operator = '<' or operator = '>=' or operator = '<=') and answer.ofType(Quantity).where(system.exists() and code.exists() and value.exists() and comparator.empty()).exists() and question in %resource.repeat(item).where(type = 'quantity').linkId and ((question in %resource.repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').exists() and extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-unitOpen').value.where($this = 'optionsOrType').empty()).linkId).not() or (question & '|' & answer.ofType(Quantity).select(system & '|' & code)) in %resource.repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').exists()).select(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').value.ofType(Coding).select('\\u001f' & system & '|' & code).join('').replace('\\u001f', '\\u001f' & $this.linkId & '|').split('\\u001f')))).select(question & '|' & answer.ofType(Quantity).select(system & '|' & code)).subsetOf(%resource.repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').exists() and extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-unitOpen').value.where($this = 'optionsOrType' or $this = 'optionsOrString').empty() and extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').value.ofType(Coding).select(system & '|' & code).distinct().count() = 1).select(linkId & '|' & extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').value.ofType(Coding).select(system & '|' & code).distinct()))"

Invariant: qg-enable-condition-type-1
Description: "An enableWhen condition with an order operator is about a question whose answers all have an order to it, so not an open-choice question, which also takes free text, or a choice question with options of several types."
Severity: #warning
Expression: "repeat(item).enableWhen.where((operator = '>' or operator = '<' or operator = '>=' or operator = '<=') and answer.ofType(integer).hasValue()).question.intersect(repeat(item).where(answerOption.value.ofType(integer).exists() and (type = 'open-choice' or (type = 'choice' and answerOption.value.ofType(integer).count() < answerOption.count()))).linkId).empty() and repeat(item).enableWhen.where((operator = '>' or operator = '<' or operator = '>=' or operator = '<=') and answer.ofType(date).where(toString().matches('^[0-9]{4}-(02-3|(04|06|09|11)-31).*$').not() and (toString().matches('^[0-9]{4}-02-29.*$').not() or toString().matches('^([0-9]{2}(0[48]|[2468][048]|[13579][26])|([02468][048]|[13579][26])00)-02-29.*$'))).exists()).question.intersect(repeat(item).where(answerOption.value.ofType(date).exists() and (type = 'open-choice' or (type = 'choice' and answerOption.value.ofType(date).count() < answerOption.count()))).linkId).empty() and repeat(item).enableWhen.where((operator = '>' or operator = '<' or operator = '>=' or operator = '<=') and answer.ofType(time).where(toString().matches('^.*:60[.].*$').not()).exists()).question.intersect(repeat(item).where(answerOption.value.ofType(time).exists() and (type = 'open-choice' or (type = 'choice' and answerOption.value.ofType(time).count() < answerOption.count()))).linkId).empty()"

Invariant: qg-expression-1
Description: "Every retained expression is a non-empty FHIRPath expression."
Severity: #error
Expression: "extension.where(url = 'http://hl7.org/fhir/StructureDefinition/variable').value.ofType(Expression).all(language = 'text/fhirpath' and expression.exists() and expression != '') and extension.where(url = 'http://hl7.org/fhir/StructureDefinition/targetConstraint').extension.where(url = 'expression').value.ofType(Expression).all(language = 'text/fhirpath' and expression.exists() and expression != '') and repeat(item).extension.where(url = 'http://hl7.org/fhir/StructureDefinition/variable' or url = 'http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-enableWhenExpression' or url = 'http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-initialExpression' or url = 'http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-calculatedExpression').value.ofType(Expression).all(language = 'text/fhirpath' and expression.exists() and expression != '') and repeat(item).extension.where(url = 'http://hl7.org/fhir/StructureDefinition/targetConstraint').extension.where(url = 'expression').value.ofType(Expression).all(language = 'text/fhirpath' and expression.exists() and expression != '')"

Invariant: qg-variable-name-1
Description: "Every variable expression has a non-empty name."
Severity: #error
Expression: "extension('http://hl7.org/fhir/StructureDefinition/variable').value.ofType(Expression).all(name.exists() and name != '') and repeat(item).extension('http://hl7.org/fhir/StructureDefinition/variable').value.ofType(Expression).all(name.exists() and name != '')"

Invariant: qg-initial-1
Description: "An item does not combine a literal initial value with an initialExpression."
Severity: #error
Expression: "repeat(item).where(initial.exists() and extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-initialExpression').exists()).empty()"

Invariant: qg-initial-type-1
Description: "An initial value has the answer type of its item."
Severity: #error
Expression: "repeat(item).where(type = 'boolean').initial.all(value.ofType(boolean).exists()) and repeat(item).where(type = 'decimal').initial.all(value.ofType(decimal).exists()) and repeat(item).where(type = 'integer').initial.all(value.ofType(integer).exists()) and repeat(item).where(type = 'date').initial.all(value.ofType(date).exists()) and repeat(item).where(type = 'dateTime').initial.all(value.ofType(dateTime).exists()) and repeat(item).where(type = 'time').initial.all(value.ofType(time).exists()) and repeat(item).where(type = 'string').initial.all(value.ofType(string).exists()) and repeat(item).where(type = 'text').initial.all(value.ofType(string).exists()) and repeat(item).where(type = 'url').initial.all(value.ofType(uri).exists()) and repeat(item).where(type = 'choice').initial.all(value.ofType(Coding).exists()) and repeat(item).where(type = 'open-choice').initial.all(value.ofType(Coding).exists() or value.ofType(string).exists()) and repeat(item).where(type = 'attachment').initial.all(value.ofType(Attachment).exists()) and repeat(item).where(type = 'quantity').initial.all(value.ofType(Quantity).exists())"

Invariant: qg-initial-unit-1
Description: "The unit of an initial Quantity is one of the item's unitOption units or one its unitOpen allows."
Severity: #error
Expression: "repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').exists()).all(initial.value.ofType(Quantity).select(system & '|' & code).subsetOf(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').value.ofType(Coding).select(system & '|' & code)) or (extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-unitOpen').value.where($this = 'optionsOrType').exists() and initial.value.ofType(Quantity).all(system.exists() and code.exists())) or (extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-unitOpen').value.where($this = 'optionsOrString').exists() and initial.value.ofType(Quantity).where(code.exists() or unit.empty()).select(system & '|' & code).subsetOf(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').value.ofType(Coding).select(system & '|' & code))))"

Invariant: qg-initial-selected-1
Description: "Only a repeating item preselects more than one answer option."
Severity: #error
Expression: "repeat(item).where(repeats.empty() or repeats = false).all(answerOption.where(initialSelected = true).count() <= 1)"

Invariant: qg-option-type-1
Description: "Only integer, date, time, string, choice, and open-choice items have answer options, and the options of an integer, date, time, or string item have its type."
Severity: #error
Expression: "repeat(item).where(answerOption.exists() and type != 'choice' and type != 'open-choice' and type != 'reference').all((type = 'integer' and answerOption.all(value.ofType(integer).exists())) or (type = 'date' and answerOption.all(value.ofType(date).exists())) or (type = 'time' and answerOption.all(value.ofType(time).exists())) or (type = 'string' and answerOption.all(value.ofType(string).exists())))"

Invariant: qg-option-limits-1
Description: "An item with answer options has no minValue, maxValue, minLength, or regex, except minLength and regex for the free text of an open-choice item, and no option is longer than maxLength."
Severity: #error
Expression: "repeat(item).where(answerOption.exists()).all(extension('http://hl7.org/fhir/StructureDefinition/minValue').empty() and extension('http://hl7.org/fhir/StructureDefinition/maxValue').empty() and (type = 'open-choice' or (extension('http://hl7.org/fhir/StructureDefinition/minLength').empty() and extension('http://hl7.org/fhir/StructureDefinition/regex').empty())) and (maxLength.empty() or answerOption.value.ofType(string).empty() or answerOption.value.ofType(string).select(replaceMatches('[\\\\s\\\\S]', 'x').length()).aggregate(iif($total.empty() or $this > $total.single(), $this, $total)) <= maxLength))"

Invariant: qg-length-1
Description: "Text length constraints are used only on string, text, url, or open-choice items."
Severity: #error
Expression: "repeat(item).where(maxLength.exists() or extension('http://hl7.org/fhir/StructureDefinition/minLength').exists()).all(type = 'string' or type = 'text' or type = 'url' or type = 'open-choice')"

Invariant: qg-decimal-1
Description: "maxDecimalPlaces is used only on decimal items."
Severity: #error
Expression: "repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/maxDecimalPlaces').exists()).all(type = 'decimal')"

Invariant: qg-value-bounds-1
Description: "Generic minimum and maximum value bounds are used only on integer, decimal, date, dateTime, or time items."
Severity: #error
Expression: "repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/minValue').exists() or extension('http://hl7.org/fhir/StructureDefinition/maxValue').exists()).all(type = 'integer' or type = 'decimal' or type = 'date' or type = 'dateTime' or type = 'time')"

Invariant: qg-quantity-1
Description: "Quantity bounds are used only on quantity items."
Severity: #error
Expression: "repeat(item).where(extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-minQuantity').exists() or extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-maxQuantity').exists()).all(type = 'quantity')"

Invariant: qg-quantity-comparator-1
Description: "A Quantity bound states its value without a comparator."
Severity: #error
Expression: "repeat(item).extension.where(url = 'http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-minQuantity' or url = 'http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-maxQuantity').value.ofType(Quantity).all(comparator.empty())"

Invariant: qg-unit-1
Description: "A fixed questionnaire unit is used only for integer or decimal items; selectable units and unitOpen are used only for quantity items, and the units come from either inline options or one ValueSet."
Severity: #error
Expression: "repeat(item).all((extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unit').empty() or type = 'integer' or type = 'decimal') and (extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').empty() or type = 'quantity') and (extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitValueSet').empty() or type = 'quantity') and (extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-unitOpen').empty() or type = 'quantity') and (extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitOption').empty() or extension('http://hl7.org/fhir/StructureDefinition/questionnaire-unitValueSet').empty()))"

Invariant: qg-attachment-1
Description: "MIME type and maximum-size constraints are used only on attachment items."
Severity: #error
Expression: "repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/mimeType').exists() or extension('http://hl7.org/fhir/StructureDefinition/maxSize').exists()).all(type = 'attachment')"

Invariant: qg-occurrence-1
Description: "Occurrence constraints are used only on repeating items, and a minimum requires required=true."
Severity: #error
Expression: "repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-minOccurs').exists() or extension('http://hl7.org/fhir/StructureDefinition/questionnaire-maxOccurs').exists()).all(repeats = true and (extension('http://hl7.org/fhir/StructureDefinition/questionnaire-minOccurs').empty() or (required.exists() and required = true)))"

Invariant: qg-min-max-1
Description: "Minimum text length and occurrence counts do not exceed their corresponding maxima."
Severity: #error
Expression: "repeat(item).all((extension('http://hl7.org/fhir/StructureDefinition/minLength').empty() or maxLength.empty() or extension('http://hl7.org/fhir/StructureDefinition/minLength').value.first() <= maxLength) and (extension('http://hl7.org/fhir/StructureDefinition/questionnaire-minOccurs').empty() or extension('http://hl7.org/fhir/StructureDefinition/questionnaire-maxOccurs').empty() or extension('http://hl7.org/fhir/StructureDefinition/questionnaire-minOccurs').value.first() <= extension('http://hl7.org/fhir/StructureDefinition/questionnaire-maxOccurs').value.first()))"

Invariant: qg-style-sensitive-1
Description: "This exchange contract does not accept presentation-sensitive semantics."
Severity: #error
Expression: "extension('http://hl7.org/fhir/StructureDefinition/rendering-styleSensitive').empty() and repeat(item).extension('http://hl7.org/fhir/StructureDefinition/rendering-styleSensitive').empty()"

Invariant: qg-translation-1
Description: "Every translation names a language other than the base language, and no string carries two translations into the same language."
Severity: #error
Expression: "descendants().where(extension('http://hl7.org/fhir/StructureDefinition/translation').exists()).all(extension('http://hl7.org/fhir/StructureDefinition/translation').extension('lang').value.select(lower()).isDistinct() and extension('http://hl7.org/fhir/StructureDefinition/translation').extension('lang').value.all(lower() != %resource.language.lower()))"

Invariant: qg-regex-1
Description: "A regex pattern is used only on string, text, url, or open-choice items."
Severity: #error
Expression: "repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/regex').exists()).all(type = 'string' or type = 'text' or type = 'url' or type = 'open-choice')"

Invariant: qg-presentation-1
Description: "A slider step is used only on integer items, a choice orientation only on boolean, choice, or open-choice items, and an open label only on open-choice items."
Severity: #error
Expression: "repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-sliderStepValue').exists()).all(type = 'integer') and repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-choiceOrientation').exists()).all(type = 'boolean' or type = 'choice' or type = 'open-choice') and repeat(item).where(extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-openLabel').exists()).all(type = 'open-choice')"

Invariant: qg-weight-1
Description: "An item weight is placed only on an inline answer option or its Coding, never in a contained ValueSet."
Severity: #error
Expression: "contained.ofType(ValueSet).descendants().extension('http://hl7.org/fhir/StructureDefinition/itemWeight').empty()"

Invariant: qg-contained-value-set-1
Description: "A contained ValueSet without a version is the only contained ValueSet with its url, and no two contained ValueSets share a url and version."
Severity: #error
Expression: "contained.ofType(ValueSet).url.where($this in %resource.contained.ofType(ValueSet).where(version.empty()).url).count() = contained.ofType(ValueSet).where(version.empty()).url.count() and contained.ofType(ValueSet).where(version.empty()).url.isDistinct() and contained.ofType(ValueSet).where(version.exists()).select(url & '|' & version).isDistinct()"

Invariant: qg-hidden-required-1
Description: "A required question that is hidden during capture, or lies beneath such an item, carries an initial value, an initial expression, or a calculated expression."
Severity: #error
Expression: "repeat(item).where(extension('http://hl7.org/fhir/StructureDefinition/questionnaire-hidden').value.ofType(boolean) = true or extension('http://hl7.org/fhir/StructureDefinition/questionnaire-usageMode').value.ofType(code).where($this = 'display' or $this = 'display-non-empty').exists()).select($this | repeat(item)).where(required = true and type != 'group').all(initial.exists() or extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-initialExpression').exists() or extension('http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-calculatedExpression').exists())"

Invariant: qg-ucum-display-1
Description: "The display of a UCUM code, also in a contained ValueSet, is the code itself."
Severity: #warning
Expression: "descendants().ofType(Coding).where(system = 'http://unitsofmeasure.org' and display != code).empty() and contained.ofType(ValueSet).compose.include.where(system = 'http://unitsofmeasure.org').concept.where(display != code).empty() and contained.ofType(ValueSet).expansion.repeat(contains).where(system = 'http://unitsofmeasure.org' and display != code).empty()"

Invariant: gqr-canonical-1
Description: "The response names the exact instrument with an absolute url|Semantic-Version canonical; neither component contains a fragment or an extra separator."
Severity: #error
Expression: "questionnaire.matches('^https?://[^\\\\s/?#|]+[^\\\\s|#]*[|](0|[1-9][0-9]*)[.](0|[1-9][0-9]*)[.](0|[1-9][0-9]*)(-((0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)([.](0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*))?([+]([0-9A-Za-z-]+)([.][0-9A-Za-z-]+)*)?$')"

Invariant: gqr-identifier-1
Description: "The response has one business identifier with a complete system and value pair."
Severity: #error
Expression: "identifier.count() = 1 and identifier.system.exists() and identifier.value.exists()"

Invariant: gqr-completion-mode-1
Description: "The response declares exactly one electronic ParticipationMode coding."
Severity: #error
Expression: "extension('http://hl7.org/fhir/StructureDefinition/questionnaireresponse-completionMode').count() = 1 and extension('http://hl7.org/fhir/StructureDefinition/questionnaireresponse-completionMode').value.ofType(CodeableConcept).coding.count() = 1 and extension('http://hl7.org/fhir/StructureDefinition/questionnaireresponse-completionMode').value.ofType(CodeableConcept).coding.all(system = 'http://terminology.hl7.org/CodeSystem/v3-ParticipationMode' and code = 'ELECTRONIC')"

Profile: GroveQuestionnaire
Parent: http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire
Id: grove-questionnaire
Title: "Grove Questionnaire"
Description: "A versioned SDC Questionnaire that can be administered and answered without relying on renderer-specific semantics."
* obeys qg-canonical-1 and qg-version-1 and qg-version-algorithm-1 and qg-item-text-1 and qg-reference-1 and qg-enable-1 and qg-enable-condition-1 and qg-enable-condition-unit-1 and qg-enable-condition-type-1 and qg-expression-1 and qg-variable-name-1 and qg-initial-1 and qg-initial-type-1 and qg-initial-unit-1 and qg-initial-selected-1 and qg-option-type-1 and qg-option-limits-1 and qg-length-1 and qg-decimal-1 and qg-value-bounds-1 and qg-quantity-1 and qg-quantity-comparator-1 and qg-unit-1 and qg-attachment-1 and qg-occurrence-1 and qg-min-max-1 and qg-style-sensitive-1 and qg-translation-1 and qg-regex-1 and qg-presentation-1 and qg-weight-1 and qg-contained-value-set-1 and qg-hidden-required-1 and qg-ucum-display-1
* extension contains
    $variable named variable 0..* MS and
    $targetConstraint named targetConstraint 0..* MS and
    $entryMode named entryMode 0..1
* extension[versionAlgorithm] 1..1 MS
* extension[versionAlgorithm].value[x] only Coding
* extension[versionAlgorithm].valueCoding.system 1..1
* extension[versionAlgorithm].valueCoding.system = $versionAlgorithm (exactly)
* extension[versionAlgorithm].valueCoding.code 1..1
* extension[versionAlgorithm].valueCoding.code = #semver (exactly)
* extension[variable].valueExpression.name 1..1 MS
* language 1..1 MS
* language ^short = "Base language of every human-readable string; other languages are translation extensions"
* url 1..1 MS
* version 1..1 MS
* status 1..1 MS
* subjectType 1..1 MS
* subjectType = #Patient (exactly)
* item 1..* MS
* item.linkId 1..1 MS
* item.definition MS
* item.code MS
* item.text MS
* item.type 1..1 MS
* item.required MS
* item.repeats MS
* item.readOnly MS
* item.enableWhen MS
* item.enableBehavior MS
* item.answerOption MS
* item.answerValueSet MS
* item.initial MS
* item.maxLength MS
* item.extension[hidden] MS
* item.extension contains
    $variable named variable 0..* MS and
    $enableWhenExpression named enableWhenExpression 0..1 MS and
    $initialExpression named initialExpression 0..1 MS and
    $calculatedExpression named calculatedExpression 0..1 MS and
    $targetConstraint named targetConstraint 0..* MS and
    $minLength named minLength 0..1 MS and
    $minValue named minValue 0..1 MS and
    $maxValue named maxValue 0..1 MS and
    $minQuantity named minQuantity 0..1 MS and
    $maxQuantity named maxQuantity 0..1 MS and
    $maxDecimalPlaces named maxDecimalPlaces 0..1 MS and
    $questionnaireUnit named unit 0..1 MS and
    $observationExtract named observationExtract 0..1 MS and
    $observationExtractCategory named observationExtractCategory 0..* MS and
    $definitionExtract named definitionExtract 0..1 MS and
    $definitionExtractValue named definitionExtractValue 0..* MS and
    $unitOption named unitOption 0..* MS and
    $unitValueSet named unitValueSet 0..1 MS and
    $unitOpen named unitOpen 0..1 MS and
    $minOccurs named minOccurs 0..1 MS and
    $maxOccurs named maxOccurs 0..1 MS and
    $mimeType named mimeType 0..* MS and
    $maxSize named maxSize 0..1 MS and
    $itemControl named itemControl 0..1 and
    $sliderStepValue named sliderStepValue 0..1 and
    $choiceOrientation named choiceOrientation 0..1 and
    $keyboard named keyboard 0..1 and
    $itemMedia named itemMedia 0..1 and
    $openLabel named openLabel 0..1 and
    $shortText named shortText 0..1 and
    $supportHyperlink named supportHyperlink 0..* and
    $usageMode named usageMode 0..1 and
    $regex named regex 0..1 and
    $entryFormat named entryFormat 0..1
* item.text.extension contains $renderingMarkdown named markdown 0..1
* item.extension[variable].valueExpression.name 1..1 MS
* item.answerOption.extension contains
    $optionExclusive named optionExclusive 0..1 MS and
    $itemWeight named itemWeight 0..1 MS and
    $optionPrefix named optionPrefix 0..1
* item.answerOption.valueCoding.extension contains
    $itemWeight named itemWeight 0..1 MS

Profile: GroveQuestionnaireResponse
Parent: http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaireresponse
Id: grove-questionnaire-response
Title: "Grove Questionnaire Response"
Description: "A response to one exact version of a Grove Questionnaire, with a stable submission identifier and electronic completion mode."
* obeys gqr-canonical-1 and gqr-identifier-1 and gqr-completion-mode-1
* language 1..1 MS
* language ^short = "Language the participant saw: the instrument's base language or one of its translations"
* questionnaire 1..1 MS
* questionnaire only Canonical(GroveQuestionnaire)
* identifier 1..1 MS
* identifier.system 1..1 MS
* identifier.value 1..1 MS
* status 1..1 MS
* subject 1..1 MS
* subject only Reference(Patient)
* authored 1..1 MS
* author MS
* source MS
* extension contains GroveQuestionnaireWriterContext named writerContext 0..1 MS
* extension[writerContext] ^short = "What captured the response, so a projection can build the application and host Device snapshots"
* extension[completionMode] 1..1 MS
* extension[completionMode].value[x] only CodeableConcept
* extension[completionMode].valueCodeableConcept.coding 1..1 MS
* extension[completionMode].valueCodeableConcept.coding.system 1..1 MS
* extension[completionMode].valueCodeableConcept.coding.system = $participationMode (exactly)
* extension[completionMode].valueCodeableConcept.coding.code 1..1 MS
* extension[completionMode].valueCodeableConcept.coding.code = #ELECTRONIC (exactly)
* extension[completionMode].valueCodeableConcept from $questionnaireResponseModeVS (required)
* item MS
* item.linkId 1..1 MS
* item.text MS
* item.answer MS
* item.answer.valueCoding.extension contains
    $itemWeight named itemWeight 0..1 MS
