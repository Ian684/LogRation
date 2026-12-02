# Decisions

- LogRation starts in its own local repository. The package supplied the two specification files, with no implementation, task ledger, or previous runs.
- P02 uses bounded streaming records and an in-memory sort under row/byte limits. The observed Windows filesystem policy denied canonicalization for the workspace drive. Manifest source paths are verified against traversal and each child component is checked for symbolic links or Windows reparse points. The explicitly chosen manifest directory is the trust anchor for CLI input.
