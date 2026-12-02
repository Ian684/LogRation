# Third-party materials

The repository owner selected the [MIT License](../LICENSE) for LogRation's
original code. Third-party materials retain the terms documented below.

The Cargo and npm lockfiles record exact dependency versions and content
integrity. The npm lock was assembled using cached registry metadata
available on the development machine, validated by a fresh offline
`npm ci` and TypeScript/Vite build. Runtime components include serde,
serde_json, clap, SHA-2, Axum, Tokio, React and React DOM. Rust compiler,
Node, npm and Vite are development tools.

On 2026-12-02 the [OSV public advisory API](https://google.github.io/osv.dev/post-v1-querybatch/)
returned no matching advisories for the 73 registry packages in Cargo.lock.
The npm registry audit returned zero advisories for the Studio lockfile.
These results describe the locked versions and advisory databases at the
time of the checks. Raw outputs are `20261202T114144.195906Z-4d35fc67bdb8`
and `20261202T114011.441976Z-36249cf741cc`.

LANL's data waiver and citation appear in
[the official dataset documentation](https://csr.lanl.gov/data/cyber1/).
The tracked public preview contains three rows from that page. Its
classification and scope are listed in datasets/README.md.

[Splunk Attack Data](https://github.com/splunk/attack_data) specifies
Apache-2.0 at the repository level. Its candidate file is not included.
The pinned SigmaHQ validation manifest is in `rules/public`. Downloaded
rule text stays in the ignored local cache. Its upstream license index
identifies Detection Rule License 1.1. The optional pySigma 2.2.0 parser
runs in an isolated project environment. PYNQ hardware, AMD Vivado, and vendor
IP are independent dependencies governed by the relevant upstream
conditions. This repository does not distribute those binaries or IP.
