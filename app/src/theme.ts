// A calm, earthy palette: paper background, deep field green, muted risk colours.
export const colors = {
  bg: "#F4F1EA",
  surface: "#FFFFFF",
  surfaceAlt: "#FAF8F3",
  ink: "#1F2621",
  muted: "#6A6F68",
  faint: "#9A9C94",
  line: "#E2DCCF",
  primary: "#25563B",
  primarySoft: "#E3EDE5",
  accent: "#A0661C",
  night: "#22302A",
  danger: "#A3311F",
  dangerSoft: "#F6E7E3",
  caution: "#94650A",
  cautionSoft: "#F7EEDA",
  safe: "#2F6B40",
  safeSoft: "#E6F0E7",
  cold: "#5D7E99",
  warm: "#D9C7A7",
};

export const radius = { sm: 8, md: 12, lg: 16 };

export const riskStyle = {
  red: { fg: colors.danger, bg: colors.dangerSoft, icon: "snowflake-alert" },
  yellow: { fg: colors.caution, bg: colors.cautionSoft, icon: "snowflake" },
  green: { fg: colors.safe, bg: colors.safeSoft, icon: "check-circle-outline" },
  none_region: { fg: colors.safe, bg: colors.safeSoft, icon: "check-circle-outline" },
} as const;

// BCP 47 codes for on-device text-to-speech (Android ships voices for most Indian languages).
export const speechCode: Record<string, string> = {
  hi: "hi-IN", en: "en-IN", bn: "bn-IN", mr: "mr-IN", te: "te-IN", ta: "ta-IN", gu: "gu-IN",
  ur: "ur-IN", kn: "kn-IN", or: "or-IN", ml: "ml-IN", pa: "pa-IN", as: "as-IN",
};
