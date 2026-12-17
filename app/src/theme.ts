export const colors = {
  bg: "#FFF8EE",
  card: "#FFFFFF",
  ink: "#1B1B1B",
  muted: "#5F5A52",
  line: "#E8DFD1",
  brand: "#1F4E79",
  red: "#C62828",
  redBg: "#FDECEA",
  yellow: "#B26A00",
  yellowBg: "#FFF4D6",
  green: "#2E7D32",
  greenBg: "#E8F5E9",
};

export const riskStyle = {
  red: { fg: colors.red, bg: colors.redBg, emoji: "🔴" },
  yellow: { fg: colors.yellow, bg: colors.yellowBg, emoji: "🟡" },
  green: { fg: colors.green, bg: colors.greenBg, emoji: "🟢" },
  none_region: { fg: colors.green, bg: colors.greenBg, emoji: "🟢" },
} as const;

// BCP 47 codes for on-device text-to-speech (Android ships voices for most Indian languages).
export const speechCode: Record<string, string> = {
  hi: "hi-IN", en: "en-IN", bn: "bn-IN", mr: "mr-IN", te: "te-IN", ta: "ta-IN", gu: "gu-IN",
  ur: "ur-IN", kn: "kn-IN", or: "or-IN", ml: "ml-IN", pa: "pa-IN", as: "as-IN",
};
