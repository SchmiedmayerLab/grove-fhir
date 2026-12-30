<!--
This source file is part of the Grove FHIR open-source project

SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)

SPDX-License-Identifier: MIT
-->

The schedule and the active period of a version are in `occurrenceTiming.repeat`.
A schedule uses local dates and times.
It never contains a time zone, so a task at 9:00 stays at 9:00 when the user travels.

### Supported schedules

A schedule is one of these. It has no other fields than those in the table and in the list below it, and no other extensions than those on this page:

| Schedule | Required | Optional |
|---|---|---|
| Once | `count: 1` | one `timeOfDay` |
| Every N days | `frequency`, `period: N`, `periodUnit: d` | `timeOfDay` |
| Every N weeks | `frequency`, `period: N`, `periodUnit: wk` | `timeOfDay`, `dayOfWeek` |
| Every N months | `frequency`, `period: N`, `periodUnit: mo` | `timeOfDay`, the day of the month |
| Every N years | `frequency`, `period: N`, `periodUnit: a` | `timeOfDay` |

- **`boundsPeriod`** is the active period. `start` is required. Both dates are complete and included. While the version is `active`, `end` is the end of the schedule, if there is one.
- **`timeOfDay`** lists the local times on each due date, from `00:00:00` to `23:59:59`, without fractions of a second. Without it, an occurrence takes the whole day.
- **The day of the month** is the standard extension `http://hl7.org/fhir/StructureDefinition/timing-dayOfMonth` on `repeat`, with a `valuePositiveInt` from 1 to 31.
- **`duration`** with `durationUnit` (`s`, `min` or `h`) says how long an occurrence lasts, from one millisecond to less than 2147483647 seconds. The two are only used together, and only in a schedule with a `timeOfDay`. Without them, an occurrence lasts until the end of its date.
- **`period`** is a positive whole number.
- **`frequency`** is the number of occurrences in one period: the number of days in `dayOfWeek`, or 1 without them, multiplied by the number of times in `timeOfDay`, or 1 without them.
- **`dayOfWeek` and `timeOfDay`** contain nothing twice.

A schedule that ends after a number of occurrences is written with the date of its last one in `boundsPeriod.end`.
It can only end after a whole date, so if a due date has several times, the number is a multiple of them.
`count` isn't used for this: it would count from the start of the active period, so every new version would have to store how many are left.

This is every third month on the 15th, or on the last day of a month that is shorter than the day:

```json
"repeat": {
  "extension": [
    { "url": "http://hl7.org/fhir/StructureDefinition/timing-dayOfMonth", "valuePositiveInt": 15 }
  ],
  "boundsPeriod": { "start": "2027-01-15" },
  "frequency": 1,
  "period": 3,
  "periodUnit": "mo"
}
```

The comments in FHIR R4 say that `frequency` and `period` can't be used together with `dayOfWeek` or `timeOfDay`.
R4's own table of example timings combines them, no R4 invariant forbids it, and FHIR R5 has removed the sentence.
This guide combines them.

### Start date

The [start](StructureDefinition-grove-scheduler-start.html) extension on `repeat` names the date from which the schedule counts.
Without it, the schedule counts from the start of the active period.

The start date is separate because every change of a task begins a new active period.
A task that is due every 2 weeks would otherwise change its rhythm with every change of its title.

```json
"repeat": {
  "extension": [
    {
      "url": "https://grovealliance.org/fhir/scheduler/StructureDefinition/grove-scheduler-start",
      "valueDate": "2026-01-05"
    }
  ],
  "boundsPeriod": { "start": "2026-12-27" },
  "frequency": 1,
  "period": 2,
  "periodUnit": "wk",
  "dayOfWeek": ["mon"],
  "timeOfDay": ["09:00:00"]
}
```

| Schedule | `repeat` | First occurrences |
|---|---|---|
| Every other week at 14:00, starting on Thursday, 7 January 2027 | `frequency: 1`, `period: 2`, `periodUnit: wk`, `timeOfDay: 14:00:00`, start date 2027-01-07 | 7 January, 21 January, 4 February |
| Every third week on Wednesday at 9:00, starting on Thursday, 7 January 2027 | `frequency: 1`, `period: 3`, `periodUnit: wk`, `dayOfWeek: wed`, `timeOfDay: 09:00:00`, start date 2027-01-07 | 27 January, 17 February, 10 March |
| Every 3 months at 9:00, starting on 30 November 2026 | `frequency: 1`, `period: 3`, `periodUnit: mo`, `timeOfDay: 09:00:00`, start date 2026-11-30 | 30 November, 28 February, 30 May |
| Every 3 days at 8:00 and 20:00, starting on 1 March 2027 | `frequency: 2`, `period: 3`, `periodUnit: d`, `timeOfDay: 08:00:00, 20:00:00`, start date 2027-03-01 | 1 March and 4 March, each at 8:00 and 20:00 |

In the second example, the Wednesday of the first week is already over, so the first occurrence is three weeks after that Wednesday.

### Triggers

A task can be due after another one, such as an ECG 3 days after a walk.
The [trigger](StructureDefinition-grove-scheduler-trigger.html) extension on `repeat` names the other task and the number of days:

```json
"repeat": {
  "extension": [
    {
      "url": "https://grovealliance.org/fhir/scheduler/StructureDefinition/grove-scheduler-trigger",
      "extension": [
        {
          "url": "task",
          "valueIdentifier": { "system": "https://example.org/my-app/tasks", "value": "walk" }
        },
        { "url": "days", "valueUnsignedInt": 3 }
      ]
    }
  ],
  "boundsPeriod": { "start": "2026-12-27" },
  "count": 1
}
```

- A task that has triggers is due once for each time that the user completes or skips one of them. [Tasks that follow others](occurrences.html#tasks-that-follow-others) defines on which day.
- It has a `count` of 1 and no start date.
- It has one trigger for each task that it follows, and names no task twice. The identifier of the other task only has a `system` and a `value`.
- A task can name itself, with at least one day in between. Each occurrence then leads to the next one.

The standard extension `relative-date` isn't used.
The current extensions package defines it with other parts than FHIR R4 itself, so a server that validates against R4 would refuse it.
It also names the other task with a `Reference`, in which a server may replace the identifier.
