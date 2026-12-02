# Acceptance and hypotheses (P01.2)

The authoritative phase thresholds are in EXECUTION_PLAN.md, Appendix C.
Record per-event/alert comparisons and file integrity in raw evidence.
A failing required check remains FAIL or BLOCKED when a partial path
succeeds. The individual release labels follow section A2.

| Hypothesis | Acceptance evidence | Falsification |
|---|---|---|
| H1, shared and independent evaluation are equivalent | P03/P04 goldens plus fixed-seed key/witness differential, P08/P10 per-event bit comparison | A single mismatch in the declared common subset |
| H2, small-instance exact search reaches the feasible Pareto front | P05 at least 50 independent exhaustive instances | A missing feasible non-dominated result or incorrect claimed optimum |
| H3, FPGA can accelerate representative high-policy replay | P13 same-board fastest correct ARM baseline, matching output boundaries, E2E at least 1.5x and kernel at least 2x | Frozen workload fails the stated thresholds or correctness/comparability fails |
| H4, minimized witnesses reproduce the lost baseline key | P05 independently verify base exists, candidate lacks key and each single removal invalidates reproduction, at least 20 cases | A reported witness fails independent replay or removal test |

The original requirements control the phase gates. See TASKS.md for
current status, including blocked dependency paths.
