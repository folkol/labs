use crate::model::{self, Account, Channel::Microsoft, Grain, Window};
use crate::{
    as_u64, bearer, body, header, json_status, origin, output, respond, Body, Reply, Request, PAGE,
};
use chrono::NaiveDate;
use serde_json::{json, Value};
use std::sync::atomic::{AtomicU64, Ordering};
use std::{
    collections::BTreeMap,
    io::{Cursor, Write},
    sync::{LazyLock, Mutex},
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

struct Job {
    account: Account,
    created: Instant,
    scope: String,
    pending: bool,
    download: Option<Instant>,
    bytes: Vec<u8>,
}
static JOBS: LazyLock<Mutex<BTreeMap<String, Job>>> = LazyLock::new(|| Mutex::new(BTreeMap::new()));
static SEQ: AtomicU64 = AtomicU64::new(0);
const TTL: Duration = Duration::from_secs(86_400);
const DOWNLOAD_TTL: Duration = Duration::from_secs(300);
const COLUMNS: &[&str] = &[
    "TimePeriod",
    "AccountId",
    "CampaignId",
    "AdGroupId",
    "AdId",
    "CurrencyCode",
    "Spend",
    "Impressions",
    "Clicks",
    "ConversionsQualified",
    "Revenue",
    "AccountName",
    "CampaignName",
    "AdGroupName",
    "AdTitle",
];

fn fault(http: u16, code: u64, name: &str, message: &str) -> Reply {
    json_status(
        http,
        json!({"TrackingId":"local-microsoft","OperationErrors":[{"Code":code,"ErrorCode":name,"Message":message,"Details":null}]}),
    )
}
fn bad(s: &str) -> Reply {
    fault(400, 2005, "InvalidReportParameter", s)
}
fn overview(a: Account) -> Value {
    json!({"Id":a.id(Microsoft).to_string(),"Name":a.name(),"Number":a.id(Microsoft).to_string(),"AccountLifeCycleStatus":"Active","CurrencyCode":a.currency(),"TimeZone":"CoordinatedUniversalTime","ParentCustomerId":a.manager(Microsoft).to_string()})
}
fn ad_id(a: Account, g: Grain, i: usize) -> String {
    model::entity(a, Microsoft, g, i).to_string()
}
fn matching(a: Account, g: Grain, id: u64) -> Option<usize> {
    (0..g.width()).find(|&n| model::entity(a, Microsoft, g, n) == id)
}
fn account(request: &Request) -> Option<Account> {
    let a = model::account(
        Microsoft,
        header(request, "customeraccountid").parse().ok()?,
    )?;
    (header(request, "customerid").parse() == Ok(a.manager(Microsoft))).then_some(a)
}
fn window(input: &Value, today: NaiveDate) -> Option<Window> {
    fn parse(value: &Value) -> Option<NaiveDate> {
        NaiveDate::from_ymd_opt(
            value["Year"].as_i64()?.try_into().ok()?,
            value["Month"].as_u64()?.try_into().ok()?,
            value["Day"].as_u64()?.try_into().ok()?,
        )
    }
    Window::new(
        parse(&input["CustomDateRangeStart"])?,
        parse(&input["CustomDateRangeEnd"])?,
        today,
    )
}
fn kind(s: &str) -> Option<Grain> {
    Some(match s {
        "AccountPerformanceReportRequest" => Grain::Account,
        "CampaignPerformanceReportRequest" => Grain::Campaign,
        "AdGroupPerformanceReportRequest" => Grain::Group,
        "AdPerformanceReportRequest" => Grain::Ad,
        _ => return None,
    })
}
fn column_grain(s: &str) -> Grain {
    match s {
        "CampaignId" | "CampaignName" => Grain::Campaign,
        "AdGroupId" | "AdGroupName" => Grain::Group,
        "AdId" | "AdTitle" => Grain::Ad,
        _ => Grain::Account,
    }
}
fn csv_cell(s: &str) -> String {
    if s.contains([',', '"', '\n', '\r']) {
        format!("\"{}\"", s.replace('"', "\"\""))
    } else {
        s.into()
    }
}
fn zip(csv: &str) -> Option<Vec<u8>> {
    let mut zip = zip::ZipWriter::new(Cursor::new(Vec::new()));
    zip.start_file(
        "report.csv",
        zip::write::SimpleFileOptions::default().compression_method(zip::CompressionMethod::Stored),
    )
    .ok()?;
    zip.write_all(csv.as_bytes()).ok()?;
    Some(zip.finish().ok()?.into_inner())
}
fn submit(a: Account, b: &Value, today: NaiveDate) -> Reply {
    let r = &b["ReportRequest"];
    let Some(g) = r["Type"].as_str().and_then(kind) else {
        return bad("Unsupported report type.");
    };
    if r["Aggregation"] != "Daily" || r["Format"] != "Csv" {
        return bad("Use Daily aggregation and Csv format.");
    }
    let Some(w) = window(&r["Time"], today) else {
        return bad("Use a custom range within the preceding 90 complete UTC days.");
    };
    let Some(cols) = r["Columns"]
        .as_array()
        .and_then(|a| a.iter().map(Value::as_str).collect::<Option<Vec<_>>>())
    else {
        return bad("Report columns are required.");
    };
    if !cols.contains(&"TimePeriod")
        || cols
            .iter()
            .any(|c| !COLUMNS.contains(c) || column_grain(c) > g)
    {
        return bad("Unsupported columns for this daily report.");
    }
    let scope = &r["Scope"];
    let ids = scope["AccountIds"].as_array();
    let included = ids.is_some_and(|ids| ids.iter().any(|id| as_u64(id) == Some(a.id(Microsoft))));
    if ids.is_some_and(|ids| ids.iter().any(|id| as_u64(id) != Some(a.id(Microsoft)))) {
        return fault(
            403,
            2003,
            "UserIsNotAuthorized",
            "Scope includes an unauthorized account.",
        );
    }
    let campaigns = scope["Campaigns"].as_array();
    let groups = scope["AdGroups"].as_array();
    if campaigns
        .into_iter()
        .flatten()
        .chain(groups.into_iter().flatten())
        .any(|s| as_u64(&s["AccountId"]) != Some(a.id(Microsoft)))
    {
        return fault(
            403,
            2003,
            "UserIsNotAuthorized",
            "Scope includes an unauthorized account.",
        );
    }
    if !included && campaigns.is_none() && groups.is_none() {
        return bad("A report scope is required.");
    }
    let mut csv = String::new();
    if r["ExcludeReportHeader"] != true {
        csv.push_str(&format!("Report Name: {}\r\nReport Aggregation: Daily\r\nReport Time: {},{}\r\nPotential Incomplete Data: false\r\n\r\n",csv_cell(r["ReportName"].as_str().unwrap_or("Daily performance")),w.start,w.end));
    }
    if r["ExcludeColumnHeaders"] != true {
        csv.push_str(&cols.join(","));
        csv.push_str("\r\n");
    }
    let mut row_count = 0;
    for i in 0..w.days() {
        let day = w.at(i);
        for n in 0..g.width() {
            let campaign = if g >= Grain::Campaign {
                Some(g.parent(n, Grain::Campaign))
            } else {
                None
            };
            let group = if g >= Grain::Group {
                Some(g.parent(n, Grain::Group))
            } else {
                None
            };
            if !included
                && !campaigns.into_iter().flatten().any(|s| {
                    campaign.is_some_and(|c| {
                        as_u64(&s["CampaignId"])
                            == Some(model::entity(a, Microsoft, Grain::Campaign, c))
                    })
                })
                && !groups.into_iter().flatten().any(|s| {
                    group.is_some_and(|j| {
                        as_u64(&s["AdGroupId"])
                            == Some(model::entity(a, Microsoft, Grain::Group, j))
                    })
                })
            {
                continue;
            }
            let m = model::daily(a, Microsoft, g, n, day, today);
            if m.impressions == 0 && m.clicks == 0 && m.conversions == 0 {
                continue;
            }
            let values = cols
                .iter()
                .map(|&col| match col {
                    "TimePeriod" => day.to_string(),
                    "AccountId" => a.id(Microsoft).to_string(),
                    "AccountName" => a.name(),
                    "CurrencyCode" => a.currency().into(),
                    "CampaignId" => ad_id(a, Grain::Campaign, campaign.unwrap()),
                    "CampaignName" => model::name(Grain::Campaign, campaign.unwrap()),
                    "AdGroupId" => ad_id(a, Grain::Group, group.unwrap()),
                    "AdGroupName" => model::name(Grain::Group, group.unwrap()),
                    "AdId" => ad_id(a, Grain::Ad, n),
                    "AdTitle" => model::name(Grain::Ad, n),
                    "Spend" => model::money(m.spend_micros / 10_000),
                    "Impressions" => m.impressions.to_string(),
                    "Clicks" => m.clicks.to_string(),
                    "ConversionsQualified" => m.conversions.to_string(),
                    "Revenue" => model::money(m.value_cents),
                    _ => unreachable!(),
                })
                .map(|v| csv_cell(&v))
                .collect::<Vec<_>>();
            csv.push_str(&values.join(","));
            csv.push_str("\r\n");
            row_count += 1;
        }
    }
    if r["ExcludeReportFooter"] != true {
        csv.push_str(&format!("\r\nTotal Rows: {row_count}\r\n"));
    }
    let Some(bytes) = (if row_count == 0 {
        Some(vec![])
    } else {
        zip(&csv)
    }) else {
        return fault(500, 1, "InternalError", "Failed to build report.");
    };
    let id = format!(
        "{:x}-{:x}",
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_nanos(),
        SEQ.fetch_add(1, Ordering::Relaxed)
    );
    let mut jobs = JOBS.lock().unwrap();
    jobs.retain(|_, j| j.created.elapsed() < TTL);
    if jobs.len() >= 256 {
        return fault(
            429,
            207,
            "ConcurrentRequestOverLimit",
            "The local report job capacity is full.",
        );
    }
    jobs.insert(
        id.clone(),
        Job {
            account: a,
            created: Instant::now(),
            scope: format!("{}", a.manager(Microsoft)),
            pending: true,
            download: None,
            bytes,
        },
    );
    output(json!({"ReportRequestId":id}))
}
pub fn handle(request: &Request, today: NaiveDate) -> Reply {
    let path = request.uri().path();
    if let Some(id) = path.strip_prefix("/report-downloads/") {
        let jobs = JOBS.lock().unwrap();
        if request.method() == "GET" {
            if let Some(j) = jobs.get(id).filter(|j| {
                j.created.elapsed() < TTL && j.download.is_some_and(|t| t.elapsed() < DOWNLOAD_TTL)
            }) {
                return respond(200, "application/zip", Body::Binary(j.bytes.clone()));
            }
        }
        return fault(404, 2100, "InvalidReportId", "Invalid or expired download.");
    }
    if !bearer(request, "local-microsoft")
        || header(request, "developertoken") != "local-developer-token"
    {
        return fault(
            401,
            105,
            "InvalidCredentials",
            "Local Microsoft credentials are required.",
        );
    }
    if request.method() != "POST" {
        return fault(404, 2007, "InvalidOperation", "Unknown operation.");
    }
    let b = body(request);
    match path {
        "/CustomerManagement/v13/User/Query" => {
            return output(
                json!({"User":{"Id":"1","UserName":"lab-reader"},"CustomerRoles":model::profiles().iter().enumerate().filter(|(_,p)|p.account_count(Microsoft)>0).map(|(i,_)|json!({"CustomerId":Account{profile:i,slot:0}.manager(Microsoft).to_string(),"RoleId":33,"AccountIds":[],"LinkedAccountIds":[]})).collect::<Vec<_>>()}),
            )
        }
        "/CustomerManagement/v13/Accounts/Search" => {
            if !b["Predicates"].as_array().is_some_and(|list| {
                list.iter().any(|p| {
                    p["Field"] == "UserId"
                        && p["Operator"] == "Equals"
                        && as_u64(&p["Value"]) == Some(1)
                })
            }) {
                return bad("Search requires a UserId predicate.");
            }
            let Some(size) = as_u64(&b["PageInfo"]["Size"]).filter(|n| (1..=1000).contains(n))
            else {
                return bad("PageInfo.Size must be between 1 and 1000.");
            };
            let first = as_u64(&b["PageInfo"]["Index"])
                .unwrap_or(0)
                .saturating_mul(size);
            return output(
                json!({"Accounts":model::accounts(Microsoft).skip(first as usize).take(size as usize).map(overview).collect::<Vec<_>>()}),
            );
        }
        _ => {}
    }
    let Some(a) = account(request) else {
        return fault(
            403,
            2003,
            "UserIsNotAuthorized",
            "Supply the authorized manager and account headers.",
        );
    };
    match path {
        "/CampaignManagement/v13/Campaigns/QueryByAccountId" => {
            if as_u64(&b["AccountId"]) != Some(a.id(Microsoft)) {
                return bad("AccountId must match CustomerAccountId.");
            }
            let campaigns = if b["CampaignType"]
                .as_str()
                .is_none_or(|s| s.split(',').any(|t| t.trim() == "Search"))
            {
                (0..Grain::Campaign.width()).map(|i|json!({"Id":ad_id(a,Grain::Campaign,i),"Name":model::name(Grain::Campaign,i),"Status":"Active","CampaignType":"Search"})).collect()
            } else {
                Vec::new()
            };
            output(json!({"Campaigns":campaigns}))
        }
        "/CampaignManagement/v13/AdGroups/QueryByCampaignId" => {
            let Some(i) = as_u64(&b["CampaignId"]).and_then(|id| matching(a, Grain::Campaign, id))
            else {
                return bad("Unknown campaign.");
            };
            output(
                json!({"AdGroups":(i*2..i*2+2).map(|i|json!({"Id":ad_id(a,Grain::Group,i),"Name":model::name(Grain::Group,i),"Status":"Active","AdGroupType":"SearchStandard"})).collect::<Vec<_>>()}),
            )
        }
        "/CampaignManagement/v13/Ads/QueryByAdGroupId" => {
            let Some(i) = as_u64(&b["AdGroupId"]).and_then(|id| matching(a, Grain::Group, id))
            else {
                return bad("Unknown ad group.");
            };
            let ads = if b["AdTypes"]
                .as_array()
                .is_some_and(|types| types.contains(&json!("ResponsiveSearch")))
            {
                (i*2..i*2+2).map(|i|json!({"Id":ad_id(a,Grain::Ad,i),"Type":"ResponsiveSearch","Status":"Active","EditorialStatus":"Active","FinalUrls":["https://example.com/product"],"Headlines":[{"Text":"Discover our collection"}],"Descriptions":[{"Text":"See the latest offers"}]})).collect()
            } else {
                Vec::new()
            };
            output(json!({"Ads":ads}))
        }
        "/Reporting/v13/GenerateReport/Submit" => submit(a, &b, today),
        "/Reporting/v13/GenerateReport/Poll" => {
            let mut jobs = JOBS.lock().unwrap();
            let Some(j) = b["ReportRequestId"]
                .as_str()
                .and_then(|id| jobs.get_mut(id))
                .filter(|j| {
                    j.account == a
                        && j.scope == header(request, "customerid")
                        && j.created.elapsed() < TTL
                })
            else {
                return fault(
                    400,
                    2100,
                    "InvalidReportId",
                    "Unknown or expired report job.",
                );
            };
            if j.pending {
                j.pending = false;
                return output(
                    json!({"ReportRequestStatus":{"Status":"Pending","ReportDownloadUrl":null}}),
                );
            }
            let link = if j.bytes.is_empty() {
                None
            } else {
                j.download = Some(Instant::now());
                Some(format!(
                    "{}/report-downloads/{}",
                    origin(request),
                    b["ReportRequestId"].as_str().unwrap()
                ))
            };
            output(json!({"ReportRequestStatus":{"Status":"Success","ReportDownloadUrl":link}}))
        }
        _ => fault(404, 2007, "InvalidOperation", "Unknown operation."),
    }
}
