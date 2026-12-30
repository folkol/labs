use crate::model::{self, Window, SOURCES};
use crate::{as_u64, bearer, body, denied, error, invalid, output, Reply, Request, PAGE};
use chrono::{Days, NaiveDate};
use lambda_http::RequestExt;
use serde_json::{json, Value};
use std::collections::BTreeMap;

const SESSION: &[&str] = &[
    "sessionSource",
    "sessionMedium",
    "sessionSourceMedium",
    "sessionCampaignId",
    "sessionCampaignName",
];
const ATTRIBUTION: &[&str] = &[
    "source",
    "medium",
    "sourceMedium",
    "campaignId",
    "campaignName",
];
const ITEM: &[&str] = &["itemId", "itemName"];
const DIMENSIONS: &[&str] = &[
    "date",
    "sessionSource",
    "sessionMedium",
    "sessionSourceMedium",
    "sessionCampaignId",
    "sessionCampaignName",
    "source",
    "medium",
    "sourceMedium",
    "campaignId",
    "campaignName",
    "itemId",
    "itemName",
];
const METRICS: &[&str] = &[
    "sessions",
    "keyEvents",
    "ecommercePurchases",
    "grossPurchaseRevenue",
    "purchaseRevenue",
    "refundAmount",
    "itemsPurchased",
    "itemRevenue",
];
fn currency_metric(n: &str) -> bool {
    matches!(
        n,
        "grossPurchaseRevenue" | "purchaseRevenue" | "refundAmount" | "itemRevenue"
    )
}
fn metric_type(n: &str) -> &str {
    if currency_metric(n) {
        "TYPE_CURRENCY"
    } else if n == "keyEvents" {
        "TYPE_FLOAT"
    } else {
        "TYPE_INTEGER"
    }
}
fn names<'a>(input: &'a Value, key: &str) -> Option<Vec<&'a str>> {
    match input.get(key) {
        None => Some(vec![]),
        Some(value) => value
            .as_array()?
            .iter()
            .map(|field| field["name"].as_str())
            .collect(),
    }
}
fn compatible(d: &[&str], m: &[&str]) -> bool {
    if !d.iter().all(|n| DIMENSIONS.contains(n)) || !m.iter().all(|n| METRICS.contains(n)) {
        return false;
    }
    let (session, attr, item) = (
        d.iter().any(|n| SESSION.contains(n)),
        d.iter().any(|n| ATTRIBUTION.contains(n)),
        d.iter().any(|n| ITEM.contains(n)),
    );
    if [session, attr, item].into_iter().filter(|v| *v).count() > 1 {
        return false;
    }
    if session {
        return m.iter().all(|n| matches!(*n, "sessions"));
    }
    if attr {
        return m
            .iter()
            .all(|n| matches!(*n, "keyEvents" | "purchaseRevenue"));
    }
    if item {
        return m
            .iter()
            .all(|n| matches!(*n, "itemsPurchased" | "itemRevenue"));
    }
    !m.iter()
        .any(|n| matches!(*n, "itemsPurchased" | "itemRevenue"))
        || m.iter()
            .all(|n| matches!(*n, "itemsPurchased" | "itemRevenue"))
}
fn dimension(name: &str) -> Value {
    json!({"apiName":name,"uiName":name,"description":format!("{} dimension",name)})
}
fn metric(name: &str) -> Value {
    json!({"apiName":name,"uiName":name,"description":format!("{} metric",name),"type":metric_type(name)})
}
fn metadata(id: &str) -> Value {
    json!({"name":format!("properties/{id}/metadata"),"dimensions":DIMENSIONS.iter().map(|n|dimension(n)).collect::<Vec<_>>(),"metrics":METRICS.iter().map(|n|metric(n)).collect::<Vec<_>>()})
}
fn available(input: &Value) -> Reply {
    let (Some(d), Some(m)) = (names(input, "dimensions"), names(input, "metrics")) else {
        return invalid("Expected dimension and metric lists.");
    };
    if !compatible(&d, &m) {
        return invalid("Incompatible GA4 dimensions and metrics.");
    }
    let only = input["compatibilityFilter"] == "COMPATIBLE";
    output(
        json!({"dimensionCompatibilities":DIMENSIONS.iter().filter_map(|&candidate|{
        let mut next=d.clone();next.push(candidate);let ok=compatible(&next,&m); (ok||!only).then(||json!({"dimensionMetadata":dimension(candidate),"compatibility":if ok{"COMPATIBLE"}else{"INCOMPATIBLE"}}))
    }).collect::<Vec<_>>(),"metricCompatibilities":METRICS.iter().filter_map(|&candidate|{
        let mut next=m.clone();next.push(candidate);let ok=compatible(&d,&next);(ok||!only).then(||json!({"metricMetadata":metric(candidate),"compatibility":if ok{"COMPATIBLE"}else{"INCOMPATIBLE"}}))
    }).collect::<Vec<_>>()}),
    )
}
fn day(s: &str, today: NaiveDate) -> Option<NaiveDate> {
    match s {
        "today" => Some(today),
        "yesterday" => today.checked_sub_days(Days::new(1)),
        _ => {
            if let Some(n) = s.strip_suffix("daysAgo").and_then(|n| n.parse().ok()) {
                today.checked_sub_days(Days::new(n))
            } else {
                model::iso(s)
            }
        }
    }
}
fn value(n: &str, e: &model::Ecommerce, item: usize) -> u64 {
    match n {
        "sessions" => e.sessions,
        "keyEvents" | "ecommercePurchases" => e.purchases,
        "grossPurchaseRevenue" => e.gross,
        "purchaseRevenue" => e.gross - e.refunds,
        "refundAmount" => e.refunds,
        "itemsPurchased" => {
            if item == 0 {
                e.items * 3 / 4
            } else {
                e.items - e.items * 3 / 4
            }
        }
        "itemRevenue" => {
            if item == 0 {
                (e.gross - e.refunds) * 3 / 4
            } else {
                (e.gross - e.refunds) - (e.gross - e.refunds) * 3 / 4
            }
        }
        _ => 0,
    }
}
fn report(input: &Value, profile: usize, today: NaiveDate) -> Reply {
    let (Some(d), Some(m)) = (names(input, "dimensions"), names(input, "metrics")) else {
        return invalid("Expected dimensions and metrics.");
    };
    if m.is_empty() || d.len() > 9 || m.len() > 8 || !compatible(&d, &m) {
        return invalid("Incompatible GA4 dimensions and metrics.");
    }
    if [
        "dimensionFilter",
        "metricFilter",
        "metricAggregations",
        "comparisons",
        "currencyCode",
    ]
    .iter()
    .any(|key| input.get(*key).is_some())
    {
        return invalid("Unsupported GA4 report option.");
    }
    let w = input["dateRanges"]
        .as_array()
        .filter(|a| a.len() == 1)
        .and_then(|a| {
            Window::new(
                day(a[0]["startDate"].as_str()?, today)?,
                day(a[0]["endDate"].as_str()?, today)?,
                today,
            )
        });
    let Some(w) = w else {
        return invalid("Use one bounded range within the preceding 90 complete UTC days.");
    };
    let item_scope = d.iter().any(|n| ITEM.contains(n));
    let event_scope = d.iter().any(|n| ATTRIBUTION.contains(n));
    let mut groups = BTreeMap::<Vec<String>, Vec<u64>>::new();
    for i in 0..w.days() {
        let date = w.at(i);
        let text = date.format("%Y%m%d").to_string();
        for (src, (source, medium, campaign)) in SOURCES.iter().enumerate() {
            let e = if event_scope {
                model::attributed(profile, src, date, today)
            } else {
                model::measured(profile, src, date, today)
            };
            for item in 0..if item_scope { 2 } else { 1 } {
                let key = d
                    .iter()
                    .map(|&n| match n {
                        "date" => text.clone(),
                        "sessionSource" | "source" => (*source).into(),
                        "sessionMedium" | "medium" => (*medium).into(),
                        "sessionSourceMedium" | "sourceMedium" => format!("{source} / {medium}"),
                        "sessionCampaignId" | "campaignId" => (*campaign).into(),
                        "sessionCampaignName" | "campaignName" => {
                            if src < 3 {
                                "Seasonal promotion".into()
                            } else {
                                (*campaign).into()
                            }
                        }
                        "itemId" => format!("SKU-{}", item + 1),
                        "itemName" => ["Everyday product", "Premium product"][item].into(),
                        _ => unreachable!(),
                    })
                    .collect();
                let contributions = m.iter().map(|n| {
                    if !item_scope && matches!(*n, "itemsPurchased" | "itemRevenue") {
                        value(n, &e, 0) + value(n, &e, 1)
                    } else {
                        value(n, &e, item)
                    }
                });
                for (sum, v) in groups
                    .entry(key)
                    .or_insert_with(|| vec![0; m.len()])
                    .iter_mut()
                    .zip(contributions)
                {
                    *sum += v;
                }
            }
        }
    }
    let keep = input["keepEmptyRows"] == true;
    let mut rows: Vec<_> = groups
        .into_iter()
        .filter(|(_, vals)| keep || vals.iter().any(|&v| v > 0))
        .collect();
    if let Some(orders) = input["orderBys"].as_array() {
        let mut specs = Vec::new();
        for order in orders {
            let desc = order["desc"] == true;
            if let Some(n) = order["dimension"]["dimensionName"]
                .as_str()
                .and_then(|n| d.iter().position(|v| *v == n))
            {
                specs.push((false, n, desc));
            } else if let Some(n) = order["metric"]["metricName"]
                .as_str()
                .and_then(|n| m.iter().position(|v| *v == n))
            {
                specs.push((true, n, desc));
            } else {
                return invalid("Order by a selected dimension or metric.");
            }
        }
        rows.sort_by(|(ad, am), (bd, bm)| {
            for &(metric, n, desc) in &specs {
                let cmp = if metric {
                    am[n].cmp(&bm[n])
                } else {
                    ad[n].cmp(&bd[n])
                };
                if !cmp.is_eq() {
                    return if desc { cmp.reverse() } else { cmp };
                }
            }
            ad.cmp(bd)
        });
    }
    let count = rows.len();
    let offset = as_u64(&input["offset"]).unwrap_or(0) as usize;
    let limit = (as_u64(&input["limit"]).unwrap_or(10_000) as usize).clamp(1, 250_000);
    let rows=rows.into_iter().skip(offset).take(limit).map(|(dims,vals)|json!({"dimensionValues":dims.into_iter().map(|s|json!({"value":s})).collect::<Vec<_>>(),"metricValues":vals.into_iter().zip(&m).map(|(v,n)|json!({"value":if currency_metric(n){model::money(v)}else{v.to_string()}})).collect::<Vec<_>>() })).collect::<Vec<_>>();
    output(
        json!({"dimensionHeaders":d.iter().map(|n|json!({"name":n})).collect::<Vec<_>>(),"metricHeaders":m.iter().map(|n|json!({"name":n,"type":metric_type(n)})).collect::<Vec<_>>(),"rows":rows,"rowCount":count,"metadata":{"currencyCode":"USD","timeZone":"UTC"},"kind":"analyticsData#runReport"}),
    )
}
pub fn handle(request: &Request, today: NaiveDate) -> Reply {
    if !bearer(request, "local-ga4") {
        return error(
            401,
            "UNAUTHENTICATED",
            "A local bearer credential is required.",
        );
    }
    let path = request.uri().path();
    if request.method() == "GET" && path == "/v1beta/accountSummaries" {
        let params = request.query_string_parameters();
        let size = params
            .first("pageSize")
            .and_then(|n| n.parse::<usize>().ok())
            .filter(|n| *n > 0)
            .unwrap_or(PAGE)
            .min(PAGE);
        let first = match params.first("pageToken") {
            None => 0,
            Some(t) => match t.strip_prefix('a').and_then(|n| n.parse::<usize>().ok()) {
                Some(n) => n,
                None => return invalid("Invalid pageToken."),
            },
        };
        let mut enabled = model::profiles()
            .iter()
            .enumerate()
            .filter(|(_, p)| p.ga4)
            .skip(first);
        let rows=enabled.by_ref().take(size).map(|(i,p)|{let id=8_000_000_001+p.id;let a=format!("accounts/{id}");json!({"name":format!("accountSummaries/{id}"),"account":a,"displayName":p.name,"propertySummaries":[{"property":format!("properties/{}",model::property_id(i)),"displayName":p.name,"propertyType":"PROPERTY_TYPE_ORDINARY","parent":a}]})}).collect::<Vec<_>>();
        let mut response = json!({"accountSummaries":rows});
        if enabled.next().is_some() {
            response["nextPageToken"] = json!(format!("a{}", first + size));
        }
        return output(response);
    }
    let Some(tail) = path.strip_prefix("/v1beta/properties/") else {
        return error(404, "NOT_FOUND", "Unknown GA4 operation.");
    };
    if request.method() == "GET" {
        if let Some(id) = tail.strip_suffix("/metadata") {
            if id == "0" || id.parse().ok().and_then(model::property).is_some() {
                return output(metadata(id));
            }
            return denied();
        }
    }
    if request.method() == "POST" {
        if let Some((id, op)) = tail.split_once(':') {
            let Some(profile) = id.parse().ok().and_then(model::property) else {
                return denied();
            };
            let b = body(request);
            return match op {
                "runReport" => report(&b, profile, today),
                "checkCompatibility" => available(&b),
                _ => error(404, "NOT_FOUND", "Unknown GA4 operation."),
            };
        }
    }
    error(404, "NOT_FOUND", "Unknown GA4 operation.")
}
