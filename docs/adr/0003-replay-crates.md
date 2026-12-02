# 0003. Replay and policy code organization

The replay crate owns predicates, restricted YAML/Sigma compilation,
correlation, policy application, impact, optimization and witness
minimization. The CLI builds a single report contract on those modules.
The hardware protocol crate independently owns packed event-count
records and the prepared-input CPU kernels. The independent Python
oracle has no Rust bindings or shared evaluator.
