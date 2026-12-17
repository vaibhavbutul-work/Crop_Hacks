import * as Speech from "expo-speech";
import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import type { AdvisoryResponse, Lang } from "../api";
import { colors, riskStyle, speechCode } from "../theme";

const ACTION_ICON = { irrigate: "💧", smoke: "💨", cover: "🛖" } as const;
const ACTION_KEY = { irrigate: "act_irrigate", smoke: "act_smoke", cover: "act_cover" } as const;

export type Mode = { replay: boolean; learned: boolean };

type Props = {
  lang: Lang;
  place: string;
  data: AdvisoryResponse | null;
  loading: boolean;
  error: string | null;
  mode: Mode;
  onMode: (m: Mode) => void;
  onEdit: () => void;
  onRetry: () => void;
};

function clock(iso: string | null) {
  if (!iso) return "";
  const d = new Date(iso);
  const h = d.getHours();
  return `${h % 12 || 12}:${String(d.getMinutes()).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}

export default function TonightScreen({ lang, place, data, loading, error, mode, onMode, onEdit, onRetry }: Props) {
  const ui = lang.ui;
  const [speaking, setSpeaking] = useState(false);
  const [feedback, setFeedback] = useState<"yes" | "no" | null>(null);

  useEffect(() => () => void Speech.stop(), []);
  useEffect(() => setFeedback(null), [data]);

  function speak(text: string) {
    Speech.stop();
    setSpeaking(true);
    Speech.speak(text, {
      language: speechCode[lang.code],
      rate: 0.9,
      onDone: () => setSpeaking(false),
      onStopped: () => setSpeaking(false),
      onError: () => setSpeaking(false),
    });
  }

  const adv = data?.advisory;
  const msg = data?.message;
  const style = adv ? riskStyle[adv.risk] : riskStyle.green;
  const sentence = (key: string) => msg?.sentences.find((s) => s.key === key)?.text ?? "";
  const filled = adv ? Math.round(adv.probability * 10) : 0;

  return (
    <ScrollView contentContainerStyle={styles.wrap}>
      <View style={styles.top}>
        <Pressable onPress={onEdit} accessibilityRole="button"><Text style={styles.link}>← 🧑‍🌾 {ui.my_field}</Text></Pressable>
        <Text style={styles.place}>📍 {place}</Text>
      </View>

      <View style={styles.modes}>
        <Toggle on={mode.replay} onPress={() => onMode({ ...mode, replay: !mode.replay })} label={`🎬 ${ui.replay}`} />
        {mode.replay && (
          <Toggle on={mode.learned} onPress={() => onMode({ ...mode, learned: !mode.learned })} label="👥 +1.5°C (village feedback)" />
        )}
      </View>

      {loading && <ActivityIndicator size="large" style={{ marginTop: 40 }} />}
      {error && !loading && (
        <View style={styles.card}>
          <Text style={styles.error}>⚠️ {error}</Text>
          <Pressable style={styles.secondary} onPress={onRetry}><Text style={styles.secondaryText}>🔄</Text></Pressable>
        </View>
      )}

      {adv && msg && !loading && (
        <>
          <View style={[styles.hero, { backgroundColor: style.bg, borderColor: style.fg }]}>
            <Text style={styles.heroTitle}>{style.emoji} {ui.tonight} · {adv.crop_icon}</Text>
            <Text style={[styles.heroText, { color: style.fg }, msg.rtl && styles.rtl]}>
              {sentence(`risk_${adv.risk}`) || sentence("no_frost_region")}
            </Text>
            {adv.risk !== "none_region" && (
              <View style={styles.dots} accessibilityLabel={`${filled} in 10`}>
                {Array.from({ length: 10 }, (_, i) => (
                  <Text key={i} style={{ fontSize: 22 }}>{i < filled ? "❄️" : "▫️"}</Text>
                ))}
                <Text style={styles.dotsLabel}>{filled}/10</Text>
              </View>
            )}
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={ui.listen}
              style={({ pressed }) => [styles.listen, { backgroundColor: style.fg }, pressed && { opacity: 0.8 }]}
              onPress={() => (speaking ? (Speech.stop(), setSpeaking(false)) : speak(msg.text))}
            >
              <Text style={styles.listenText}>{speaking ? "⏹️" : "🔊"} {ui.listen}</Text>
            </Pressable>
          </View>

          {adv.actions.length > 0 && (
            <View style={styles.actions}>
              {adv.actions.map((a, i) => (
                <View key={i} style={styles.action}>
                  <Text style={styles.actionIcon}>{ACTION_ICON[a.type]}</Text>
                  <Text style={styles.actionTime}>
                    🕒 {a.type === "irrigate" ? `${clock(a.start)} – ${clock(a.end)}` : clock(a.at)}
                  </Text>
                  <Text style={[styles.actionText, msg.rtl && styles.rtl]}>{sentence(ACTION_KEY[a.type])}</Text>
                </View>
              ))}
            </View>
          )}

          {adv.wake_at && (
            <View style={styles.wake}>
              <Text style={styles.wakeText}>⏰ {clock(adv.wake_at)}</Text>
              <Text style={[styles.wakeSub, msg.rtl && styles.rtl]}>{msg.wake_text}</Text>
            </View>
          )}

          <NightChart hourly={adv.hourly} coldest={adv.coldest_at} />

          <View style={styles.card}>
            <Text style={[styles.feedbackQ, msg.rtl && styles.rtl]}>🌅 {msg.feedback_text}</Text>
            <View style={styles.feedbackRow}>
              <Pressable style={[styles.fb, feedback === "yes" && styles.fbOn]} onPress={() => setFeedback("yes")}>
                <Text style={styles.fbText}>❄️👍 {ui.yes}</Text>
              </Pressable>
              <Pressable style={[styles.fb, feedback === "no" && styles.fbOn]} onPress={() => setFeedback("no")}>
                <Text style={styles.fbText}>🌤️👎 {ui.no}</Text>
              </Pressable>
            </View>
          </View>

          <Text style={styles.meta}>
            {adv.night_of} · {adv.crop_id} ({adv.stage}{adv.estimated_crop ? ", estimated" : ""}) · leaf {adv.min_leaf_c}°C / air {adv.min_air_c}°C ·
            {" "}{adv.ensemble_members ? `${adv.ensemble_members} ensemble runs` : adv.data_source} · cell {adv.cell}
          </Text>
        </>
      )}
    </ScrollView>
  );
}

function Toggle({ on, onPress, label }: { on: boolean; onPress: () => void; label: string }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="switch" accessibilityState={{ checked: on }} style={[styles.toggle, on && styles.toggleOn]}>
      <Text style={[styles.toggleText, on && { color: "white" }]}>{label}</Text>
    </Pressable>
  );
}

function NightChart({ hourly, coldest }: { hourly: { t: string; air: number }[]; coldest: string }) {
  const temps = hourly.map((h) => h.air);
  const max = Math.max(...temps, 10);
  const min = Math.min(...temps, 0);
  return (
    <View style={styles.card}>
      <Text style={styles.chartTitle}>🌡️ 5 PM → 9 AM</Text>
      <View style={styles.chart}>
        {hourly.map((h) => {
          const height = 10 + ((h.air - min) / (max - min || 1)) * 90;
          const cold = h.air <= 4;
          return (
            <View key={h.t} style={styles.barCol}>
              <Text style={styles.barVal}>{Math.round(h.air)}°</Text>
              <View style={[styles.bar, { height, backgroundColor: h.t === coldest ? colors.red : cold ? "#5C9BD6" : "#F2B05E" }]} />
              <Text style={styles.barHour}>{new Date(h.t).getHours()}</Text>
            </View>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 16, gap: 14, maxWidth: 820, alignSelf: "center", width: "100%", paddingBottom: 40 },
  top: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 },
  link: { fontSize: 16, color: colors.brand },
  place: { fontSize: 16, fontWeight: "600", color: colors.ink },
  modes: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  toggle: { paddingVertical: 8, paddingHorizontal: 12, borderRadius: 999, borderWidth: 2, borderColor: colors.brand },
  toggleOn: { backgroundColor: colors.brand },
  toggleText: { color: colors.brand, fontWeight: "600" },
  hero: { borderRadius: 20, borderWidth: 3, padding: 18, gap: 12 },
  heroTitle: { fontSize: 22, fontWeight: "800", color: colors.ink },
  heroText: { fontSize: 24, fontWeight: "800", lineHeight: 34 },
  rtl: { writingDirection: "rtl", textAlign: "right" },
  dots: { flexDirection: "row", alignItems: "center", flexWrap: "wrap" },
  dotsLabel: { fontSize: 18, fontWeight: "700", marginLeft: 8, color: colors.ink },
  listen: { borderRadius: 16, paddingVertical: 16, alignItems: "center" },
  listenText: { color: "white", fontSize: 22, fontWeight: "800" },
  actions: { flexDirection: "row", flexWrap: "wrap", gap: 12 },
  action: { flexGrow: 1, flexBasis: 220, backgroundColor: colors.card, borderRadius: 16, padding: 14, borderWidth: 1, borderColor: colors.line, gap: 6 },
  actionIcon: { fontSize: 48 },
  actionTime: { fontSize: 22, fontWeight: "800", color: colors.ink },
  actionText: { fontSize: 17, color: colors.ink, lineHeight: 24 },
  wake: { backgroundColor: "#1E2A3A", borderRadius: 16, padding: 16, gap: 4 },
  wakeText: { color: "white", fontSize: 26, fontWeight: "800" },
  wakeSub: { color: "#D6E2F0", fontSize: 17 },
  card: { backgroundColor: colors.card, borderRadius: 16, padding: 14, borderWidth: 1, borderColor: colors.line, gap: 10 },
  error: { color: colors.red, fontSize: 16 },
  secondary: { alignSelf: "flex-start", padding: 10, borderRadius: 12, borderWidth: 2, borderColor: colors.line },
  secondaryText: { fontSize: 20 },
  chartTitle: { fontSize: 16, fontWeight: "700", color: colors.ink },
  chart: { flexDirection: "row", alignItems: "flex-end", gap: 3, height: 140 },
  barCol: { flex: 1, alignItems: "center", justifyContent: "flex-end" },
  bar: { width: "80%", borderTopLeftRadius: 4, borderTopRightRadius: 4 },
  barVal: { fontSize: 9, color: colors.muted },
  barHour: { fontSize: 10, color: colors.muted },
  feedbackQ: { fontSize: 18, fontWeight: "600", color: colors.ink },
  feedbackRow: { flexDirection: "row", gap: 12 },
  fb: { flex: 1, paddingVertical: 16, borderRadius: 14, borderWidth: 2, borderColor: colors.line, alignItems: "center" },
  fbOn: { borderColor: colors.brand, backgroundColor: "#E6EEF6" },
  fbText: { fontSize: 20, fontWeight: "700" },
  meta: { fontSize: 11, color: colors.muted, textAlign: "center" },
});
