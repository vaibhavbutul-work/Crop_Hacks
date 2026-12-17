import * as Speech from "expo-speech";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import type { Lang } from "../api";
import { colors, radius, speechCode } from "../theme";
import { Header, Icon } from "../ui";

type Props = { languages: Lang[]; current?: string; onPick: (lang: Lang) => void };

export default function LanguageScreen({ languages, current, onPick }: Props) {
  return (
    <View style={{ flex: 1 }}>
      <Header />
      <ScrollView contentContainerStyle={styles.wrap}>
        <Text style={styles.title}>भाषा चुनें</Text>
        <Text style={styles.sub}>Choose your language · the app will speak to you in it</Text>
        <View style={styles.grid}>
          {languages.map((l) => {
            const active = l.code === current;
            return (
              <Pressable
                key={l.code}
                accessibilityRole="button"
                accessibilityLabel={`${l.native}, ${l.english}`}
                style={({ pressed }) => [styles.row, active && styles.rowActive, pressed && { opacity: 0.85 }]}
                onPress={() => {
                  Speech.stop();
                  Speech.speak(l.native, { language: speechCode[l.code] });
                  onPick(l);
                }}
              >
                <View style={{ flex: 1 }}>
                  <Text style={styles.native}>{l.native}</Text>
                  <Text style={styles.english}>{l.english}</Text>
                </View>
                <Icon name={active ? "check-circle" : "chevron-right"} size={22} color={active ? colors.primary : colors.faint} />
              </Pressable>
            );
          })}
        </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 20, gap: 6, maxWidth: 760, width: "100%", alignSelf: "center" },
  title: { fontSize: 28, fontWeight: "700", color: colors.ink, marginTop: 8 },
  sub: { fontSize: 15, color: colors.muted, marginBottom: 16 },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  row: {
    flexGrow: 1, flexBasis: 220, flexDirection: "row", alignItems: "center", paddingVertical: 14, paddingHorizontal: 16,
    backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.line,
  },
  rowActive: { borderColor: colors.primary, backgroundColor: colors.primarySoft },
  native: { fontSize: 21, fontWeight: "600", color: colors.ink },
  english: { fontSize: 13, color: colors.muted, marginTop: 2 },
});
