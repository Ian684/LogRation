use axum::{
    Json, Router,
    body::Bytes,
    extract::{DefaultBodyLimit, Path, RawQuery, Request as HttpRequest, State},
    http::{HeaderMap, StatusCode},
    middleware::{self, Next},
    response::{Html, IntoResponse, Response},
    routing::{get, post},
};
use logration_ingest::{Input, Limits, Manifest, Mapping, normalize};
use serde::Deserialize;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::error::Error;
use std::fs;
use std::io::{BufRead, BufReader, Write};
use std::path::{Path as FsPath, PathBuf};
use std::process::{ExitCode, Stdio};
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicU64, Ordering},
};
use std::time::{Duration, SystemTime, UNIX_EPOCH};
use tokio::{
    process::Command,
    sync::{Semaphore, watch},
};

type Api = Result<Json<Value>, (StatusCode, Json<Value>)>;
const IMPORT_LIMIT: usize = 4 << 20;
const DEMO_DATASET: &str = "datasets/fixtures/synthetic/manifest.json";
const DEMO_RULES: &str = "rules/examples/demo.json";
struct Job {
    status: &'static str,
    cancel: watch::Sender<bool>,
}
struct App {
    state: PathBuf,
    root: PathBuf,
    executable: PathBuf,
    jobs: Mutex<BTreeMap<String, Job>>,
    workers: Arc<Semaphore>,
    serial: AtomicU64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    dataset: String,
    rules: String,
    rule_ids: Option<Vec<String>>,
    #[serde(default)]
    policies: Option<Value>,
    #[serde(default)]
    search: Option<Value>,
    #[serde(default)]
    backend: Option<String>,
}

fn error(status: StatusCode, message: &str) -> (StatusCode, Json<Value>) {
    (status, Json(json!({"error":message})))
}
fn internal() -> (StatusCode, Json<Value>) {
    error(
        StatusCode::INTERNAL_SERVER_ERROR,
        "local job storage failed",
    )
}
fn absent() -> (StatusCode, Json<Value>) {
    error(StatusCode::NOT_FOUND, "run or resource is unavailable")
}

fn read(path: &FsPath) -> Api {
    let size = fs::symlink_metadata(path).map_err(|_| absent())?;
    if !size.is_file() || size.len() > 128 << 20 {
        return Err(absent());
    }
    let bytes = fs::read(path).map_err(|_| absent())?;
    Ok(Json(
        serde_json::from_slice(&bytes).map_err(|_| internal())?,
    ))
}

fn write(path: &FsPath, value: &Value) -> Result<(), (StatusCode, Json<Value>)> {
    let mut file = fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(path)
        .map_err(|_| internal())?;
    serde_json::to_writer(&mut file, value).map_err(|_| internal())?;
    file.flush().map_err(|_| internal())
}

fn token(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 64
        && name.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-')
}

fn same_host(headers: &HeaderMap) -> bool {
    let host = headers
        .get("host")
        .and_then(|value| value.to_str().ok())
        .unwrap_or("");
    let binding = host.split(':').next().unwrap_or("");
    matches!(binding, "127.0.0.1" | "localhost")
        && headers.get("origin").is_none_or(|value| {
            value
                .to_str()
                .is_ok_and(|origin| origin == format!("http://{host}"))
        })
}

async fn loopback(request: HttpRequest, next: Next) -> Response {
    if same_host(request.headers()) {
        next.run(request).await
    } else {
        error(StatusCode::FORBIDDEN, "loopback origin required").into_response()
    }
}

async fn health() -> Json<Value> {
    let archived: Value =
        serde_json::from_str(include_str!("../../../docs/results/board_status.json"))
            .expect("invalid bundled board evidence");
    Json(json!({"status":"ready","fpga":"blocked","archived_fpga":archived["studio_archive"]}))
}

