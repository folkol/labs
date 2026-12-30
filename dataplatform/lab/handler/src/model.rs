use chrono::{Datelike, Days, NaiveDate};
use serde::Deserialize;
use std::{collections::BTreeMap, sync::LazyLock};

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Channel {
    Google,
    Meta,
    Microsoft,
}
impl Channel {
    fn key(self) -> &'static str {
        match self {
            Self::Google => "google",
            Self::Meta => "meta",
            Self::Microsoft => "microsoft",
        }
    }
    fn index(self) -> u64 {
        match self {
            Self::Google => 0,
            Self::Meta => 1,
            Self::Microsoft => 2,
        }
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Profile {
    pub id: u64,
    pub name: String,
    pub journeys: u64,
    pub accounts: usize,
    pub sensitivity: u64,
    pub markets: Vec<String>,
    pub currencies: Vec<String>,
    #[serde(default)]
    pub provider_accounts: BTreeMap<String, usize>,
    pub ga4: bool,
}
impl Profile {
    pub fn account_count(&self, channel: Channel) -> usize {
        self.provider_accounts
            .get(channel.key())
            .copied()
            .unwrap_or(self.accounts)
    }
}

static PROFILES: LazyLock<Vec<Profile>> = LazyLock::new(|| {
    let config = std::env::var("LAB_PROFILES")
        .unwrap_or_else(|_| include_str!("../../profiles.json").into());
    serde_json::from_str(&config).expect("valid profiles")
});
static SEED: LazyLock<u64> = LazyLock::new(|| {
    std::env::var("LAB_SEED")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(42)
});
pub fn profiles() -> &'static [Profile] {
    &PROFILES
}
pub fn accounts(channel: Channel) -> impl Iterator<Item = Account> {
    profiles().iter().enumerate().flat_map(move |(profile, p)| {
        (0..p.account_count(channel)).map(move |slot| Account { profile, slot })
    })
}
pub fn profile_by_id(id: u64) -> Option<usize> {
    profiles().iter().position(|p| p.id == id)
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub struct Account {
    pub profile: usize,
    pub slot: usize,
}
impl Account {
    pub fn id(self, channel: Channel) -> u64 {
        1_000_000_001
            + channel.index() * 100_000_000
            + profiles()[self.profile].id * 100_000
            + self.slot as u64
    }
    pub fn name(self) -> String {
        format!(
            "{} — account {}",
            profiles()[self.profile].name,
            self.slot + 1
        )
    }
    pub fn currency(self) -> &'static str {
        let currencies = &profiles()[self.profile].currencies;
        &currencies[self.slot % currencies.len()]
    }
    pub fn manager(self, channel: Channel) -> u64 {
        9_000_000_001 + channel.index() * 100_000_000 + profiles()[self.profile].id
    }
}
pub fn account(channel: Channel, id: u64) -> Option<Account> {
    let n = id.checked_sub(1_000_000_001 + channel.index() * 100_000_000)?;
    let profile = profile_by_id(n / 100_000)?;
    let slot = (n % 100_000) as usize;
    (slot < profiles()[profile].account_count(channel)).then_some(Account { profile, slot })
}
pub fn property(id: u64) -> Option<usize> {
    let p = profile_by_id(id.checked_sub(7_000_000_001)?)?;
    profiles()[p].ga4.then_some(p)
}
pub fn property_id(profile: usize) -> u64 {
    7_000_000_001 + profiles()[profile].id
}

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum Grain {
    Account,
    Campaign,
    Group,
    Ad,
}
impl Grain {
    pub fn width(self) -> usize {
        match self {
            Self::Account => 1,
            Self::Campaign => 2,
            Self::Group => 4,
            Self::Ad => 8,
        }
    }
    pub fn parent(self, index: usize, parent: Self) -> usize {
        index / (self.width() / parent.width())
    }
}
pub fn entity(account: Account, channel: Channel, grain: Grain, index: usize) -> u64 {
    if grain == Grain::Account {
        return account.id(channel);
    }
    account.id(channel) * 100 + grain.width() as u64 * 10 + index as u64
}
pub fn name(grain: Grain, index: usize) -> String {
    match grain {
        Grain::Account => "Account".into(),
        Grain::Campaign => ["Always on", "Seasonal promotion"][index].into(),
        Grain::Group => format!(
            "{} · audience {}",
            name(Grain::Campaign, index / 2),
            index % 2 + 1
        ),
        Grain::Ad => format!("Creative {}", index + 1),
    }
}

