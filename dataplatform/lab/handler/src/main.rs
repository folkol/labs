use chrono::{DateTime, Datelike, Days, NaiveDate};
use lambda_http::{run, service_fn, Body, Error, Request, Response};
use serde_json::{json, Value};
use std::time::{SystemTime, UNIX_EPOCH};

const CUSTOMER: &str = "1000000001";
const TOKEN: &str = "local-google-ads";
const PAGE: usize = 2;
const PREFIX: &str = "select campaign.resource_name, segments.date, metrics.cost_micros, metrics.impressions, metrics.clicks, metrics.conversions, metrics.conversions_value from campaign where segments.date between ";
const MASK: &str = "campaign.resourceName,segments.date,metrics.costMicros,metrics.impressions,metrics.clicks,metrics.conversions,metrics.conversionsValue";

fn error(code: u16, status: &str, message: &str) -> (u16, Value) {
    (code, json!({"error":{"code":code,"status":status,"message":message}}))
}

fn dates(query: &str, today: NaiveDate) -> Option<(NaiveDate, NaiveDate)> {
    let normalized = query.split_whitespace().collect::<Vec<_>>().join(" ").to_ascii_lowercase();
    let bounds = normalized.strip_prefix(PREFIX)?.strip_suffix(" order by segments.date, campaign.resource_name")?;
    let (start, end) = bounds.split_once(" and ")?;
    let parse = |s: &str| NaiveDate::parse_from_str(s.strip_prefix('\'')?.strip_suffix('\'')?, "%Y-%m-%d").ok();
    let (start, end) = (parse(start)?, parse(end)?);
    (start <= end && end < today && start >= today.checked_sub_days(Days::new(90))?).then_some((start, end))
}

fn search(input: &Value, today: NaiveDate) -> (u16, Value) {
    let Some((start, end)) = input["query"].as_str().and_then(|query| dates(query, today)) else {
        return error(400, "INVALID_ARGUMENT", "Use the documented campaign query within the preceding 90 complete UTC days.");
    };
    let count = (end - start).num_days() as usize + 1;
    let scope = format!("{start}/{end}/");
    let offset = match input.get("pageToken") {
        None => 0,
        Some(token) => match token.as_str().and_then(|token| token.strip_prefix(&scope)).and_then(|token| token.parse::<usize>().ok()) {
            Some(offset) if offset != 0 && offset < count && offset % PAGE == 0 => offset,
            _ => return error(400, "INVALID_ARGUMENT", "Invalid page token."),
        },
    };
    let stop = (offset + PAGE).min(count);
    let rows: Vec<_> = (offset..stop).map(|offset| {
        let date = start + Days::new(offset as u64);
        let impressions = 100 + date.ordinal() % 60;
        let clicks = impressions / 10;
        let conversions = clicks / 7;
        json!({"campaign":{"resourceName":format!("customers/{CUSTOMER}/campaigns/2000000001")},
            "segments":{"date":date.to_string()},"metrics":{"impressions":impressions.to_string(),
            "clicks":clicks.to_string(),"costMicros":(clicks * 500_000).to_string(),
            "conversions":f64::from(conversions),"conversionsValue":f64::from(conversions * 50)}})
    }).collect();
    let mut response = json!({"results":rows,"fieldMask":MASK});
    if stop < count {
        response["nextPageToken"] = json!(format!("{scope}{stop}"));
    }
    (200, response)
}

fn route(request: &Request, today: NaiveDate) -> (u16, Value) {
    if !request.headers().get("authorization").is_some_and(|header| header.as_bytes() == format!("Bearer {TOKEN}").as_bytes()) {
        return error(401, "UNAUTHENTICATED", "A local bearer credential is required.");
    }
    match (request.method().as_str(), request.uri().path()) {
        ("GET", "/v26/customers:listAccessibleCustomers") => (200, json!({"resourceNames":[format!("customers/{CUSTOMER}")]})),
        ("POST", path) if path.starts_with("/v26/customers/") && path.ends_with("/googleAds:search") => {
            if path != format!("/v26/customers/{CUSTOMER}/googleAds:search") {
                return error(403, "PERMISSION_DENIED", "The credential cannot access that customer.");
            }
            match serde_json::from_slice(request.body().as_ref()) {
                Ok(input) => search(&input, today),
                Err(_) => error(400, "INVALID_ARGUMENT", "Expected a JSON request body."),
            }
        }
        _ => error(404, "NOT_FOUND", "Unknown operation."),
    }
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Error> {
    run(service_fn(|request: Request| async move {
        let seconds = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
        let today = DateTime::from_timestamp(seconds as i64, 0).expect("valid system time").date_naive();
        let (code, body) = route(&request, today);
        Ok::<_, Error>(Response::builder().status(code).header("content-type", "application/json").body(Body::Text(body.to_string()))?)
    })).await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pages_are_ordered_and_repeatable() {
        let today = NaiveDate::from_ymd_opt(2026, 12, 30).unwrap();
        let query = format!("{PREFIX}'2026-12-25' and '2026-12-27' order by segments.date, campaign.resource_name");
        let first = json!({"query":query});
        let (status, page) = search(&first, today);
        assert_eq!(status, 200);
        assert_eq!(page["results"].as_array().unwrap().len(), 2);
        let next = json!({"query":query,"pageToken":page["nextPageToken"]});
        let (_, last) = search(&next, today);
        assert_eq!(last["results"][0]["segments"]["date"], "2026-12-27");
        assert!(last.get("nextPageToken").is_none());
        assert_eq!(search(&first, today).1, page);
    }
}
