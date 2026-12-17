import { Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from "react-native";

import type { Lang } from "../api";
import { colors, radius } from "../theme";
import { Header, Icon, type IconName } from "../ui";

export type HomeTarget = "field" | "volunteer" | "smoke" | "damage";

type Props = { lang: Lang; onPick: (t: HomeTarget) => void; onBack: () => void };

export default function HomeScreen({ lang, onPick, onBack }: Props) {
  const ui = lang.ui;
  const { width } = useWindowDimensions();
  // Two big squares per row; easy to hit with a thumb.
  const tile = Math.floor((Math.min(width, 640) - 16 * 2 - 12) / 2);
  const tiles: { key: HomeTarget; icon: IconName; title: string; sub: string; bg: string; fg: string; iconBg: string }[] = [
    { key: "field", icon: "weather-night", title: ui.tonight, sub: ui.my_field, bg: colors.night, fg: "#fff", iconBg: "rgba(255,255,255,0.14)" },
    { key: "volunteer", icon: "account-group-outline", title: ui.village_mode, sub: "Paala Mitra", bg: colors.surface, fg: colors.ink, iconBg: colors.primarySoft },
    { key: "smoke", icon: "weather-fog", title: ui.smoke_night, sub: "Saanjha Dhuaan", bg: colors.surface, fg: colors.ink, iconBg: colors.primarySoft },
    { key: "damage", icon: "file-document-outline", title: ui.damage_record, sub: "Nuksaan ka Saboot", bg: colors.surface, fg: colors.ink, iconBg: colors.primarySoft },
  ];
  return (
    <View style={{ flex: 1 }}>
      <Header onBack={onBack} right={<Text style={s.langTag}>{lang.native}</Text>} />
      <ScrollView contentContainerStyle={s.wrap}>
        <Text style={s.h1}>{ui.home_title}</Text>
        <View style={s.grid}>
          {tiles.map((t) => (
            <Pressable
              key={t.key}
              onPress={() => onPick(t.key)}
              accessibilityRole="button"
              accessibilityLabel={t.title}
              style={({ pressed }) => [s.tile, { width: tile, height: tile, backgroundColor: t.bg }, pressed && { opacity: 0.88 }]}
            >
              <View style={[s.iconWrap, { backgroundColor: t.iconBg, width: tile * 0.4, height: tile * 0.4, borderRadius: tile * 0.2 }]}>
                <Icon name={t.icon} size={tile * 0.22} color={t.fg === "#fff" ? "#fff" : colors.primary} />
              </View>
              <Text style={[s.title, { color: t.fg }]} numberOfLines={3}>{t.title}</Text>
              <Text style={[s.sub, { color: t.fg === "#fff" ? "#C9D6CD" : colors.muted }]} numberOfLines={1}>{t.sub}</Text>
            </Pressable>
          ))}
        </View>
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { padding: 16, gap: 14, maxWidth: 640, alignSelf: "center", width: "100%" },
  langTag: { fontSize: 14, color: colors.muted },
  h1: { fontSize: 26, fontWeight: "700", color: colors.ink },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 12 },
  tile: {
    borderRadius: radius.lg, borderWidth: 1, borderColor: colors.line, padding: 12,
    alignItems: "center", justifyContent: "center", gap: 8,
  },
  iconWrap: { alignItems: "center", justifyContent: "center" },
  title: { fontSize: 18, fontWeight: "700", textAlign: "center", lineHeight: 24 },
  sub: { fontSize: 13, textAlign: "center" },
});
