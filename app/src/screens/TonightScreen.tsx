import { useEffect, useState } from "react";
import { ActivityIndicator, Modal, Pressable, ScrollView, StyleSheet, Switch, Text, View } from "react-native";

import * as voice from "../voice";
import { alarmSetFor, cancelWakeAlarm, ringNow, setRingHandler, setWakeAlarm, stopRinging } from "../alarm";

import { sendFeedback, type AdvisoryResponse, type Correction, type Lang } from "../api";
import { remember } from "../share";
import { colors, radius, riskStyle } from "../theme";
import PictureCard from "../PictureCard";
import { Card, clock, CropPhoto, Header, Icon, Label, PrimaryButton, type IconName } from "../ui";

const ACTION_ICON: Record<string, IconName> = { irrigate: "water-outline", smoke: "weather-fog", cover: "home-roof" };
const ACTION_KEY = { irrigate: "act_irrigate", smoke: "act_smoke", cover: "act_cover" } as const;

export type Mode = { replay: boolean; learned: boolean };

type Props = {
  lang: Lang;
  place: string;
  lat: number;
  lon: number;
  cropId: string;
  cropName: string;
  data: AdvisoryResponse | null;
  loading: boolean;
  error: string | null;
  mode: Mode;
  onMode: (m: Mode) => void;
  onEdit: () => void;
  onRetry: () => void;
};

