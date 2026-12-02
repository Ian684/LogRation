# LogRation V1 semantics

P02 — Event identity uses the ordered dataset manifest. The first row is
event ID 1 and file-local record index 0. Each row consumes an ID,
including isolated malformed rows. Distinct identical records retain
their IDs. Signed UTC milliseconds and event ID form the replay order.
The LANL source uses a declared synthetic epoch for its relative clock.
This preserves elapsed time without disclosing or inferring the civil
date. Record byte counts include input record terminators.

P02/P03 — Field values are null, booleans, JSON numbers in the signed /
unsigned 64-bit integer range or finite doubles, strings, and lists of
these values. Objects exist at the IR struct and field-map levels. Field
lookup returns missing separately from present null. Integer and float
types are separate. Nonnegative integers use signed representation
where it fits. Canonical Rust JSON uses compact UTF-8, declaration order
for structures and lexicographic field-map keys. Versions other than
v1 require a migration before replay.

P03 — Only True matches. Missing is Unknown except for `exists`. NOT
preserves Unknown. False dominates AND and True dominates OR.
Native string matching is case sensitive. The supported Sigma text
profile folds ASCII case, keeps other code points unchanged, and
treats an event list as an OR across elements where a scalar
comparison is expected. Glob supports `*`, `?` and backslash escapes
for these characters and backslash. Unsupported modifiers, logsource
mappings and correlation forms are reported explicitly. A source-scope
mismatch evaluates False. Grouping uses ordered typed field tuples.
Missing grouping fields exclude the event and produce a diagnostic.

P03 — An event_count match triggers for every retained true event after
the threshold is reached in the closed window. Its witness is the most
recent K matching IDs in replay order. A zero-width window includes
events at the same timestamp. An ordered pattern uses distinct events
sorted by (timestamp, ID). Its witness is the lexicographically earliest
valid sequence in that order with the final trigger fixed. Duplicate IDs
and invalid rule parameters are rejected.

P04 — Protected keep precedes the first matching action. Unknown filter
decisions keep the event and emit a diagnostic when reached. Apply
projection later, preserving required metadata and protected fields.
Recompute the relevant predicate and grouping on projected data. Compare
against keep-all AlertKeys (rule ID, typed group, trigger event ID).
Record changed witnesses separately. An empty baseline gives null
retention. Raw, canonical and hot byte counts have separate boundaries.

P05 — Optimization may consider only allowed actions with protected
fields/events and declared retention constraints. A retained baseline
with zero eligible alert keys is unknown for a protected rule.
One-minimal witness means removing any single eligible included element
fails the lost-key predicate. Global minimum requires exhaustive proof
within the declared slice and search scope.

P08–P13 — FPGA handles pure retain masks for one event_count rule,
one grouping field, and a checked nonnegative timestamp offset. Baseline
bit 0 always retains input. Report explicit fallback when the request
requires software semantics. Batch ends preserve state. Job clear
discards old state before accepting another job.
