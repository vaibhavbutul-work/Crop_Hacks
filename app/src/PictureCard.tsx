// Shows the server-drawn picture card and lets the farmer (or volunteer) share or save it.
import { useEffect, useState } from "react";
import { ActivityIndicator, Modal, Pressable, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { SvgXml } from "react-native-svg";

import { getCardSvg, type Advisory, type Lang, type Message } from "./api";
import { shareCard } from "./share";
import { colors, radius } from "./theme";
import { Icon } from "./ui";

type Props = { lang: Lang; advisory: Advisory; message: Message; cropName: string; place: string; farmer?: string | null; onClose: () => void };

export default function PictureCard({ lang, advisory, message, cropName, place, farmer, onClose }: Props) {
  const { width, height } = useWindowDimensions();
  const [svg, setSvg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getCardSvg({ advisory, message, crop_name: cropName, place, farmer })
      .then((s) => alive && setSvg(s))
      .catch((e) => alive && setError(String(e?.message ?? e)));
    return () => { alive = false; };
  }, [advisory, message, cropName, place, farmer]);

  // Card is 600 x 880; fit it to the screen with room for the buttons.
  const cardW = Math.min(width - 32, 480, ((height - 150) * 600) / 880);
  const cardH = (cardW * 880) / 600;

  async function onShare() {
    if (!svg) return;
    setStatus(null);
    try {
      const how = await shareCard(svg, `paala-${advisory.night_of}-${(farmer || cropName).replace(/\s+/g, "-")}`, message.text);
      setStatus(how === "downloaded" ? "Saved as an image" : null);
    } catch (e) {
      setStatus(String((e as Error)?.message ?? e));
    }
  }

  return (
    <Modal transparent animationType="none" onRequestClose={onClose}>
    <View style={s.backdrop}>
      <View style={s.sheet}>
        <View style={s.top}>
          <Text style={s.title}>{lang.ui.picture_card}</Text>
          <Pressable onPress={onClose} accessibilityRole="button" accessibilityLabel="Close" hitSlop={12}>
            <Icon name="close" size={24} color={colors.ink} />
          </Pressable>
        </View>
        <View style={{ width: cardW, height: cardH, alignItems: "center", justifyContent: "center" }}>
          {svg ? <SvgXml xml={svg} width={cardW} height={cardH} /> : error ? <Text style={s.err}>{error}</Text> : <ActivityIndicator color={colors.primary} />}
        </View>
        <Pressable onPress={onShare} disabled={!svg} accessibilityRole="button" style={({ pressed }) => [s.share, (!svg || pressed) && { opacity: 0.8 }]}>
          <Icon name="share-variant-outline" size={20} color="#fff" />
          <Text style={s.shareText}>{lang.ui.share}</Text>
        </Pressable>
        {status && <Text style={s.status}>{status}</Text>}
      </View>
    </View>
    </Modal>
  );
}

const s = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: "rgba(31,38,33,0.55)", alignItems: "center", justifyContent: "center", padding: 12 },
  sheet: { backgroundColor: colors.bg, borderRadius: radius.lg, padding: 14, gap: 10, alignItems: "center", maxWidth: "100%" },
  top: { flexDirection: "row", alignItems: "center", alignSelf: "stretch", justifyContent: "space-between" },
  title: { fontSize: 17, fontWeight: "700", color: colors.ink },
  share: {
    flexDirection: "row", gap: 8, alignItems: "center", justifyContent: "center", alignSelf: "stretch",
    backgroundColor: colors.primary, borderRadius: radius.md, paddingVertical: 12,
  },
  shareText: { color: "#fff", fontSize: 16, fontWeight: "700" },
  status: { fontSize: 13, color: colors.muted },
  err: { color: colors.danger, padding: 16 },
});
