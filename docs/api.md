# Local Studio API

The server prints its HTTP address after binding to 127.0.0.1. Requests
use the matching local Host and, when present, same-origin Origin.
JSON bodies have a 128 KiB limit. The built-in dataset and rule catalog
use IDs, not arbitrary input paths. Jobs run at most two at a time.

| Method and endpoint | Purpose |
|---|---|
| GET /api/health | Local readiness and FPGA availability |
| GET /api/datasets | Synthetic fixture information |
| GET /api/rules | Configured native demo rules |
| POST /api/replays | `dataset`, `rules`, `policies` with optional `backend` |
| POST /api/optimizations | `dataset`, `rules`, `search` |
| GET or DELETE /api/jobs/{id} | Inspect or cancel a running job |
| GET /api/runs/{id} | Completed replay metadata or optimization result |
| GET /api/runs/{id}/impacts | Replay impact report |
| POST /api/runs/{id}/witnesses | Minimize a lost alert using `policy_id` and `key` |
| GET /api/runs/{id}/witnesses/{witness} | Read a saved witness |
| GET /api/runs/{id}/export | JSON impact and cost or Pareto export |

Jobs return `running` and publish a new result only on successful
completion. Terminal states are `completed`, `failed` or `canceled`.
The FPGA request path returns 409 while no verified FPGA runtime exists.
CLI schema and wire definitions are under schemas/.
