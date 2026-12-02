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

The screenshot below comes from an actual Edge run importing the authored
Windows fixture through Studio with only `failed_logon` selected. The nine
baseline alerts and nine lost keys were checked against the completed run API.
The downloaded witness reproduced with the CLI and the fields inspector
preserved the exact 64-bit counter. Evidence
`20261202T114831.181379Z-ce7e951084e8`.

![Imported synthetic Windows fixture replay](studio-impact.png)

Run the browser checks with installed Microsoft Edge and the existing CLI
and Studio build. The script creates a fresh state directory and tests
real server responses without HTTP response mocks.

```powershell
build/sigma-env/Scripts/python.exe -m pip install playwright==1.65.3
build/sigma-env/Scripts/python.exe scripts/verify_browser.py
```
