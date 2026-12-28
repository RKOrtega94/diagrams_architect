# Timing diagrams

Use this reference to choose, build and review UML timing diagrams. Sourced rules carry a marker such as [UML-1 §17.11]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A timing diagram shows an interaction when the main purpose is to reason about time [UML-1 §17.1.4]. It focuses on conditions that change within and among lifelines along a linear time axis [UML-1 §17.11]. Its most common use is to show how the state of an object changes over time in response to events [UML-1 §17.11.2]. It is an optional part of UML: tools are not required to implement it [UML-1 §17.1.4], and Mermaid does not.

## Choosing the diagram

This section is a **skill guideline**. A sequence diagram is almost always enough: UML also lets a sequence diagram carry timing constraints [UML-1 §17.11.2]. Write the limit as a note, for example `Note over API,Pay: {timeout 5 s}`. See `sequence-diagrams.md`.

| Need | Diagram |
|---|---|
| Order of the messages, with one or two time limits | Sequence, with a note for each limit. See `sequence-diagrams.md` |
| Several limits that overlap in time, and which one wins | Timing |

Use a timing diagram for questions such as: does the retry budget fit inside the caller's deadline? Does the lease of a lock outlast the job that holds it? Does a scheduled task finish before its next run? Do not use it without numbers, to plan the work of a project, or to show measurements over time: that is a chart of metrics.

## Elements

| Element | Meaning [UML-1 §17.11.1.1] | Mermaid `gantt` |
|---|---|---|
| State or condition timeline | The state of the participant, of an attribute or of a testable condition, drawn along the time axis | Not available |
| General value lifeline, one per participant | The value as a function of time, written as text. A crossing marks the moment at which it changes | A `section` per participant and one bar per state, with the state as its text. The bars meet where the state changes |
| Message | A message between two lifelines | Not available. Use a milestone for the event |
| Duration or time constraint | A limit on a duration or on a moment. Its notation depends on the diagram [UML-1 §8.5.4] | A milestone named after the limit |

## Construction rules

This whole section is a **skill guideline**.

- One scenario per diagram, named in the title with its case (worst, normal or measured) and its unit. Start at 0.
- Write the table of times first, and draw from it: participant, state, from, to, and the origin of each number.
- Two to four lifelines. Each one is in exactly one state at every moment: no gaps and no overlaps.
- A final state has no end: draw it to the end of the axis, write "End of the axis" in the table and say below it where the axis ends and why.
- Give the limits their own rows in the diagram, so that the reader sees which state each one cuts.

## Deriving the times from the code

This whole section is a **skill guideline**. Follow the calls as in `sequence-diagrams.md`, and collect the numbers.

| What to look for | What it gives |
|---|---|
| Timeouts of clients and drivers, and deadlines of a gateway, a proxy, a context or a job | The longest wait of a call or of the whole operation |
| Retry policies: attempts, backoff, multiplier, jitter | Number and spacing of the attempts |
| Schedules: cron expressions, fixed delays, polling intervals | Period of a task |
| TTL and expiry: caches, tokens, sessions, leases of locks, visibility of queue messages, open time of a circuit breaker | How long a value, a claim or a refusal lasts |

Read the value that applies: the default of the library, the configuration file and the environment may differ. The code gives configured limits, not real durations: those come from traces or metrics. In the table, give each number its evidence (`file:key`) and its origin: configured, measured or assumed. Do not copy hosts, accounts or tokens from the configuration. Keep the table even if the user asked only for the diagram: without it the bars cannot be checked.

## Writing it in Mermaid

Mermaid has no timing diagram. Use `gantt` [MER-1] and say below the diagram that it is drawn as a Gantt chart, with no transitions and no messages between lifelines. If the user asks for the UML notation, PlantUML has a timing diagram [PUML-1]; it was not rendered for this reference.

- Add `displayMode: compact` in the front matter [MER-1]. Without it, each state is drawn on its own row.
- Use `dateFormat x` and write every start and end in milliseconds: `Backoff :a2, 5000, 6000`. With `dateFormat X` (seconds) a start other than 0 is ignored and the bar starts at 0, **with no error**.
- Give a milestone the same start and end: Mermaid draws it at the midpoint of the two. Do not use `vert` for a limit: the line is drawn and its label is lost.
- Do not write a colon in the name of a state: the text after it is lost without warning.
- A name that does not fit in its bar is drawn outside it: to its right, over the next bar, or to its left, over the previous one, near the end of the axis. Shorten it. A long section name runs into the bars: widen the margin with `leftPadding`, as in the example.
- For hours, write one hour as 1000 and use `axisFormat %s h`; say so below the diagram.

## Example

This system is fictitious: in a real project, each number needs evidence.

| Participant | State | From | To | Evidence and origin |
|---|---|---|---|---|
| Gateway request | Pending | 0 s | 10 s | `gateway.yaml:routes.orders.timeout`, configured: 10 s |
| Gateway request | Timed out, 504 | 10 s | End of the axis | Final state |
| Orders API | Attempt 1 | 0 s | 5 s | `payments.yaml:charge.timeout`, configured: 5 s |
| Orders API | Backoff | 5 s | 6 s | `payments.yaml:charge.retry.backoff`, configured: 1 s |
| Orders API | Attempt 2 | 6 s | 11 s | `payments.yaml:charge.retry.attempts`, configured: 2; same timeout |
| Orders API | Failed | 11 s | End of the axis | Final state |

The axis ends at 13 s, 2 s after the last limit, so that the final states can be read.

```mermaid
---
title: "Charge with one retry: configured times in seconds, worst case"
displayMode: compact
config:
  gantt:
    leftPadding: 130
---
gantt
    dateFormat x
    axisFormat %s s
    section Gateway request
    Pending :g1, 0, 10000
    Timed out, 504 :crit, g2, 10000, 13000
    section Orders API
    Attempt 1 :a1, 0, 5000
    Backoff :done, a2, 5000, 6000
    Attempt 2 :a3, 6000, 11000
    Failed :crit, a4, 11000, 13000
    section Charge timeout, 5 s
    Attempt 1 :milestone, e1, 5000, 5000
    Attempt 2 :milestone, e2, 11000, 11000
    section Gateway deadline
    10 s :milestone, e3, 10000, 10000
```

Legend: row, participant or limit; bar, state during that time; grey bar, waiting; red bar, failure; diamond, the moment at which a limit expires. Drawn as a Gantt chart, with no transitions and no messages between lifelines. Reading: the second attempt can last until 11 s, and the gateway gives up at 10 s.

## Common mistakes

- Bars without a source for their numbers, or that mix configured and measured values without saying so.
- Showing only the case in which nothing expires.
- Presenting the Gantt chart as UML notation.

## Review checklist

- Would a sequence diagram with a note answer the question?
- Does the title name the scenario, the case and the unit?
- Does each number of the table have evidence and an origin?
- Is each participant in exactly one state at every moment, and does each limit appear?
- Was it rendered and compared with the table: does each bar start and end where the table says, and is every text complete?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejects automated requests; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [MER-1] Mermaid, Gantt diagrams: https://mermaid.js.org/syntax/gantt.html
- [PUML-1] PlantUML, timing diagram: https://plantuml.com/timing-diagram. Read only to confirm that the type exists.

Compact mode, `dateFormat X` and `x`, the milestones, `vert`, the colon, the long name, the name drawn to the left, `axisFormat %s h`, `leftPadding`, the note in a sequence diagram and the example were rendered with Mermaid 12.4.1, which has no timing diagram type.
