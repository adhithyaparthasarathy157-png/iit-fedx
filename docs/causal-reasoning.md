# Causal reasoning status

The verifier uses investigation-owned, retrieved evidence and checks persisted
calls before accepting a claim. A top-ranked hypothesis, a nearby event, or a
dependency edge does not establish an initiating cause. Every verified claim
keeps links to its supporting observations. If multiple mechanisms remain
plausible, evidence is missing, or the causal join is incomplete, the report
retains an unresolved cause.

The implementation supports a limited set of structured mechanisms. These
include a removed schema column named by a later error, a policy change whose
version and environment are named by a matching access denial, an explicitly
rejected configuration version and environment, a deployment record named by
a runtime regression, and an upstream outage whose latest health state before
a dependent failure is still unavailable. Scheduler evidence can establish a
proximate blocked prerequisite while leaving the reason for that prerequisite
failure unknown. These rules do not cover every SQL, API, data-quality,
infrastructure, application, or unfamiliar failure.

Health events are evaluated by event time. A later recovery followed by a new
outage can support an active outage at the time of a dependent error. A later
healthy state removes that support. Missing event times are retained in the
timeline as incomplete observations and cannot establish causal order.

Offline investigations continue when a read fails and another distinct,
authorized action remains. A failed read is not presented as retrieved
evidence. The failed tool attempt remains in the execution trace. See
[architecture decisions](decisions.md) and the [Level 1 readiness checkpoint](level1-readiness.md) for evaluation
limits. The visible synthetic benchmark is not a blind test and does not
establish broad causal accuracy.
