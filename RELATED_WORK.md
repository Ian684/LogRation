# Related work

Source check date: 2026-12-02. Product documentation is a dated snapshot.
The comparison uses official docs and original papers. A documented
operator or suggested workflow is `partial` when automation or semantics
are unclear. `unknown` means these sources do not establish the capability.

| Source | Source filter | Field projection | Alert-key diff | Correlation | Policy sweep | Exact / heuristic search | Counterexample | FPGA | CPU baseline | Dataset terms | Local only |
|---|---|---|---|---|---|---|---|---|---|---|---|
| [Tenzir reduction guide][T1], [historical replay guide][T2] | yes | yes | partial | unknown | partial | unknown / unknown | partial | unknown | unknown | unknown | unknown |
| [Tarsal YC profile][Y] | yes | unknown | unknown | partial | unknown | unknown / unknown | unknown | unknown | unknown | unknown | unknown |
| [Cribl Eval][C1], [Functions][C2], [S3 replay, v4.1][C3] | yes | yes | unknown | unknown | partial | unknown / unknown | unknown | unknown | unknown | unknown | unknown |
| [Microsoft Sentinel summary rules][M1], [rule reruns][M2] | yes | yes | partial | partial | partial | unknown / unknown | unknown | unknown | unknown | unknown | no |
| [Sigma specification 2.1.0][S1], [correlations][S2], [pySigma][S3] | yes | unknown | unknown | yes | unknown | unknown / unknown | unknown | unknown | unknown | unknown | partial |
| [Woods et al., PVLDB 2010][W] | partial | unknown | unknown | yes | unknown | unknown / unknown | unknown | yes | partial | unknown | partial |
| [Moussalli et al., SSTD 2013][R] | partial | unknown | unknown | yes | unknown | unknown / unknown | unknown | yes | yes | unknown | partial |
| [Splunk Attack Data / TOTAL-REPLAY][D] | partial | unknown | unknown | unknown | partial | unknown / unknown | unknown | unknown | unknown | partial | partial |

Tenzir is the closest documented workflow. Its reduction guide recommends
replaying the same capture on both routes and comparing findings and
evidence. Its replay guide describes sorting finite archives without
changing original timestamps. Cribl also documents configurable replay,
drop and field selection. Sentinel documents testing scheduled analytics
with historical windows. Splunk TOTAL-REPLAY selects historical test
events using detection metadata.

Sigma defines source categories and count and ordered correlation syntax.
pySigma parses and converts rule descriptions. Reusing a parsable rule
does not establish the same window, missing-field or witness semantics.

Woods et al. place a streaming pattern engine between the NIC and CPU and
retrieve an independent state vector per partition. The pipeline can run
out of partition slots. Moussalli et al. evaluate temporal and spatial
trajectory predicates with multiple parallel query nodes and report
comparisons with host-side alternatives. Neither workload supplies the
same measurement boundary as a same-board Cortex-A9 comparison of
historical retention policies with DMA and host preprocessing included.

LogRation will test the combined workflow of shared counterfactual replay,
stable alert keys, replayable minimized witnesses and retention-constrained
search. This matrix establishes overlap and comparison boundaries.
Competitor performance and market-wide originality remain unmeasured.

Data for independent evaluation: [LANL cyber1][L] is de-identified and time
relative. Its sampled authentication failures are conditional on users
with some successful authentication in the corpus. LANL waives related
copyright rights to the extent possible under law. Its download page
requires a usage form and lists a 7.2 GB authentication archive, above
the default download cap. Splunk publishes an Apache-2.0 repository
license. Verify the pinned dataset's
metadata and any additional terms before reuse. Its labeled scenarios
describe specific captures, so sample results cannot establish normal
traffic rates.

[T1]: https://tenzir.com/blog/a-reduction-policy-per-source/
[T2]: https://tenzir.com/docs/guides/replay/replay-historical-events/
[Y]: https://www.ycombinator.com/companies/tarsal
[C1]: https://docs.cribl.io/stream/eval-function/
[C2]: https://docs.cribl.io/stream/functions/
[C3]: https://docs.cribl.io/stream/4.1/usecase-replay-s3/
[M1]: https://learn.microsoft.com/en-us/azure/sentinel/summary-rules
[M2]: https://learn.microsoft.com/en-us/azure/sentinel/monitor-optimize-analytics-rule-execution
[S1]: https://sigmahq.io/sigma-specification/
[S2]: https://sigmahq.io/docs/meta/correlations.html
[S3]: https://github.com/SigmaHQ/pySigma
[W]: https://vldb.org/pvldb/vol3/R59.pdf
[R]: https://link.springer.com/chapter/10.1007/978-3-642-40235-7_12
[D]: https://github.com/splunk/attack_data
[L]: https://csr.lanl.gov/data/cyber1/

Paper identities: Woods, Teubner and Alonso, PVLDB 3(1), pp. 660–669
(2010), checked against the publisher PDF and the author's institutional
publication page. Moussalli, Vieira, Najjar and Tsotras, SSTD 2013, pp.
201–222, DOI 10.1007/978-3-642-40235-7_12, checked against the Springer
record and the author's PDF. The separate local OpenAlex HTTP probe
could not resolve the host (evidence `20261202T074501.929555Z-df67a37c68fc`).
