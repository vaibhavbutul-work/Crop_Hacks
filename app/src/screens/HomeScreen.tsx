import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import type { Lang } from "../api";
import { colors, radius } from "../theme";
import { Header, Icon, type IconName } from "../ui";

export type HomeTarget = "field" | "volunteer" | "smoke" | "damage";

type Props = { lang: Lang; onPick: (t: HomeTarget) => void; onBack: () => void };

export default function HomeScreen({ lang, onPick, onBack }: Props) {
  const ui = lang.ui;
  const tiles: { key: HomeTarget; icon: IconName; title: string; sub: string; primary?: boolean }[] = [
    { key: "field", icon: "weather-night", title: ui.tonight, sub: ui.my_field, primary: true },
    { key: "volunteer", icon: "account-group-outline", title: ui.village_mode, sub: "Paala Mitra · 10–20 farmers" },
    { key: "smoke", icon: "weather-fog", title: ui.smoke_night, sub: "Saanjha Dhuaan" },
    { key: "damage", icon: "file-document-outline", title: ui.damage_record, sub: "Nuksaan ka Saboot" },
  ];
  return (
    <View style={{ flex: 1 }}>
      <Header onBack={onBack} right={<Text style={s.langTag}>{lang.native}</Text>} />
      <ScrollView contentContainerStyle={s.wrap}>
        <Text style={s.h1}>{ui.home_title}</Text>
        {tiles.map((t) => (
          <Pressable
            key={t.key}
            onPress={() => onPick(t.key)}
            accessibilityRole="button"
            accessibilityLabel={t.title}
            style={({ pressed }) => [s.tile, t.primary && s.tilePrimary, pressed && { opacity: 0.88 }]}
          >
            <View style={[s.iconWrap, t.primary && { backgroundColor: "rgba(255,255,255,0.14)" }]}>
              <Icon name={t.icon} size={30} color={t.primary ? "#fff" : colors.primary} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={[s.title, t.primary && { color: "#fff" }]}>{t.title}</Text>
              <Text style={[s.sub, t.primary && { color: "#C9D6CD" }]}>{t.sub}</Text>
            </View>
            <Icon name="chevron-right" size={24} color={t.primary ? "#fff" : colors.faint} />
          </Pressable>
        ))}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { padding: 16, gap: 12, maxWidth: 820, alignSelf: "center", width: "100%" },
  langTag: { fontSize: 14, color: colors.muted },
  h1: { fontSize: 26, fontWeight: "700", color: colors.ink, marginBottom: 4 },
  tile: {
    flexDirection: "row", alignItems: "center", gap: 14, padding: 16, borderRadius: radius.lg,
    backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line,
  },
  tilePrimary: { backgroundColor: colors.night, borderColor: colors.night, paddingVertical: 22 },
  iconWrap: { width: 56, height: 56, borderRadius: 28, backgroundColor: colors.primarySoft, alignItems: "center", justifyContent: "center" },
  title: { fontSize: 19, fontWeight: "700", color: colors.ink },
  sub: { fontSize: 14, color: colors.muted, marginTop: 2 },
});
