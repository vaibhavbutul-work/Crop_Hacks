// Nuksaan ka Saboot: a dated frost-damage record with that night's weather attached, for the crop-loss survey.
import { useEffect, useMemo, useState } from "react";
import { ActivityIndicator, Image, Platform, ScrollView, StyleSheet, Text, View } from "react-native";

import { addDamagePhoto, createDamage, getDamage, getRegion, photoUrl, type Crop, type DamageRecord, type Lang } from "../api";
import { pickDamagePhoto } from "../photos";
import PlacePicker, { type PickedPlace } from "../PlacePicker";
import { remember } from "../share";
import { colors, radius } from "../theme";
import { Card, Chip, clock, CropPhoto, ErrorText, Header, Input, Label, PrimaryButton, SecondaryButton } from "../ui";

const DAMAGE = [10, 25, 50, 75, 100];
const AREAS = [0.5, 1, 2, 5];
const DEMO_NIGHT = "2023-01-15";

function isoDaysAgo(n: number) {
  const d = new Date();
  if (d.getHours() < 9) d.setDate(d.getDate() - 1);
  d.setDate(d.getDate() - n);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

type Props = { lang: Lang; crops: Crop[]; startPlace: PickedPlace; startCrop?: Crop; startName?: string; onBack: () => void };

export default function DamageScreen({ lang, crops, startPlace, startCrop, startName, onBack }: Props) {
  const ui = lang.ui;
  const [record, setRecord] = useState<DamageRecord | null>(null);
  const [loadingLast, setLoadingLast] = useState(() => Boolean(remember.get("damage")));

  useEffect(() => {
    const last = remember.get("damage");
    if (last) getDamage(last).then(setRecord).catch(() => remember.set("damage", null)).finally(() => setLoadingLast(false));
  }, []);

  return (
    <View style={{ flex: 1 }}>
      <Header onBack={onBack} right={<Text style={s.langTag}>{lang.native}</Text>} />
      <ScrollView contentContainerStyle={s.wrap} keyboardShouldPersistTaps="handled">
        {loadingLast ? <ActivityIndicator color={colors.primary} /> : record ? (
          <Report lang={lang} record={record} onChange={setRecord} onNew={() => { setRecord(null); remember.set("damage", null); }} />
        ) : (
          <>
            <Text style={s.h1}>{ui.damage_record}</Text>
            <DamageForm lang={lang} crops={crops} startPlace={startPlace} startCrop={startCrop} startName={startName}
              onSaved={(r) => { setRecord(r); remember.set("damage", r.id); }} />
          </>
        )}
      </ScrollView>
    </View>
  );
}

function DamageForm({ lang, crops, startPlace, startCrop, startName, onSaved }: {
  lang: Lang; crops: Crop[]; startPlace: PickedPlace; startCrop?: Crop; startName?: string; onSaved: (r: DamageRecord) => void;
}) {
  const ui = lang.ui;
  const [place, setPlace] = useState<PickedPlace>(startPlace);
  const [village, setVillage] = useState(startPlace.name.split(",")[0]);
  const [name, setName] = useState(startName ?? "");
  const [crop, setCrop] = useState<string | null>(startCrop?.id ?? null);
  const [local, setLocal] = useState<string[]>([]);
  const [area, setArea] = useState(1);
  const [damage, setDamage] = useState(25);
  const [night, setNight] = useState(isoDaysAgo(1));
  const [customNight, setCustomNight] = useState("");
  const [notes, setNotes] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    getRegion(place.lat, place.lon).then((r) => {
      setLocal(r.suggested_crops.slice(0, 8));
      setCrop((c) => c ?? r.suggested_crops[0] ?? null);
    }).catch(() => setLocal([]));
  }, [place.lat, place.lon]);

  const cropChoices = useMemo(() => {
    const ids = [...new Set([...(crop ? [crop] : []), ...local])];
    return ids.map((id) => crops.find((c) => c.id === id)).filter(Boolean) as Crop[];
  }, [crop, local, crops]);

  const nights = [
    { iso: isoDaysAgo(1), label: "Last night" },
    { iso: isoDaysAgo(2), label: "2 nights ago" },
    { iso: isoDaysAgo(3), label: "3 nights ago" },
    { iso: DEMO_NIGHT, label: "15 Jan 2023" },
  ];

  async function save() {
    if (!crop) return;
    const nightOf = customNight.trim() || night;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(nightOf)) { setErr("Date must look like 2026-12-15"); return; }
    setSaving(true);
    setErr(null);
    try {
      onSaved(await createDamage({
        name: name.trim(), village: village.trim(), lat: place.lat, lon: place.lon, crop, area_acres: area,
        damage_pct: damage, night_of: nightOf, notes: notes.trim() || undefined, lang: lang.code,
      }));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <Text style={s.lead}>
        Make a record the morning after frost. It carries that night's measured weather, so the Patwari can see
        the frost was real when the crop-loss survey (girdawari) comes.
      </Text>
      <PlacePicker lang={lang} place={place} onPlace={(p) => { setPlace(p); setVillage(p.name.split(",")[0]); }} />
      <Card>
        <Label icon="account-outline">{ui.name}</Label>
        <Input value={name} onChangeText={setName} placeholder="Ramesh" />
        <Label icon="home-group">{ui.village}</Label>
        <Input value={village} onChangeText={setVillage} placeholder="Palsana" />
      </Card>
      <Card>
        <Label icon="sprout-outline">{ui.crop}</Label>
        <View style={s.row}>
          {cropChoices.map((c) => <Chip key={c.id} label={c.name} active={crop === c.id} onPress={() => setCrop(c.id)} />)}
        </View>
        <Label icon="texture-box">{ui.area_acres}</Label>
        <View style={s.row}>
          {AREAS.map((a) => <Chip key={a} label={`${a}`} active={area === a} onPress={() => setArea(a)} />)}
        </View>
        <Label icon="leaf-off">{ui.damage}</Label>
        <View style={s.row}>
          {DAMAGE.map((d) => <Chip key={d} label={`${d}%`} active={damage === d} onPress={() => setDamage(d)} />)}
        </View>
      </Card>
      <Card>
        <Label icon="weather-night">{ui.night}</Label>
        <View style={s.row}>
          {nights.map((n) => <Chip key={n.iso} label={n.label} active={!customNight && night === n.iso} onPress={() => { setNight(n.iso); setCustomNight(""); }} />)}
        </View>
        <Input value={customNight} onChangeText={setCustomNight} placeholder="Other date: YYYY-MM-DD" />
        <Input value={notes} onChangeText={setNotes} placeholder="Notes (optional): leaves turned white, flowers fell…" multiline style={{ minHeight: 70 }} />
        <ErrorText>{err}</ErrorText>
        <PrimaryButton label={ui.save} icon="file-document-edit-outline" disabled={saving || !name.trim() || !village.trim() || !crop} onPress={save} />
        {saving && <ActivityIndicator color={colors.primary} />}
      </Card>
    </>
  );
}

