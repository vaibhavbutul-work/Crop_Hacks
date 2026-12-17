import { useEffect, useMemo, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";

import { getRegion, type Crop, type FieldInput, type Lang, type PowerSlot, type Region } from "../api";
import PlacePicker from "../PlacePicker";
import { colors, radius } from "../theme";
import { Card, Chip, CropPhoto, Header, Icon, Label, PrimaryButton, type IconName } from "../ui";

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

const DEFAULT_PLACE = { name: "Sikar", lat: 27.61, lon: 75.14 };
const SOWN = [15, 30, 45, 60, 75, 90, 120];
const POWER: { key: string; icon: IconName; label?: string; slots: PowerSlot[] | null }[] = [
  { key: "any", icon: "power-plug-outline", slots: null },
  { key: "evening", icon: "weather-sunset", label: "5–9 PM", slots: [{ start: "17:00", end: "21:00" }] },
  { key: "night", icon: "weather-night", label: "10 PM–4 AM", slots: [{ start: "22:00", end: "04:00" }] },
  { key: "late", icon: "moon-waning-crescent", label: "12–6 AM", slots: [{ start: "00:00", end: "06:00" }] },
  { key: "day", icon: "white-balance-sunny", label: "9 AM–5 PM", slots: [{ start: "09:00", end: "17:00" }] },
];
const PUMPS: { key: FieldSetup["pump"]; icon: IconName }[] = [
  { key: "electric", icon: "flash-outline" },
  { key: "diesel", icon: "gas-station-outline" },
  { key: "solar", icon: "solar-power" },
  { key: "canal", icon: "waves" },
  { key: "none", icon: "weather-pouring" },
];

type Props = { lang: Lang; crops: Crop[]; initial?: FieldSetup; onDone: (f: FieldSetup) => void; onBack: () => void };

export default function FieldScreen({ lang, crops, initial, onDone, onBack }: Props) {
  const ui = lang.ui;
  const [place, setPlace] = useState(initial ? { name: initial.place, lat: initial.lat, lon: initial.lon } : DEFAULT_PLACE);
  const [region, setRegion] = useState<Region | null>(null);
  const [crop, setCrop] = useState<Crop | undefined>(initial?.crop);
  const [userPickedCrop, setUserPickedCrop] = useState(Boolean(initial));
  const [sown, setSown] = useState<number | null>(initial?.sownDaysAgo ?? 60);
  const [power, setPower] = useState(
    initial ? POWER.find((p) => JSON.stringify(p.slots) === JSON.stringify(initial.power))?.key ?? "any" : "night",
  );
  const [pump, setPump] = useState<FieldSetup["pump"]>(initial?.pump ?? "electric");
  const [name, setName] = useState(initial?.name ?? "");

  const [cropQuery, setCropQuery] = useState("");
  const [showAll, setShowAll] = useState(false);

  // Region (state, elevation, usual crops) follows the chosen place.
  useEffect(() => {
    let alive = true;
    setRegion(null);
    getRegion(place.lat, place.lon)
      .then((r) => {
        if (!alive) return;
        setRegion(r);
        if (!userPickedCrop) setCrop(crops.find((c) => c.id === r.suggested_crops[0]) ?? crops[0]);
      })
      .catch(() => alive && setRegion(null));
    return () => { alive = false; };
  }, [place.lat, place.lon]); // eslint-disable-line react-hooks/exhaustive-deps

  const suggested = useMemo(
    () =>
      (region?.crop_data?.crops ?? [])
        .map((s) => ({ crop: crops.find((c) => c.id === s.id), ha: s.ha }))
        .filter((x): x is { crop: Crop; ha: number | null } => Boolean(x.crop)),
    [region, crops],
  );
  const data = region?.crop_data;
  const sourceLine = data
    ? data.scope === "curated"
      ? "Common crops for this area (curated list)"
      : `Area sown, ${data.scope === "district" ? `${data.matched_district} district` : region?.state}, ${data.season} season · ` +
        `Govt. of India crop statistics (DES) ${data.years?.[0] ?? ""} to ${data.years?.[1] ?? ""}` +
        (region?.hill ? " · hill orchards & plantations added first" : "")
    : null;
  const filtered = useMemo(() => {
    const q = cropQuery.trim().toLowerCase();
    return q ? crops.filter((c) => c.name.toLowerCase().includes(q) || c.id.includes(q)) : crops;
  }, [crops, cropQuery]);

  const placeLine = region
    ? [region.place && place.name === ui.use_location ? region.place : place.name, region.district, region.state]
        .flatMap((v) => (v ? v.split(",").map((p) => p.trim()) : []))
        .filter((v, i, a) => v && a.findIndex((x) => x.toLowerCase() === v.toLowerCase()) === i)
        .join(", ")
    : place.name;

  const pick = (c: Crop) => { setCrop(c); setUserPickedCrop(true); };

  return (
    <View style={{ flex: 1 }}>
      <Header onBack={onBack} right={<Text style={styles.langTag}>{lang.native}</Text>} />
      <ScrollView contentContainerStyle={styles.wrap} keyboardShouldPersistTaps="handled">
        <Text style={styles.h1}>{ui.my_field}</Text>

        <PlacePicker
          lang={lang}
          place={place}
          title={placeLine}
          meta={region?.elevation != null ? `${Math.round(region.elevation)} m` : undefined}
          busy={!region}
          onPlace={(p) => { setPlace(p); setUserPickedCrop(false); }}
        />

        <Card>
          <Label icon="sprout-outline">{region ? `${ui.crops_here} · ${region.state}` : ui.crop}</Label>
          {sourceLine && <Text style={styles.sourceLine}>{sourceLine}</Text>}
          <View style={styles.cropGrid}>
            {!region && <ActivityIndicator color={colors.primary} />}
            {suggested.map(({ crop: c, ha }) => (
              <CropTile key={c.id} crop={c} ha={ha} active={crop?.id === c.id} onPress={() => pick(c)} />
            ))}
          </View>
          <Pressable onPress={() => setShowAll((v) => !v)} style={styles.moreBtn} accessibilityRole="button">
            <Text style={styles.moreText}>{ui.all_crops} ({crops.length})</Text>
            <Icon name={showAll ? "chevron-up" : "chevron-down"} size={20} color={colors.primary} />
          </Pressable>
          {showAll && (
            <>
              <View style={styles.searchBox}>
                <Icon name="magnify" size={20} color={colors.muted} />
                <TextInput value={cropQuery} onChangeText={setCropQuery} placeholder={ui.search_crops} placeholderTextColor={colors.faint} style={styles.searchInput} />
              </View>
              <View style={styles.cropGrid}>
                {filtered.map((c) => <CropTile key={c.id} crop={c} active={crop?.id === c.id} onPress={() => pick(c)} />)}
              </View>
            </>
          )}
        </Card>

        <Card>
          <Label icon="calendar-blank-outline">{ui.sowing_date} · {ui.days_sown}</Label>
          <View style={styles.row}>
            {SOWN.map((d) => <Chip key={d} label={`${d}`} active={sown === d} onPress={() => setSown(d)} />)}
            <Chip label="?" active={sown === null} onPress={() => setSown(null)} />
          </View>
        </Card>

        <Card>
          <Label icon="transmission-tower">{ui.power_hours}</Label>
          <View style={styles.row}>
            {POWER.map((p) => (
              <Chip key={p.key} icon={p.icon} label={p.label ?? ui.any_time} active={power === p.key} onPress={() => setPower(p.key)} />
            ))}
          </View>
          <View style={styles.row}>
            {PUMPS.map((p) => (
              <Chip key={p.key} icon={p.icon} label={ui[`pump_${p.key}`]} active={pump === p.key} onPress={() => setPump(p.key)} />
            ))}
          </View>
        </Card>

        <Card>
          <Label icon="account-outline">Name / नाम</Label>
          <TextInput value={name} onChangeText={setName} placeholder="Suresh" placeholderTextColor={colors.faint} style={styles.input} />
        </Card>

        <PrimaryButton
          icon="weather-night"
          label={ui.check}
          disabled={!crop}
          onPress={() =>
            crop &&
            onDone({
              place: placeLine, lat: place.lat, lon: place.lon, crop, sownDaysAgo: sown,
              power: POWER.find((p) => p.key === power)?.slots ?? null, pump, name: name.trim(),
            })
          }
        />
        <View style={{ height: 32 }} />
      </ScrollView>
    </View>
  );
}

function formatHa(ha: number) {
  if (ha >= 100000) return `${(ha / 100000).toFixed(1)} lakh ha`;
  if (ha >= 1000) return `${Math.round(ha / 1000)}k ha`;
  return `${ha} ha`;
}

function CropTile({ crop, ha, active, onPress }: { crop: Crop; ha?: number | null; active: boolean; onPress: () => void }) {
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={crop.name}
      accessibilityState={{ selected: active }}
      style={({ pressed }) => [styles.tile, active && styles.tileActive, pressed && { opacity: 0.85 }]}
    >
      <CropPhoto id={crop.id} name={crop.name} size={104} />
      <Text style={[styles.tileName, active && { color: colors.primary, fontWeight: "700" }]} numberOfLines={1}>{crop.name}</Text>
      {ha ? <Text style={styles.tileHa}>{formatHa(ha)}</Text> : null}
      {active && (
        <View style={styles.check}><Icon name="check" size={14} color="#fff" /></View>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 16, gap: 14, maxWidth: 820, alignSelf: "center", width: "100%" },
  langTag: { fontSize: 14, color: colors.muted },
  h1: { fontSize: 26, fontWeight: "700", color: colors.ink },
  searchBox: {
    flexDirection: "row", alignItems: "center", gap: 8, borderWidth: 1, borderColor: colors.line,
    borderRadius: radius.md, paddingHorizontal: 12, backgroundColor: colors.surfaceAlt,
  },
  searchInput: { flex: 1, paddingVertical: 12, fontSize: 16, color: colors.ink },
  cropGrid: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  tile: { width: 116, padding: 6, borderRadius: radius.md, borderWidth: 1, borderColor: colors.line, backgroundColor: colors.surface, gap: 6 },
  tileActive: { borderColor: colors.primary, borderWidth: 2, padding: 5, backgroundColor: colors.primarySoft },
  tileName: { fontSize: 14, color: colors.ink, textAlign: "center" },
  tileHa: { fontSize: 11, color: colors.muted, textAlign: "center", marginTop: -4 },
  sourceLine: { fontSize: 12, color: colors.muted, lineHeight: 17 },
  check: {
    position: "absolute", top: 10, right: 10, width: 22, height: 22, borderRadius: 11,
    backgroundColor: colors.primary, alignItems: "center", justifyContent: "center",
  },
  moreBtn: { flexDirection: "row", alignItems: "center", gap: 4, alignSelf: "flex-start", paddingVertical: 4 },
  moreText: { color: colors.primary, fontWeight: "600", fontSize: 15 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  input: {
    borderWidth: 1, borderColor: colors.line, borderRadius: radius.md, padding: 12, fontSize: 17,
    backgroundColor: colors.surfaceAlt, color: colors.ink,
  },
});