fn dataset_path(app: &App, id: &str) -> Option<PathBuf> {
    if id == "synthetic" {
        return Some(app.root.join(DEMO_DATASET));
    }
    if !token(id) || !id.starts_with("local-") {
        return None;
    }
    let directory = app.state.join("datasets").join(id);
    let entry = read(&directory.join("entry.json")).ok()?.0;
    (entry["id"] == id).then(|| directory.join("manifest.json"))
}

fn paginate(items: Vec<Value>, query: Option<String>) -> Api {
    let invalid = || {
        error(
            StatusCode::BAD_REQUEST,
            "expected offset >= 0 and limit between 1 and 100",
        )
    };
    let (mut offset, mut limit) = (None, None);
    if let Some(query) = query.filter(|query| !query.is_empty()) {
        for part in query.split('&') {
            let (key, value) = part.split_once('=').ok_or_else(invalid)?;
            let slot = match key {
                "offset" => &mut offset,
                "limit" => &mut limit,
                _ => return Err(invalid()),
            };
            if slot
                .replace(value.parse::<usize>().map_err(|_| invalid())?)
                .is_some()
            {
                return Err(invalid());
            }
        }
    }
    let offset = offset.unwrap_or(0);
    let limit = limit.unwrap_or(50);
    if !(1..=100).contains(&limit) {
        return Err(invalid());
    }
    let total = items.len();
    let next = offset.saturating_add(limit);
    Ok(Json(
        json!({"items": items.into_iter().skip(offset).take(limit).collect::<Vec<_>>(),
                   "total": total, "next_offset": (next < total).then_some(next)}),
    ))
}

async fn catalog(State(app): State<Arc<App>>, RawQuery(query): RawQuery) -> Api {
    let mut items = vec![json!({"id":"synthetic","kind":"synthetic","records":40,
                                "provenance":"checked-in authored JSONL and CSV","license":"original fixture"})];
    match fs::read_dir(app.state.join("datasets")) {
        Ok(entries) => {
            let mut imported = BTreeMap::new();
            for entry in entries {
                let entry = entry.map_err(|_| internal())?;
                let id = entry.file_name().to_string_lossy().into_owned();
                if id.starts_with("local-")
                    && token(&id)
                    && entry.file_type().map_err(|_| internal())?.is_dir()
                {
                    imported.insert(id, read(&entry.path().join("entry.json"))?.0);
                }
            }
            items.extend(imported.into_values());
        }
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => {}
        Err(_) => return Err(internal()),
    }
    paginate(items, query)
}

async fn import_dataset(
    State(app): State<Arc<App>>,
    Path(mapping): Path<String>,
    body: Bytes,
) -> Api {
    let mapping = match mapping.as_str() {
        "windows_json_v1" => Mapping::WindowsJsonV1,
        "lanl_auth_v1" => Mapping::LanlAuthV1,
        _ => {
            return Err(error(
                StatusCode::BAD_REQUEST,
                "unsupported dataset mapping",
            ));
        }
    };
    if body.is_empty() {
        return Err(error(StatusCode::BAD_REQUEST, "dataset is empty"));
    }
    let permit = Arc::clone(&app.workers)
        .try_acquire_owned()
        .map_err(|_| error(StatusCode::TOO_MANY_REQUESTS, "local job capacity reached"))?;
    tokio::task::spawn_blocking(move || {
        let _permit = permit;
        let id = format!("local-{}", identifier(&app)?);
        let root = app.state.join("datasets");
        fs::create_dir_all(&root).map_err(|_| internal())?;
        let staging = root.join(format!(".{id}"));
        fs::create_dir(&staging).map_err(|_| internal())?;
        let result = (|| {
            let sha256 = format!("{:x}", Sha256::digest(&body));
            fs::write(staging.join("source"), &body).map_err(|_| internal())?;
            let manifest = Manifest {
                schema_version: 1,
                dataset_id: id.clone(),
                files: vec![Input { path: "source".into(), mapping, sha256: sha256.clone() }],
            };
            let manifest_path = staging.join("manifest.json");
            write(&manifest_path, &json!(manifest))?;
            let normalized = normalize(&manifest_path, Limits::default())
                .map_err(|_| error(StatusCode::UNPROCESSABLE_ENTITY, "dataset exceeded normalization limits or could not be read"))?;
            if normalized.report.rejected != 0 || normalized.events.is_empty() {
                return Err((StatusCode::UNPROCESSABLE_ENTITY, Json(json!({
                    "error":"dataset contains rejected records or no events",
                    "accepted":normalized.report.accepted,"rejected":normalized.report.rejected
                }))));
            }
            let entry = json!({"id":id,"kind":"local","records":normalized.report.accepted,
                               "provenance":"user-selected local file","license":"provided by operator",
                               "mapping":mapping,"source_sha256":sha256,"stats":normalized.report});
            write(&staging.join("entry.json"), &entry)?;
            fs::rename(&staging, root.join(&id)).map_err(|_| internal())?;
            Ok(Json(entry))
        })();
        if result.is_err() {
            let _ = fs::remove_dir_all(&staging);
        }
        result
    }).await.map_err(|_| internal())?
}