function Report({ lang, record: r, onChange, onNew }: {
  lang: Lang; record: DamageRecord; onChange: (r: DamageRecord) => void; onNew: () => void;
}) {
  const ui = lang.ui;
  const [uploading, setUploading] = useState(false);
  const [photoErr, setPhotoErr] = useState<string | null>(null);

  async function addPhoto(source: "camera" | "library") {
    setPhotoErr(null);
    try {
      const ph = await pickDamagePhoto(source);
      if (!ph) return;
      setUploading(true);
      onChange(await addDamagePhoto(r.id, ph));
    } catch (e) {
      setPhotoErr((e as Error).message);
    } finally {
      setUploading(false);
    }
  }

  const L = r.labels;
  const E = r.labels_en;
  const ev = r.evidence;
  const rtl = r.rtl ? { writingDirection: "rtl" as const, textAlign: "right" as const } : null;
  const rows: [string, string][] = [
    ["record_id", r.id],
    ["name", r.name],
    ["village", `${r.village} (${r.lat.toFixed(3)}°N, ${r.lon.toFixed(3)}°E)`],
    ["crop", r.crop_name === r.crop_name_en ? r.crop_name : `${r.crop_name} / ${r.crop_name_en}`],
    ["area_acres", `${r.area_acres}`],
    ["damage", `${r.damage_pct}%`],
    ["night", r.night_of],
    ["min_temp", `${ev.min_air_c} °C air · about ${ev.min_leaf_c} °C at the leaf · ${clock(ev.coldest_at)}`],
    ["hours_below", `${ev.hours_below_2c} h (below 0 °C: ${ev.hours_below_0c} h)`],
    ["est_loss", `₹${r.estimated_loss_inr.toLocaleString("en-IN")}`],
    ["recorded_on", r.recorded_at.replace("T", " ").slice(0, 16)],
    ["weather_source", ev.source.startsWith("archive") ? "ERA5 reanalysis (Copernicus) via Open-Meteo" : "Open-Meteo forecast archive"],
  ];
  return (
    <>
      <View style={s.report}>
        <View style={s.reportHead}>
          <View style={{ flex: 1 }}>
            <Text style={[s.reportTitle, rtl]}>{L.report_title}</Text>
            {L.report_title !== E.report_title && <Text style={s.reportTitleEn}>{E.report_title}</Text>}
          </View>
          <CropPhoto id={r.crop} name={r.crop_name} size={84} />
        </View>
        {rows.map(([k, v]) => (
          <View key={k} style={s.reportRow}>
            <View style={{ width: 170 }}>
              <Text style={[s.reportKey, rtl]}>{L[k]}</Text>
              {L[k] !== E[k] && <Text style={s.reportKeyEn}>{E[k]}</Text>}
            </View>
            <Text style={s.reportVal} selectable>{v}</Text>
          </View>
        ))}
        {r.notes && <Text style={s.notes}>“{r.notes}”</Text>}
        {r.photos.length > 0 && (
          <View style={s.photoBlock}>
            <Text style={[s.reportKey, rtl]}>{L.photos ?? ui.photos}{(L.photos ?? ui.photos) !== "Photos" ? " / Photos" : ""}</Text>
            <View style={s.photoGrid}>
              {r.photos.map((ph, i) => (
                <View key={ph.id} style={s.photoItem}>
                  <Image source={{ uri: photoUrl(ph.url) }} style={s.photo} resizeMode="cover" accessibilityLabel={`Damage photo ${i + 1}`} />
                  <Text style={s.photoMeta}>
                    {i + 1}. {(ph.taken_at ?? ph.uploaded_at).replace("T", " ").slice(0, 16)}
                    {ph.lat != null && ph.lon != null ? ` · ${ph.lat.toFixed(4)}°N, ${ph.lon.toFixed(4)}°E` : ""}
                  </Text>
                </View>
              ))}
            </View>
          </View>
        )}
        <Text style={[s.reportNote, rtl]}>{L.report_note}</Text>
        {L.report_note !== E.report_note && <Text style={s.reportNoteEn}>{E.report_note}</Text>}
        <Text style={s.fine}>
          Weather cell {ev.cell} · crop stage {ev.stage.replace(/_/g, " ")} (damage below {ev.critical_c} °C) ·
          {ev.clear_and_calm ? " clear, calm night (radiation frost)" : " cloud or wind present"} · Paala Pehredaar
        </Text>
      </View>
      {r.photos.length < 6 && (
        <View>
          <Card>
            <Label icon="camera-outline">{ui.add_photo}</Label>
            <Text style={s.lead}>A clear photo of the burnt leaves, taken in your own field, makes the claim much stronger.</Text>
            <View style={s.row}>
              {Platform.OS !== "web" && <PrimaryButton label="Camera" icon="camera-outline" disabled={uploading} onPress={() => addPhoto("camera")} />}
              <SecondaryButton label={Platform.OS === "web" ? ui.add_photo : "Gallery"} icon="image-outline" disabled={uploading} onPress={() => addPhoto("library")} />
            </View>
            {uploading && <ActivityIndicator color={colors.primary} />}
            <ErrorText>{photoErr}</ErrorText>
          </Card>
        </View>
      )}
      <View style={s.row}>
        {Platform.OS === "web" && <PrimaryButton label="Print / save PDF" icon="printer-outline" onPress={() => window.print()} />}
        <SecondaryButton label="New record" icon="plus" onPress={onNew} />
      </View>
    </>
  );
}

