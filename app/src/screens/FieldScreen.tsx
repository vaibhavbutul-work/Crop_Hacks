import * as Location from "expo-location";
import { useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";

import type { Crop, FieldInput, Lang, PowerSlot } from "../api";
import { colors } from "../theme";

export type FieldSetup = {
  place: string;
  lat: number;
  lon: number;
  crop: Crop;
  sownDaysAgo: number | null;
  power: PowerSlot[] | null;
  pump: NonNullable<FieldInput["pump"]>;
  name: string;
};

// Places across India where frost matters (plains, hills, North-East). Farmers can also use GPS.
export const PLACES = [
  { name: "Sikar, Rajasthan", lat: 27.61, lon: 75.14 },
  { name: "Bharatpur, Rajasthan", lat: 27.22, lon: 77.49 },
  { name: "Hisar, Haryana", lat: 29.15, lon: 75.72 },
  { name: "Ludhiana, Punjab", lat: 30.9, lon: 75.85 },
  { name: "Agra, Uttar Pradesh", lat: 27.18, lon: 78.01 },
  { name: "Gwalior, Madhya Pradesh", lat: 26.22, lon: 78.18 },
  { name: "Shimla, Himachal", lat: 31.1, lon: 77.17 },
  { name: "Srinagar, Kashmir", lat: 34.08, lon: 74.8 },
  { name: "Ooty (Nilgiris), Tamil Nadu", lat: 11.41, lon: 76.7 },
  { name: "Munnar, Kerala", lat: 10.09, lon: 77.06 },
  { name: "Tawang, Arunachal", lat: 27.59, lon: 91.87 },
];

const SOWN = [15, 30, 45, 60, 75, 90, 120];

const POWER: { key: string; icon: string; label: string; slots: PowerSlot[] | null }[] = [
  { key: "any", icon: "🔌", label: "24h", slots: null },
  { key: "evening", icon: "🌇", label: "5–9 PM", slots: [{ start: "17:00", end: "21:00" }] },
  { key: "night", icon: "🌙", label: "10 PM–4 AM", slots: [{ start: "22:00", end: "04:00" }] },
  { key: "late", icon: "🌌", label: "12–6 AM", slots: [{ start: "00:00", end: "06:00" }] },
  { key: "day", icon: "☀️", label: "9 AM–5 PM", slots: [{ start: "09:00", end: "17:00" }] },
];

const PUMPS: { key: FieldSetup["pump"]; icon: string; label: string }[] = [
  { key: "electric", icon: "⚡", label: "Electric" },
  { key: "diesel", icon: "⛽", label: "Diesel" },
  { key: "solar", icon: "🔆", label: "Solar" },
  { key: "canal", icon: "🌊", label: "Canal" },
  { key: "none", icon: "🌧️", label: "Rain-fed" },
];

type Props = { lang: Lang; crops: Crop[]; initial?: FieldSetup; onDone: (f: FieldSetup) => void; onBack: () => void };

export default function FieldScreen({ lang, crops, initial, onDone, onBack }: Props) {
  const ui = lang.ui;
  const [place, setPlace] = useState(initial ? { name: initial.place, lat: initial.lat, lon: initial.lon } : PLACES[0]);
  const [crop, setCrop] = useState<Crop | undefined>(initial?.crop ?? crops.find((c) => c.id === "mustard"));
  const [sown, setSown] = useState<number | null>(initial?.sownDaysAgo ?? 60);
  const [power, setPower] = useState(initial ? POWER.find((p) => JSON.stringify(p.slots) === JSON.stringify(initial.power))?.key ?? "any" : "night");
  const [pump, setPump] = useState<FieldSetup["pump"]>(initial?.pump ?? "electric");
  const [name, setName] = useState(initial?.name ?? "");
  const [locating, setLocating] = useState(false);
  const [gpsError, setGpsError] = useState<string | null>(null);

  async function useGps() {
    setLocating(true);
    setGpsError(null);
    try {
      const perm = await Location.requestForegroundPermissionsAsync();
      if (perm.status !== "granted") throw new Error("Location permission denied");
      const pos = await Location.getCurrentPositionAsync({});
      setPlace({ name: "📍 GPS", lat: +pos.coords.latitude.toFixed(3), lon: +pos.coords.longitude.toFixed(3) });
    } catch (e) {
      setGpsError(e instanceof Error ? e.message : String(e));
    } finally {
      setLocating(false);
    }
  }

  return (
    <ScrollView contentContainerStyle={styles.wrap}>
      <Pressable onPress={onBack} accessibilityRole="button"><Text style={styles.back}>← 🗣️ {lang.native}</Text></Pressable>
      <Text style={styles.h1}>🧑‍🌾 {ui.my_field}</Text>

      <Section icon="📍">
        <View style={styles.row}>
          <Chip active={place.name === "📍 GPS"} onPress={useGps} icon={locating ? "⏳" : "🛰️"} label="GPS" />
          {PLACES.map((p) => (
            <Chip key={p.name} active={place.name === p.name} onPress={() => setPlace(p)} label={p.name} />
          ))}
        </View>
        {locating && <ActivityIndicator />}
        {gpsError && <Text style={styles.error}>{gpsError}</Text>}
        <Text style={styles.hint}>{place.lat.toFixed(2)}°N, {place.lon.toFixed(2)}°E</Text>
      </Section>

      <Section icon="🌱" title={ui.crop}>
        <View style={styles.row}>
          {crops.map((c) => (
            <Pressable
              key={c.id}
              onPress={() => setCrop(c)}
              accessibilityRole="button"
              accessibilityLabel={c.name}
              style={[styles.cropTile, crop?.id === c.id && styles.active]}
            >
              <Text style={styles.cropIcon}>{c.icon}</Text>
              <Text style={styles.cropName} numberOfLines={2}>{c.name}</Text>
            </Pressable>
          ))}
        </View>
      </Section>

      <Section icon="📅" title={ui.sowing_date}>
        <View style={styles.row}>
          {SOWN.map((d) => (
            <Chip key={d} active={sown === d} onPress={() => setSown(d)} icon="🌱" label={`${d}`} />
          ))}
          <Chip active={sown === null} onPress={() => setSown(null)} icon="❓" label="" />
        </View>
      </Section>

      <Section icon="🔌" title={ui.power_hours}>
        <View style={styles.row}>
          {POWER.map((p) => (
            <Chip key={p.key} active={power === p.key} onPress={() => setPower(p.key)} icon={p.icon} label={p.label} />
          ))}
        </View>
        <View style={styles.row}>
          {PUMPS.map((p) => (
            <Chip key={p.key} active={pump === p.key} onPress={() => setPump(p.key)} icon={p.icon} label={p.label} />
          ))}
        </View>
      </Section>

      <Section icon="🙂">
        <TextInput value={name} onChangeText={setName} placeholder="Name / नाम" style={styles.input} />
      </Section>

      <Pressable
        disabled={!crop}
        accessibilityRole="button"
        style={({ pressed }) => [styles.cta, (!crop || pressed) && { opacity: 0.7 }]}
        onPress={() =>
          crop &&
          onDone({
            place: place.name, lat: place.lat, lon: place.lon, crop, sownDaysAgo: sown,
            power: POWER.find((p) => p.key === power)?.slots ?? null, pump, name: name.trim(),
          })
        }
      >
        <Text style={styles.ctaText}>🌙 {ui.check}</Text>
      </Pressable>
    </ScrollView>
  );
}

function Section({ icon, title, children }: { icon: string; title?: string; children: React.ReactNode }) {
  return (
    <View style={styles.section}>
      <Text style={styles.h2}>{icon} {title ?? ""}</Text>
      {children}
    </View>
  );
}

function Chip({ active, onPress, icon, label }: { active: boolean; onPress: () => void; icon?: string; label: string }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label} style={[styles.chip, active && styles.active]}>
      <Text style={styles.chipText}>{icon ? `${icon} ` : ""}{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 16, gap: 14, maxWidth: 820, alignSelf: "center", width: "100%" },
  back: { fontSize: 16, color: colors.brand, paddingVertical: 6 },
  h1: { fontSize: 26, fontWeight: "800", color: colors.ink },
  h2: { fontSize: 18, fontWeight: "700", color: colors.ink, marginBottom: 8 },
  section: { backgroundColor: colors.card, borderRadius: 16, padding: 14, borderWidth: 1, borderColor: colors.line },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 6 },
  chip: { paddingVertical: 10, paddingHorizontal: 14, borderRadius: 999, borderWidth: 2, borderColor: colors.line, backgroundColor: "#FFFDF9" },
  chipText: { fontSize: 15, color: colors.ink },
  active: { borderColor: colors.brand, backgroundColor: "#E6EEF6" },
  cropTile: { width: 92, height: 92, borderRadius: 14, borderWidth: 2, borderColor: colors.line, alignItems: "center", justifyContent: "center", padding: 4, backgroundColor: "#FFFDF9" },
  cropIcon: { fontSize: 32 },
  cropName: { fontSize: 12, textAlign: "center", color: colors.ink },
  hint: { fontSize: 12, color: colors.muted },
  error: { color: colors.red },
  input: { borderWidth: 2, borderColor: colors.line, borderRadius: 12, padding: 12, fontSize: 18, backgroundColor: "#FFFDF9" },
  cta: { backgroundColor: colors.brand, borderRadius: 18, paddingVertical: 18, alignItems: "center", marginBottom: 40 },
  ctaText: { color: "white", fontSize: 22, fontWeight: "800" },
});