async fn rule_catalog(State(app): State<Arc<App>>, RawQuery(query): RawQuery) -> Api {
    let raw = read(&app.root.join(DEMO_RULES))?;
    paginate(vec![json!({"id":"demo","rules":raw.0})], query)
}

fn identifier(app: &App) -> Result<String, (StatusCode, Json<Value>)> {
    let clock = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| internal())?
        .as_nanos();
    Ok(format!(
        "{clock:x}-{:x}",
        app.serial.fetch_add(1, Ordering::Relaxed)
    ))
}

async fn replay_job(
    State(app): State<Arc<App>>,
    headers: HeaderMap,
    request: Json<Request>,
) -> Api {
    start(app, headers, request.0, "replay").await
}
async fn optimize_job(
    State(app): State<Arc<App>>,
    headers: HeaderMap,
    request: Json<Request>,
) -> Api {
    start(app, headers, request.0, "optimize").await
}

async fn start(app: Arc<App>, headers: HeaderMap, request: Request, command: &'static str) -> Api {
    if !same_host(&headers) {
        return Err(error(StatusCode::FORBIDDEN, "loopback origin required"));
    }
    let dataset = dataset_path(&app, &request.dataset);
    if dataset.is_none() || request.rules != "demo" {
        return Err(error(
            StatusCode::BAD_REQUEST,
            "unrecognized dataset or rule-set ID",
        ));
    }
    let dataset = dataset.ok_or_else(absent)?;
    let demo_rules_path = app.root.join(DEMO_RULES);
    let selected_rules = if let Some(ids) = &request.rule_ids {
        let Json(catalog) = read(&demo_rules_path)?;
        let catalog = catalog.as_array().ok_or_else(internal)?;
        let selected: Vec<_> = catalog
            .iter()
            .filter(|rule| {
                rule["rule_id"]
                    .as_str()
                    .is_some_and(|id| ids.iter().any(|value| value == id))
            })
            .collect();
        if selected.is_empty() || selected.len() != ids.len() {
            return Err(error(
                StatusCode::BAD_REQUEST,
                "select distinct configured rule IDs",
            ));
        }
        Some(json!(selected))
    } else {
        None
    };
    if request
        .backend
        .as_ref()
        .is_some_and(|name| name != "cpu" && name != "auto")
    {
        return Err(error(
            StatusCode::CONFLICT,
            "verified FPGA runtime unavailable",
        ));
    }
    let payload = match (command, request.policies, request.search) {
        ("replay", Some(policies), None) if policies.is_array() => policies,
        ("optimize", None, Some(search)) if search.is_object() => search,
        _ => {
            return Err(error(
                StatusCode::BAD_REQUEST,
                "request does not match the job schema",
            ));
        }
    };
    let permit = Arc::clone(&app.workers)
        .try_acquire_owned()
        .map_err(|_| error(StatusCode::TOO_MANY_REQUESTS, "local job capacity reached"))?;
    let id = identifier(&app)?;
    let private = app.state.join(&id);
    fs::create_dir(&private).map_err(|_| internal())?;
    let input = private.join("input.json");
    write(&input, &payload)?;
    write(&private.join("dataset.json"), &json!(request.dataset))?;
    let rules_path = if let Some(selected) = selected_rules {
        let path = private.join("rules.json");
        write(&path, &selected)?;
        path
    } else {
        demo_rules_path
    };
    let run = private.join(&id);
    let executable = app.executable.clone();
    let (cancel, mut canceled) = watch::channel(false);
    let mut jobs = app.jobs.lock().map_err(|_| internal())?;
    if jobs.len() >= 1024 {
        jobs.retain(|_, job| job.status == "running");
    }
    jobs.insert(
        id.clone(),
        Job {
            status: "running",
            cancel,
        },
    );
    drop(jobs);
    let task_id = id.clone();
    tokio::spawn(async move {
        let mut child = Command::new(executable);
        child
            .current_dir(&app.root)
            .arg(command)
            .arg("--dataset")
            .arg(dataset)
            .arg("--rules")
            .arg(rules_path);
        if command == "replay" {
            child.args([
                "--backend",
                request.backend.as_deref().unwrap_or("cpu"),
                "--profile",
            ]);
        }
        child
            .arg(if command == "replay" {
                "--policies"
            } else {
                "--search"
            })
            .arg(input);
        child
            .arg("--out")
            .arg(&run)
            .kill_on_drop(true)
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        let result = tokio::select! {
            _ = canceled.changed() => "canceled",
            outcome = tokio::time::timeout(Duration::from_secs(30), child.status()) => {
                match outcome {
                    Ok(Ok(exit)) if exit.success() => "completed",
                    _ => "failed",
                }
            }
        };
        if let Ok(mut jobs) = app.jobs.lock() {
            if let Some(job) = jobs.get_mut(&task_id) {
                let final_result = if *job.cancel.borrow() {
                    "canceled"
                } else {
                    result
                };
                job.status = final_result;
                let _ = write(
                    &private.join("job.json"),
                    &json!({"id":task_id,"status":final_result}),
                );
            }
        }
        drop(permit);
    });
    Ok(Json(json!({"id":id,"status":"running"})))
}

