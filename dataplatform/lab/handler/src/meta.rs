use crate::model::{self, Account, Channel::Meta, Grain, Window};
use crate::{bearer, json_status, origin, output, Reply, Request, PAGE};
use chrono::NaiveDate;
use lambda_http::RequestExt;
use serde_json::{json, Value};

fn fault(http: u16, code: u64, message: &str) -> Reply {
    json_status(
        http,
        json!({"error":{"message":message,"type":"OAuthException","code":code}}),
    )
}
fn grain(s: &str) -> Option<Grain> {
    Some(match s {
        "account" => Grain::Account,
        "campaign" => Grain::Campaign,
        "adset" => Grain::Group,
        "ad" => Grain::Ad,
        _ => return None,
    })
}
fn metadata(a: Account, g: Grain, i: usize) -> Value {
    let id = model::entity(a, Meta, g, i).to_string();
    let account_id = a.id(Meta).to_string();
    if g == Grain::Account {
        return json!({"id":format!("act_{account_id}"),"account_id":account_id,"name":a.name(),"account_status":1,"currency":a.currency(),"timezone_name":"UTC"});
    }
    let campaign =
        model::entity(a, Meta, Grain::Campaign, g.parent(i, Grain::Campaign)).to_string();
    let mut row = json!({"id":id,"account_id":account_id,"name":model::name(g,i),"effective_status":"ACTIVE"});
    match g {
        Grain::Campaign => row["objective"] = json!("OUTCOME_SALES"),
        Grain::Group => {
            row["campaign_id"] = json!(campaign);
            row["attribution_spec"] = json!([{"event_type":"CLICK_THROUGH","window_days":7}]);
        }
        Grain::Ad => {
            row["campaign_id"] = json!(campaign);
            row["adset_id"] = json!(model::entity(a, Meta, Grain::Group, i / 2).to_string());
            row["creative"] = json!({"id":format!("{id}0")});
        }
        _ => {}
    }
    row
}
fn limit(request: &Request) -> usize {
    request
        .query_string_parameters()
        .first("limit")
        .and_then(|n| n.parse::<usize>().ok())
        .filter(|&n| n > 0)
        .unwrap_or(PAGE)
        .min(PAGE)
}
fn page(request: &Request, mut rows: Vec<Value>, next: Option<usize>) -> Reply {
    let params = request.query_string_parameters();
    if let Some(fields) = params.first("fields") {
        let fields: Vec<_> = fields.split(',').collect();
        for row in &mut rows {
            if let Some(row) = row.as_object_mut() {
                row.retain(|key, _| fields.contains(&key.as_str()) || key == "id");
            }
        }
    }
    let mut result = json!({"data":rows});
    if let Some(n) = next {
        let after = format!("m{n}");
        let mut query = form_urlencoded::Serializer::new(String::new());
        for (k, v) in params.iter() {
            if k != "after" && k != "access_token" {
                query.append_pair(k, v);
            }
        }
        query.append_pair("after", &after);
        result["paging"] = json!({"cursors":{"after":after},"next":format!("{}{}?{}",origin(request),request.uri().path(),query.finish())});
    }
    output(result)
}
pub fn handle(request: &Request, today: NaiveDate) -> Reply {
    let params = request.query_string_parameters();
    if !bearer(request, "local-meta") && params.first("access_token") != Some("local-meta") {
        return fault(401, 190, "An access token is required.");
    }
    if request.method() != "GET" {
        return fault(400, 100, "Only read requests are supported.");
    }
    let first = match params.first("after") {
        None => 0,
        Some(t) => match t.strip_prefix('m').and_then(|s| s.parse::<usize>().ok()) {
            Some(n) => n,
            None => return fault(400, 100, "Invalid cursor."),
        },
    };
    let cap = limit(request);
    let path = request.uri().path();
    if path == "/v27.0/me/adaccounts" {
        let mut iter = model::accounts(Meta).skip(first);
        let rows = iter
            .by_ref()
            .take(cap)
            .map(|a| metadata(a, Grain::Account, 0))
            .collect::<Vec<_>>();
        return page(request, rows, iter.next().map(|_| first + cap));
    }
    let Some(tail) = path.strip_prefix("/v27.0/act_") else {
        return fault(404, 100, "Unsupported path.");
    };
    let (id, edge) = tail.split_once('/').unwrap_or((tail, ""));
    let Some(a) = id.parse().ok().and_then(|id| model::account(Meta, id)) else {
        return fault(403, 200, "Account access denied.");
    };
    if edge.is_empty() {
        return output(metadata(a, Grain::Account, 0));
    }
    if edge != "insights" {
        let Some(g) = grain(edge.strip_suffix('s').unwrap_or(edge)) else {
            return fault(404, 100, "Unsupported edge.");
        };
        let end = first.saturating_add(cap).min(g.width());
        return page(
            request,
            (first..end).map(|i| metadata(a, g, i)).collect(),
            (end < g.width()).then_some(end),
        );
    }
    if params.first("time_increment") != Some("1") || params.first("breakdowns").is_some() {
        return fault(
            400,
            100,
            "Only daily insights without extra breakdowns are supported.",
        );
    }
    let Some(g) = grain(params.first("level").unwrap_or("account")) else {
        return fault(400, 100, "Unsupported insights level.");
    };
    let w = params
        .first("time_range")
        .and_then(|s| serde_json::from_str::<Value>(s).ok())
        .and_then(|range| {
            Window::new(
                model::iso(range["since"].as_str()?)?,
                model::iso(range["until"].as_str()?)?,
                today,
            )
        });
    let Some(w) = w else {
        return fault(
            400,
            100,
            "Use a bounded time_range within the preceding 90 complete UTC days.",
        );
    };
    let mut rows = Vec::new();
    let mut next = None;
    for n in first..w.days() * g.width() {
        let i = n % g.width();
        let day = w.at(n / g.width());
        let m = model::daily(a, Meta, g, i, day, today);
        if m.impressions == 0 && m.clicks == 0 && m.conversions == 0 {
            continue;
        }
        if rows.len() == cap {
            next = Some(n);
            break;
        }
        let day = day.to_string();
        let event = "offsite_conversion.fb_pixel_purchase";
        let mut row = json!({"account_id":a.id(Meta).to_string(),"account_name":a.name(),"account_currency":a.currency(),"date_start":day,"date_stop":day,
            "spend":model::money(m.spend_micros/10_000),"impressions":m.impressions.to_string(),"clicks":m.clicks.to_string()});
        for (parent, k) in [
            (Grain::Campaign, "campaign"),
            (Grain::Group, "adset"),
            (Grain::Ad, "ad"),
        ] {
            if g >= parent {
                let j = g.parent(i, parent);
                row[format!("{k}_id")] = json!(model::entity(a, Meta, parent, j).to_string());
                row[format!("{k}_name")] = json!(model::name(parent, j));
            }
        }
        if m.conversions > 0 {
            row["actions"] = json!([{"action_type":event,"value":m.conversions.to_string()}]);
            row["action_values"] =
                json!([{"action_type":event,"value":model::money(m.value_cents)}]);
        }
        rows.push(row);
    }
    page(request, rows, next)
}
