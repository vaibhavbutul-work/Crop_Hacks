// Client for the Paala Pehredaar API (AWS Lambda behind API Gateway, or local_server.py in development).

import Constants from "expo-constants";
import { Platform } from "react-native";

/** Where the API lives. Set EXPO_PUBLIC_API_URL to override (e.g. the AWS API Gateway URL).
 *  In development the API runs on the same laptop as Expo, port 8787, so use the laptop's address:
 *  - website: the host in the address bar (localhost, or the laptop's Wi-Fi IP when opened from a phone)
 *  - Expo Go on a phone: the host Expo Go loaded the app from (e.g. 192.168.1.5:8081) */
function devApiUrl(): string {
  if (Platform.OS === "web" && typeof window !== "undefined" && window.location?.hostname) {
    return `http://${window.location.hostname}:8787`;
  }
  const host = Constants.expoConfig?.hostUri?.split(":")[0];
  return `http://${host || "localhost"}:8787`;
}

export const API_URL = (process.env.EXPO_PUBLIC_API_URL || devApiUrl()).replace(/\/$/, "");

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
  terrain?: { field_m: number; surroundings_m: number; lower_by_m: number; pooling_c: number } | null;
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

export type Correction = { cell: string; correction_c: number; answers: number; frost_answers: number; learning: boolean; used_c?: number };
export type AdvisoryResponse = { advisory: Advisory; message: Message; correction?: Correction };
export const sendFeedback = (b: { lat: number; lon: number; frost: "yes" | "no"; device: string; crop?: string; night_of?: string }) =>
  call<Correction & { recorded: { night_of: string; frost: boolean; model_min_leaf_c: number } }>("/feedback", { method: "POST", body: JSON.stringify(b) });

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

// ---------------------------------------------------------------- picture card

export const getCardSvg = (body: { advisory: Advisory; message: Message; crop_name: string; place: string; farmer?: string | null }) =>
  call<{ svg: string }>("/card", { method: "POST", body: JSON.stringify(body) }).then((r) => r.svg);

// ---------------------------------------------------------------- Paala Mitra (village volunteer)

export type Pump = NonNullable<FieldInput["pump"]>;
export type Farmer = {
  id: string; name: string; crop: string; sown_days: number | null; registered_on: string;
  pump: Pump; area_acres: number; lang: string; phone: string | null; created_at: string; updated_at?: string;
};
export type Protected = { inr: number; farmer_nights: number; nights: number; since: string; estimate: boolean };
export type Group = { code: string; village: string; volunteer: string; lat: number; lon: number; lang: string; created_at: string; farmers: Farmer[]; protected?: Protected };
export type GroupResult = { farmer: Farmer; crop_name: string; advisory: Advisory; message: Message };
export type GroupCheck = {
  group: Pick<Group, "code" | "village" | "volunteer" | "lat" | "lon" | "lang">;
  night_of: string; source: string; protect: number; coldest_at: string | null;
  counts: Record<Advisory["risk"], number>; results: GroupResult[]; protected?: Protected;
};

export const createGroup = (b: { village: string; volunteer: string; lat: number; lon: number; lang: string }) =>
  call<Group>("/groups", { method: "POST", body: JSON.stringify(b) });
export const getGroup = (code: string) => call<Group>(`/groups/${encodeURIComponent(code)}`);
export const addFarmer = (code: string, b: FarmerInput) =>
  call<Farmer>(`/groups/${encodeURIComponent(code)}/farmers`, { method: "POST", body: JSON.stringify(b) });
export type FarmerInput = { name: string; crop: string; sown_days: number | null; pump: Pump; lang: string; phone?: string; area_acres?: number };
export const updateFarmer = (code: string, id: string, b: Partial<FarmerInput>) =>
  call<Farmer>(`/groups/${encodeURIComponent(code)}/farmers/${encodeURIComponent(id)}`, { method: "POST", body: JSON.stringify(b) });