const s = StyleSheet.create({
  wrap: { padding: 16, gap: 12, maxWidth: 820, alignSelf: "center", width: "100%", paddingBottom: 48 },
  langTag: { fontSize: 14, color: colors.muted },
  h1: { fontSize: 26, fontWeight: "700", color: colors.ink },
  lead: { fontSize: 15, color: colors.muted, lineHeight: 22 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8, alignItems: "center" },
  report: { backgroundColor: "#fff", borderRadius: radius.md, borderWidth: 1, borderColor: colors.line, padding: 20, gap: 2 },
  reportHead: { flexDirection: "row", alignItems: "center", gap: 12, paddingBottom: 12, marginBottom: 6, borderBottomWidth: 2, borderBottomColor: colors.ink },
  reportTitle: { fontSize: 24, fontWeight: "700", color: colors.ink },
  reportTitleEn: { fontSize: 15, color: colors.muted, marginTop: 2 },
  reportRow: { flexDirection: "row", gap: 12, paddingVertical: 8, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.line },
  reportKey: { fontSize: 15, fontWeight: "600", color: colors.ink },
  reportKeyEn: { fontSize: 12, color: colors.muted },
  reportVal: { flex: 1, fontSize: 15, color: colors.ink },
  notes: { fontSize: 15, fontStyle: "italic", color: colors.ink, paddingVertical: 10 },
  reportNote: { fontSize: 15, color: colors.ink, marginTop: 12, lineHeight: 22, fontWeight: "600" },
  reportNoteEn: { fontSize: 13, color: colors.muted, marginTop: 2 },
  fine: { fontSize: 11, color: colors.faint, marginTop: 12 },
  photoBlock: { paddingVertical: 10, gap: 8 },
  photoGrid: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  photoItem: { width: 240, gap: 4 },
  photo: { width: 240, height: 180, borderRadius: radius.sm, backgroundColor: colors.line },
  photoMeta: { fontSize: 12, color: colors.muted },
});