async fn job(State(app): State<Arc<App>>, Path(id): Path<String>) -> Api {
    if !token(&id) {
        return Err(absent());
    }
    if let Some(job) = app.jobs.lock().map_err(|_| internal())?.get(&id) {
        return Ok(Json(json!({"id":id,"status":job.status})));
    }
    read(&app.state.join(id).join("job.json"))
}

async fn cancel(State(app): State<Arc<App>>, Path(id): Path<String>, headers: HeaderMap) -> Api {
    if !same_host(&headers) {
        return Err(error(StatusCode::FORBIDDEN, "loopback origin required"));
    }
    let jobs = app.jobs.lock().map_err(|_| internal())?;
    let job = jobs.get(&id).ok_or_else(absent)?;
    if job.status != "running" {
        return Err(error(StatusCode::CONFLICT, "job already terminal"));
    }
    job.cancel
        .send(true)
        .map_err(|_| error(StatusCode::CONFLICT, "job already terminal"))?;
    Ok(Json(json!({"id":id,"status":"canceling"})))
}

fn run_path(app: &App, id: &str) -> Result<PathBuf, (StatusCode, Json<Value>)> {
    if !token(id) {
        return Err(absent());
    }
    let private = app.state.join(id);
    let record = read(&private.join("job.json"))?;
    if record.0["status"] != "completed" {
        return Err(absent());
    }
    Ok(private.join(id))
}

