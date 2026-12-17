// Client for the Paala Pehredaar API (AWS Lambda behind API Gateway, or local_server.py in development).

export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? "http://localhost:8787").replace(/\/$/, "");

export type Lang = {
  code: string;
  native: string;
  english: string;
  rtl: boolean;
  voice: boolean;
  speech_input: boolean;
  ui: Record<string, string>;
};

export type Crop = { id: string; icon: string; name: string; category: string; type: string };

export type PowerSlot = { start: string; end: string };

export type FieldInput = {
  lat: number;
  lon: number;
  crop: string;
  sowing_date?: string | null;
  area_acres?: number;
  pump?: "electric" | "diesel" | "solar" | "canal" | "none";
  power_slots?: PowerSlot[] | null;
  correction_c?: number;
  lang: string;
  name?: string;
};

export type Action = { type: "irrigate" | "smoke" | "cover"; start: string | null; end: string | null; at: string | null };

export type Advisory = {
  night_of: string;
  risk: "red" | "yellow" | "green" | "none_region";
  protect: boolean;
  probability: number;
  min_air_c: number;
  min_leaf_c: number;
  coldest_at: string;
  onset_at: string | null;
  wake_at: string | null;
  actions: Action[];
  reasons: string[];
  crop_id: string;
  crop_icon: string;
  stage: string;
  critical_c: number;
  estimated_crop: boolean;
  expected_loss_inr: number;
  action_cost_inr: number;
  data_source: string;
  ensemble_members: number;
  cell: string;
  hourly: { t: string; air: number; cloud: number; wind: number }[];
};

export type Message = {
  lang: string;
  rtl: boolean;
  text: string;
  sentences: { key: string; text: string }[];
  wake_text: string | null;
  feedback_text: string;
};

export type AdvisoryResponse = { advisory: Advisory; message: Message };

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "content-type": "application/json", ...(init?.headers ?? {}) },
  });
  const body = await res.json();
  if (!res.ok) throw new Error(body?.error ?? `Request failed (${res.status})`);
  return body as T;
}

export type Place = {
  name: string;
  district: string | null;
  state: string | null;
  state_code: string | null;
  lat: number;
  lon: number;
  elevation: number | null;
};

export type Region = {
  state_code: string;
  state: string;
  district: string | null;
  place: string | null;
  elevation: number | null;
  hill: boolean;
  suggested_crops: string[];
  source: "osm" | "nearest";
  crop_data: {
    season: "rabi" | "kharif";
    scope: "district" | "state" | "curated";
    matched_district: string | null;
    years: [string, string] | null;
    source: string;
    crops: { id: string; source: "official" | "curated"; ha: number | null }[];
  };
};

export type Approximate = { lat: number; lon: number; city: string | null; state: string | null; approximate: true };
export const getApproximate = () => call<{ approximate: Approximate | null }>("/locate").then((r) => r.approximate);

export const searchPlaces = (q: string, lang: string) =>
  call<{ places: Place[] }>(`/places?q=${encodeURIComponent(q)}&lang=${lang}`).then((r) => r.places);
export const getRegion = (lat: number, lon: number) => call<Region>(`/region?lat=${lat}&lon=${lon}`);

export const getLanguages =() => call<{ languages: Lang[] }>("/languages").then((r) => r.languages);
export const getCrops = (lang: string) => call<{ crops: Crop[] }>(`/crops?lang=${lang}`).then((r) => r.crops);
export const getAdvisory = (input: FieldInput) =>
  call<AdvisoryResponse>("/advisory", { method: "POST", body: JSON.stringify(input) });
export const getReplay = (input: FieldInput & { date: string }) =>
  call<AdvisoryResponse>("/replay", { method: "POST", body: JSON.stringify(input) });
