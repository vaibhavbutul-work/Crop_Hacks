// Place card shared by every screen that needs a location: GPS, a confirmable rough guess, and village search.
import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";

import { getApproximate, searchPlaces, type Approximate, type Lang, type Place } from "./api";
import { getPosition, GPS_HELP } from "./location";
import { colors, radius } from "./theme";
import { Card, Icon, Label } from "./ui";

export type PickedPlace = { name: string; lat: number; lon: number };

type Props = {
  lang: Lang;
  place: PickedPlace;
  onPlace: (p: PickedPlace) => void;
  title?: string;        // place line override, e.g. "village, district, state" once the region is known
  meta?: string;         // extra info after the coordinates (elevation)
  busy?: boolean;
};

export default function PlacePicker({ lang, place, onPlace, title, meta, busy }: Props) {
  const ui = lang.ui;
  const [locating, setLocating] = useState(false);
  const [gpsMsg, setGpsMsg] = useState<string | null>(null);
  const [gpsDetail, setGpsDetail] = useState<string | null>(null);
  const [approx, setApprox] = useState<Approximate | null>(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Place[]>([]);
  const [searching, setSearching] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (timer.current) clearTimeout(timer.current);
    if (query.trim().length < 2) { setResults([]); return; }
    timer.current = setTimeout(() => {
      setSearching(true);
      searchPlaces(query, lang.code).then(setResults).catch(() => setResults([])).finally(() => setSearching(false));
    }, 350);
  }, [query, lang.code]);

  function clearNotices() {
    setApprox(null);
    setGpsMsg(null);
    setGpsDetail(null);
  }

  async function useGps() {
    setLocating(true);
    clearNotices();
    const r = await getPosition();
    if (r.ok) {
      setLocating(false);
      onPlace({ name: ui.use_location, lat: +r.lat.toFixed(3), lon: +r.lon.toFixed(3) });
      return;
    }
    setGpsMsg(GPS_HELP[r.reason]);
    setGpsDetail(r.detail ?? null);
    // Offer (never auto-apply) a city-level guess from the internet connection.
    setApprox(await getApproximate().catch(() => null));
    setLocating(false);
  }

  return (
    <Card>
      <Label icon="map-marker-outline">{ui.find_place}</Label>
      <View style={s.placeNow}>
        <Icon name="map-marker" size={22} color={colors.primary} />
        <View style={{ flex: 1 }}>
          <Text style={s.placeName}>{title ?? place.name}</Text>
          <Text style={s.placeMeta}>
            {place.lat.toFixed(3)}°N, {place.lon.toFixed(3)}°E{meta ? ` · ${meta}` : ""}
          </Text>
        </View>
        {busy && <ActivityIndicator color={colors.primary} />}
      </View>
      <Pressable onPress={useGps} accessibilityRole="button" style={({ pressed }) => [s.gpsBtn, pressed && { opacity: 0.85 }]}>
        {locating ? <ActivityIndicator color={colors.primary} /> : <Icon name="crosshairs-gps" size={20} color={colors.primary} />}
        <Text style={s.gpsText}>{ui.use_location}</Text>
      </Pressable>
      {gpsMsg && (
        <View style={s.notice}>
          <Icon name="information-outline" size={18} color={colors.caution} />
          <View style={{ flex: 1 }}>
            <Text style={s.noticeText}>{gpsMsg}</Text>
            {gpsDetail && <Text style={s.noticeDetail}>{gpsDetail}</Text>}
          </View>
        </View>
      )}
      {approx && (
        <View style={s.approx}>
          <Icon name="map-marker-question-outline" size={22} color={colors.primary} />
          <View style={{ flex: 1 }}>
            <Text style={s.approxTitle}>Near {[approx.city, approx.state].filter(Boolean).join(", ")}?</Text>
            <Text style={s.approxSub}>Rough guess from your internet connection. It can be far off, so please confirm.</Text>
          </View>
          <Pressable
            accessibilityRole="button"
            style={({ pressed }) => [s.approxBtn, pressed && { opacity: 0.85 }]}
            onPress={() => {
              onPlace({ name: approx.city ?? ui.use_location, lat: approx.lat, lon: approx.lon });
              clearNotices();
            }}
          >
            <Text style={s.approxBtnText}>{ui.yes}</Text>
          </Pressable>
        </View>
      )}
      <View style={s.searchBox}>
        <Icon name="magnify" size={20} color={colors.muted} />
        <TextInput value={query} onChangeText={setQuery} placeholder={ui.find_place} placeholderTextColor={colors.faint} style={s.searchInput} />
        {searching && <ActivityIndicator color={colors.muted} />}
      </View>
      {results.map((p) => (
        <Pressable
          key={`${p.lat},${p.lon}`}
          style={({ pressed }) => [s.result, pressed && { backgroundColor: colors.surfaceAlt }]}
          onPress={() => {
            onPlace({ name: p.name, lat: p.lat, lon: p.lon });
            setQuery("");
            setResults([]);
            clearNotices();
          }}
        >
          <Text style={s.resultName}>{p.name}</Text>
          <Text style={s.resultMeta}>{[p.district, p.state].filter(Boolean).join(", ")}</Text>
        </Pressable>
      ))}
    </Card>
  );
}

const s = StyleSheet.create({
  placeNow: { flexDirection: "row", alignItems: "center", gap: 10 },
  placeName: { fontSize: 18, fontWeight: "600", color: colors.ink },
  placeMeta: { fontSize: 13, color: colors.muted, marginTop: 2 },
  gpsBtn: {
    flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8, paddingVertical: 12,
    borderRadius: radius.md, borderWidth: 1, borderColor: colors.primary, backgroundColor: colors.primarySoft,
  },
  gpsText: { color: colors.primary, fontWeight: "600", fontSize: 16 },
  notice: { flexDirection: "row", gap: 8, padding: 10, borderRadius: radius.sm, backgroundColor: colors.cautionSoft },
  noticeText: { flex: 1, color: colors.ink, fontSize: 14, lineHeight: 20 },
  noticeDetail: { fontSize: 12, color: colors.muted, marginTop: 4 },
  approx: {
    flexDirection: "row", alignItems: "center", gap: 10, padding: 12, borderRadius: radius.md,
    borderWidth: 1, borderColor: colors.primary, backgroundColor: colors.surface,
  },
  approxTitle: { fontSize: 15, fontWeight: "600", color: colors.ink },
  approxSub: { fontSize: 12, color: colors.muted, marginTop: 2 },
  approxBtn: { paddingVertical: 8, paddingHorizontal: 16, borderRadius: radius.sm, backgroundColor: colors.primary },
  approxBtnText: { color: "#fff", fontWeight: "700", fontSize: 15 },
  searchBox: {
    flexDirection: "row", alignItems: "center", gap: 8, borderWidth: 1, borderColor: colors.line,
    borderRadius: radius.md, paddingHorizontal: 12, backgroundColor: colors.surfaceAlt,
  },
  searchInput: { flex: 1, paddingVertical: 12, fontSize: 16, color: colors.ink },
  result: { paddingVertical: 10, paddingHorizontal: 8, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.line },
  resultName: { fontSize: 16, color: colors.ink, fontWeight: "500" },
  resultMeta: { fontSize: 13, color: colors.muted },
});
