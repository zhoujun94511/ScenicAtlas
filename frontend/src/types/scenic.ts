// Frontend domain/API types — the shared contract with the Flask backend.
// Mirrors backend/schemas/scenic.py (TypedDicts). Keep the two in sync when the
// API shape changes.

export type Level = "ALL" | "5A" | "4A" | "3A" | "2A";

export interface ScenicConfidence {
  tags?: string;
  summary?: string;
  lngLat?: string;
  ticketPrice?: string;
  openingHours?: string;
}

export interface ScenicSource {
  base?: string;
  enriched?: string;
  geo?: string;
}

export interface ScenicRecord {
  id: string;
  name: string;
  city: string;
  level: string;
  category?: string;
  recommendScore?: number;
  score?: number;
  lng?: number | null;
  lat?: number | null;
  x?: number;
  y?: number;
  image?: string;
  tags?: string[];
  summary?: string;
  playTime?: string;
  bestSeason?: string[];
  suitableFor?: string[];
  reason?: string;
  address?: string;
  ticketPrice?: string;
  openingHours?: string;
  dataConfidence?: ScenicConfidence;
  dataSource?: ScenicSource;
}

export interface CityHero {
  id: string;
  name: string;
  level: string;
  score: number;
  category?: string;
  summary?: string;
  playTime?: string;
  ticketPrice?: string;
  openingHours?: string;
  tags?: string[];
}

export interface CitySummary {
  id: string;
  name: string;
  label: string;
  count: number;
  visibleCount?: number;
  avgScore: number;
  x?: number;
  y?: number;
  lng: number;
  lat: number;
  levels?: Record<string, number>;
  hero?: CityHero;
  topItems?: ScenicRecord[];
}

export interface MapBounds {
  minLng: number;
  maxLng: number;
  minLat: number;
  maxLat: number;
}

export interface Stats {
  total: number;
  avgScore: number;
  levelCounts: Record<string, number>;
  cityCount: number;
  topCity: string;
  topCityId: string;
  topCityCount: number;
}

export interface BootstrapPayload {
  stats: Stats;
  assets: Record<string, string>;
  bounds: MapBounds;
  records: ScenicRecord[];
  cities: CitySummary[];
  featured: ScenicRecord[];
  topScenic: ScenicRecord[];
  topCities: CitySummary[];
}

export interface CityDetail {
  city: CitySummary;
  records: ScenicRecord[];
  featured: ScenicRecord[];
}

export interface RecordDetail {
  record: ScenicRecord;
  city: CitySummary | null;
  related: ScenicRecord[];
}

export interface SearchResult {
  query: string;
  city: string | null;
  level: string;
  scenic: ScenicRecord[];
  cities: CitySummary[];
}
