mod ga;
mod google;
mod meta;
mod microsoft;
mod model;

use chrono::{DateTime, NaiveDate};
use lambda_http::{run, service_fn, Body, Error, Request, Response};
use serde_json::{json, Value};
use std::time::{SystemTime, UNIX_EPOCH};

type Reply = Response<Body>;
const PAGE: usize = 2;

fn respond(code: u16, content_type: &str, body: Body) -> Reply {
    Response::builder()
        .status(code)
        .header("content-type", content_type)
        .body(body)
        .expect("valid response")
}
fn output(value: Value) -> Reply {
    json_status(200, value)
}
fn json_status(code: u16, value: Value) -> Reply {
    respond(code, "application/json", Body::Text(value.to_string()))
}
fn error(code: u16, status: &str, message: &str) -> Reply {
    json_status(
        code,
        json!({"error":{"code":code,"status":status,"message":message}}),
    )
}
fn invalid(message: &str) -> Reply {
    error(400, "INVALID_ARGUMENT", message)
}
fn denied() -> Reply {
    error(
        403,
        "PERMISSION_DENIED",
        "The local credential cannot access that resource.",
    )
}
fn header<'a>(request: &'a Request, key: &str) -> &'a str {
    request
        .headers()
        .get(key)
        .and_then(|v| v.to_str().ok())
        .unwrap_or_default()
}
fn bearer(request: &Request, expected: &str) -> bool {
    header(request, "authorization").strip_prefix("Bearer ") == Some(expected)
}
fn body(request: &Request) -> Value {
    serde_json::from_slice(request.body().as_ref()).unwrap_or(Value::Null)
}
fn as_u64(v: &Value) -> Option<u64> {
    v.as_u64().or_else(|| v.as_str()?.parse().ok())
}
fn origin(request: &Request) -> String {
    let host = header(request, "host");
    let scheme = if header(request, "x-forwarded-proto") == "https" {
        "https"
    } else {
        "http"
    };
    format!("{scheme}://{host}")
}
fn offset(token: Option<&str>, scope: &str) -> Option<usize> {
    match token {
        None => Some(0),
        Some(v) => v.strip_prefix(scope)?.strip_prefix('/')?.parse().ok(),
    }
}
fn token(scope: &str, offset: usize) -> String {
    format!("{scope}/{offset}")
}

fn route(request: &Request, today: NaiveDate) -> Reply {
    let path = request.uri().path();
    if path.starts_with("/v26/") {
        google::handle(request, today)
    } else if path.starts_with("/v27.0/") {
        meta::handle(request, today)
    } else if path.starts_with("/v1beta/") {
        ga::handle(request, today)
    } else if [
        "/CustomerManagement/",
        "/CampaignManagement/",
        "/Reporting/",
        "/report-downloads/",
    ]
    .iter()
    .any(|prefix| path.starts_with(prefix))
    {
        microsoft::handle(request, today)
    } else {
        error(404, "NOT_FOUND", "Unknown operation.")
    }
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Error> {
    run(service_fn(|request: Request| async move {
        let seconds = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
        let today = DateTime::from_timestamp(seconds as i64, 0)
            .expect("valid system time")
            .date_naive();
        Ok::<_, Error>(route(&request, today))
    }))
    .await
}
