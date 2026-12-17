// Saanjha Dhuaan: the whole village lights smoke at the same hour, so the smoke blanket covers every field.
import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Platform, Pressable, ScrollView, Share, StyleSheet, Text, View } from "react-native";

import { createSmoke, getSmoke, joinSmoke, setSmokeTime, type Lang, type SmokeBoard } from "../api";
import PlacePicker, { type PickedPlace } from "../PlacePicker";
import { remember } from "../share";
import { colors, radius } from "../theme";
import { Card, Chip, clock, ErrorText, Header, hhmmLabel, Icon, Input, Label, PrimaryButton, SecondaryButton } from "../ui";

export type SmokePrefill = { code: string; village: string; lat: number; lon: number } | null;

type Props = { lang: Lang; startPlace: PickedPlace; prefill: SmokePrefill; onBack: () => void };

function shift(hhmm: string, minutes: number) {
  const [h, m] = hhmm.split(":").map(Number);
  const t = (((h * 60 + m + minutes) % 1440) + 1440) % 1440;
  return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
}

export default function SmokeScreen({ lang, startPlace, prefill, onBack }: Props) {
  const ui = lang.ui;
  const [code, setCode] = useState<string | null>(() => (prefill ? null : remember.get("smoke")));
  const [board, setBoard] = useState<SmokeBoard | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (c: string) => {
    try {
      const b = await getSmoke(c);
      setBoard(b);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
      setBoard(null);
      setCode(null);
      remember.set("smoke", null);
    }
  }, []);

  useEffect(() => {
    if (!code) return;
    void refresh(code);
    const t = setInterval(() => void refresh(code), 15000); // others confirm from their phones
    return () => clearInterval(t);
  }, [code, refresh]);

  const opened = (b: SmokeBoard) => {
    setBoard(b);
    setCode(b.code);
    remember.set("smoke", b.code);
  };

  return (
    <View style={{ flex: 1 }}>
      <Header onBack={onBack} right={<Text style={s.langTag}>{lang.native}</Text>} />
      <ScrollView contentContainerStyle={s.wrap} keyboardShouldPersistTaps="handled">
        <Text style={s.h1}>{ui.smoke_night}</Text>
        {code && !board && !error && <ActivityIndicator color={colors.primary} />}
        {!code && <StartSmoke lang={lang} startPlace={startPlace} prefill={prefill} error={error} onOpened={opened} onOpenCode={(c) => setCode(c)} />}
        {board && <Board lang={lang} board={board} onBoard={setBoard}
          onLeave={() => { setBoard(null); setCode(null); remember.set("smoke", null); }} />}
      </ScrollView>
    </View>
  );
}

