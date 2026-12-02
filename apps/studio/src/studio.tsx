import {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import "./studio.css";

type AlertKey = {rule_id: string; trigger_event_id: number; group_key: unknown[]};
type Impact = {baseline: number; retained: number; retention: number | null; lost: AlertKey[];
  new: AlertKey[]; witness_drift: {key: AlertKey; baseline: number[]; candidate: number[]}[]};
type ImpactRow = {policy_id: string; impact: Impact; backend_actual: string; per_rule: Record<string, Impact>};
type Cost = {policy_id: string; raw_bytes: number; canonical_bytes: number; hot_bytes: number; kept_events: number};
type Export = {impacts: {policies: ImpactRow[]}; cost: {policies: Cost[]}};
type Plan = {mask: number; retained: number; new_alerts: number; hot_bytes: number; policy: unknown};
type Pareto = {result: {outcome: string; evaluated: number; optimum_proven: boolean; timed_out: boolean;
  budget_exhausted: boolean; pareto: Plan[]}};
type Dataset = {id: string; kind: string; records: number; provenance: string; license: string;
  mapping?: string; source_sha256?: string; stats?: {rejected: number; duplicate_contents: number;
    raw_bytes: number; earliest_ts_ms: number | null; latest_ts_ms: number | null;
    source_counts: Record<string, number>}};
type Catalog = {items: Dataset[]; next_offset: number | null};
type Rule = {rule_id: string; predicate: object; group_by?: string[];
  correlation?: {window_ms: number; threshold: number}};
type Job = {id: string; status: string};
type WitnessEvent = {event_id: number; ts_ms: number; source: string; event_type: string};
type AlertRecord = {alert: {key: AlertKey; witness_ids: number[]; backend: string};
  trigger_ts_ms?: number | null; source?: string | null};
type AlertPage = {items: AlertRecord[]; next_offset: number | null};
type ReplayProfile = {events: number; policies: number; wall_ns: number; read_and_normalize_ns: number;
  configuration_ns: number; evaluation_ns: number; aggregate_and_export_ns: number};
type BoardArchive = {backend_actual: string; dataset: string; events: number; policies: number;
  board: string; profile: string; build_id: string; clock_mhz: number; lut: number; ff: number;
  bram36_equivalent: number; dsp: number; setup_wns_ns: number; hold_whs_ns: number;
  samples: number; p50_ns: number; p95_ns: number; events_per_second: number;
  evidence_id: string; implementation_evidence_id: string};
type Health = {fpga: string; archived_fpga?: BoardArchive | null};

async function request<T>(url: string, config?: RequestInit): Promise<T> {
  const result = await fetch(url, config);
  const value = await result.json();
  if (!result.ok) throw Error(value.error || `HTTP ${result.status}`);
  return value as T;
}

const pretty = (value: number) => new Intl.NumberFormat().format(value);
const witnessCommand = "logration reproduce --witness witness.json";
const utc = (value: number | null) => {
  const timestamp = value === null ? NaN : new Date(value).getTime();
  return Number.isNaN(timestamp) ? "Unavailable" : new Date(timestamp).toISOString();
};
const post = (data: unknown) => ({method: "POST", headers: {"Content-Type": "application/json"},
  body: JSON.stringify(data)});

function predicateFields(predicate: object): string[] {
  return Object.entries(predicate).flatMap(([operator, operand]) => {
    if (operator === "always") return [];
    if (operator === "and" || operator === "or") return (operand as object[]).flatMap(predicateFields);
    if (operator === "not" || operator === "ascii_fold") return predicateFields(operand as object);
    return typeof operand[0] === "string" ? [operand[0]] : [];
  });
}

function AlertTimeline({run, policy, baseline, rule}: {run: string; policy: string; baseline: string; rule: string}) {
  const [showBaseline, setShowBaseline] = useState(false);
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<AlertPage>();
  const [error, setError] = useState("");
  const limit = 20;

  useEffect(() => {
    const controller = new AbortController();
    setPage(undefined);
    setError("");
    const query = new URLSearchParams({policy: showBaseline ? baseline : policy,
      offset: String(offset), limit: String(limit)});
    if (rule) query.set("rule", rule);
    request<AlertPage>(`/api/runs/${run}/alerts?${query}`, {signal: controller.signal})
      .then(value => {if (!controller.signal.aborted) setPage(value);})
      .catch(reason => {if (!controller.signal.aborted) setError(String(reason.message));});
    return () => controller.abort();
  }, [run, policy, baseline, rule, showBaseline, offset]);

  return <section aria-label="Alert timeline"><h3>Alert timeline</h3>
    {policy !== baseline && <label><input type="checkbox" checked={showBaseline} onChange={event => {
      setShowBaseline(event.target.checked); setOffset(0);
    }}/> Show baseline alerts</label>}
    {error ? <p role="alert">{error}</p> : !page ? <p role="status">Loading alerts…</p> :
      page.items.length === 0 ? <p>No alerts match this selection.</p> : <>
        <div className="table-scroll"><table><thead><tr><th>Triggered (UTC)</th><th>Rule</th><th>Source</th>
          <th>Event</th><th>Witness event IDs</th></tr></thead>
          <tbody>{page.items.map(item => <tr key={JSON.stringify(item.alert.key)}>
            <td>{utc(item.trigger_ts_ms ?? null)}</td><td>{item.alert.key.rule_id}</td>
            <td>{item.source ?? "Unavailable"}</td><td>{item.alert.key.trigger_event_id}</td>
            <td>{item.alert.witness_ids.join(", ")}</td></tr>)}</tbody></table></div>
        <p>Alerts {offset + 1}–{offset + page.items.length}</p>
        <button disabled={!offset} onClick={() => setOffset(offset - limit)}>Previous alerts</button>{" "}
        <button disabled={page.next_offset === null} onClick={() => setOffset(page.next_offset ?? offset)}>Next alerts</button>
      </>}
  </section>;
}

function Studio() {
  const [data, setData] = useState<Dataset>();
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [mapping, setMapping] = useState("windows_json_v1");
  const [file, setFile] = useState<File>();
  const [importing, setImporting] = useState(false);
  const [rules, setRules] = useState<Rule[]>([]);
  const [selectedRules, setSelectedRules] = useState<string[]>([]);
  const [tab, setTab] = useState("Replay");
  const [health, setHealth] = useState<Health>();
  const [error, setError] = useState("");
  const [job, setJob] = useState<Job>();
  const [jobInputs, setJobInputs] = useState<{dataset: string; ruleIds: string[]}>();
  const [result, setResult] = useState<Export>();
  const [resultRun, setResultRun] = useState("");
  const [profile, setProfile] = useState<ReplayProfile>();
  const [plans, setPlans] = useState<Pareto>();
  const [planInputs, setPlanInputs] = useState<typeof jobInputs>();
  const [planDraft, setPlanDraft] = useState<unknown>();
  const [drop, setDrop] = useState(false);
  const [project, setProject] = useState(true);
  const [protect, setProtect] = useState(false);
  const [minimum, setMinimum] = useState(90);
  const [maximumBytes, setMaximumBytes] = useState("");
  const [visiblePolicy, setVisiblePolicy] = useState("candidate");
  const [ruleFilter, setRuleFilter] = useState("");
  const [selected, setSelected] = useState<AlertKey>();
  const [witness, setWitness] = useState<{id: string; event_fields_json: string[]; witness: {events: WitnessEvent[];
    one_minimal: boolean; global_minimal: boolean}}>();
  const [copyStatus, setCopyStatus] = useState("");
  const active = job?.status === "running" || job?.status === "canceling";

  useEffect(() => {
    Promise.all([request<Catalog>("/api/datasets"),
      request<{items: {rules: Rule[]}[]}>("/api/rules"), request<Health>("/api/health")])
      .then(([datasets, ruleSet, health]) => {
        setData(datasets.items[0]);
        setDatasets(datasets.items);
        setNextOffset(datasets.next_offset);
        const configured = ruleSet.items[0]?.rules ?? [];
        setRules(configured);
        setSelectedRules(configured.map(rule => rule.rule_id));
        setHealth(health);
      }).catch(reason => setError(String(reason.message)));
  }, []);

  useEffect(() => {
    if (!job || !active) return;
    let ignored = false;
    const timer = setTimeout(async () => {
      try {
        const state = await request<Job>(`/api/jobs/${job.id}`);
        if (ignored) return;
        if (state.status === "completed") {
          const result = await request<Export | Pareto>(`/api/runs/${job.id}/export`);
          if (ignored) return;
          if ("result" in result) {
            setPlans(result); setPlanInputs(jobInputs); setPlanDraft(undefined); setTab("Optimizer");
          } else {
            setResult(result); setResultRun(job.id); setRuleFilter("");
            setVisiblePolicy(result.impacts.policies[1]?.policy_id ?? "keep_all"); setTab("Impact");
          }
        } else if (state.status === "failed") {
          setError("The local job failed before producing a complete run.");
        }
        setJob(state);
      } catch (reason) {
        if (!ignored) setError(reason instanceof Error ? reason.message : String(reason));
      }
    }, 150);
    return () => {ignored = true; clearTimeout(timer);};
  }, [job, jobInputs, active]);

  useEffect(() => {
    setProfile(undefined);
    if (!resultRun) return;
    const controller = new AbortController();
    request<ReplayProfile>(`/api/runs/${resultRun}/profile`, {signal: controller.signal})
      .then(value => {if (!controller.signal.aborted) setProfile(value);})
      .catch(() => {});
    return () => controller.abort();
  }, [resultRun]);

  async function moreDatasets() {
    if (nextOffset === null) return;
    try {
      const page = await request<Catalog>(`/api/datasets?offset=${nextOffset}`);
      setDatasets(current => [...current, ...page.items.filter(item => !current.some(old => old.id === item.id))]);
      setNextOffset(page.next_offset);
    } catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); }
  }

  async function importDataset() {
    if (!file || importing) return;
    if (file.size > 4 * 1024 * 1024) { setError("Choose a file up to 4 MiB."); return; }
    setImporting(true);
    setError("");
    try {
      const item = await request<Dataset>(`/api/datasets/import/${mapping}`, {method: "POST", body: file});
      setDatasets(current => [...current, item]);
      setData(item);
    } catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); }
    finally { setImporting(false); }
  }

  const hotLimit = maximumBytes === "" ? undefined : Number(maximumBytes);
  const validBudget = hotLimit === undefined || (Number.isSafeInteger(hotLimit) && hotLimit >= 0);

  async function submit(kind: "replay" | "optimization", policy?: unknown,
      dataset = data?.id, ruleIds = selectedRules) {
    if (!dataset || !ruleIds.length || (kind === "optimization" && !validBudget)) return;
    setError("");
    setSelected(undefined);
    setWitness(undefined);
    const filter = drop ? [{action: "drop", when: {and: [
      {eq: ["source", "windows_security"]}, {eq: ["event_type", "logon_failed"]}]}}] : [];
    const draft = policy ?? {schema_version: 1, policy_id: "candidate", filters: filter,
      projection: {remove_fields: project ? ["fields.IpAddress"] : []},
      protected_constraints: protect ? [{type: "event", when: {eq: ["event_type", "logon_failed"]}}] : []};
    const body = kind === "replay" ? {policies: [draft]} :
      {search: {actions: [{type: "remove_field", value: "fields.IpAddress"},
        {type: "remove_field", value: "fields.host"}, {type: "drop_event_type", value: "logon_failed"}],
        min_retention_bps: Math.round(minimum * 100), max_hot_bytes: hotLimit,
        max_new: 0, max_evaluations: 16, timeout_ms: 15000}};
    const endpoint = kind === "replay" ? "replays" : "optimizations";
    try {
      const created = await request<Job>(`/api/${endpoint}`, post({dataset, rules: "demo", rule_ids: ruleIds, ...body}));
      setJobInputs({dataset, ruleIds});
      setJob(created);
    }
    catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); }
  }

  async function cancel() {
    if (!job) return;
    try { setJob(await request<Job>(`/api/jobs/${job.id}`, {method: "DELETE"})); }
    catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); }
  }

  async function inspectWitness() {
    if (!resultRun || !selected) return;
    setError("");
    setCopyStatus("");
    try {setWitness(await request(`/api/runs/${resultRun}/witnesses`,
      post({policy_id: visiblePolicy, key: selected})));}
    catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); }
  }

  async function copyWitnessCommand() {
    try {
      await navigator.clipboard.writeText(witnessCommand);
      setCopyStatus("Replay command copied.");
    } catch {
      setCopyStatus("Clipboard unavailable. Select the command below to copy it manually.");
    }
  }

  const impactRow = result?.impacts.policies.find(row => row.policy_id === visiblePolicy);
  const costRow = result?.cost.policies.find(row => row.policy_id === visiblePolicy);
  const lostKeys = impactRow?.impact.lost.filter(key => !ruleFilter || key.rule_id === ruleFilter) ?? [];
  return <>
    <header className="masthead"><div className="wordmark"><span className="mark" aria-hidden="true">LR</span>LogRation</div>
      <div className="connection">Local CPU workspace</div>
    </header>
    <main>
      <div className="page-title"><div><h1>Policy replay</h1><p>Compare how retention policies change historical detections.</p></div>
        {data && <span className="source-tag">{data.kind === "synthetic" ? "Synthetic demo" : "Local dataset"}</span>}
      </div>
      <nav aria-label="Studio sections">
        {["Replay", "Dataset & rules", "Impact", "Optimizer", "Hardware"].map(name =>
          <button key={name} aria-current={tab === name ? "page" : undefined} onClick={() => setTab(name)}>{name}</button>)}
      </nav>
      {error && <p role="alert" className="error">{error}</p>}
      {job && <div className="notice" aria-live="polite"><span>Job <code>{job.id}</code> · {job.status}</span>
        {active && <button onClick={cancel}>Cancel job</button>}
        {job.status === "completed" && <span>
          <a href={`/api/runs/${job.id}/export`} download={`logration-${job.id}.json`}>Export JSON</a>{" · "}
          <a href={`/api/runs/${job.id}/export/csv`} download={`logration-${job.id}.csv`}>CSV</a>{" · "}
          <a href={`/api/runs/${job.id}/export/markdown`} download={`logration-${job.id}.md`}>Markdown</a>
        </span>}
      </div>}
      {tab === "Replay" && <div className="columns">
        <section><h2>Candidate policy</h2><p>LogRation runs keep-all on the same data and rules.</p>
          <fieldset><legend>Event and field handling</legend>
            <label><input type="checkbox" checked={drop} onChange={e => setDrop(e.target.checked)}/> Drop failed Windows logons</label>
            <label><input type="checkbox" checked={project} onChange={e => setProject(e.target.checked)}/> Remove source IP field</label>
            <label><input type="checkbox" checked={protect} onChange={e => setProtect(e.target.checked)}/> Protect failed logon events</label>
          </fieldset><button className="primary" disabled={active || !data || !selectedRules.length} onClick={() => submit("replay")}>Run replay</button>
        </section><section><h2>Inputs</h2><dl><dt>Dataset</dt><dd>{data?.id ?? "Loading"}</dd>
          <dt>Events</dt><dd>{data ? pretty(data.records) : "—"}</dd>
          <dt>Selected rules</dt><dd>{selectedRules.length}</dd><dt>Baseline</dt><dd>Keep all events and fields</dd></dl>
        </section>
      </div>}
      {tab === "Dataset & rules" && <div className="columns">
        <section><h2>Local data</h2>
          <label>Dataset <select aria-label="Dataset" value={data?.id ?? ""}
            onChange={e => setData(datasets.find(item => item.id === e.target.value))}>
            {datasets.map(item => <option key={item.id} value={item.id}>{item.id}</option>)}
          </select></label>
          {nextOffset !== null && <button onClick={moreDatasets}>Load more datasets</button>}
          <fieldset><legend>Import file · up to 4 MiB</legend>
            <label>Mapping <select value={mapping} onChange={e => setMapping(e.target.value)}>
              <option value="windows_json_v1">Windows JSONL</option>
              <option value="lanl_auth_v1">LANL authentication CSV</option>
            </select></label>
            <label>File <input type="file" accept=".jsonl,.csv,.txt" onChange={e => setFile(e.target.files?.[0])}/></label>
            <button className="primary" disabled={!file || importing} onClick={importDataset}>{importing ? "Importing…" : "Import"}</button>
          </fieldset>
        </section>
        <section><h2>Dataset provenance</h2><dl><dt>Dataset</dt><dd>{data?.id}</dd><dt>Type</dt><dd>{data?.kind}</dd>
          <dt>Origin</dt><dd>{data?.provenance}</dd><dt>Terms</dt><dd>{data?.license}</dd>
          <dt>Accepted events</dt><dd>{data ? pretty(data.records) : "—"}</dd>
          {data?.stats && <><dt>Rejected records</dt><dd>{pretty(data.stats.rejected)}</dd>
            <dt>Duplicate contents</dt><dd>{pretty(data.stats.duplicate_contents)}</dd>
            <dt>Source bytes</dt><dd>{pretty(data.stats.raw_bytes)}</dd>
            <dt>First event (UTC)</dt><dd>{utc(data.stats.earliest_ts_ms)}</dd>
            <dt>Last event (UTC)</dt><dd>{utc(data.stats.latest_ts_ms)}</dd>
            <dt>Sources</dt><dd>{Object.entries(data.stats.source_counts)
              .map(([source, count]) => `${source}: ${pretty(count)}`).join(", ")}</dd>
            <dt>Mapping</dt><dd>{data.mapping}</dd>
            <dt>Source SHA-256</dt><dd style={{overflowWrap: "anywhere"}}><code>{data.source_sha256}</code></dd></>}
        </dl></section>
        <section><h2>Configured rules</h2>{rules.map(rule => <div key={rule.rule_id}>
          <label><input type="checkbox" checked={selectedRules.includes(rule.rule_id)} onChange={event => {
            const checked = event.currentTarget.checked;
            setSelectedRules(current => checked ? [...current, rule.rule_id] : current.filter(id => id !== rule.rule_id));
          }}/>{rule.rule_id}</label>
          <details><summary>Rule details</summary>
          <p>Supported · {result?.impacts.policies[0]?.per_rule[rule.rule_id]?.baseline ?? "—"} baseline alerts</p>
          <p>Fields · {[...new Set([...predicateFields(rule.predicate), ...(rule.group_by ?? [])])].join(", ") || "None"}</p>
          {rule.correlation && <p>At least {rule.correlation.threshold} matches in {rule.correlation.window_ms} ms</p>}
          <pre>{JSON.stringify(rule.predicate, null, 2)}</pre></details></div>)}</section>
      </div>}
      {tab === "Impact" && <section><h2>Detection impact</h2>
        {!result ? <p>Run a replay to see detection changes.</p> : <>
          <label>Policy <select value={visiblePolicy} onChange={e => {setVisiblePolicy(e.target.value); setSelected(undefined); setWitness(undefined);}}>
            {result.impacts.policies.map(row => <option key={row.policy_id}>{row.policy_id}</option>)}</select></label>
          {impactRow && <><div className="metrics">
            <div><span>Baseline alerts</span><strong>{pretty(impactRow.impact.baseline)}</strong></div>
            <div><span>Retained</span><strong>{impactRow.impact.retention === null ? "N/A" : `${(impactRow.impact.retention * 100).toFixed(1)}%`}</strong></div>
            <div><span>Lost alerts</span><strong>{pretty(impactRow.impact.lost.length)}</strong></div>
            <div><span>Hot bytes</span><strong>{costRow ? pretty(costRow.hot_bytes) : "—"}</strong></div>
          </div>
          <table><thead><tr><th>Rule</th><th>Lost</th><th>Retained</th><th>New</th><th>Witness changes</th></tr></thead>
            <tbody>{Object.entries(impactRow.per_rule).map(([name, value]) =>
              <tr key={name}><th>{name}</th><td>{value.lost.length}</td><td>{value.retained}</td>
                <td>{value.new.length}</td><td>{value.witness_drift.length}</td></tr>)}</tbody></table>
          <label>Rule <select value={ruleFilter} onChange={event => {
            setRuleFilter(event.target.value); setSelected(undefined); setWitness(undefined);
          }}><option value="">All rules</option>
            {Object.keys(impactRow.per_rule).map(rule => <option key={rule}>{rule}</option>)}
          </select></label>
          <AlertTimeline key={JSON.stringify([resultRun, visiblePolicy, ruleFilter])} run={resultRun}
            policy={visiblePolicy} baseline={result.impacts.policies[0].policy_id} rule={ruleFilter}/>
          <h3>Lost alert evidence</h3>
          {lostKeys.length === 0 ? <p>No lost keys match this selection.</p> :
            <div className="lost">{lostKeys.map(key => <button key={JSON.stringify(key)}
              onClick={() => {setSelected(key); setWitness(undefined);}}>{key.rule_id} · event {key.trigger_event_id}</button>)}</div>}
          {selected && <><pre aria-label="Selected lost alert">{JSON.stringify(selected, null, 2)}</pre>
            <button onClick={inspectWitness}>Minimize witness</button></>}
          {witness && <><p>Events {witness.witness.events.map(item => item.event_id).join(", ")} ·
            {witness.witness.global_minimal ? " global minimum" : witness.witness.one_minimal ? " single-event minimal" : " search bounded"}</p>
            <details><summary>Show local witness event fields</summary>
              {witness.witness.events.map((event, index) => <div key={event.event_id}>
                <p>Event {event.event_id} · {event.source} · {event.event_type} · {utc(event.ts_ms)}</p>
                <pre>{witness.event_fields_json[index]}</pre>
              </div>)}
            </details>
            <a href={`/api/runs/${resultRun}/witnesses/${witness.id}`} download="witness.json">Download witness</a>
            <p><button onClick={copyWitnessCommand}>Copy replay command</button></p>
            <span role="status">{copyStatus}</span>
            <pre>{witnessCommand}</pre></>}
          </>}
        </>}
      </section>}
      {tab === "Optimizer" && <section><h2>Policy budget search</h2>
        <div className="inline"><label>Minimum retention (%) <input type="number" min={0} max={100}
          value={minimum} onChange={event => setMinimum(event.currentTarget.valueAsNumber)}/></label>
          <label>Maximum hot bytes <input type="number" min={0} step={1} placeholder="No limit"
            value={maximumBytes} onChange={event => setMaximumBytes(event.target.value)}/></label>
          <button className="primary" disabled={active || !data || !selectedRules.length || !validBudget || !(minimum >= 0 && minimum <= 100)}
            onClick={() => submit("optimization")}>Find policies</button></div>
        {plans && <><p>{planInputs?.dataset} · {plans.result.evaluated} evaluated · {plans.result.outcome}
          {plans.result.optimum_proven ? " · exact optimum" : " · optimum unproven"}
          {plans.result.timed_out ? " · timed out" : ""}{plans.result.budget_exhausted ? " · evaluation budget exhausted" : ""}</p>
          {plans.result.pareto.length === 0 ? <p>No feasible policy in the evaluated set.</p> :
            <table><thead><tr><th>Hot bytes</th><th>Retained alerts</th><th>New alerts</th><th>Policy</th></tr></thead>
              <tbody>{plans.result.pareto.map(plan => <tr key={plan.mask}><td>{pretty(plan.hot_bytes)}</td>
                <td>{plan.retained}</td><td>{plan.new_alerts}</td><td><button onClick={() => setPlanDraft(plan.policy)}>Inspect</button>
                  <button disabled={active || !planInputs}
                    onClick={() => planInputs && submit("replay", plan.policy, planInputs.dataset, planInputs.ruleIds)}>Replay</button></td></tr>)}</tbody></table>}
          {planDraft != null && <pre>{JSON.stringify(planDraft, null, 2)}</pre>}</>}
      </section>}
      {tab === "Hardware" && <section><h2>Hardware availability</h2><p>FPGA status · {health?.fpga ?? "Checking"}</p>
        {result && <dl><dt>Last replay</dt><dd><code>{resultRun}</code></dd>
          {result.impacts.policies.map(row => <div key={row.policy_id} style={{display: "contents"}}>
            <dt>{row.policy_id}</dt><dd>{row.backend_actual}</dd></div>)}</dl>}
        <p>Studio replays use the local CPU.</p>
        <h3>Archived FPGA measurements</h3>
        {health?.archived_fpga ? <ArchivedBoard archive={health.archived_fpga}/> :
          <p>{health ? "No verified board measurements are bundled." : "Loading board evidence…"}</p>}
        <h3>Local CPU measurements</h3>
        {profile ? <><p>One replay · {pretty(profile.events)} events · {pretty(profile.policies)} policies · {pretty(profile.wall_ns / 1e6)} ms total</p>
          <dl>{profile.wall_ns > 0 && <><dt>Throughput</dt><dd>{pretty(Math.round(profile.events * 1e9 / profile.wall_ns))} events/s</dd></>}
            <dt>Read and normalize</dt><dd>{pretty(profile.read_and_normalize_ns / 1e6)} ms</dd>
            <dt>Configure</dt><dd>{pretty(profile.configuration_ns / 1e6)} ms</dd>
            <dt>Evaluate</dt><dd>{pretty(profile.evaluation_ns / 1e6)} ms</dd>
            <dt>Aggregate and export</dt><dd>{pretty(profile.aggregate_and_export_ns / 1e6)} ms</dd></dl>
          <p>Latency percentiles require repeated measurements.</p></> : <p>Run a replay to measure the local CPU pipeline.</p>}
      </section>}
    </main>
  </>;
}

