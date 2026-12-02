# Trust boundaries (P01.2, P15.2)

Raw logs, datasets, rules, policies and generated reports may carry
malicious content or identifiers. Parsing enforces explicit size/type
limits, safe constructors, local configuration and policy decisions
without execution of untrusted text. Treat all user data as inert when
rendering HTML or exporting spreadsheets. Preserve unknown diagnostics.

The CLI opens explicit inputs read-only and writes outputs to new
destinations. The local API binds to loopback and accepts identifiers
under configured roots with resource limits. Test path traversal,
symlinks, malformed/oversized inputs, cancellation and browser injection.

Board credentials stay outside Git or public artifacts. Deployment
requires a configured verified host and explicit authorization. Validate
DMA extents, framing, counters, build identity and timeouts, and
invalidate failed jobs. Public artifacts require data and privacy review.
