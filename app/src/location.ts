import * as Location from "expo-location";
import { Platform } from "react-native";

export type GpsFailure = "insecure" | "denied" | "unavailable" | "timeout" | "unsupported";
export type GpsResult =
  | { ok: true; lat: number; lon: number; accuracy: number | null }
  | { ok: false; reason: GpsFailure; detail?: string };

export const GPS_HELP: Record<GpsFailure, string> = {
  insecure: "Location only works on https or on localhost. Open the app at http://localhost:8081, or search your village below.",
  denied: "Location is blocked for this site. Click the lock icon in the address bar, set Location to Allow, reload, and try again.",
  unavailable:
    "Your browser was allowed, but this computer could not work out where it is. Desktops on a cable connection with no Wi-Fi or GPS often cannot. Use the suggestion below or search your village.",
  timeout: "Finding your location took too long. Try again, or search your village below.",
  unsupported: "This browser cannot share location. Search your village below.",
};

type WebAttempt = { ok: true; pos: GeolocationPosition } | { ok: false; error: GeolocationPositionError };

function webAttempt(highAccuracy: boolean, timeout: number): Promise<WebAttempt> {
  return new Promise((resolve) =>
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve({ ok: true, pos }),
      (error) => resolve({ ok: false, error }),
      { enableHighAccuracy: highAccuracy, timeout, maximumAge: 10 * 60 * 1000 },
    ),
  );
}

async function webPosition(): Promise<GpsResult> {
  if (typeof window !== "undefined" && !window.isSecureContext) return { ok: false, reason: "insecure" };
  if (typeof navigator === "undefined" || !navigator.geolocation) return { ok: false, reason: "unsupported" };

  // First a quick network-based fix; if that fails for a reason other than permission, retry with high accuracy.
  let r = await webAttempt(false, 12000);
  if (!r.ok && r.error.code !== r.error.PERMISSION_DENIED) r = await webAttempt(true, 25000);
  if (r.ok) return { ok: true, lat: r.pos.coords.latitude, lon: r.pos.coords.longitude, accuracy: r.pos.coords.accuracy ?? null };

  const e = r.error;
  const reason: GpsFailure = e.code === e.PERMISSION_DENIED ? "denied" : e.code === e.TIMEOUT ? "timeout" : "unavailable";
  console.warn("Geolocation failed", e.code, e.message);
  return { ok: false, reason, detail: `browser error ${e.code}: ${e.message || "no details"}` };
}

async function nativePosition(): Promise<GpsResult> {
  const perm = await Location.requestForegroundPermissionsAsync();
  if (perm.status !== "granted") return { ok: false, reason: "denied" };
  if (!(await Location.hasServicesEnabledAsync())) return { ok: false, reason: "unavailable", detail: "location services are off" };
  const timeout = new Promise<null>((r) => setTimeout(() => r(null), 20000));
  const fix = await Promise.race([Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }), timeout]);
  const pos = fix ?? (await Location.getLastKnownPositionAsync({ maxAge: 60 * 60 * 1000 }));
  if (!pos) return { ok: false, reason: "timeout" };
  return { ok: true, lat: pos.coords.latitude, lon: pos.coords.longitude, accuracy: pos.coords.accuracy ?? null };
}

export async function getPosition(): Promise<GpsResult> {
  try {
    return Platform.OS === "web" ? await webPosition() : await nativePosition();
  } catch (e) {
    return { ok: false, reason: "unavailable", detail: String(e) };
  }
}