function ArchivedBoard({archive}: {archive: BoardArchive}) {
  return <>
    <p>{archive.dataset} · {pretty(archive.events)} events · {archive.policies} policies · {archive.samples} trials</p>
    <dl>
      <dt>Actual backend</dt><dd>{archive.backend_actual} · {archive.board} · {archive.profile} · {archive.clock_mhz} MHz</dd>
      <dt>Build ID</dt><dd><code>{archive.build_id}</code></dd>
      <dt>Prepared wire P50 / P95</dt><dd>{pretty(archive.p50_ns / 1e6)} / {pretty(archive.p95_ns / 1e6)} ms</dd>
      <dt>Prepared wire throughput</dt><dd>{pretty(Math.round(archive.events_per_second))} events/s</dd>
      <dt>Routed resources</dt><dd>{pretty(archive.lut)} LUTs · {pretty(archive.ff)} FFs · {archive.bram36_equivalent} BRAM36 equivalents · {archive.dsp} DSPs</dd>
      <dt>Setup / hold slack</dt><dd>{archive.setup_wns_ns} / {archive.hold_whs_ns} ns</dd>
      <dt>Board run</dt><dd><code>{archive.evidence_id}</code></dd>
      <dt>Implementation run</dt><dd><code>{archive.implementation_evidence_id}</code></dd>
    </dl>
  </>;
}

createRoot(document.getElementById("root")!).render(<Studio/>);
  const [copyStatus, setCopyStatus] = useState("");