async fn run(State(app): State<Arc<App>>, Path(id): Path<String>) -> Api {
    let path = run_path(&app, &id)?;
    read(&path.join("run.json")).or_else(|_| read(&path.join("pareto.json")))
}

async fn impacts(State(app): State<Arc<App>>, Path(id): Path<String>) -> Api {
    read(&run_path(&app, &id)?.join("impacts.json"))
}

async fn profile(State(app): State<Arc<App>>, Path(id): Path<String>) -> Api {
    read(&run_path(&app, &id)?.join("replay-profile.json"))
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct AlertPage {
    policy: String,
    rule: Option<String>,
    offset: Option<usize>,
    limit: Option<usize>,
}

async fn alerts(
    State(app): State<Arc<App>>,
    Path(id): Path<String>,
    query: Result<axum::extract::Query<AlertPage>, axum::extract::rejection::QueryRejection>,
) -> Api {
    let invalid = || error(StatusCode::BAD_REQUEST, "invalid alert page parameters");
    let axum::extract::Query(query) = query.map_err(|_| invalid())?;
    let offset = query.offset.unwrap_or(0);
    let limit = query.limit.unwrap_or(50);
    if query.policy.is_empty() || !(1..=100).contains(&limit) {
        return Err(invalid());
    }
    let path = run_path(&app, &id)?.join("alerts.jsonl");
    tokio::task::spawn_blocking(move || {
        let input = BufReader::new(fs::File::open(path).map_err(|err| match err.kind() {
            std::io::ErrorKind::NotFound => absent(),
            _ => internal(),
        })?);
        let mut items = Vec::new();
        let mut skipped = 0;
        for line in input.lines() {
            let alert: Value =
                serde_json::from_str(&line.map_err(|_| internal())?).map_err(|_| internal())?;
            if alert["policy_id"] != query.policy
                || query
                    .rule
                    .as_ref()
                    .is_some_and(|rule| alert["alert"]["key"]["rule_id"] != *rule)
            {
                continue;
            }
            if skipped < offset {
                skipped += 1;
            } else if items.len() == limit {
                return Ok(Json(json!({"items":items,"next_offset":offset + limit})));
            } else {
                items.push(alert);
            }
        }
        Ok(Json(json!({"items":items,"next_offset":null})))
    })
    .await
    .map_err(|_| internal())?
}

async fn export(State(app): State<Arc<App>>, Path(id): Path<String>) -> Api {
    Ok(Json(
        crate::report::export_value(&run_path(&app, &id)?).map_err(|_| internal())?,
    ))
}

async fn export_text(
    State(app): State<Arc<App>>,
    Path((id, format)): Path<(String, String)>,
) -> Result<Response, (StatusCode, Json<Value>)> {
    use crate::report::Format;
    let (format, mime) = match format.as_str() {
        "csv" => (Format::Csv, "text/csv; charset=utf-8"),
        "markdown" => (Format::Markdown, "text/markdown; charset=utf-8"),
        _ => return Err(absent()),
    };
    let value = crate::report::export_value(&run_path(&app, &id)?).map_err(|_| internal())?;
    let body = crate::report::render(value, format).map_err(|_| internal())?;
    Ok((
        [
            ("content-type", mime),
            ("x-content-type-options", "nosniff"),
        ],
        body,
    )
        .into_response())
}

async fn witness(State(app): State<Arc<App>>, Path((id, witness)): Path<(String, String)>) -> Api {
    if !token(&witness) {
        return Err(absent());
    }
    read(
        &run_path(&app, &id)?
            .join("witnesses")
            .join(witness)
            .join("witness.json"),
    )
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct WitnessRequest {
    policy_id: String,
    key: logration_ir::AlertKey,
}

fn witness_response(id: &str, witness: Value) -> Api {
    let fields = witness["events"]
        .as_array()
        .ok_or_else(internal)?
        .iter()
        .map(|event| serde_json::to_string_pretty(&event["fields"]))
        .collect::<Result<Vec<_>, _>>()
        .map_err(|_| internal())?;
    Ok(Json(
        json!({"id":id,"witness":witness,"event_fields_json":fields}),
    ))
}

async fn create_witness(
    State(app): State<Arc<App>>,
    Path(id): Path<String>,
    Json(request): Json<WitnessRequest>,
) -> Api {
    let run = run_path(&app, &id)?;
    let selector = app.state.join(&id).join("dataset.json");
    let dataset = match fs::symlink_metadata(&selector) {
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => app.root.join(DEMO_DATASET),
        _ => {
            let selection = read(&selector)?.0;
            dataset_path(&app, selection.as_str().ok_or_else(absent)?).ok_or_else(absent)?
        }
    };
    let policies = read(&app.state.join(&id).join("input.json"))?;
    let saved_rules = app.state.join(&id).join("rules.json");
    let rules_path = match fs::symlink_metadata(&saved_rules) {
        Ok(metadata) if metadata.is_file() => saved_rules,
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => app.root.join(DEMO_RULES),
        _ => return Err(absent()),
    };
    let candidate = policies
        .0
        .as_array()
        .and_then(|policies| {
            policies
                .iter()
                .find(|item| item["policy_id"] == request.policy_id)
        })
        .ok_or_else(absent)?;
    let key = serde_json::to_string(&request.key).map_err(|_| internal())?;
    let hash = format!(
        "{:x}",
        Sha256::digest(format!("{}\n{key}", request.policy_id))
    );
    let witness_id = &hash[..24];
    let dir = run.join("witnesses");
    let output = dir.join(witness_id);
    if let Ok(existing) = read(&output.join("witness.json")) {
        return witness_response(witness_id, existing.0);
    }
    let _permit = Arc::clone(&app.workers)
        .try_acquire_owned()
        .map_err(|_| error(StatusCode::TOO_MANY_REQUESTS, "local job capacity reached"))?;
    fs::create_dir_all(&dir).map_err(|_| internal())?;
    let chosen = dir.join(format!("{witness_id}-policy.json"));
    write(&chosen, candidate)?;
    let mut child = Command::new(&app.executable);
    child
        .current_dir(&app.root)
        .args(["explain", "--dataset"])
        .arg(dataset)
        .arg("--rules")
        .arg(rules_path)
        .arg("--policy")
        .arg(chosen)
        .args(["--rule", &request.key.rule_id, "--alert-key", &key, "--out"])
        .arg(&output)
        .kill_on_drop(true)
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    match tokio::time::timeout(Duration::from_secs(15), child.status()).await {
        Ok(Ok(status)) if status.success() => {
            witness_response(witness_id, read(&output.join("witness.json"))?.0)
        }
        _ => Err(error(
            StatusCode::UNPROCESSABLE_ENTITY,
            "key does not yield a witness for this policy",
        )),
    }
}

async fn index(State(app): State<Arc<App>>) -> Response {
    match fs::read_to_string(app.root.join("apps/studio/dist/index.html")) {
        Ok(html) => Html(html).into_response(),
        Err(_) => (
            StatusCode::NOT_FOUND,
            "Studio assets have not been built. The API is available.",
        )
            .into_response(),
    }
}

async fn asset(State(app): State<Arc<App>>, Path(name): Path<String>) -> Response {
    let (base, suffix) = name.rsplit_once('.').unwrap_or(("", ""));
    if base.is_empty()
        || base.len() > 128
        || !base
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_'))
    {
        return StatusCode::NOT_FOUND.into_response();
    }
    let mime = match suffix {
        "js" => "application/javascript",
        "css" => "text/css",
        _ => return StatusCode::NOT_FOUND.into_response(),
    };
    match fs::read(app.root.join("apps/studio/dist/assets").join(&name)) {
        Ok(data) => (
            [
                ("content-type", mime),
                ("x-content-type-options", "nosniff"),
            ],
            data,
        )
            .into_response(),
        Err(_) => StatusCode::NOT_FOUND.into_response(),
    }
}

pub fn router(state: PathBuf, root: PathBuf, executable: PathBuf) -> Router {
    let app = Arc::new(App {
        state,
        root,
        executable,
        jobs: Mutex::default(),
        workers: Arc::new(Semaphore::new(2)),
        serial: AtomicU64::new(0),
    });
    Router::new()
        .route("/", get(index))
        .route("/assets/{name}", get(asset))
        .route("/api/health", get(health))
        .route("/api/datasets", get(catalog))
        .route(
            "/api/datasets/import/{mapping}",
            post(import_dataset).layer(DefaultBodyLimit::max(IMPORT_LIMIT)),
        )
        .route("/api/rules", get(rule_catalog))
        .route("/api/replays", post(replay_job))
        .route("/api/optimizations", post(optimize_job))
        .route("/api/jobs/{id}", get(job).delete(cancel))
        .route("/api/runs/{id}", get(run))
        .route("/api/runs/{id}/impacts", get(impacts))
        .route("/api/runs/{id}/profile", get(profile))
        .route("/api/runs/{id}/alerts", get(alerts))
        .route("/api/runs/{id}/export", get(export))
        .route("/api/runs/{id}/export/{format}", get(export_text))
        .route("/api/runs/{id}/witnesses", post(create_witness))
        .route("/api/runs/{id}/witnesses/{witness}", get(witness))
        .layer(DefaultBodyLimit::max(128 << 10))
        .layer(middleware::from_fn(loopback))
        .with_state(app)
}

pub fn doctor(as_json: bool) -> Result<ExitCode, Box<dyn Error>> {
    let root = std::env::current_dir()?;
    let fixture = normalize(&root.join(DEMO_DATASET), Limits::default())
        .is_ok_and(|dataset| dataset.report.rejected == 0 && !dataset.events.is_empty());
    let rules = read(&root.join(DEMO_RULES)).is_ok_and(|Json(value)| value.is_array());
    let studio = root.join("apps/studio/dist/index.html").is_file();
    let parallelism = std::thread::available_parallelism().ok().map(|n| n.get());
    if as_json {
        println!(
            "{}",
            json!({"version": env!("CARGO_PKG_VERSION"), "os": std::env::consts::OS,
                   "architecture": std::env::consts::ARCH, "available_threads": parallelism,
                   "cpu_replay": true, "demo_dataset_valid": fixture,
                   "demo_rules_readable": rules, "studio_assets_present": studio,
                   "fpga": "blocked", "fpga_reason": "verified overlay/runtime unavailable"})
        );
    } else {
        println!(
            "LogRation {} on {} {}",
            env!("CARGO_PKG_VERSION"),
            std::env::consts::OS,
            std::env::consts::ARCH
        );
        println!("CPU replay available. FPGA overlay/runtime unavailable.");
        println!(
            "Demo dataset valid: {fixture}. Demo rules readable: {rules}. Studio assets present: {studio}."
        );
        if !fixture || !rules || !studio {
            println!("Run from the LogRation root with the demo files and built Studio assets.");
        }
    }
    Ok(ExitCode::SUCCESS)
}

pub fn serve(port: u16, state: PathBuf) -> Result<ExitCode, Box<dyn Error>> {
    fs::create_dir_all(&state)?;
    let router = router(
        std::path::absolute(state)?,
        std::env::current_dir()?,
        std::env::current_exe()?,
    );
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    runtime.block_on(async {
        let listener = tokio::net::TcpListener::bind(("127.0.0.1", port)).await?;
        println!("http://{}", listener.local_addr()?);
        std::io::stdout().flush()?;
        axum::serve(listener, router).await?;
        Ok(ExitCode::SUCCESS)
    })
}
