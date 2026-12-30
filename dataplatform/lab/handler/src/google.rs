use crate::model::{self, Account, Channel::Google, Grain, Window};
use crate::{bearer, body, denied, error, invalid, offset, output, token, Reply, Request, PAGE};
use chrono::NaiveDate;
use serde_json::{json, Value};

fn resource(grain: Grain) -> &'static str {
    match grain {
        Grain::Account => "customer",
        Grain::Campaign => "campaign",
        Grain::Group => "ad_group",
        Grain::Ad => "ad_group_ad",
    }
}
fn id(a: Account, grain: Grain, n: usize) -> u64 {
    model::entity(a, Google, grain, n)
}
fn resource_name(a: Account, grain: Grain, n: usize) -> String {
    let customer = a.id(Google);
    let id = id(a, grain, n);
    match grain {
        Grain::Account => format!("customers/{customer}"),
        Grain::Campaign => format!("customers/{customer}/campaigns/{id}"),
        Grain::Group => format!("customers/{customer}/adGroups/{id}"),
        Grain::Ad => format!(
            "customers/{customer}/adGroupAds/{}~{id}",
            model::entity(a, Google, Grain::Group, n / 2)
        ),
    }
}
fn camel(s: &str) -> String {
    let mut upper = false;
    s.chars()
        .filter_map(|c| {
            if c == '_' {
                upper = true;
                None
            } else if upper {
                upper = false;
                Some(c.to_ascii_uppercase())
            } else {
                Some(c)
            }
        })
        .collect()
}
fn project(row: &Value, fields: &[String]) -> Option<Value> {
    let mut result = json!({});
    for field in fields {
        let parts: Vec<_> = field.split('.').map(camel).collect();
        let v = parts.iter().try_fold(row, |value, key| value.get(key))?;
        let target = parts.iter().fold(&mut result, |value, key| &mut value[key]);
        *target = v.clone();
    }
    Some(result)
}
fn manager(id: u64) -> Option<usize> {
    let p = model::profile_by_id(id.checked_sub(9_000_000_001)?)?;
    (model::profiles()[p].account_count(Google) > 1).then_some(p)
}
fn select(query: &str) -> Option<(Vec<String>, &str, &str)> {
    let (columns, rest) = query.strip_prefix("select ")?.split_once(" from ")?;
    let at = rest.find(' ').unwrap_or(rest.len());
    Some((
        columns.split(',').map(|s| s.trim().to_owned()).collect(),
        &rest[..at],
        rest[at..].trim(),
    ))
}
fn metadata(a: Account, grain: Grain, n: usize) -> Value {
    let key = camel(resource(grain));
    let entity_id = id(a, grain, n).to_string();
    let rn = resource_name(a, grain, n);
    let record = match grain {
        Grain::Account => {
            json!({"id":entity_id,"resourceName":rn,"descriptiveName":a.name(),"currencyCode":a.currency(),"timeZone":"UTC","manager":false})
        }
        Grain::Campaign => {
            json!({"id":entity_id,"resourceName":rn,"name":model::name(grain,n),"status":"ENABLED","advertisingChannelType":"SEARCH"})
        }
        Grain::Group => {
            json!({"id":entity_id,"resourceName":rn,"name":model::name(grain,n),"status":"ENABLED","type":"SEARCH_STANDARD","campaign":resource_name(a,Grain::Campaign,n/2)})
        }
        Grain::Ad => {
            json!({"resourceName":rn,"status":"ENABLED","adGroup":resource_name(a,Grain::Group,n/2),"ad":{"id":entity_id,"name":model::name(grain,n),"type":"RESPONSIVE_SEARCH_AD"}})
        }
    };
    json!({(key): record})
}
fn window(tail: &str, grain: Grain, today: NaiveDate) -> Option<Window> {
    let bounds = tail.strip_prefix("where segments.date between ")?;
    let (bounds, order) = bounds
        .split_once(" order by ")
        .map_or((bounds, None), |(a, b)| (a, Some(b)));
    if order.is_some_and(|s| {
        s != "segments.date" && s != format!("segments.date, {}.resource_name", resource(grain))
    }) {
        return None;
    }
    let (start, end) = bounds.split_once(" and ")?;
    Window::new(
        model::iso(start.strip_prefix('\'')?.strip_suffix('\'')?)?,
        model::iso(end.strip_prefix('\'')?.strip_suffix('\'')?)?,
        today,
    )
}
fn search(input: &Value, today: NaiveDate, customer: u64) -> Reply {
    let Some(query) = input["query"].as_str() else {
        return invalid("Expected a GAQL query.");
    };
    if input.get("pageSize").is_some() {
        return invalid("Search does not accept pageSize.");
    }
    let query = query
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
        .to_ascii_lowercase();
    let Some((fields, from, tail)) = select(&query) else {
        return invalid("Expected SELECT … FROM ….");
    };
    // These are opaque paging cursors, not access credentials.
    let scope = format!(
        "g{customer}-{:016x}",
        query
            .bytes()
            .fold(0u64, |acc, b| acc.wrapping_mul(131).wrapping_add(b.into()))
    );
    let Some(first) = offset(input["pageToken"].as_str(), &scope) else {
        return invalid("Invalid page token.");
    };
    let mut results = Vec::new();
    let mut next = None;
    if from == "customer_client" {
        if !matches!(
            tail,
            "" | "where customer_client.level <= 1" | "where customer_client.level = 1"
        ) {
            return invalid("Unsupported manager traversal query.");
        }
        let Some(profile) = manager(customer) else {
            return denied();
        };
        let includes_self = tail != "where customer_client.level = 1";
        let count = model::profiles()[profile].account_count(Google) + usize::from(includes_self);
        if first >= count {
            return invalid("Invalid page token.");
        }
        for n in first..(first + PAGE).min(count) {
            let is_self = includes_self && n == 0;
            let a = Account {
                profile,
                slot: n.saturating_sub(usize::from(includes_self)),
            };
            let id = if is_self { customer } else { a.id(Google) };
            let row = json!({"customerClient":{"id":id.to_string(),"resourceName":format!("customers/{customer}/customerClients/{id}"),"clientCustomer":format!("customers/{id}"),"level":if is_self {"0"} else {"1"},"manager":is_self,"status":"ENABLED","descriptiveName":if is_self {model::profiles()[profile].name.clone()} else {a.name()},"timeZone":"UTC","currencyCode":a.currency()}});
            let Some(row) = project(&row, &fields) else {
                return invalid("Unsupported customer_client field.");
            };
            results.push(row);
        }
        if first + PAGE < count {
            next = Some(first + PAGE);
        }
    } else {
        let Some(grain) = [Grain::Account, Grain::Campaign, Grain::Group, Grain::Ad]
            .into_iter()
            .find(|&g| resource(g) == from)
        else {
            return invalid("Unsupported report resource.");
        };
        let Some(a) = model::account(Google, customer) else {
            return denied();
        };
        let daily = fields
            .iter()
            .any(|f| f == "segments.date" || f.starts_with("metrics."));
        let days = if daily {
            if !fields.iter().any(|f| f == "segments.date") {
                return invalid("Only daily performance is supported.");
            }
            let Some(w) = window(tail, grain, today) else {
                return invalid("Use BETWEEN within the preceding 90 complete UTC days.");
            };
            Some(w)
        } else {
            if !tail.is_empty() {
                return invalid("Unsupported metadata query options.");
            }
            None
        };
        let count = days.map_or(1, Window::days) * grain.width();
        if first >= count {
            return invalid("Invalid page token.");
        }
        for n in first..count {
            let index = n % grain.width();
            let mut row = metadata(a, grain, index);
            if let Some(w) = days {
                let day = w.at(n / grain.width());
                let m = model::daily(a, Google, grain, index, day, today);
                row["segments"] = json!({"date":day.to_string()});
                row["metrics"] = json!({"costMicros":m.spend_micros.to_string(),"impressions":m.impressions.to_string(),"clicks":m.clicks.to_string(),"conversions":m.conversions as f64,"conversionsValue":m.value_cents as f64/100.0});
            }
            let Some(projected) = project(&row, &fields) else {
                return invalid("Unsupported field for this resource.");
            };
            if daily
                && fields
                    .iter()
                    .filter(|name| name.starts_with("metrics."))
                    .all(|name| {
                        let value = &row["metrics"][camel(name.trim_start_matches("metrics."))];
                        value.as_f64() == Some(0.0) || value.as_str() == Some("0")
                    })
                && fields.iter().any(|name| name.starts_with("metrics."))
            {
                continue;
            }
            if results.len() == PAGE {
                next = Some(n);
                break;
            }
            results.push(projected);
        }
    }
    let mut response = json!({"results":results,"fieldMask":fields.iter().map(|f| camel(f)).collect::<Vec<_>>().join(",")});
    if let Some(n) = next {
        response["nextPageToken"] = json!(token(&scope, n));
    }
    output(response)
}
pub fn handle(request: &Request, today: NaiveDate) -> Reply {
    if !bearer(request, "local-google-ads") {
        return error(
            401,
            "UNAUTHENTICATED",
            "A local bearer credential is required.",
        );
    }
    let path = request.uri().path();
    if request.method() == "GET" && path == "/v26/customers:listAccessibleCustomers" {
        return output(
            json!({"resourceNames":model::profiles().iter().enumerate().filter(|(_, p)| p.account_count(Google)>0).map(|(profile,p)| {let a=Account{profile,slot:0};format!("customers/{}",if p.account_count(Google)==1 {a.id(Google)} else {a.manager(Google)})}).collect::<Vec<_>>()}),
        );
    }
    if request.method() == "POST" {
        if let Some(id) = path
            .strip_prefix("/v26/customers/")
            .and_then(|p| p.strip_suffix("/googleAds:search"))
            .and_then(|id| id.parse().ok())
        {
            return search(&body(request), today, id);
        }
    }
    error(404, "NOT_FOUND", "Unknown Google Ads operation.")
}
