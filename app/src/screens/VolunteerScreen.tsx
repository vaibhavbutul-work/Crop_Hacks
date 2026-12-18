// Paala Mitra: one volunteer registers farmers who have no smartphone and checks tonight for all of them.
import { useCallback, useEffect, useMemo, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import {
  addFarmer, checkGroup, createGroup, getGroup, getRegion, notifyGroup, removeFarmer, updateFarmer,
  type Crop, type Farmer, type Group, type GroupCheck, type GroupResult, type Lang, type NotifyResult, type Pump,
} from "../api";
import PictureCard from "../PictureCard";
import * as voice from "../voice";
import PlacePicker, { type PickedPlace } from "../PlacePicker";
import { remember } from "../share";
import { colors, radius, riskStyle } from "../theme";
import { Card, Chip, clock, CropPhoto, ErrorText, Header, Icon, Input, Label, PrimaryButton, SecondaryButton, type IconName } from "../ui";

const REPLAY_NIGHT = "2023-01-15";
const LEARNED_CORRECTION_C = 1.5;
const SOWN = [15, 30, 45, 60, 90, 120];
const PUMPS: { key: Pump; icon: IconName }[] = [
  { key: "electric", icon: "flash-outline" },
  { key: "diesel", icon: "gas-station-outline" },
  { key: "solar", icon: "solar-power" },
  { key: "canal", icon: "waves" },
  { key: "none", icon: "weather-pouring" },
];
const ACTION_ICON: Record<string, IconName> = { irrigate: "water-outline", smoke: "weather-fog", cover: "home-roof" };

type Props = {
  lang: Lang;
  languages: Lang[];
  crops: Crop[];
  startPlace: PickedPlace;
  onBack: () => void;
  onSmoke: (g: { code: string; village: string; lat: number; lon: number }) => void;
};

export default function VolunteerScreen({ lang, languages, crops, startPlace, onBack, onSmoke }: Props) {
  const ui = lang.ui;
  const [code, setCode] = useState<string | null>(() => remember.get("group"));
  const [group, setGroup] = useState<Group | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (c: string) => {
    setBusy(true);
    setError(null);
    try {
      const g = await getGroup(c);
      setGroup(g);
      setCode(g.code);
      remember.set("group", g.code);
    } catch (e) {
      setError((e as Error).message);
      setGroup(null);
      remember.set("group", null);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    if (code && !group) void load(code);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <View style={{ flex: 1 }}>
      <Header onBack={onBack} right={<Text style={s.langTag}>{lang.native}</Text>} />
      <ScrollView contentContainerStyle={s.wrap} keyboardShouldPersistTaps="handled">
        <Text style={s.h1}>{ui.village_mode}</Text>
        {busy && !group && <ActivityIndicator color={colors.primary} />}
        {!group && !busy && (
          <StartGroup lang={lang} startPlace={startPlace} error={error} onOpen={load}
            onCreated={(g) => { setGroup(g); setCode(g.code); remember.set("group", g.code); }} />
        )}
        {group && (
          <GroupView lang={lang} languages={languages} crops={crops} group={group} onChange={setGroup}
            onLeave={() => { setGroup(null); setCode(null); remember.set("group", null); }} onSmoke={onSmoke} />
        )}
      </ScrollView>
    </View>
  );
}

function StartGroup({ lang, startPlace, error, onOpen, onCreated }: {
  lang: Lang; startPlace: PickedPlace; error: string | null; onOpen: (code: string) => void; onCreated: (g: Group) => void;
}) {
  const ui = lang.ui;
  const [place, setPlace] = useState<PickedPlace>(startPlace);
  const [village, setVillage] = useState(startPlace.name.split(",")[0]);
  const [volunteer, setVolunteer] = useState("");
  const [joinCode, setJoinCode] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function create() {
    setSaving(true);
    setErr(null);
    try {
      onCreated(await createGroup({ village: village.trim(), volunteer: volunteer.trim(), lat: place.lat, lon: place.lon, lang: lang.code }));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <Text style={s.lead}>
        One person with a phone looks after 10–20 farmers who have none: registers them once, checks every evening,
        and tells or shows each farmer their picture card.
      </Text>
      <PlacePicker lang={lang} place={place} onPlace={(p) => { setPlace(p); setVillage(p.name.split(",")[0]); }} />
      <Card>
        <Label icon="home-group">{ui.village}</Label>
        <Input value={village} onChangeText={setVillage} placeholder="Palsana" />
        <Label icon="account-outline">{ui.your_name_volunteer}</Label>
        <Input value={volunteer} onChangeText={setVolunteer} placeholder="Sunita" />
        <ErrorText>{err}</ErrorText>
        <PrimaryButton label={ui.create_group} icon="account-group-outline" disabled={saving || !village.trim() || !volunteer.trim()} onPress={create} />
      </Card>
      <Card>
        <Text style={s.haveCode}>{ui.have_code}</Text>
        <View style={s.row}>
          <Input value={joinCode} onChangeText={(t) => setJoinCode(t.toUpperCase())} placeholder="ABC234" autoCapitalize="characters" style={{ flex: 1 }} />
          <SecondaryButton label={ui.open} icon="arrow-right" disabled={joinCode.trim().length < 4} onPress={() => onOpen(joinCode.trim())} />
        </View>
        <ErrorText>{error}</ErrorText>
      </Card>
    </>
  );
}

function GroupView({ lang, languages, crops, group, onChange, onLeave, onSmoke }: {
  lang: Lang; languages: Lang[]; crops: Crop[]; group: Group; onChange: (g: Group) => void; onLeave: () => void;
  onSmoke: Props["onSmoke"];
}) {
  const ui = lang.ui;
  const [adding, setAdding] = useState(group.farmers.length === 0);
  const [editing, setEditing] = useState<Farmer | null>(null);
  const [replay, setReplay] = useState(false);
  const [sent, setSent] = useState<NotifyResult | null>(null);
  const [sending, setSending] = useState(false);
  const [check, setCheck] = useState<GroupCheck | null>(null);
  const [checking, setChecking] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [card, setCard] = useState<GroupResult | null>(null);
  const cropName = (id: string) => crops.find((c) => c.id === id)?.name ?? id;
  const langName = (code: string) => languages.find((l) => l.code === code)?.native ?? code;

  const modeBody = (r: boolean) => (r ? { date: REPLAY_NIGHT, correction_c: LEARNED_CORRECTION_C } : {});

  async function runCheck(r: boolean) {
    setReplay(r);
    setChecking(true);
    setErr(null);
    setSent(null);
    try {
      const res = await checkGroup(group.code, modeBody(r));
      setCheck(res);
      if (res.protected) onChange({ ...group, protected: res.protected });
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setChecking(false);
    }
  }

  async function sendAll() {
    setSending(true);
    setErr(null);
    try {
      setSent(await notifyGroup(group.code, modeBody(replay)));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSending(false);
    }
  }

  function changed(f: Farmer) {
    onChange({ ...group, farmers: group.farmers.map((x) => (x.id === f.id ? f : x)) });
    setEditing(null);
    setCheck(null);
    setSent(null);
  }

  async function remove(id: string) {
    await removeFarmer(group.code, id);
    onChange({ ...group, farmers: group.farmers.filter((f) => f.id !== id) });
    setCheck(null);
  }

  return (
    <>
      <View style={s.groupHead}>
        <View style={{ flex: 1 }}>
          <Text style={s.groupVillage}>{group.village}</Text>
          <Text style={s.groupMeta}>{group.volunteer} · {group.farmers.length} {ui.farmers.toLowerCase()}</Text>
        </View>
        <View style={s.codeBox}>
          <Text style={s.codeLabel}>CODE</Text>
          <Text style={s.code} selectable>{group.code}</Text>
        </View>
      </View>

      {group.protected && group.protected.farmer_nights > 0 && (
        <View style={s.saved}>
          <Icon name="shield-check-outline" size={28} color={colors.safe} />
          <View style={{ flex: 1 }}>
            <Text style={s.savedInr}>₹{group.protected.inr.toLocaleString("en-IN")}</Text>
            <Text style={s.savedText}>
              crop value protected this winter (estimate) · {group.protected.farmer_nights} farmer-{group.protected.farmer_nights === 1 ? "night" : "nights"} over {group.protected.nights} {group.protected.nights === 1 ? "night" : "nights"} with a warning
            </Text>
            <Text style={s.savedFine}>Expected frost loss avoided minus the cost of protecting, if the advice was followed.</Text>
          </View>
        </View>
      )}

      <Card>
        <Label icon="account-multiple-outline">{ui.farmers}</Label>
        {group.farmers.length === 0 && <Text style={s.muted}>No farmers yet.</Text>}
        {group.farmers.map((f) => (
          <View key={f.id} style={s.farmerRow}>
            <CropPhoto id={f.crop} name={cropName(f.crop)} size={56} />
            <View style={{ flex: 1 }}>
              <Text style={s.farmerName}>{f.name}</Text>
              <Text style={s.farmerMeta}>
                {cropName(f.crop)} · {f.sown_days != null ? `${f.sown_days} ${ui.days_sown}` : "?"} · {langName(f.lang)}
                {f.phone ? ` · ${f.phone}` : ""}
              </Text>
            </View>
            <Pressable onPress={() => { setAdding(false); setEditing(f); }} accessibilityRole="button" accessibilityLabel={`${ui.edit} ${f.name}`}
              hitSlop={8} style={s.editBtn}>
              <Icon name="pencil-outline" size={18} color={colors.primary} />
              <Text style={s.editText}>{ui.edit}</Text>
            </Pressable>
            <Pressable onPress={() => remove(f.id)} accessibilityRole="button" accessibilityLabel={`Remove ${f.name}`} hitSlop={10}>
              <Icon name="close" size={20} color={colors.faint} />
            </Pressable>
          </View>
        ))}
        {editing ? (
          <AddFarmer key={editing.id} lang={lang} languages={languages} crops={crops} group={group} initial={editing}
            onAdded={changed} onClose={() => setEditing(null)} />
        ) : adding ? (
          <AddFarmer lang={lang} languages={languages} crops={crops} group={group}
            onAdded={(f) => { onChange({ ...group, farmers: [...group.farmers, f] }); setCheck(null); }} onClose={() => setAdding(false)} />
        ) : (
          <SecondaryButton label={ui.add_farmer} icon="account-plus-outline" onPress={() => setAdding(true)} />
        )}
      </Card>

      {group.farmers.length > 0 && (
        <Card>
          <View style={s.checkRow}>
            <View style={{ flex: 1, minWidth: 220 }}>
              <PrimaryButton label={ui.check_all} icon="weather-night" disabled={checking} onPress={() => runCheck(false)} />
            </View>
            <View style={{ flex: 1, minWidth: 220 }}>
              <SecondaryButton label={ui.replay_demo} icon="history" disabled={checking} onPress={() => runCheck(true)} />
            </View>
          </View>
          {check && (
            <Text style={s.muted}>
              {replay ? "Showing: 15 Jan 2023 cold wave, with an example village correction (+1.5 °C colder). Live checks use this village's own morning answers" : "Showing: tonight's live forecast"}
            </Text>
          )}
          {checking && <ActivityIndicator color={colors.primary} />}
          <ErrorText>{err}</ErrorText>
        </Card>
      )}

      {check && !checking && check.protect > 0 && (
        <Card>
          <PrimaryButton label={`${ui.send_all} (${check.protect})`} icon="send-outline" disabled={sending} onPress={sendAll} />
          {sending && <ActivityIndicator color={colors.primary} />}
          {sent && <SendResults lang={lang} sent={sent} />}
        </Card>
      )}
      {check && !checking && <CheckResults lang={lang} check={check} onCard={setCard}
        onSmoke={() => onSmoke({ code: group.code, village: group.village, lat: group.lat, lon: group.lon })} />}

      <Pressable onPress={onLeave} style={s.leave} accessibilityRole="button">
        <Text style={s.leaveText}>Use another group code</Text>
      </Pressable>

      {card && (
        <PictureCard lang={lang} advisory={card.advisory} message={card.message} cropName={card.crop_name}
          place={group.village} farmer={card.farmer.name} onClose={() => setCard(null)} />
      )}
    </>
  );
}

function AddFarmer({ lang, languages, crops, group, initial, onAdded, onClose }: {
  lang: Lang; languages: Lang[]; crops: Crop[]; group: Group; initial?: Farmer; onAdded: (f: Farmer) => void; onClose: () => void;
}) {
  const ui = lang.ui;
  const [name, setName] = useState(initial?.name ?? "");
  const [crop, setCrop] = useState<string | null>(initial?.crop ?? null);
  const [sown, setSown] = useState<number | null>(initial ? initial.sown_days : 60);
  const [pump, setPump] = useState<Pump>(initial?.pump ?? "electric");
  const [flang, setFlang] = useState(initial?.lang ?? group.lang);
  const [phone, setPhone] = useState(initial?.phone?.replace(/^\+91/, "") ?? "");
  const [local, setLocal] = useState<string[]>([]);
  const [cropQuery, setCropQuery] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    getRegion(group.lat, group.lon).then((r) => {
      setLocal([...new Set([...(initial ? [initial.crop] : []), ...r.suggested_crops.slice(0, 8)])]);
      setCrop((c) => c ?? r.suggested_crops[0] ?? null);
    }).catch(() => setLocal(crops.slice(0, 8).map((c) => c.id)));
  }, [group.lat, group.lon, crops]);

  const choices = useMemo(() => {
    const q = cropQuery.trim().toLowerCase();
    if (q) return crops.filter((c) => c.name.toLowerCase().includes(q) || c.id.includes(q)).slice(0, 12);
    return local.map((id) => crops.find((c) => c.id === id)).filter(Boolean) as Crop[];
  }, [cropQuery, crops, local]);

  async function save() {
    if (!crop) return;
    setSaving(true);
    setErr(null);
    try {
      const body = { name: name.trim(), crop, sown_days: sown, pump, lang: flang, phone: phone.trim() };
      onAdded(initial ? await updateFarmer(group.code, initial.id, body) : await addFarmer(group.code, body));
      if (!initial) {
        setName("");
        setPhone("");
        setCropQuery("");
      }
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <View style={s.addBox}>
      <View style={s.addHead}>
        <Text style={s.addTitle}>{initial ? `${ui.edit}: ${initial.name}` : ui.add_farmer}</Text>
        <Pressable onPress={onClose} hitSlop={10} accessibilityRole="button" accessibilityLabel="Close"><Icon name="close" size={20} color={colors.muted} /></Pressable>
      </View>
      <Input value={name} onChangeText={setName} placeholder={`${ui.name} (Ramesh)`} />
      <View style={s.phoneRow}>
        <Text style={s.phonePrefix}>+91</Text>
        <Input value={phone} onChangeText={(t) => setPhone(t.replace(/[^\d ]/g, ""))} placeholder={`${ui.phone} (98290 12345)`}
          keyboardType="phone-pad" maxLength={12} style={{ flex: 1 }} />
      </View>
      <Text style={s.phoneHint}>Used for the frost message. Until automatic sending is switched on, you send it from your WhatsApp with one tap.</Text>
      <Text style={s.small}>{ui.crop}</Text>
      <View style={s.row}>
        {choices.map((c) => <Chip key={c.id} label={c.name} active={crop === c.id} onPress={() => setCrop(c.id)} />)}
      </View>
      <Input value={cropQuery} onChangeText={setCropQuery} placeholder={ui.search_crops} />
      <Text style={s.small}>{ui.days_sown}</Text>
      <View style={s.row}>
        {SOWN.map((d) => <Chip key={d} label={`${d}`} active={sown === d} onPress={() => setSown(d)} />)}
        <Chip label="?" active={sown === null} onPress={() => setSown(null)} />
      </View>
      <View style={s.row}>
        {PUMPS.map((p) => <Chip key={p.key} icon={p.icon} label={ui[`pump_${p.key}`]} active={pump === p.key} onPress={() => setPump(p.key)} />)}
      </View>
      <Text style={s.small}>Language for this farmer's message</Text>
      <View style={s.row}>
        {languages.map((l) => <Chip key={l.code} label={l.native} active={flang === l.code} onPress={() => setFlang(l.code)} />)}
      </View>
      <ErrorText>{err}</ErrorText>
      <PrimaryButton label={ui.save} icon="account-plus-outline" disabled={saving || !name.trim() || !crop} onPress={save} />
    </View>
  );
}

function CheckResults({ lang, check, onCard, onSmoke }: { lang: Lang; check: GroupCheck; onCard: (r: GroupResult) => void; onSmoke: () => void }) {
  const ui = lang.ui;
  const [speaking, setSpeaking] = useState<string | null>(null);
  useEffect(() => () => voice.stop(), []);

  function speak(r: GroupResult) {
    voice.stop();
    if (speaking === r.farmer.id) { setSpeaking(null); return; }
    setSpeaking(r.farmer.id);
    void voice.speak(r.message.text, r.message.lang, () => setSpeaking(null));
  }

  const c = check.counts;
  return (
    <>
      <View style={s.summary}>
        <Count n={c.red} label="red" color={colors.danger} />
        <Count n={c.yellow} label="yellow" color={colors.caution} />
        <Count n={c.green + c.none_region} label="safe" color={colors.safe} />
        <View style={{ flex: 1.4, paddingLeft: 8 }}>
          <Text style={s.sumTitle}>{check.protect} to protect</Text>
          <Text style={s.muted}>{check.night_of} · coldest {clock(check.coldest_at)}</Text>
        </View>
      </View>
      {check.protect > 1 && (
        <SecondaryButton label={`${ui.smoke_night} · ${check.protect} ${ui.farmers.toLowerCase()}`} icon="weather-fog" onPress={onSmoke} />
      )}
      {check.results.map((r) => {
        const risk = riskStyle[r.advisory.risk];
        const lead = r.message.sentences.find((x) => x.key.startsWith("risk_") || x.key === "no_frost_region")?.text ?? "";
        return (
          <View key={r.farmer.id} style={[s.result, { borderLeftColor: risk.fg, backgroundColor: risk.bg, borderColor: risk.fg }]}>
            <View style={s.resultTop}>
              <View style={[s.level, { backgroundColor: risk.fg }]}>
                <Icon name={risk.icon} size={16} color="#fff" />
                <Text style={s.levelText}>{levelLabel(ui, r.advisory.risk)}</Text>
              </View>
              <Text style={s.resultName}>{r.farmer.name}</Text>
              <Text style={s.resultCrop}>· {r.crop_name}</Text>
              <View style={{ flex: 1 }} />
              <Text style={[s.resultProb, { color: risk.fg }]}>{Math.round(r.advisory.probability * 10)}/10</Text>
            </View>
            <Text style={[s.resultText, r.message.rtl && { writingDirection: "rtl", textAlign: "right" }]}>{lead}</Text>
            {r.advisory.actions.length > 0 && (
              <View style={s.row}>
                {r.advisory.actions.map((a, i) => (
                  <View key={i} style={s.actPill}>
                    <Icon name={ACTION_ICON[a.type]} size={16} color={colors.primary} />
                    <Text style={s.actText}>{a.type === "irrigate" ? `${clock(a.start)}–${clock(a.end)}` : a.at ? clock(a.at) : "before dusk"}</Text>
                  </View>
                ))}
                {r.advisory.wake_at && (
                  <View style={s.actPill}><Icon name="alarm" size={16} color={colors.primary} /><Text style={s.actText}>{clock(r.advisory.wake_at)}</Text></View>
                )}
              </View>
            )}
            <View style={s.row}>
              <SecondaryButton label={ui.listen} icon={speaking === r.farmer.id ? "stop" : "volume-high"} onPress={() => speak(r)} />
              <SecondaryButton label={ui.picture_card} icon="image-outline" onPress={() => onCard(r)} />
            </View>
          </View>
        );
      })}
    </>
  );
}

export function levelLabel(ui: Record<string, string>, risk: string) {
  return risk === "red" ? ui.level_red : risk === "yellow" ? ui.level_yellow : ui.level_green;
}

const STATUS_TEXT: Record<string, string> = {
  sent: "Sent ✓", already_sent: "Already sent tonight", failed: "Sending failed",
};

const onComputer = () =>
  Platform.OS === "web" && typeof window !== "undefined" && window.matchMedia?.("(pointer: coarse)").matches !== true;

function SendResults({ lang, sent }: { lang: Lang; sent: NotifyResult }) {
  const ui = lang.ui;
  const auto = sent.automatic.length > 0;
  const reached = (m: NotifyResult["messages"][number]) => m.deliveries.some((d) => d.status === "sent" || d.status === "already_sent");
  const ok = sent.messages.filter(reached).length;
  const failed = sent.messages.filter((m) => !reached(m) && m.deliveries.some((d) => d.status === "failed")).length;
  const computer = onComputer();
  const [copied, setCopied] = useState<string | null>(null);
  const copy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(id);
    } catch {
      setCopied(null);
    }
  };
  return (
    <View style={{ gap: 10 }}>
      <View style={[s.sendNote, { backgroundColor: auto && !failed ? colors.safeSoft : colors.cautionSoft }]}>
        <Icon name={auto && !failed ? "check-circle-outline" : "information-outline"} size={20} color={auto && !failed ? colors.safe : colors.caution} />
        <Text style={s.sendNoteText}>
          {auto
            ? `${sent.automatic.join(" and ").toUpperCase()}: reached ${ok} farmer${ok === 1 ? "" : "s"} directly from here${failed ? `; ${failed} not reached (reason below each name, or use "Open WhatsApp")` : ""}.`
            : `Not sent yet. Messages are not sent by themselves until automatic sending is switched on (Amazon SNS / WhatsApp on AWS). For now: tap "Open WhatsApp" next to each farmer. WhatsApp${computer ? " Web" : ""} opens with that farmer's message already typed; press Send there.${computer ? " SMS works only from a phone: open this page on your phone to use it." : ""}`}
        </Text>
      </View>
      {sent.messages.map((m) => {
        const risk = riskStyle[m.risk];
        return (
          <View key={m.farmer_id} style={s.sendRow}>
            <View style={[s.dotSmall, { backgroundColor: risk.fg }]} />
            <View style={{ flex: 1 }}>
              <Text style={s.farmerName}>{m.name}</Text>
              <Text style={s.farmerMeta}>
                {m.phone ?? `No ${ui.phone.toLowerCase()}`}
                {m.deliveries.map((d) => ` · ${d.channel.toUpperCase()}: ${STATUS_TEXT[d.status] ?? d.status}`).join("")}
              </Text>
              {m.deliveries.filter((d) => d.status === "failed").map((d, i) => (
                <Text key={i} style={s.sendFail}>{d.hint ?? d.error}</Text>
              ))}
            </View>
            {m.links && (
              <View style={s.chanRow}>
                <Pressable onPress={() => Linking.openURL(m.links!.whatsapp)} accessibilityRole="link" accessibilityLabel={`WhatsApp ${m.name}`} style={[s.chan, { backgroundColor: "#1F7A4D" }]}>
                  <Icon name="whatsapp" size={18} color="#fff" />
                  <Text style={s.chanText}>Open WhatsApp</Text>
                </Pressable>
                {!computer && (
                  <Pressable onPress={() => Linking.openURL(m.links!.sms)} accessibilityRole="link" accessibilityLabel={`SMS ${m.name}`} style={[s.chan, { backgroundColor: colors.night }]}>
                    <Icon name="message-text-outline" size={18} color="#fff" />
                    <Text style={s.chanText}>SMS</Text>
                  </Pressable>
                )}
                {Platform.OS === "web" && (
                  <Pressable onPress={() => copy(m.farmer_id, m.text)} accessibilityRole="button" accessibilityLabel={`Copy message for ${m.name}`} style={[s.chan, s.chanGhost]}>
                    <Icon name={copied === m.farmer_id ? "check" : "content-copy"} size={18} color={colors.primary} />
                    <Text style={[s.chanText, { color: colors.primary }]}>{copied === m.farmer_id ? "Copied" : "Copy"}</Text>
                  </Pressable>
                )}
              </View>
            )}
          </View>
        );
      })}
      {sent.without_phone.length > 0 && (
        <Text style={s.muted}>Add a {ui.phone.toLowerCase()} to message: {sent.without_phone.join(", ")} (tap {ui.edit}).</Text>
      )}
    </View>
  );
}

