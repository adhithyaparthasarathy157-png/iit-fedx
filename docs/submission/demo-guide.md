# NEXUS · Four-minute demonstration

For the current controlled shipment workload and portable Python startup,
follow the [three-minute live demo guide](live-demo-three-minute.md). The
PowerShell command below is the older synthetic scenario guide.

From the repository root, use Windows PowerShell with Python 3.11 or 3.12, uv and Node 24 with npm. Run setup once while online for dependency downloads. No runtime credentials are needed.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

Open [the dashboard](http://127.0.0.1:8000/). Check **Connected** and **Offline deterministic**. Use only the synthetic data. Each run has new IDs, durations and retrieval times.

| Time | Action and narration |
| --- | --- |
| 0:00–0:25 | Show Dashboard. An alert tells us something looks wrong. The engineer needs to know if a failure occurred and how far the evidence supports a cause. Counts come from this machine's history. A first launch has no cases. |
| 0:25–0:55 | Choose **New investigation → Shipment transformation → Start investigation**. The scenario supplies observations. The service takes one probe and decides what to read. This is a synchronous local run. |
| 0:55–1:25 | Open **Investigation trace**. Point to the initial log read, follow-up schema read, stop reason and zero model calls. Open **Hypotheses**. Explain how support, counterevidence and requested checks qualify each candidate. This case records one supported candidate. |
| 1:25–2:15 | Return to **Overview → Causal chain**. Open evidence IDs. In **Timeline**, compare the 10:58 UTC schema containing zone, the 10:59 revision without it and the 11:00 consumer error. Source and retrieval times differ. Matching the column across observations supports an origin. |
| 2:15–2:45 | Show the confidence rationale and missing evidence. High is an ordinal judgment. Select **Export → JSON report**, then **Markdown**. Reopen from **History** to show persistence. |
| 2:45–3:25 | Run **Pipeline interruption**. The failed prerequisite explains the blocked publish task. The reason for the first failure remains unknown. In **Dependencies**, select a downstream node, follow the edge citation and explain potential impact. |
| 3:25–4:00 | Run **Quiet telemetry**. Show the gaps and inconclusive outcome. If time permits, compare **Availability alert** and its healthy counterevidence. Close by explaining that the system records findings. Any future intervention would require separate authorization and human approval. |

## Backup

If the server is occupied, append `-Port 8001` and change the URL. If the UI is unavailable, run the same local workflow after dependency setup.

```powershell
uv run --locked python -m app.demo_level1 --case schema
uv run --locked python -m app.demo_level1 --case insufficient
```

If the machine cannot run the application, identify the [schema report](sample-reports/schema.md), [trace](investigation-traces/schema.json) and [screenshots](screenshots/) as previously captured runs. Never present them as a live result. Stop the foreground server with Ctrl+C.

## Level 2 and controlled local operations

For the full local operational demonstration, follow the repeatable producer,
catalog and one-signal workflow in [controlled-ops-demo.md](../../examples/controlled-ops-demo.md).
The verified local run used two NEXUS read calls and six evidence references,
including the producer's observed schema transition, SQL failure and later
recovery. This is synthetic local telemetry; do not describe it as production
or cloud integration.

After the report is stored, open **Remediation and review** and inspect the
specific target, evidence, risk and impact, validation checks, rollback
uncertainty, and approval package. The package can be exported as JSON,
Markdown or a print view. Human review is the terminal stage. No source-system
change is applied. The demo leaves the package pending review unless a human
reviewer explicitly chooses and records a decision.
