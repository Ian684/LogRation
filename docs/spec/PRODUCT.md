# Product specification (P01.1–P01.2)

LogRation evaluates the effect of offline security telemetry retention
policies against the same historical events and supported rules. It
returns byte costs, changed alert keys, evidence of those changes and
candidate policies satisfying declared detection constraints.

1. An SOC engineer estimates ingestion costs by testing event removal
   and field projection against keep-all, then inspects lost and new keys
   per rule before recommending a policy.
2. Before a rule upgrade, a detection engineer compares each rule
   version under the same projection and inspects missing dependencies
   and replayable witnesses.
3. During a historical incident review, a responder compares protections
   on authorized, isolated captures with disclosed labeling limitations.
   The baseline is the supported rule output on the original capture.

V1 includes local JSONL/CSV ingestion, native and supported Sigma rules,
software correlation, scalar/shared replay, impact and costs, exact and
bounded optimization, CLI/API/Studio, and the FPGA event-count subset
specified in P08–P13. The tool reads original data offline. It does not
install production retention policies or connect to production ingestion.

LogRation's original code uses the [MIT License](../../LICENSE).
Dataset, rule and vendor terms are documented in [third-party.md](../third-party.md).