export const removeFarmer = (code: string, id: string) =>
  call<{ ok: boolean }>(`/groups/${encodeURIComponent(code)}/farmers/${encodeURIComponent(id)}`, { method: "DELETE" });
export const checkGroup = (code: string, b: { date?: string; correction_c?: number } = {}) =>
  call<GroupCheck>(`/groups/${encodeURIComponent(code)}/check`, { method: "POST", body: JSON.stringify(b) });

export type NotifyResult = {
  night_of: string;
  automatic: ("sms" | "whatsapp")[];
  counts: Record<Advisory["risk"], number>;
  without_phone: string[];
  messages: {
    farmer_id: string; name: string; risk: Advisory["risk"]; lang: string; text: string; phone: string | null;
    links?: { whatsapp: string; sms: string };
    deliveries: { channel: string; status: string; error?: string; hint?: string }[];
  }[];
};
export const notifyGroup = (code: string, b: { date?: string; correction_c?: number; only_at_risk?: boolean } = {}) =>
  call<NotifyResult>(`/groups/${encodeURIComponent(code)}/notify`, { method: "POST", body: JSON.stringify(b) });

// ---------------------------------------------------------------- Saanjha Dhuaan (shared smoke night)

export type SmokeBoard = {
  code: string; village: string; organiser: string; lat: number; lon: number; night_of: string; start_time: string;
  group_code: string | null; lang: string; created_at: string;
  suggestion: { coldest_at: string; min_air_c: number; start_time: string } | null;
  joined: { name: string; field: string | null; joined_at: string }[];
  waiting?: string[];
};

export const createSmoke = (b: { village: string; organiser: string; lat: number; lon: number; lang: string; start_time?: string; group_code?: string | null }) =>
  call<SmokeBoard>("/smoke", { method: "POST", body: JSON.stringify(b) });
export const getSmoke = (code: string) => call<SmokeBoard>(`/smoke/${encodeURIComponent(code)}`);
export const joinSmoke = (code: string, name: string) =>
  call<SmokeBoard>(`/smoke/${encodeURIComponent(code)}/join`, { method: "POST", body: JSON.stringify({ name }) });
export const setSmokeTime = (code: string, start_time: string) =>
  call<SmokeBoard>(`/smoke/${encodeURIComponent(code)}/time`, { method: "POST", body: JSON.stringify({ start_time }) });

// ---------------------------------------------------------------- Nuksaan ka Saboot (damage record)

export type DamageRecord = {
  id: string; name: string; village: string; lat: number; lon: number; crop: string; crop_name: string; crop_name_en: string;
  area_acres: number; damage_pct: number; night_of: string; notes: string | null; lang: string; rtl: boolean;
  estimated_loss_inr: number; recorded_at: string;
  evidence: {
    source: string; min_air_c: number; min_leaf_c: number; coldest_at: string; hours_below_2c: number; hours_below_0c: number;
    clear_and_calm: boolean; stage: string; critical_c: number; cell: string;
  };
  labels: Record<string, string>;
  labels_en: Record<string, string>;
  photos: { id: string; url: string; content_type: string; bytes: number; uploaded_at: string; taken_at: string | null; lat: number | null; lon: number | null }[];
};

export const createDamage = (b: {
  name: string; village: string; lat: number; lon: number; crop: string; area_acres: number; damage_pct: number;
  night_of: string; sown_days?: number | null; notes?: string; lang: string;
}) => call<DamageRecord>("/damage", { method: "POST", body: JSON.stringify(b) });
export const getDamage = (id: string) => call<DamageRecord>(`/damage/${encodeURIComponent(id)}`);
export const addDamagePhoto = (id: string, b: { image: string; taken_at?: string | null; lat?: number | null; lon?: number | null }) =>
  call<DamageRecord>(`/damage/${encodeURIComponent(id)}/photos`, { method: "POST", body: JSON.stringify(b) });
export const photoUrl = (path: string) => `${API_URL}${path}`;
