import "server-only";
import { readFile } from "node:fs/promises";
import path from "node:path";
import type { CityIndex, MarketReport, Report, SourcesPayload } from "./types";

/**
 * Server-side data access. API_URL set → FastAPI (ISR, revalidate 1 h, key never reaches the browser).
 * Not set → the JSON snapshot in ./data (exported by `python -m app.cli export`), used for static builds.
 */
const API = process.env.API_URL;

async function load<T>(scope: string): Promise<T | null> {
  if (API) {
    try {
    const url = scope === "INDEX" ? `${API}/v1/cities` : scope === "SOURCES" ? `${API}/v1/sources` : scope.startsWith("M-")
      ? `${API}/v1/market/${scope.slice(2)}` : scope === "VN"
      ? `${API}/v1/report/country?horizon=all&lang=all` : `${API}/v1/report/${scope}?horizon=all&lang=all`;
    const r = await fetch(url, { headers: { "X-API-Key": process.env.API_KEY ?? "" }, next: { revalidate: 3600 } });
    if (r.status === 404) return null;
    if (!r.ok) throw new Error(`API ${r.status} for ${scope}`);
    return await r.json();
    } catch (e) {
      // API unreachable (e.g. during `docker compose build`): fall back to the last exported snapshot
      console.warn(`[data] ${scope}: ${(e as Error).message}; using snapshot`);
    }
  }
  try {
    return JSON.parse(await readFile(path.join(process.cwd(), "data", `${scope}.json`), "utf8"));
  } catch {
    return null;
  }
}

export const getIndex = () => load<CityIndex>("INDEX");
export const getReport = (scope: string) => load<Report>(scope.toUpperCase());
export async function allScopes(): Promise<string[]> {
  const idx = await getIndex();
  return idx ? idx.cities.map((c) => c.iata) : [];
}

export const getSources = () => load<SourcesPayload>("SOURCES");
export const MARKET_CODES = ["RU", "KR", "CN", "KZ", "JP", "TW"];
export const getMarket = (code: string) => load<MarketReport>(`M-${code.toUpperCase()}`);