#[derive(Clone, Copy, Default)]
pub struct Metrics {
    pub impressions: u64,
    pub clicks: u64,
    pub spend_micros: u64,
    pub conversions: u64,
    pub value_cents: u64,
}
impl std::ops::AddAssign for Metrics {
    fn add_assign(&mut self, r: Self) {
        self.impressions += r.impressions;
        self.clicks += r.clicks;
        self.spend_micros += r.spend_micros;
        self.conversions += r.conversions;
        self.value_cents += r.value_cents;
    }
}
fn mix(mut x: u64) -> u64 {
    x ^= x >> 30;
    x = x.wrapping_mul(0xbf58476d1ce4e5b9);
    x ^= x >> 27;
    x = x.wrapping_mul(0x94d049bb133111eb);
    x ^ (x >> 31)
}
fn conditions(profile: usize, day: NaiveDate, promotion: bool, channel: u64) -> (u64, u64) {
    let p = &profiles()[profile];
    let week = if day.weekday().number_from_monday() >= 6 {
        82
    } else {
        100
    };
    let campaign = if promotion && (20..=27).contains(&day.day()) {
        140 + channel * 8 - p.markets.len().saturating_sub(1).min(10) as u64
    } else {
        100
    };
    let downturn = (day.num_days_from_ce().div_euclid(45) + (*SEED % 3) as i32).rem_euclid(3) == 1;
    let demand = if downturn {
        100 - p.sensitivity.min(80)
    } else {
        100
    };
    let budget = if downturn {
        100 - p.sensitivity.min(80) / 2
    } else {
        100
    };
    (week * campaign * demand, week * campaign * budget)
}
pub fn daily(
    a: Account,
    channel: Channel,
    grain: Grain,
    index: usize,
    day: NaiveDate,
    today: NaiveDate,
) -> Metrics {
    let p = &profiles()[a.profile];
    let mut total = Metrics::default();
    let leaves = Grain::Ad.width() / grain.width();
    for i in index * leaves..(index + 1) * leaves {
        let salt = *SEED
            ^ a.id(channel)
            ^ (day.num_days_from_ce() as u64).rotate_left(17)
            ^ (i as u64).rotate_left(33);
        let noise = mix(salt);
        if noise % 29 == 0 {
            continue;
        }
        let (demand, budget) = conditions(a.profile, day, i >= 4, channel.index());
        let base = p.journeys * 4 / p.account_count(channel) as u64;
        let impressions = base * budget / 1_000_000 * (80 + noise % 41) / 100;
        let clicks = impressions * (3 + channel.index() + noise % 3) / 100;
        // Deterministic rounding keeps small campaigns from having either zero conversions
        // every day or a guaranteed conversion on every low-volume ad.
        let credit = clicks * (2 + channel.index() + noise % 2) * demand;
        let eligible = (credit + (mix(salt ^ 179) % 100_000_000)) / 100_000_000;
        // Recently completed days can pick up native conversion credit on subsequent reads.
        let late = (today - day).num_days() < 3 && mix(salt ^ 389) % 4 == 0;
        let conversions = if late {
            eligible.saturating_sub(1)
        } else {
            eligible
        };
        total += Metrics {
            impressions,
            clicks,
            spend_micros: clicks * (300_000 + noise % 500_000),
            conversions,
            value_cents: conversions * (4_000 + noise % 4_000),
        };
    }
    total
}

