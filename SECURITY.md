# Security

LogRation is an offline analysis tool. Keep historical telemetry and its
derived alert/witness exports inside the authorized environment. Do not
use replay retention as a prediction of future detections.

The Studio binds to loopback. It checks Host and Origin, caps request
bodies and concurrent jobs, and resolves approved dataset/rule IDs in a
fixed local catalog. The API accepts typed policy documents and does not
accept commands, arbitrary filesystem paths or remote datasource URLs.
The CLI takes explicit local file paths. Do not share its working
directory or run stores with untrusted writers.

Board reprogramming requires separate authorization, matching bitstream
and handoff hashes, and verified address/profile information. Download
and replay artifacts may include identifiers. Review them before any
transfer. Disclose issues privately to the repository owner before
sharing a reproducer or any real logs.