function StartSmoke({ lang, startPlace, prefill, error, onOpened, onOpenCode }: {
  lang: Lang; startPlace: PickedPlace; prefill: SmokePrefill; error: string | null;
  onOpened: (b: SmokeBoard) => void; onOpenCode: (code: string) => void;
}) {
  const ui = lang.ui;
  const [place, setPlace] = useState<PickedPlace>(prefill ? { name: prefill.village, lat: prefill.lat, lon: prefill.lon } : startPlace);
  const [village, setVillage] = useState(prefill?.village ?? startPlace.name.split(",")[0]);
  const [organiser, setOrganiser] = useState("");
  const [joinCode, setJoinCode] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function create() {
    setSaving(true);
    setErr(null);
    try {
      onOpened(await createSmoke({
        village: village.trim(), organiser: organiser.trim(), lat: place.lat, lon: place.lon, lang: lang.code,
        group_code: prefill?.code ?? null,
      }));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <View style={s.why}>
        <Icon name="weather-fog" size={28} color={colors.primary} />
        <Text style={s.whyText}>
          Smoke from one field drifts away. When the whole village lights smoke at the same hour, it stays over all the
          fields like a blanket and keeps the frost off. Set one time, and everyone confirms.
        </Text>
      </View>
      {!prefill && <PlacePicker lang={lang} place={place} onPlace={(p) => { setPlace(p); setVillage(p.name.split(",")[0]); }} />}
      <Card>
        <Label icon="home-group">{ui.village}</Label>
        <Input value={village} onChangeText={setVillage} placeholder="Palsana" />
        <Label icon="account-outline">{ui.name}</Label>
        <Input value={organiser} onChangeText={setOrganiser} placeholder="Sunita" />
        <Text style={s.muted}>The start time is set 90 minutes before tonight's coldest hour. You can change it next.</Text>
        <ErrorText>{err}</ErrorText>
        <PrimaryButton label={ui.smoke_night} icon="weather-fog" disabled={saving || !village.trim() || !organiser.trim()} onPress={create} />
      </Card>
      <Card>
        <Label icon="key-outline">Smoke night code</Label>
        <View style={s.row}>
          <Input value={joinCode} onChangeText={(t) => setJoinCode(t.toUpperCase())} placeholder="KM7Q2P" autoCapitalize="characters" style={{ flex: 1 }} />
          <SecondaryButton label="Open" icon="arrow-right" disabled={joinCode.trim().length < 4} onPress={() => onOpenCode(joinCode.trim())} />
        </View>
        <ErrorText>{error}</ErrorText>
      </Card>
    </>
  );
}

function Board({ lang, board, onBoard, onLeave }: { lang: Lang; board: SmokeBoard; onBoard: (b: SmokeBoard) => void; onLeave: () => void }) {
  const ui = lang.ui;
  const [name, setName] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [shared, setShared] = useState<string | null>(null);

  async function join() {
    setSaving(true);
    setErr(null);
    try {
      onBoard(await joinSmoke(board.code, name.trim()));
      setName("");
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function changeTime(t: string) {
    try {
      onBoard(await setSmokeTime(board.code, t));
    } catch (e) {
      setErr((e as Error).message);
    }
  }

  async function share() {
    const text = `${ui.smoke_night}: ${board.village}, ${board.night_of}. ${ui.start_time} ${hhmmLabel(board.start_time)}. Code ${board.code}`;
    if (Platform.OS === "web") {
      const nav = navigator as Navigator;
      if (nav.share) {
        try { await nav.share({ text }); return; } catch { /* cancelled */ }
      }
      await nav.clipboard?.writeText(text);
      setShared("Copied. Paste it in the village WhatsApp group.");
    } else {
      await Share.share({ message: text });
    }
  }

  const sug = board.suggestion;
  return (
    <>
      <View style={s.timeCard}>
        <Text style={s.timeLabel}>{ui.start_time} · {board.village} · {board.night_of}</Text>
        <Text style={s.time}>{hhmmLabel(board.start_time)}</Text>
        {sug && (
          <Text style={s.timeSub}>
            Coldest around {clock(sug.coldest_at)} ({sug.min_air_c}°C). Smoke works best when it starts 90 minutes before.
          </Text>
        )}
        <View style={s.codeRow}>
          <Text style={s.codeText}>Code <Text style={{ fontWeight: "700", letterSpacing: 2 }}>{board.code}</Text></Text>
          <Pressable onPress={share} accessibilityRole="button" style={s.shareBtn}>
            <Icon name="share-variant-outline" size={18} color="#fff" />
            <Text style={s.shareText}>{ui.share}</Text>
          </Pressable>
        </View>
      </View>
      {shared && <Text style={s.muted}>{shared}</Text>}

      <Card>
        <Label icon="clock-edit-outline">{ui.start_time}</Label>
        <View style={s.row}>
          <Chip label="−30" active={false} onPress={() => changeTime(shift(board.start_time, -30))} />
          <Chip label="−15" active={false} onPress={() => changeTime(shift(board.start_time, -15))} />
          <Chip label="+15" active={false} onPress={() => changeTime(shift(board.start_time, 15))} />
          <Chip label="+30" active={false} onPress={() => changeTime(shift(board.start_time, 30))} />
          {sug && sug.start_time !== board.start_time && (
            <Chip icon="restore" label={hhmmLabel(sug.start_time)} active={false} onPress={() => changeTime(sug.start_time)} />
          )}
        </View>
      </Card>

      <Card>
        <Label icon="account-check-outline">{ui.joined} · {board.joined.length}</Label>
        {board.joined.map((j, i) => (
          <View key={j.name + i} style={s.person}>
            <View style={s.tick}><Icon name="check" size={16} color="#fff" /></View>
            <Text style={s.personName}>{j.name}</Text>
            <View style={{ flex: 1 }} />
            <Text style={s.muted}>{clock(j.joined_at)}</Text>
          </View>
        ))}
        {(board.waiting ?? []).map((n) => (
          <View key={n} style={s.person}>
            <View style={[s.tick, { backgroundColor: colors.line }]}><Icon name="clock-outline" size={14} color={colors.muted} /></View>
            <Text style={[s.personName, { color: colors.muted }]}>{n}</Text>
          </View>
        ))}
        <View style={s.row}>
          <Input value={name} onChangeText={setName} placeholder={ui.name} style={{ flex: 1, minWidth: 160 }} />
          <PrimaryButton label={ui.i_will_join} icon="fire" disabled={saving || !name.trim()} onPress={join} />
        </View>
        <ErrorText>{err}</ErrorText>
      </Card>

      <Pressable onPress={onLeave} style={s.leave} accessibilityRole="button">
        <Text style={s.leaveText}>Start or open another smoke night</Text>
      </Pressable>
    </>
  );
}

const s = StyleSheet.create({
  wrap: { padding: 16, gap: 12, maxWidth: 820, alignSelf: "center", width: "100%", paddingBottom: 48 },
  langTag: { fontSize: 14, color: colors.muted },
  h1: { fontSize: 26, fontWeight: "700", color: colors.ink },
  muted: { fontSize: 13, color: colors.muted },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8, alignItems: "center" },
  why: { flexDirection: "row", gap: 12, padding: 14, borderRadius: radius.lg, backgroundColor: colors.primarySoft },
  whyText: { flex: 1, fontSize: 15, color: colors.ink, lineHeight: 22 },
  timeCard: { padding: 18, borderRadius: radius.lg, backgroundColor: colors.night, gap: 6 },
  timeLabel: { color: "#C9D6CD", fontSize: 14 },
  time: { color: "#fff", fontSize: 48, fontWeight: "700", letterSpacing: 0.5 },
  timeSub: { color: "#C9D6CD", fontSize: 14, lineHeight: 20 },
  codeRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginTop: 8 },
  codeText: { color: "#fff", fontSize: 16 },
  shareBtn: {
    flexDirection: "row", gap: 6, alignItems: "center", paddingVertical: 8, paddingHorizontal: 14,
    borderRadius: radius.md, backgroundColor: "rgba(255,255,255,0.14)",
  },
  shareText: { color: "#fff", fontWeight: "600" },
  person: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 4 },
  tick: { width: 26, height: 26, borderRadius: 13, backgroundColor: colors.safe, alignItems: "center", justifyContent: "center" },
  personName: { fontSize: 17, color: colors.ink, fontWeight: "500" },
  leave: { alignSelf: "center", padding: 8 },
  leaveText: { color: colors.muted, textDecorationLine: "underline", fontSize: 14 },
});