pub const SOURCES: [(&str, &str, &str); 5] = [
    ("google", "cpc", "G-1"),
    ("facebook", "paid_social", "M-1"),
    ("bing", "cpc", "B-1"),
    ("google", "organic", "(organic)"),
    ("(direct)", "(none)", "(direct)"),
];
#[derive(Default)]
pub struct Ecommerce {
    pub sessions: u64,
    pub purchases: u64,
    pub gross: u64,
    pub refunds: u64,
    pub items: u64,
}
pub fn attributed(profile: usize, source: usize, day: NaiveDate, today: NaiveDate) -> Ecommerce {
    let mut result = measured(profile, source, day, today);
    // Under the fixture's paid-and-organic last-click attribution, some purchases
    // in direct sessions still credit an earlier non-direct interaction.
    let direct = measured(profile, 4, day, today);
    let attributed_source = day.ordinal() as usize % 4;
    if source == 4 {
        result.purchases -= direct.purchases / 3;
        result.gross -= direct.gross / 3;
        result.refunds -= direct.refunds / 3;
    } else if source == attributed_source {
        result.purchases += direct.purchases / 3;
        result.gross += direct.gross / 3;
        result.refunds += direct.refunds / 3;
    }
    result
}

pub fn measured(profile: usize, source: usize, day: NaiveDate, today: NaiveDate) -> Ecommerce {
    let p = &profiles()[profile];
    let (demand, _) = conditions(profile, day, source < 3, source as u64);
    let noise = mix(*SEED
        ^ (day.num_days_from_ce() as u64).rotate_left(13)
        ^ p.id.rotate_left(31)
        ^ source as u64);
    let sessions = p.journeys * [26, 19, 10, 27, 18][source] * demand / 100_000_000;
    let late = (today - day).num_days() < 2;
    let purchases = sessions * (3 + noise % 4) / if late { 130 } else { 100 };
    let gross = purchases * (5_000 + noise % 2_500);
    let refunds = gross / (27 + noise % 15);
    Ecommerce {
        sessions,
        purchases,
        gross,
        refunds,
        items: purchases * 2,
    }
}

#[derive(Clone, Copy)]
pub struct Window {
    pub start: NaiveDate,
    pub end: NaiveDate,
}
impl Window {
    pub fn new(start: NaiveDate, end: NaiveDate, today: NaiveDate) -> Option<Self> {
        (start <= end && end < today && start >= today.checked_sub_days(Days::new(90))?)
            .then_some(Self { start, end })
    }
    pub fn days(self) -> usize {
        (self.end - self.start).num_days() as usize + 1
    }
    pub fn at(self, n: usize) -> NaiveDate {
        self.start + Days::new(n as u64)
    }
}
pub fn iso(s: &str) -> Option<NaiveDate> {
    NaiveDate::parse_from_str(s, "%Y-%m-%d").ok()
}
pub fn money(cents: u64) -> String {
    format!("{}.{:02}", cents / 100, cents % 100)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn profile_aggregate_matches_children_and_has_promotion_lift() {
        let d = iso("2026-11-23").unwrap();
        let today = iso("2026-12-01").unwrap();
        let a = Account {
            profile: 1,
            slot: 0,
        };
        let total = daily(a, Channel::Google, Grain::Account, 0, d, today);
        assert_eq!(
            total.clicks,
            (0..8)
                .map(|i| daily(a, Channel::Google, Grain::Ad, i, d, today).clicks)
                .sum::<u64>()
        );
        assert!(conditions(1, d, true, 0).0 > conditions(1, d, false, 0).0);
        let weak = (0..135)
            .map(|n| d + Days::new(n))
            .find(|day| {
                (day.num_days_from_ce().div_euclid(45) + (*SEED % 3) as i32).rem_euclid(3) == 1
            })
            .unwrap();
        assert!(conditions(0, weak, false, 0).0 < conditions(2, weak, false, 0).0);
        assert!(conditions(0, weak, false, 0).1 < conditions(2, weak, false, 0).1);
    }

    #[test]
    fn direct_sessions_and_later_attribution_remain_distinct() {
        let date = iso("2026-11-23").unwrap();
        let early = date + Days::new(1);
        let later = date + Days::new(5);
        let direct = measured(2, 4, date, later);
        assert!(direct.sessions > 0);
        assert!(measured(2, 4, date, early).purchases < direct.purchases);
        assert!(attributed(2, 4, date, later).purchases < direct.purchases);
        assert_eq!(
            (0..SOURCES.len())
                .map(|i| measured(2, i, date, later).purchases)
                .sum::<u64>(),
            (0..SOURCES.len())
                .map(|i| attributed(2, i, date, later).purchases)
                .sum::<u64>()
        );
    }
}
