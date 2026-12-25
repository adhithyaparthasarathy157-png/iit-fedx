# NEXUS — eight-slide presentation outline

## 1. Problem

- An alert identifies a symptom, not necessarily its initiating cause.
- On-call engineers must correlate logs, jobs, schemas, permissions and dependencies while avoiding unsupported conclusions.
- Level 1 asks for observation, incident detection and evidence-backed diagnosis. Level 2 adds risk-aware remediation advice and human review.

## 2. NEXUS solution

- One signal starts a bounded, read-only investigation.
- Use predefined scenarios, upload sanitized evidence exports or opt in to a configured local log file.
- Reports show classification, evidence, competing explanations, missing information and confidence separately. Level 2 adds recommendation, impact, validation, rollback and a versioned approval package.

## 3. Architecture

- React/TypeScript console, FastAPI contracts and existing investigation controller.
- Typed, scoped Gateway routes reads to authorized catalog, per-run upload readers or configured local log source.
- SQLite links sanitized evidence, decisions, calls and reports for repeatable replay.

## 4. Investigation workflow

- Signal validation → evidence discovery → assessment → hypotheses → bounded follow-up reads → timeline/dependencies → causal verification → report.
- Replay controls show recorded execution events.
- The approval stage records a human decision and stops. No tool applies remediation or modifies an investigated source.

## 5. Evidence-backed diagnosis

- Demonstrate schema version evidence joined to the consumer error.
- Show the citation drawer and the difference between verified origin and immediate failure.
- Contrast with the blocked pipeline, where the downstream impact is supported but the original task failure remains unresolved.

## 6. Live demonstration

- Use the separate disposable shipment processor and point NEXUS at its generated scoped read-only catalog.
- Show the successful baseline, observed schema change, actual SQLite failure and recovery correlated to one job; label all records synthetic local telemetry.
- Open remediation, risk, validation/rollback and the approval package. Stop at pending human review unless a reviewer chooses a decision.

## 7. Evaluation and security

- The separately authored 16-case unfamiliar set scored 14/16 detection, 15/16 exact domains, 11/12 top hypotheses and 2/2 expected roots with the unchanged answer key.
- 32/32 cited references resolved and 16/16 investigations stayed in bounds. Five cases produced eight follow-up steps, seven with retrieved evidence; 24 hypothesis lifecycle events persisted; zero model calls. Level 2 approval safety is covered by focused workflow tests, not this Level 1 scorer.
- Limits, masking, investigation isolation and read-only tools have targeted tests. The dataset is not blind.

## 8. Limitations and next work

- No genuine AI provider, cloud account, OpenTelemetry collector or managed production connector was used.
- Two false-alarm labels lack a prior incident/alert observation; the app abstains. The stale-approval case's exact domain differs from the answer label.
- Next validation should use organizer-held incidents and independently labeled evidence, then address unsupported mechanisms without tuning to this visible set.
