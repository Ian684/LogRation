# Local Studio API

The server prints its HTTP address after binding to 127.0.0.1. Requests
use the matching local Host and, when present, same-origin Origin.
JSON job bodies have a 128 KiB limit. Dataset and rule requests use IDs.
The server runs at most two jobs or imports at a time.
Replay and optimization requests may include a nonempty array of distinct
`rule_ids` from the configured catalog. Omit the field to use the complete
set. The server saves the selected rules with the job and reuses them for
witness generation.
The witness creation response includes `event_fields_json` in witness event
order. The strings preserve numeric values such as 64-bit counters for display.

| Method and endpoint | Purpose |
|---|---|
| GET /api/health | Local readiness, live FPGA availability and bundled archived board evidence |
| GET /api/datasets | Synthetic fixture and locally imported datasets |
| POST /api/datasets/import/{mapping} | Import a local file using `windows_json_v1` or `lanl_auth_v1` |
| GET /api/rules | Configured native demo rules |
| POST /api/replays | `dataset`, `rules`, `policies` with optional `backend` |
| POST /api/optimizations | `dataset`, `rules`, `search` |
| GET or DELETE /api/jobs/{id} | Inspect or cancel a running job |
| GET /api/runs/{id} | Completed replay metadata or optimization result |
| GET /api/runs/{id}/impacts | Replay impact report |
| GET /api/runs/{id}/profile | Completed replay wall time and stage timings in nanoseconds |
| GET /api/runs/{id}/alerts | Replay alerts with trigger time, source and witness event IDs |
| POST /api/runs/{id}/witnesses | Minimize a lost alert using `policy_id` and `key` |
| GET /api/runs/{id}/witnesses/{witness} | Read a saved witness |
| GET /api/runs/{id}/export | JSON impact and cost or Pareto export |
| GET /api/runs/{id}/export/{format} | Same run summarized as `csv` or `markdown` |

Catalog responses use `items`, `total` and `next_offset`. Query with
`offset` (default 0) and `limit` (default 50, maximum 100).
Alert pages use `items` and `next_offset` with the same controls. Pass
the required `policy` ID and optionally a `rule` ID. A missing trigger
timestamp or source indicates an older replay whose alert records omit it.
Import accepts the raw file body up to 4 MiB. It returns the opaque
dataset ID, source SHA-256 and normalization counts and range. Empty
input returns 400, oversized input 413, and input with rejected rows
or no events 422. The server stores successful imports under the
configured local state directory and reuses their manifest for witnesses.

Jobs return `running` and publish a new result only on successful
completion. Terminal states are `completed`, `failed` or `canceled`.
The FPGA request path returns 409 while no verified FPGA runtime exists.
The `archived_fpga` field in the health response contains a published
physical case and its evidence IDs when bundled. The `fpga` field describes
live job availability independently.
CLI schema and wire definitions are under schemas/.
