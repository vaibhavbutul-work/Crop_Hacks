// Pick or take a photo of crop damage and turn it into a small JPEG ready to upload.
import * as ImagePicker from "expo-image-picker";
import { Platform } from "react-native";

import { getPosition } from "./location";

export type PreparedPhoto = { image: string; taken_at: string | null; lat: number | null; lon: number | null };

const MAX_SIDE = 1600;

/** EXIF "2026:12:16 07:10:05" -> "2026-12-16T07:10:05" */
function exifTime(exif: Record<string, unknown> | null | undefined): string | null {
  const v = exif?.DateTimeOriginal ?? exif?.DateTime;
  if (typeof v !== "string") return null;
  const m = v.match(/^(\d{4}):(\d{2}):(\d{2}) (\d{2}:\d{2}:\d{2})/);
  return m ? `${m[1]}-${m[2]}-${m[3]}T${m[4]}` : null;
}

function localNow(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

/** Web: shrink on a canvas so uploads stay small on slow village connections. */
async function shrinkOnWeb(uri: string): Promise<string> {
  const img = new Image();
  img.src = uri;
  await img.decode();
  const scale = Math.min(1, MAX_SIDE / Math.max(img.naturalWidth, img.naturalHeight));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(img.naturalWidth * scale);
  canvas.height = Math.round(img.naturalHeight * scale);
  canvas.getContext("2d")!.drawImage(img, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/jpeg", 0.8);
}

/** Returns null if the farmer cancels. Throws a readable message if permission is refused. */
export async function pickDamagePhoto(source: "camera" | "library"): Promise<PreparedPhoto | null> {
  const options: ImagePicker.ImagePickerOptions = { mediaTypes: ["images"], quality: 0.6, base64: Platform.OS !== "web", exif: true };
  if (source === "camera" && Platform.OS !== "web") {
    const perm = await ImagePicker.requestCameraPermissionsAsync();
    if (!perm.granted) throw new Error("Camera permission is off. Allow it in phone settings, or choose a photo from the gallery.");
  }
  const res = source === "camera" && Platform.OS !== "web"
    ? await ImagePicker.launchCameraAsync(options)
    : await ImagePicker.launchImageLibraryAsync(options);
  if (res.canceled || !res.assets?.[0]) return null;
  const a = res.assets[0];
  const image = Platform.OS === "web" ? await shrinkOnWeb(a.uri) : `data:${a.mimeType ?? "image/jpeg"};base64,${a.base64}`;
  const gpsLat = (a.exif?.GPSLatitude as number | undefined) ?? null;
  const gpsLon = (a.exif?.GPSLongitude as number | undefined) ?? null;
  let lat = typeof gpsLat === "number" ? gpsLat : null;
  let lon = typeof gpsLon === "number" ? gpsLon : null;
  if (lat == null && source === "camera") {
    // A photo taken just now in the field: the phone's position is where it was taken.
    const pos = await getPosition();
    if (pos.ok) ({ lat, lon } = pos);
  }
  return { image, taken_at: exifTime(a.exif) ?? (source === "camera" ? localNow() : null), lat, lon };
}
