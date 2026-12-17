import * as Speech from "expo-speech";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import type { Lang } from "../api";
import { colors, speechCode } from "../theme";

type Props = { languages: Lang[]; onPick: (lang: Lang) => void };

export default function LanguageScreen({ languages, onPick }: Props) {
  return (
    <ScrollView contentContainerStyle={styles.wrap}>
      <Text style={styles.logo}>🛡️🌾</Text>
      <Text style={styles.title}>Paala Pehredaar</Text>
      <Text style={styles.sub}>पाला पहरेदार · Frost guard for your crop</Text>
      <Text style={styles.prompt}>🗣️ भाषा चुनें · Choose your language</Text>
      <View style={styles.grid}>
        {languages.map((l) => (
          <Pressable
            key={l.code}
            accessibilityRole="button"
            accessibilityLabel={`${l.native} ${l.english}`}
            style={({ pressed }) => [styles.tile, pressed && styles.pressed]}
            onPress={() => {
              Speech.stop();
              Speech.speak(l.native, { language: speechCode[l.code] });
              onPick(l);
            }}
          >
            <Text style={styles.native}>{l.native}</Text>
            <Text style={styles.english}>{l.english}</Text>
          </Pressable>
        ))}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 20, alignItems: "center", gap: 6 },
  logo: { fontSize: 56, marginTop: 24 },
  title: { fontSize: 30, fontWeight: "800", color: colors.brand },
  sub: { fontSize: 16, color: colors.muted, marginBottom: 16 },
  prompt: { fontSize: 18, fontWeight: "600", color: colors.ink, marginBottom: 8 },
  grid: { flexDirection: "row", flexWrap: "wrap", justifyContent: "center", gap: 12, maxWidth: 720 },
  tile: {
    width: 150, paddingVertical: 18, borderRadius: 16, backgroundColor: colors.card,
    borderWidth: 2, borderColor: colors.line, alignItems: "center",
  },
  pressed: { borderColor: colors.brand, transform: [{ scale: 0.97 }] },
  native: { fontSize: 24, fontWeight: "700", color: colors.ink },
  english: { fontSize: 13, color: colors.muted, marginTop: 4 },
});