function Count({ n, label, color }: { n: number; label: string; color: string }) {
  return (
    <View style={s.count}>
      <Text style={[s.countN, { color }]}>{n}</Text>
      <Text style={s.countL}>{label}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { padding: 16, gap: 12, maxWidth: 820, alignSelf: "center", width: "100%", paddingBottom: 48 },
  langTag: { fontSize: 14, color: colors.muted },
  h1: { fontSize: 26, fontWeight: "700", color: colors.ink },
  lead: { fontSize: 15, color: colors.muted, lineHeight: 22 },
  muted: { fontSize: 13, color: colors.muted },
  small: { fontSize: 13, fontWeight: "600", color: colors.muted, marginTop: 4 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8, alignItems: "center" },
  groupHead: {
    flexDirection: "row", alignItems: "center", gap: 12, padding: 16, borderRadius: radius.lg, backgroundColor: colors.night,
  },
  groupVillage: { color: "#fff", fontSize: 22, fontWeight: "700" },
  groupMeta: { color: "#C9D6CD", fontSize: 14, marginTop: 2 },
  codeBox: { alignItems: "center", backgroundColor: "rgba(255,255,255,0.1)", borderRadius: radius.md, paddingVertical: 8, paddingHorizontal: 14 },
  codeLabel: { color: "#C9D6CD", fontSize: 11, letterSpacing: 1.5 },
  code: { color: "#fff", fontSize: 22, fontWeight: "700", letterSpacing: 3 },
  farmerRow: { flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 6, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.line },
  farmerName: { fontSize: 17, fontWeight: "600", color: colors.ink },
  farmerMeta: { fontSize: 13, color: colors.muted, marginTop: 2 },
  addBox: { gap: 10, padding: 12, borderRadius: radius.md, backgroundColor: colors.surfaceAlt, borderWidth: 1, borderColor: colors.line },
  addHead: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  addTitle: { fontSize: 16, fontWeight: "700", color: colors.ink },
  replayRow: { flexDirection: "row", alignItems: "center", gap: 12 },
  replayTitle: { fontSize: 16, fontWeight: "600", color: colors.ink },
  summary: {
    flexDirection: "row", alignItems: "center", padding: 12, borderRadius: radius.lg,
    backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line,
  },
  count: { flex: 1, alignItems: "center" },
  countN: { fontSize: 28, fontWeight: "700" },
  countL: { fontSize: 12, color: colors.muted, textTransform: "uppercase", letterSpacing: 0.5 },
  sumTitle: { fontSize: 16, fontWeight: "700", color: colors.ink },
  result: {
    gap: 10, padding: 14, borderRadius: radius.lg, backgroundColor: colors.surface,
    borderWidth: 1, borderColor: colors.line, borderLeftWidth: 6,
  },
  resultTop: { flexDirection: "row", alignItems: "center", gap: 6 },
  dot: { width: 12, height: 12, borderRadius: 6 },
  resultName: { fontSize: 18, fontWeight: "700", color: colors.ink },
  resultCrop: { fontSize: 15, color: colors.muted },
  resultProb: { fontSize: 16, fontWeight: "700" },
  resultText: { fontSize: 16, color: colors.ink, lineHeight: 23 },
  actPill: {
    flexDirection: "row", alignItems: "center", gap: 6, paddingVertical: 6, paddingHorizontal: 10,
    borderRadius: 999, backgroundColor: colors.primarySoft,
  },
  actText: { fontSize: 14, fontWeight: "600", color: colors.primary },
  leave: { alignSelf: "center", padding: 8 },
  haveCode: { fontSize: 15, fontWeight: "600", color: colors.ink },
  saved: { flexDirection: "row", gap: 12, alignItems: "center", padding: 14, borderRadius: radius.md, backgroundColor: colors.safeSoft },
  savedInr: { fontSize: 26, fontWeight: "800", color: colors.safe },
  savedText: { fontSize: 14, color: colors.ink },
  savedFine: { fontSize: 12, color: colors.muted, marginTop: 2 },
  editBtn: {
    flexDirection: "row", alignItems: "center", gap: 4, paddingVertical: 6, paddingHorizontal: 10,
    borderRadius: radius.sm, borderWidth: 1, borderColor: colors.primary, marginRight: 6,
  },
  editText: { color: colors.primary, fontWeight: "600", fontSize: 14 },
  phoneRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  phonePrefix: { fontSize: 17, color: colors.muted, fontWeight: "600" },
  checkRow: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  level: { flexDirection: "row", alignItems: "center", gap: 4, paddingVertical: 3, paddingHorizontal: 8, borderRadius: 999 },
  levelText: { color: "#fff", fontWeight: "700", fontSize: 13 },
  sendNote: { flexDirection: "row", gap: 8, padding: 10, borderRadius: radius.sm },
  sendNoteText: { flex: 1, fontSize: 14, color: colors.ink, lineHeight: 20 },
  sendRow: { flexDirection: "row", alignItems: "center", gap: 8, paddingVertical: 6, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.line, flexWrap: "wrap" },
  dotSmall: { width: 10, height: 10, borderRadius: 5 },
  chan: { flexDirection: "row", alignItems: "center", gap: 6, paddingVertical: 8, paddingHorizontal: 12, borderRadius: radius.sm },
  chanText: { color: "#fff", fontWeight: "700", fontSize: 14 },
  chanRow: { flexDirection: "row", gap: 8, flexWrap: "wrap" },
  chanGhost: { backgroundColor: "transparent", borderWidth: 1, borderColor: colors.primary },
  phoneHint: { fontSize: 12, color: colors.muted },
  leaveText: { color: colors.muted, textDecorationLine: "underline", fontSize: 14 },
  sendFail: { fontSize: 13, color: colors.danger, marginTop: 2 },
});
