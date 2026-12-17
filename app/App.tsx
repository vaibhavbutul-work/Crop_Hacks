import { StatusBar } from "expo-status-bar";
import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, SafeAreaView, StyleSheet, Text, View } from "react-native";

import { API_URL, getAdvisory, getCrops, getLanguages, getReplay, type AdvisoryResponse, type Crop, type FieldInput, type Lang } from "./src/api";
import DamageScreen from "./src/screens/DamageScreen";
import FieldScreen, { type FieldSetup } from "./src/screens/FieldScreen";
import HomeScreen from "./src/screens/HomeScreen";
import LanguageScreen from "./src/screens/LanguageScreen";
import SmokeScreen, { type SmokePrefill } from "./src/screens/SmokeScreen";
import TonightScreen, { type Mode } from "./src/screens/TonightScreen";
import VolunteerScreen from "./src/screens/VolunteerScreen";
import { colors } from "./src/theme";

// Replay: a real cold-wave night (ERA5 reanalysis) used for demos when no frost is forecast.
const REPLAY_NIGHT = "2023-01-15";
const LEARNED_CORRECTION_C = 1.5;

type Screen = "language" | "home" | "field" | "tonight" | "volunteer" | "smoke" | "damage";
const DEFAULT_PLACE = { name: "Sikar", lat: 27.61, lon: 75.14 };

function isoDaysBefore(night: string, days: number) {
  const d = new Date(`${night}T12:00:00`);
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

function tonightIso() {
  const now = new Date();
  if (now.getHours() < 9) now.setDate(now.getDate() - 1);
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

export default function App() {
  const [screen, setScreen] = useState<Screen>("language");
  const [languages, setLanguages] = useState<Lang[]>([]);
  const [lang, setLang] = useState<Lang | null>(null);
  const [crops, setCrops] = useState<Crop[]>([]);
  const [field, setField] = useState<FieldSetup | null>(null);
  const [mode, setMode] = useState<Mode>({ replay: false, learned: false });
  const [data, setData] = useState<AdvisoryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [bootError, setBootError] = useState<string | null>(null);
  const [smokePrefill, setSmokePrefill] = useState<SmokePrefill>(null);

  const boot = useCallback(() => {
    setBootError(null);
    getLanguages().then(setLanguages).catch((e) => setBootError(String(e?.message ?? e)));
  }, []);
  useEffect(boot, [boot]);

  useEffect(() => {
    if (lang) getCrops(lang.code).then(setCrops).catch((e) => setBootError(String(e?.message ?? e)));
  }, [lang]);

  const load = useCallback(async () => {
    if (!field || !lang) return;
    const night = mode.replay ? REPLAY_NIGHT : tonightIso();
    const input: FieldInput = {
      lat: field.lat,
      lon: field.lon,
      crop: field.crop.id,
      sowing_date: field.sownDaysAgo == null ? null : isoDaysBefore(night, field.sownDaysAgo),
      pump: field.pump,
      power_slots: field.power,
      // Live: the server uses what this village's morning answers taught it. Replay demo: an example correction, or none.
      correction_c: mode.replay ? (mode.learned ? LEARNED_CORRECTION_C : 0) : undefined,
      lang: lang.code,
      name: field.name || undefined,
    };
    setLoading(true);
    setError(null);
    try {
      setData(mode.replay ? await getReplay({ ...input, date: REPLAY_NIGHT }) : await getAdvisory(input));
    } catch (e) {
      setData(null);
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [field, lang, mode]);

  useEffect(() => {
    if (screen === "tonight") void load();
  }, [screen, load]);

  const startPlace = field ? { name: field.place, lat: field.lat, lon: field.lon } : DEFAULT_PLACE;
  let body: React.ReactNode;
  const spinner = <View style={styles.center}><ActivityIndicator size="large" color={colors.primary} /></View>;
  if (bootError) {
    body = (
      <View style={styles.center}>
        <Text style={styles.err}>Could not reach the server: {bootError}</Text>
        <Text style={styles.hint}>API: {API_URL}</Text>
        <Pressable style={styles.retry} onPress={boot} accessibilityRole="button"><Text style={styles.retryText}>Try again</Text></Pressable>
      </View>
    );
  } else if (!languages.length) {
    body = spinner;
  } else if (screen === "language" || !lang) {
    body = <LanguageScreen languages={languages} current={lang?.code} onPick={(l) => { setLang(l); setScreen("home"); }} />;
  } else if (!crops.length) {
    body = spinner;
  } else if (screen === "home") {
    body = <HomeScreen lang={lang} onBack={() => setScreen("language")} onPick={(t) => { if (t === "smoke") setSmokePrefill(null); setScreen(t); }} />;
  } else if (screen === "volunteer") {
    body = <VolunteerScreen key={lang.code} lang={lang} languages={languages} crops={crops} startPlace={startPlace} onBack={() => setScreen("home")}
      onSmoke={(g) => { setSmokePrefill(g); setScreen("smoke"); }} />;
  } else if (screen === "smoke") {
    body = <SmokeScreen key={`${lang.code}-${smokePrefill?.code ?? ""}`} lang={lang} startPlace={startPlace} prefill={smokePrefill} onBack={() => setScreen("home")} />;
  } else if (screen === "damage") {
    body = <DamageScreen key={lang.code} lang={lang} crops={crops} startPlace={startPlace} startCrop={field?.crop} startName={field?.name}
      onBack={() => setScreen("home")} />;
  } else if (screen === "field") {
    body = crops.length ? (
      <FieldScreen key={lang.code} lang={lang} crops={crops} initial={field ?? undefined} onBack={() => setScreen("home")}
        onDone={(f) => { setField(f); setScreen("tonight"); }} />
    ) : spinner;
  } else {
    const cropName = crops.find((c) => c.id === field?.crop.id)?.name ?? field?.crop.name ?? "";
    body = (
      <TonightScreen lang={lang} place={field?.place ?? ""} lat={field?.lat ?? 0} lon={field?.lon ?? 0} cropId={field?.crop.id ?? ""} cropName={cropName} data={data} loading={loading} error={error}
        mode={mode} onMode={setMode} onEdit={() => setScreen("field")} onRetry={load} />
    );
  }

  return (
    <SafeAreaView style={styles.root}>
      <StatusBar style="dark" />
      {body}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  center: { flex: 1, alignItems: "center", justifyContent: "center", gap: 12, padding: 24 },
  err: { color: colors.danger, fontSize: 16, textAlign: "center" },
  hint: { color: colors.muted },
  retry: { paddingVertical: 10, paddingHorizontal: 18, borderRadius: 12, borderWidth: 1, borderColor: colors.primary },
  retryText: { color: colors.primary, fontWeight: "600", fontSize: 16 },
});
