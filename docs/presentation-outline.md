# NEXUS — eight-slide presentation outline

## 1. Problem

- An alert identifies a symptom, not necessarily its initiating cause.
- On-call engineers must correlate logs, jobs, schemas, permissions and dependencies while avoiding unsupported conclusions.
- Level 1 asks for observation, incident detection and evidence-backed diagnosis.

## 2. NEXUS solution

- One signal starts a bounded, read-only investigation.
- Use predefined scenarios, upload sanitized evidence exports or opt in to a configured local log file.
- Reports show classification, evidence, competing explanations, missing information and confidence separately.

## 3. Architecture

- React/TypeScript console, FastAPI contracts and existing investigation controller.
- Typed, scoped Gateway routes reads to authorized catalog, per-run upload readers or configured local log source.
- SQLite links sanitized evidence, decisions, calls and reports for repeatable replay.

## 4. Investigation workflow

- Signal validation → evidence discovery → assessment → hypotheses → bounded follow-up reads → timeline/dependencies → causal verification → report.
- Replay controls show recorded execution events.
- No tool can apply remediation or modify an investigated source.

## 5. Evidence-backed diagnosis

- Demonstrate schema version evidence joined to the consumer error.
- Show the citation drawer and the difference between verified origin and immediate failure.
- Contrast with the blocked pipeline, where the downstream impact is supported but the original task failure remains unresolved.

## 6. Live demonstration

- Use the optional synthetic log producer with the explicitly configured read-only file and resource.
- Show opt-in monitoring state and generated report; label producer events as synthetic.
- Briefly show CSV upload preview, category, record count and evidence provenance.

## 7. Evaluation and security

- The new 17-case visible synthetic set scored 11/17 detection agreement, 13/17 exact domains, 9/13 primary hypotheses and 0/2 supported roots in its recorded run.
- 17/17 citation sets resolved and 17/17 runs stayed in bounds; zero model calls and zero adaptive steps.
- Limits, masking, investigation isolation and read-only tools have targeted tests. The dataset is not blind.

## 8. Limitations and next work

- No genuine AI provider, cloud account, OpenTelemetry collector or managed production connector was used.
- Resource-renamed and mixed evidence cases exposed low diagnostic generalization, especially root-cause verification.
- Next validation should use organizer-held incidents and independently labeled evidence, then address unsupported mechanisms without tuning to this visible set.
