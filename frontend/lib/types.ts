export type Lang = "ru" | "en" | "vi";
export const LANGS: Lang[] = ["ru", "en", "vi"];
export type L10n<T = string> = { ru: T; en: T; vi: T };
export type Direction = "up" | "down" | "flat";

export interface Driver { key: string; kind: "holiday" | "season" | "trend"; pct: number; label_ru: string; label_en: string; label_vi?: string }
export interface SignalDriver { key: string; kind: "signal"; family: "search" | "temp" | "fx" | "tone" | "holiday" | "events" | "rain";
  market: string | null; pct: number; label_ru: string; label_en: string; label_vi?: string }
export interface MarketEvent { id: number; date: string; type: string; impact: number; weight: number; title: L10n; summary: L10n; demo: boolean;
  market?: string; market_name?: L10n; url?: string; source?: string }
export interface MarketItem {
  code: string; name: L10n; mix_pct: number; outlook_pct: Record<"7" | "30" | "90", number>; parts_30: Record<string, number>;
  signals: {
    search: { yoy_pct: number | null; accel_pct: number | null; term: string | null; engine: string | null; spark: number[]; demo: boolean; shared?: string[] };
    temp: { anom_c: number | null; vs_ly_c: number | null; places: L10n[]; demo: boolean };
    fx: { yoy_pct: number | null; ccy: string; demo: boolean };
    tone: { delta: number | null; demo: boolean };
    holiday: { delta_share: number };
  };
  events: MarketEvent[];
}
export interface Markets { intl_share: number; mix_source: "official" | "flights" | "national"; items: MarketItem[];
  fit: { n: number; r2: number | null; prior_weight: number; beta: Record<string, number> } }
export interface Risk { level: "low" | "medium" | "high"; score: number; items: MarketEvent[]; tone_drops: { market: string; name: L10n; delta: number }[] }
export interface ChartPoint { t: string; actual?: number | null; forecast?: number | null; lo80?: number | null; hi80?: number | null;
  lo95?: number | null; hi95?: number | null; last_year?: number | null; partial?: boolean }
export interface Horizon {
  start: string; end: string; point: number; lo80: number; hi80: number; lo95: number; hi95: number; halfwidth_pct: number;
  last_year: number | null; normal: number | null; yoy_pct: number | null; vs_normal_pct: number | null;
  direction: Direction; verdict: L10n; drivers: Driver[];
  reliability: { mape: number | null; low: boolean; threshold: number; calibrated: boolean;
    ensemble?: { prophet: number; snaive: number }; live_mape?: number | null; live_n?: number; model_refit?: boolean };
  summary: L10n; recommendations: L10n<string[]>; text_kind: "template" | "llm";
  baseline_point?: number; signal_adjustment?: { pct: number; intl_pct: number; rain_pct: number };
  signal_drivers?: SignalDriver[];
  chart: { granularity: "day" | "week"; unit: "per_day" | "per_day_avg"; today: string; points: ChartPoint[] };
}
export interface SourceInfo { id: string; name: string; title?: L10n | null; kind: string; demo: boolean; updated_at: string | null; error: boolean; disabled?: L10n | null;
  url?: string | null; license?: L10n | null; freq?: L10n | null; gives?: L10n | null; feeds?: L10n | null }
export interface SourcesPayload { generated_at: string; groups: Record<string, L10n>;
  sources: (SourceInfo & { group: string; connected: boolean })[];
  feeds: { id: string; name: string; url: string; kind: "news" | "stats" }[];
  news: (NewsItem & { market: string | null; city: { iata: string; name: L10n } | null })[] }
export interface NewsItem { id: number; date: string; type: "visa" | "flights" | "festival" | "weather" | "macro" | "politics"; impact: number;
  title: L10n; summary: L10n; url: string; source: string; demo: boolean }
