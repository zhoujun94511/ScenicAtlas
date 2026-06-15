// Typed API layer over the Flask backend. Existing .js code can adopt these
// incrementally (e.g. useTourismDashboard.js can import fetchBootstrap instead
// of its inline fetch) to get end-to-end types without a full rewrite.

import type { BootstrapPayload, CityDetail, RecordDetail, SearchResult } from "../types/scenic";

async function fetchJSON<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(`Request failed: ${path} (${response.status})`);
  }
  return (await response.json()) as T;
}

export function fetchBootstrap(): Promise<BootstrapPayload> {
  return fetchJSON<BootstrapPayload>("/api/bootstrap");
}

export function fetchCityDetail(cityRef: string): Promise<CityDetail> {
  return fetchJSON<CityDetail>(`/api/cities/${encodeURIComponent(cityRef)}`);
}

export function fetchRecordDetail(id: string): Promise<RecordDetail> {
  return fetchJSON<RecordDetail>(`/api/scenic/${encodeURIComponent(id)}`);
}

export interface SearchParams {
  q?: string;
  level?: string;
  minScore?: number;
  limit?: number;
}

export function searchCatalog(params: SearchParams): Promise<SearchResult> {
  const sp = new URLSearchParams();
  if (params.q) sp.set("q", params.q);
  if (params.level && params.level !== "ALL") sp.set("level", params.level);
  if (params.minScore != null) sp.set("minScore", String(params.minScore));
  if (params.limit != null) sp.set("limit", String(params.limit));
  const qs = sp.toString();
  return fetchJSON<SearchResult>(`/api/search${qs ? `?${qs}` : ""}`);
}
