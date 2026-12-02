#[allow(dead_code)]
#[path = "../src/server.rs"]
mod server;

use axum::{
    Router,
    body::{Body, to_bytes},
    http::{Request, StatusCode},
};
use serde_json::{Value, json};
use std::{
    fs,
    path::PathBuf,
    time::{Duration, SystemTime, UNIX_EPOCH},
};
use tower::ServiceExt;

async fn send(router: &Router, method: &str, path: &str, data: Value, code: StatusCode) -> Value {
    let result = router
        .clone()
        .oneshot(
            Request::builder()
                .method(method)
                .uri(path)
                .header("host", "127.0.0.1:8765")
                .header("content-type", "application/json")
                .body(Body::from(data.to_string()))
                .unwrap(),
        )
        .await
        .unwrap();
    let status = result.status();
    let bytes = to_bytes(result.into_body(), 1 << 20).await.unwrap();
    assert_eq!(status, code, "{path}: {}", String::from_utf8_lossy(&bytes));
    serde_json::from_slice(&bytes).unwrap()
}

async fn wait(router: &Router, id: &str, terminal: &str) {
    for _ in 0..100 {
        let status = send(
            router,
            "GET",
            &format!("/api/jobs/{id}"),
            Value::Null,
            StatusCode::OK,
        )
        .await;
        if status["status"] != "running" {
            assert_eq!(status["status"], terminal);
            return;
        }
        tokio::time::sleep(Duration::from_millis(30)).await;
    }
    panic!("job {id} timed out");
}

#[tokio::test]
async fn local_routes_and_cli_integration() {
    let source = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..");
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let state = source.join("build").join(format!("route-test-{now}"));
    fs::create_dir_all(&state).unwrap();
    let router = server::router(
        state.clone(),
        source,
        env!("CARGO_BIN_EXE_logration").into(),
    );
    let dataset = send(&router, "GET", "/api/datasets", Value::Null, StatusCode::OK).await;
    assert_eq!(dataset["items"][0]["records"], 40);
    let health = send(&router, "GET", "/api/health", Value::Null, StatusCode::OK).await;
    assert_eq!(health["fpga"], "blocked");
    let rules = send(&router, "GET", "/api/rules", Value::Null, StatusCode::OK).await;
    assert_eq!(rules["items"][0]["rules"].as_array().unwrap().len(), 2);

    let policy = json!({"schema_version":1,"policy_id":"drop-failures",
                       "filters":[{"action":"drop","when":{"eq":["event_type","logon_failed"]}}]});
    let plan = json!({"dataset":"synthetic","rules":"demo","policies":[policy]});
    let job = send(
        &router,
        "POST",
        "/api/replays",
        plan.clone(),
        StatusCode::OK,
    )
    .await;
    let id = job["id"].as_str().unwrap();
    wait(&router, id, "completed").await;
    let impact = send(
        &router,
        "GET",
        &format!("/api/runs/{id}/impacts"),
        Value::Null,
        StatusCode::OK,
    )
    .await;
    let loss = &impact["policies"][1]["impact"]["lost"];
    assert!(!loss.as_array().unwrap().is_empty());
    assert_eq!(impact["policies"][1]["impact"]["retained"], 0);
    let exported = send(
        &router,
        "GET",
        &format!("/api/runs/{id}/export"),
        Value::Null,
        StatusCode::OK,
    )
    .await;
    assert_eq!(exported["impacts"], impact);
    let witness = send(
        &router,
        "POST",
        &format!("/api/runs/{id}/witnesses"),
        json!({"key": loss[0], "policy_id":"drop-failures"}),
        StatusCode::OK,
    )
    .await;
    assert_eq!(witness["witness"]["one_minimal"], true);
    let witness_id = witness["id"].as_str().unwrap();
    let persisted = send(
        &router,
        "GET",
        &format!("/api/runs/{id}/witnesses/{witness_id}"),
        Value::Null,
        StatusCode::OK,
    )
    .await;
    assert_eq!(witness["witness"], persisted);
    println!(
        "real run {id} produced {} lost alerts and persisted witness {witness_id}",
        loss.as_array().unwrap().len()
    );

    let search = json!({"actions":[{"type":"remove_field","value":"fields.IpAddress"}],
                        "min_retention_bps":10000,"max_hot_bytes":0,"max_evaluations":8,"timeout_ms":10000});
    let job = send(
        &router,
        "POST",
        "/api/optimizations",
        json!({"dataset":"synthetic","rules":"demo","search": search}),
        StatusCode::OK,
    )
    .await;
    let id = job["id"].as_str().unwrap();
    wait(&router, id, "completed").await;
    let export = send(
        &router,
        "GET",
        &format!("/api/runs/{id}/export"),
        Value::Null,
        StatusCode::OK,
    )
    .await;
    assert_eq!(export["result"]["outcome"], "proved_infeasible");

    let mut wrong = plan.clone();
    wrong["dataset"] = json!("../private");
    send(
        &router,
        "POST",
        "/api/replays",
        wrong,
        StatusCode::BAD_REQUEST,
    )
    .await;
    let mut fpga = plan;
    fpga["backend"] = json!("fpga");
    send(&router, "POST", "/api/replays", fpga, StatusCode::CONFLICT).await;
    let rebinding = router
        .clone()
        .oneshot(
            Request::builder()
                .uri("/api/health")
                .header("host", "external.invalid")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(rebinding.status(), StatusCode::FORBIDDEN);

    let actions: Vec<_> = (0..12)
        .map(|i| json!({"type":"remove_field","value":format!("fields.optional_{i}")}))
        .collect();
    let long = json!({"dataset":"synthetic","rules":"demo","search":{"actions":actions,
                     "min_retention_bps":10000,"max_evaluations":4096,"timeout_ms":10000}});
    let job = send(&router, "POST", "/api/optimizations", long, StatusCode::OK).await;
    let id = job["id"].as_str().unwrap();
    send(
        &router,
        "DELETE",
        &format!("/api/jobs/{id}"),
        Value::Null,
        StatusCode::OK,
    )
    .await;
    wait(&router, id, "canceled").await;
    send(
        &router,
        "GET",
        &format!("/api/runs/{id}/export"),
        Value::Null,
        StatusCode::NOT_FOUND,
    )
    .await;
    println!(
        "catalog, hardware status, rules, replay, export, witness, infeasible, path rejection, FPGA rejection, Host validation and cancellation exercised"
    );
}
