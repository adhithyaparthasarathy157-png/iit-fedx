# NEXUS Level 1 demonstration script

## Prepare

1. Start NEXUS using the [README launcher](../README.md#launch-on-windows). For a clean run, set `INCIDENT_INTELLIGENCE_DATABASE_PATH` to a new temporary file first.
2. Keep **Offline deterministic** selected. It uses no external model or paid service.
3. Open `http://127.0.0.1:8000/` and use the synthetic cases first. Explain that all scenario data is fictional.

## Four-minute walkthrough

**Opening (0:00):** “An alert tells us what looks wrong, but not necessarily
what started it. NEXUS follows a signal through authorized evidence and keeps
the diagnosis bounded by what it can verify.”

| Time | Demonstration | Point to make |
| --- | --- | --- |
| 0:00–0:30 | Dashboard and runtime status | Mode, configured provider, availability and usage are separate. No genuine provider is claimed in this demo. |
| 0:30–1:15 | Shipment transformation | Follow the schema change and transformation error. Open citations to distinguish recorded evidence from an explanation. |
| 1:15–1:50 | Pipeline interruption | The failed prerequisite explains the blocked task. Open the dependency graph to show affected downstream resources and the unresolved initiating cause. |
| 1:50–2:15 | Availability and quiet telemetry | Show counterevidence for a false alarm and abstention when evidence is absent. |
| 2:15–3:00 | Custom investigation | Enter one signal, add exported evidence, choose a category if needed, validate and start. Show sanitized provenance. |
| 3:00–3:40 | Recorded workflow replay | Select a stage, step backward/forward and change speed. State that replay shows recorded execution, not invented progress. |
| 3:40–4:00 | Export and limits | Export a report and trace. Mention local read-only scope, unsupported cloud connectors and the synthetic evaluation results. |

**Close (4:00):** “NEXUS connects each claim to retrieved evidence, shows what
is still uncertain and never changes the investigated system.”

## Optional live-file demonstration

Set `INCIDENT_INTELLIGENCE_LIVE_LOG_PATH` and
`INCIDENT_INTELLIGENCE_LIVE_LOG_RESOURCE` before starting the server. Follow
the README producer example in a second terminal. On **Live investigation**,
inspect source status and explicitly select **Start monitoring**. Label the
producer as a synthetic local demo feed. Monitoring stops when a report opens
or is paused. Do not describe this as a production telemetry subscription.

## Safety and reset

- Do not paste credentials into NEXUS or include secrets in sample evidence.
- Do not use `ai_assisted` unless an eligible provider is configured and its
  authorization and usage requirements are met. Simulation is not inference.
- No demonstration step performs remediation or writes to an investigated
  source. The producer writes only to its explicit local demo file.
- Stop with Ctrl+C. Keep test/sample runs in a disposable database.