export interface MonthRow { period: string; international: number; domestic: number; total: number; estimate: boolean; demo?: boolean }
export interface HeatCell { v: number; dev: number | null; est: boolean }
export interface Report {
  scope: string; kind: "city" | "country"; state: "ok" | "partial" | "empty";
  city: { iata: string; name: L10n; province?: string; lat?: number; lon?: number; tier: "full" | "partial" };
  generated_at: string; data_mode: "demo" | "mixed" | "live"; stale_after_hours: number; sources: SourceInfo[];
  partial_reason?: L10n; metric?: "international";
  history?: { monthly: MonthRow[]; annual: { year: number; total: number; complete: boolean; months?: number; demo_months?: number }[];
    by_market?: { code: string; name: L10n; years: { year: number; total: number; months: number; demo: boolean }[] }[];
    cagr: { from: number; to: number; pct: number } | null; yoy_last_month: number | null; last_period: string };
  seasonality?: { grid: { year: number; months: (HeatCell | null)[] }[]; index: Record<string, number> };
  horizons?: Record<"7" | "30" | "90", Horizon>;
  kpis?: { events_ahead_30?: number; yoy_30d_pct?: number | null; seasonal_index?: number; airport_7d_yoy_pct?: number | null; events_30d?: number;
    last_30d?: number; yoy_last_month_pct?: number | null; cities_tracked?: number; full_cities?: number };
  flights?: { daily: { t: string; flights: number }[]; by_country_30d: { code: string; name: L10n; flights: number; share: number }[];
    totals: Record<"7" | "30" | "90", { flights: number; yoy_pct: number | null }>; international_share_30d: number; updated_to: string } | null;
  news: NewsItem[];
  markets?: Markets; risk?: Risk;
  happenings?: Happenings;
  top_cities?: { iata: string; name: L10n; tier: string; last_12m: number; yoy_pct: number | null; spark: number[]; estimate: boolean }[];
}
export interface CityIndexRow { iata: string; name: L10n; province: string; lat: number; lon: number; tier: "full" | "partial";
  state: string; spark: number[]; forecast_30d: number | null; yoy_pct: number | null; direction: Direction | null;
  heat_pct: number | null; last_12m: number | null }
export interface MarketIndexRow { code: string; flag: string; name: L10n; mix_pct: number | null; outlook_30: number | null; temp_c: number | null;
  interest_yoy: number | null; fx_yoy: number | null; next_holiday: MarketHoliday | null; top_cities: string[] }
export interface UpcomingEvent { id: string; key: string; kind: Happening["kind"]; name: L10n; when: L10n; start: string; end: string; level: Level;
  significance: number; in_forecast: boolean; confidence: Happening["confidence"]; cities: { iata: string; name: L10n }[]; extra: number }
export interface CityIndex { generated_at: string; cities: CityIndexRow[]; data_mode: "demo" | "mixed" | "live"; markets?: MarketIndexRow[]; upcoming?: UpcomingEvent[];
  country: { forecast_30d: number; yoy_pct: number | null; direction: Direction } }

export type Level = "low" | "medium" | "high" | "very_high";
export interface Happening {
  id: string; key: string; kind: "holiday" | "festival" | "sport" | "culture" | "countdown" | "market_holiday";
  scale: "local" | "regional" | "national" | "international"; market: string | null; market_name?: L10n;
  name: L10n; about: L10n; start: string; end: string; days: number; when: L10n;
  confidence: "confirmed" | "estimated" | "news"; url: string | null; source: "calendar" | "news";
  in_forecast: boolean; significance: number; level: Level; share_pct?: number;
  inflow: { pct: number; extra: number; lo: number; hi: number; per_day: number } | null;
  horizons: ("7" | "30" | "90")[];
}
export interface Happenings { window: { start: string; end: string }; items: Happening[];
  by_horizon: Record<"7" | "30" | "90", { count: number; extra_outside_forecast: number; top: string | null; high: number }> }

export interface MarketHoliday { key: string; name: L10n; about: L10n; start: string; end: string; days: number; when: L10n;
  confidence: "confirmed" | "estimated"; url: string | null; in_days: number }
export interface SeriesPoint { t: string; v: number | null; ly?: number | null; fc?: boolean }
export interface MarketReport {
  scope: string; kind: "market"; code: string; flag: string; name: L10n; generated_at: string; data_mode: "demo" | "mixed" | "live";
  national_mix_pct: number | null; outlook_pct: Record<"7" | "30" | "90", number>; parts_30: Record<string, number> | null;
  cities: { iata: string; name: L10n; mix_pct: number; share_of_all_pct: number | null; outlook_pct: Record<"7" | "30" | "90", number>; mix_source: string }[];
  weather: { now_c: number | null; next_c: number | null; places: L10n[]; points: SeriesPoint[]; demo: boolean };
  interest: { wiki: string | null; term: string | null; points: SeriesPoint[]; yoy_pct: number | null;
    by_city: { iata: string; name: L10n; yoy_pct: number | null; term: string | null }[]; demo: boolean };
  fx: { ccy: string; ccy_name: L10n; now: number | null; yoy_pct: number | null; m3_pct: number | null; points: SeriesPoint[]; demo: boolean };
  tone: { now: number | null; mean_year: number | null; delta: number | null; points: SeriesPoint[]; demo: boolean };
  holidays: MarketHoliday[]; news: NewsItem[];
  flights: { total_30d: number; demo: boolean; by_airport: { iata: string; flights: number; share: number }[] } | null;
  years: { year: number; total: number; months: number; demo: boolean }[];
  summary: L10n<string[]>; tips: L10n<string[]>; sources: SourceInfo[];
}
