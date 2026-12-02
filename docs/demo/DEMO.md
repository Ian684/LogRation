# Local CPU demo

1. Inspect the synthetic fixture with the README command. Record the
   manifest hash, source counts and time range.
2. Run the keep-all / reduced replay from the README. Compare
   `impacts.json` and `policy-cost.json` in the output directory.
3. Open Studio locally. Choose **Drop failed Windows logons**, then run.
   Select a lost alert and minimize its witness. Save the JSON and run
   `logration reproduce --witness witness.json`.
4. Change the protected-event setting and compare a new replay
   with the previous IDs. Open **Optimizer** and run with a minimum
   retention constraint, then choose a returned policy to replay.
5. Read the prepared CPU timings in the benchmark report. The FPGA
   page displays its current availability. No live hardware demo or
   FPGA speed measurement is available.