export default function TonightScreen({ lang, place, lat, lon, cropId, cropName, data, loading, error, mode, onMode, onEdit, onRetry }: Props) {
  const ui = lang.ui;
  const [speaking, setSpeaking] = useState(false);
  const [feedback, setFeedback] = useState<"yes" | "no" | null>(null);
  const [showCard, setShowCard] = useState(false);

  useEffect(() => () => voice.stop(), []);
  const [learned, setLearned] = useState<Correction | null>(null);
  const [alarmAt, setAlarmAt] = useState<string | null>(alarmSetFor());
  const [alarmMsg, setAlarmMsg] = useState<string | null>(null);
  const [ring, setRing] = useState<{ title: string; body: string } | null>(null);
  useEffect(() => {
    setRingHandler((title, body) => setRing({ title, body }));
    return () => setRingHandler(null);
  }, []);

  async function toggleAlarm(at: string, title: string, body: string) {
    setAlarmMsg(null);
    if (alarmAt === at) {
      await cancelWakeAlarm();
      setAlarmAt(null);
      return;
    }
    const r = await setWakeAlarm(new Date(at), title, body);
    if (r.ok) setAlarmAt(at);
    else setAlarmMsg(r.reason);
  }
  const [fbErr, setFbErr] = useState<string | null>(null);
  useEffect(() => { setFeedback(null); setLearned(null); setFbErr(null); }, [data]);

  async function answer(v: "yes" | "no") {
    setFeedback(v);
    setFbErr(null);
    try {
      let device = remember.get("device");
      if (!device) {
        device = Math.random().toString(36).slice(2, 12);
        remember.set("device", device);
      }
      setLearned(await sendFeedback({ lat, lon, frost: v, device, crop: cropId }));
    } catch (e) {
      setFbErr((e as Error).message);
    }
  }

  function toggleSpeech(text: string) {
    if (speaking) {
      voice.stop();
      setSpeaking(false);
      return;
    }
    setSpeaking(true);
    void voice.speak(text, lang.code, () => setSpeaking(false));
  }

  const adv = data?.advisory;
  const msg = data?.message;
  const risk = adv ? riskStyle[adv.risk] : riskStyle.green;
  const sentence = (key: string) => msg?.sentences.find((s) => s.key === key)?.text ?? "";
  const tenths = adv ? Math.round(adv.probability * 10) : 0;
  const rtl = msg?.rtl ? styles.rtl : null;

  return (
    <View style={{ flex: 1 }}>
      <Header onBack={onEdit} right={<Text style={styles.langTag}>{lang.native}</Text>} />
      <ScrollView contentContainerStyle={styles.wrap}>
        <View style={styles.segment}>
          <Segment label={ui.tonight} icon="weather-night" active={!mode.replay} onPress={() => onMode({ replay: false, learned: false })} />
          <Segment label={ui.replay} icon="history" active={mode.replay} onPress={() => onMode({ ...mode, replay: true })} />
        </View>
        {mode.replay && (
          <View style={styles.learnRow}>
            <View style={{ flex: 1 }}>
              <Text style={styles.learnTitle}>15 Jan 2023 cold wave · village correction</Text>
              <Text style={styles.learnSub}>Example: what a village learns after a few winters of morning answers (here, 1.5 °C colder than the forecast). Live forecasts use your own village's answers.</Text>
            </View>
            <Switch
              value={mode.learned}
              onValueChange={(v) => onMode({ ...mode, learned: v })}
              trackColor={{ true: colors.primary, false: colors.line }}
              thumbColor="#fff"
            />
          </View>
        )}

        {loading && <ActivityIndicator size="large" color={colors.primary} style={{ marginTop: 40 }} />}
        {error && !loading && (
          <Card>
            <Text style={styles.error}>{error}</Text>
            <PrimaryButton label="Try again" icon="refresh" onPress={onRetry} />
          </Card>
        )}

        {adv && msg && !loading && (
          <>
            <View style={[styles.hero, { borderLeftColor: risk.fg }]}>
              <View style={styles.heroTop}>
                <CropPhoto id={adv.crop_id} name={cropName} size={88} />
                <View style={{ flex: 1, gap: 4 }}>
                  <Text style={styles.heroMeta}>{ui.tonight} · {place}</Text>
                  <View style={[styles.badge, { backgroundColor: risk.bg }]}>
                    <Icon name={risk.icon} size={16} color={risk.fg} />
                    <Text style={[styles.badgeText, { color: risk.fg }]}>{cropName}</Text>
                  </View>
                </View>
              </View>
              <Text style={[styles.heroText, rtl]}>{sentence(`risk_${adv.risk}`) || sentence("no_frost_region")}</Text>

              {adv.risk !== "none_region" && (
                <View style={{ gap: 6 }}>
                  <View style={styles.meter} accessibilityLabel={`${tenths} in 10`}>
                    {Array.from({ length: 10 }, (_, i) => (
                      <View key={i} style={[styles.meterCell, { backgroundColor: i < tenths ? risk.fg : colors.line }]} />
                    ))}
                  </View>
                  <Text style={styles.meterLabel}>
                    <Text style={{ fontWeight: "700", color: risk.fg }}>{tenths}/10</Text>
                    {"  "}·  {adv.min_leaf_c}°C
                  </Text>
                </View>
              )}

              <View style={styles.heroBtns}>
                <View style={{ flex: 1 }}>
                  <PrimaryButton label={ui.listen} icon={speaking ? "stop" : "volume-high"} color={colors.primary} onPress={() => toggleSpeech(msg.text)} />
                </View>
                <Pressable onPress={() => setShowCard(true)} accessibilityRole="button" style={({ pressed }) => [styles.cardBtn, pressed && { opacity: 0.85 }]}>
                  <Icon name="image-outline" size={22} color={colors.primary} />
                  <Text style={styles.cardBtnText}>{ui.picture_card}</Text>
                </Pressable>
              </View>
            </View>

            {adv.actions.map((a, i) => (
              <View key={i} style={styles.action}>
                <View style={styles.actionIcon}><Icon name={ACTION_ICON[a.type]} size={26} color={colors.primary} /></View>
                <View style={{ flex: 1, gap: 4 }}>
                  <Text style={styles.actionTime}>{a.type === "irrigate" ? `${clock(a.start)} – ${clock(a.end)}` : clock(a.at)}</Text>
                  <Text style={[styles.actionText, rtl]}>{sentence(ACTION_KEY[a.type])}</Text>
                </View>
              </View>
            ))}

            {adv.wake_at && (
              <View style={styles.wake}>
                <Icon name="alarm" size={26} color="#E9EFEA" />
                <View style={{ flex: 1 }}>
                  <Text style={styles.wakeTime}>{clock(adv.wake_at)}</Text>
                  <Text style={[styles.wakeText, rtl]}>{msg.wake_text}</Text>
                </View>
              </View>
            )}
            {adv.wake_at && (
              <View style={styles.alarmRow}>
                {mode.replay ? (
                  <Pressable onPress={() => ringNow(`Jaago! ${clock(adv.wake_at)}`, msg.wake_text ?? "")} accessibilityRole="button"
                    style={styles.alarmBtn}>
                    <Icon name="bell-ring-outline" size={20} color={colors.primary} />
                    <Text style={styles.alarmBtnText}>Hear the wake-up alarm now (demo)</Text>
                  </Pressable>
                ) : (
                  <Pressable onPress={() => toggleAlarm(adv.wake_at!, `Jaago! ${clock(adv.wake_at)}`, msg.wake_text ?? "")}
                    accessibilityRole="button" style={[styles.alarmBtn, alarmAt === adv.wake_at && styles.alarmBtnOn]}>
                    <Icon name={alarmAt === adv.wake_at ? "alarm-check" : "alarm-plus"} size={20} color={alarmAt === adv.wake_at ? "#fff" : colors.primary} />
                    <Text style={[styles.alarmBtnText, alarmAt === adv.wake_at && { color: "#fff" }]}>
                      {alarmAt === adv.wake_at ? `Alarm set for ${clock(adv.wake_at)} · tap to cancel` : `Set wake-up alarm for ${clock(adv.wake_at)}`}
                    </Text>
                  </Pressable>
                )}
                {alarmAt === adv.wake_at && !mode.replay && (
                  <Text style={styles.learnSub}>On the website the alarm rings only while this page stays open. In the phone app it rings even if the app is closed.</Text>
                )}
                {alarmMsg && <Text style={styles.learnSub}>{alarmMsg}</Text>}
              </View>
            )}

            {adv.terrain && adv.terrain.pooling_c > 0 && (
              <View style={styles.terrain}>
                <Icon name="image-filter-hdr" size={22} color={colors.primary} />
                <Text style={styles.terrainText}>
                  Your field lies about {adv.terrain.lower_by_m} m lower than the land around it. On clear, still nights cold air
                  collects there, so we count it up to {adv.terrain.pooling_c.toFixed(1)} °C colder than the forecast.
                </Text>
              </View>
            )}
            <NightChart hourly={adv.hourly} coldest={adv.coldest_at} />

            {!mode.replay && (
              <Card>
                <Text style={[styles.feedbackQ, rtl]}>{msg.feedback_text}</Text>
                <View style={styles.feedbackRow}>
                  <FeedbackButton icon="thumb-up-outline" label={ui.yes} active={feedback === "yes"} onPress={() => answer("yes")} />
                  <FeedbackButton icon="thumb-down-outline" label={ui.no} active={feedback === "no"} onPress={() => answer("no")} />
                </View>
                {learned && (
                  <Text style={styles.learnSub}>
                    Thank you. {learned.answers} {learned.answers === 1 ? "answer" : "answers"} from your area so far.{" "}
                    {learned.learning
                      ? "A few more mornings and the forecast will adjust to your village."
                      : Math.abs(learned.correction_c) < 0.2
                        ? "The forecast matches your village well."
                        : `Your village runs about ${Math.abs(learned.correction_c).toFixed(1)} °C ${learned.correction_c > 0 ? "colder" : "warmer"} than the forecast; tonight's advice already includes this.`}
                  </Text>
                )}
                {fbErr && <Text style={styles.learnSub}>{fbErr}</Text>}
              </Card>
            )}
            {!mode.replay && data?.correction && data.correction.answers > 0 && !learned && (
              <Text style={styles.learnSub}>
                Village correction from {data.correction.answers} morning {data.correction.answers === 1 ? "answer" : "answers"}: {data.correction.correction_c > 0 ? "+" : ""}{data.correction.correction_c.toFixed(1)} °C
              </Text>
            )}

            <Text style={styles.meta}>
              {adv.night_of} · {adv.stage.replace(/_/g, " ")}{adv.estimated_crop ? " (estimated)" : ""} · air {adv.min_air_c}°C ·{" "}
              {adv.ensemble_members ? `${adv.ensemble_members} forecast runs` : adv.data_source} · cell {adv.cell}
            </Text>
          </>
        )}
      </ScrollView>
      {ring && (
        <Modal transparent animationType="none" onRequestClose={() => { stopRinging(); setRing(null); }}>
          <View style={styles.ringBack}>
            <Icon name="alarm" size={96} color="#fff" />
            <Text style={styles.ringTitle}>{ring.title}</Text>
            <Text style={[styles.ringBody, rtl]}>{ring.body}</Text>
            <Pressable onPress={() => { stopRinging(); setRing(null); }} accessibilityRole="button" style={styles.ringStop}>
              <Text style={styles.ringStopText}>Stop</Text>
            </Pressable>
          </View>
        </Modal>
      )}
      {showCard && adv && msg && (
        <PictureCard lang={lang} advisory={adv} message={msg} cropName={cropName} place={place.split(",")[0]} onClose={() => setShowCard(false)} />
      )}
    </View>
  );
}

