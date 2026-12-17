import * as Location from "expo-location";
import { Platform } from "react-native";

export type GpsResult = { ok: true; lat: number; lon: number; accuracy: number | null } | { ok: false; reason: GpsFailure };
export type GpsFailure = "insecure" | "denied" | "unavailable" | "timeout" | "unsupported";

export const GPS_HELP: Record<GpsFailure, string> = {
  insecure: "Location only works on https or localhost. Open the app at http://localhost:8081, or search your village below.",
  denied: "Location permission is blocked for this site. Allow it from the lock icon in the address bar, then try again.",
  unavailable: "Your device could not find its location. On Windows, turn on Settings > Privacy & security > Location. Or search your village below.",
  timeout: "Finding your location took too long. Try again outdoors, or search your village below.",
  unsupported: "This browser cannot share location. Search your village below.",
};

const TIMEOUT_MS = 15000;

function webPosition(): Promise<GpsResult> {
  if (typeof window !== "undefined" && !window.isSecureContext) return Promise.resolve({ ok: false, reason: "insecure" });
  if (typeof navigator === "undefined" || !navigator.geolocation) return Promise.resolve({ ok: false, reason: "unsupported" });
  return new Promise((resolve) => {
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ ok: true, lat: p.coords.latitude, lon: p.coords.longitude, accuracy: p.coords.accuracy ?? null }),
      (e) => resolve({ ok: false, reason: e.code === e.PERMISSION_DENIED ? "denied" : e.code === e.TIMEOUT ? "timeout" : "unavailable" }),
      // Wi-Fi / IP based location is plenty for a ~10 km forecast cell; high accuracy makes laptops time out.
      { enableHighAccuracy: false, timeout: TIMEOUT_MS, maximumAge: 10 * 60 * 1000 },
    );
  });
}

async function nativePosition(): Promise<GpsResult> {
  const perm = await Location.requestForegroundPermissionsAsync();
  if (perm.status !== "granted") return { ok: false, reason: "denied" };
  if (!(await Location.hasServicesEnabledAsync())) return { ok: false, reason: "unavailable" };
  const timeout = new Promise<null>((r) => setTimeout(() => r(null), TIMEOUT_MS));
  const fix = await Promise.race([Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }), timeout]);
  const pos = fix ?? (await Location.getLastKnownPositionAsync({ maxAge: 60 * 60 * 1000 }));
  if (!pos) return { ok: false, reason: "timeout" };
  return { ok: true, lat: pos.coords.latitude, lon: pos.coords.longitude, accuracy: pos.coords.accuracy ?? null };
}

export async function getPosition(): Promise<GpsResult> {
  try {
    return Platform.OS === "web" ? await webPosition() : await nativePosition();
  } catch {
    return { ok: false, reason: "unavailable" };
  }
}
