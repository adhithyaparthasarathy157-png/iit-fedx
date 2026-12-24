# Causal reasoning status

The current verifier uses retrieved, investigation-owned evidence and replays
the report before accepting it. It can verify one narrow causal mechanism: a
failed scheduler prerequisite and its dependent task marked upstream-failed in
the same execution, with compatible event order and no competing candidate.
The report labels the dependency's initiating defect as unknown.

Recorded dependency topology, a recent schema change, an error keyword, or a
historical incident alone is not causal proof. Other failure domains remain
provisional or unresolved. The project does not currently verify schema
compatibility, IAM/authentication, configuration changes, API failures, or
multi-step heterogeneous causal chains. See Audit 04 and the Level 1 readiness
matrix before relying on a diagnosis outside the tested scheduler case.