function Segment({ label, icon, active, onPress }: { label: string; icon: IconName; active: boolean; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="tab" accessibilityState={{ selected: active }} style={[styles.segBtn, active && styles.segActive]}>
      <Icon name={icon} size={18} color={active ? colors.ink : colors.muted} />
      <Text style={[styles.segText, active && { color: colors.ink, fontWeight: "600" }]} numberOfLines={1}>{label}</Text>
    </Pressable>
  );
}

function FeedbackButton({ icon, label, active, onPress }: { icon: IconName; label: string; active: boolean; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" style={[styles.fb, active && styles.fbActive]}>
      <Icon name={icon} size={22} color={active ? colors.primary : colors.ink} />
      <Text style={[styles.fbText, active && { color: colors.primary }]}>{label}</Text>
    </Pressable>
  );
}

function NightChart({ hourly, coldest }: { hourly: { t: string; air: number }[]; coldest: string }) {
  const temps = hourly.map((h) => h.air);
  const max = Math.max(...temps);
  const min = Math.min(...temps, 0);
  return (
    <Card>
      <Label icon="thermometer">5 PM – 9 AM</Label>
      <View style={styles.chart}>
        {hourly.map((h) => {
          const height = 8 + ((h.air - min) / (max - min || 1)) * 92;
          const isMin = h.t === coldest;
          return (
            <View key={h.t} style={styles.barCol}>
              <Text style={[styles.barVal, isMin && { color: colors.danger, fontWeight: "700" }]}>{Math.round(h.air)}°</Text>
              <View style={[styles.bar, { height, backgroundColor: isMin ? colors.danger : h.air <= 4 ? colors.cold : colors.warm }]} />
              <Text style={styles.barHour}>{new Date(h.t).getHours()}</Text>
            </View>
          );
        })}
      </View>
    </Card>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 16, gap: 12, maxWidth: 820, alignSelf: "center", width: "100%", paddingBottom: 40 },
  langTag: { fontSize: 14, color: colors.muted },
  rtl: { writingDirection: "rtl", textAlign: "right" },
  segment: { flexDirection: "row", backgroundColor: "#E8E3D7", borderRadius: radius.md, padding: 4, gap: 4 },
  segBtn: { flex: 1, flexDirection: "row", gap: 6, alignItems: "center", justifyContent: "center", paddingVertical: 10, borderRadius: radius.sm },
  segActive: { backgroundColor: colors.surface },
  segText: { color: colors.muted, fontSize: 14 },
  learnRow: {
    flexDirection: "row", alignItems: "center", gap: 12, padding: 12, borderRadius: radius.md,
    backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line,
  },
  learnTitle: { fontSize: 14, fontWeight: "600", color: colors.ink },
  learnSub: { fontSize: 13, color: colors.muted, marginTop: 2 },
  error: { color: colors.danger, fontSize: 15 },
  hero: {
    backgroundColor: colors.surface, borderRadius: radius.lg, padding: 16, gap: 14,
    borderWidth: 1, borderColor: colors.line, borderLeftWidth: 6,
  },
  heroTop: { flexDirection: "row", gap: 12, alignItems: "center" },
  heroMeta: { fontSize: 13, color: colors.muted },
  badge: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-start", paddingVertical: 4, paddingHorizontal: 10, borderRadius: 999 },
  badgeText: { fontSize: 14, fontWeight: "700" },
  heroText: { fontSize: 22, fontWeight: "700", color: colors.ink, lineHeight: 32 },
  meter: { flexDirection: "row", gap: 4 },
  heroBtns: { flexDirection: "row", gap: 10, alignItems: "stretch" },
  cardBtn: {
    flexDirection: "row", gap: 8, alignItems: "center", justifyContent: "center", paddingHorizontal: 16,
    borderRadius: radius.md, borderWidth: 1, borderColor: colors.primary, backgroundColor: colors.primarySoft,
  },
  cardBtnText: { color: colors.primary, fontWeight: "700", fontSize: 16 },
  meterCell: { flex: 1, height: 10, borderRadius: 3 },
  meterLabel: { fontSize: 14, color: colors.muted },
  action: {
    flexDirection: "row", gap: 14, alignItems: "flex-start", backgroundColor: colors.surface, borderRadius: radius.lg,
    padding: 16, borderWidth: 1, borderColor: colors.line,
  },
  actionIcon: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.primarySoft, alignItems: "center", justifyContent: "center" },
  actionTime: { fontSize: 20, fontWeight: "700", color: colors.ink },
  actionText: { fontSize: 16, color: colors.ink, lineHeight: 23 },
  wake: { flexDirection: "row", gap: 14, alignItems: "center", backgroundColor: colors.night, borderRadius: radius.lg, padding: 16 },
  wakeTime: { color: "#fff", fontSize: 22, fontWeight: "700" },
  wakeText: { color: "#C9D6CD", fontSize: 15, marginTop: 2 },
  chart: { flexDirection: "row", alignItems: "flex-end", gap: 3, height: 140 },
  barCol: { flex: 1, alignItems: "center", justifyContent: "flex-end" },
  bar: { width: "70%", borderTopLeftRadius: 3, borderTopRightRadius: 3 },
  barVal: { fontSize: 10, color: colors.muted, marginBottom: 2 },
  barHour: { fontSize: 10, color: colors.faint, marginTop: 4 },
  feedbackQ: { fontSize: 17, fontWeight: "600", color: colors.ink },
  feedbackRow: { flexDirection: "row", gap: 10 },
  alarmRow: { gap: 6 },
  terrain: { flexDirection: "row", gap: 10, padding: 12, borderRadius: radius.md, backgroundColor: colors.primarySoft, alignItems: "center" },
  terrainText: { flex: 1, fontSize: 14, color: colors.ink, lineHeight: 20 },
  alarmBtn: {
    flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8, paddingVertical: 12, paddingHorizontal: 14,
    borderRadius: radius.md, borderWidth: 2, borderColor: colors.primary, backgroundColor: "#fff",
  },
  alarmBtnOn: { backgroundColor: colors.primary },
  alarmBtnText: { fontSize: 16, fontWeight: "700", color: colors.primary },
  ringBack: { flex: 1, backgroundColor: "#A3311F", alignItems: "center", justifyContent: "center", gap: 18, padding: 24 },
  ringTitle: { fontSize: 40, fontWeight: "800", color: "#fff", textAlign: "center" },
  ringBody: { fontSize: 22, color: "#fff", textAlign: "center", lineHeight: 30 },
  ringStop: { backgroundColor: "#fff", borderRadius: 999, paddingVertical: 18, paddingHorizontal: 64 },
  ringStopText: { fontSize: 24, fontWeight: "800", color: "#A3311F" },
  fb: {
    flex: 1, flexDirection: "row", gap: 8, paddingVertical: 14, borderRadius: radius.md, borderWidth: 1,
    borderColor: colors.line, alignItems: "center", justifyContent: "center", backgroundColor: colors.surfaceAlt,
  },
  fbActive: { borderColor: colors.primary, backgroundColor: colors.primarySoft },
  fbText: { fontSize: 17, fontWeight: "600", color: colors.ink },
  meta: { fontSize: 11, color: colors.faint, textAlign: "center" },
});
