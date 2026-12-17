// Small shared building blocks so every screen looks consistent.
import { MaterialCommunityIcons } from "@expo/vector-icons";
import type { ComponentProps, ReactNode } from "react";
import { Image, Pressable, StyleSheet, Text, TextInput, View, type TextInputProps } from "react-native";

import { cropPhotos } from "./cropPhotos";
import { colors, radius } from "./theme";

export type IconName = ComponentProps<typeof MaterialCommunityIcons>["name"];

export function Icon({ name, size = 20, color = colors.ink }: { name: IconName; size?: number; color?: string }) {
  return <MaterialCommunityIcons name={name} size={size} color={color} />;
}

export function Header({ right, onBack }: { right?: ReactNode; onBack?: () => void }) {
  return (
    <View style={s.header}>
      {onBack ? (
        <Pressable onPress={onBack} accessibilityRole="button" accessibilityLabel="Back" hitSlop={12} style={s.headerBtn}>
          <Icon name="arrow-left" size={22} color={colors.ink} />
        </Pressable>
      ) : null}
      <View style={s.brand}>
        <Icon name="shield-half-full" size={22} color={colors.primary} />
        <Text style={s.brandText}>Paala Pehredaar</Text>
      </View>
      <View style={{ flex: 1 }} />
      {right}
    </View>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: object }) {
  return <View style={[s.card, style]}>{children}</View>;
}

export function Label({ children, icon }: { children: ReactNode; icon?: IconName }) {
  return (
    <View style={s.labelRow}>
      {icon ? <Icon name={icon} size={16} color={colors.muted} /> : null}
      <Text style={s.label}>{children}</Text>
    </View>
  );
}

export function Chip({ label, active, onPress, icon }: { label: string; active: boolean; onPress: () => void; icon?: IconName }) {
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ selected: active }}
      style={({ pressed }) => [s.chip, active && s.chipActive, pressed && { opacity: 0.85 }]}
    >
      {icon ? <Icon name={icon} size={16} color={active ? colors.primary : colors.muted} /> : null}
      <Text style={[s.chipText, active && { color: colors.primary, fontWeight: "600" }]}>{label}</Text>
    </Pressable>
  );
}

export function CropPhoto({ id, name, size = 96 }: { id: string; name: string; size?: number }) {
  const src = cropPhotos[id];
  if (src) return <Image source={src} style={{ width: size, height: size * 0.75, borderRadius: radius.sm }} resizeMode="cover" />;
  return (
    <View style={[s.placeholder, { width: size, height: size * 0.75 }]}>
      <Icon name="sprout-outline" size={size / 3.2} color={colors.primary} />
      <Text style={s.placeholderText} numberOfLines={1}>{name}</Text>
    </View>
  );
}

export function PrimaryButton({ label, onPress, icon, disabled, color = colors.primary }: {
  label: string; onPress: () => void; icon?: IconName; disabled?: boolean; color?: string;
}) {
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      accessibilityRole="button"
      style={({ pressed }) => [s.primary, { backgroundColor: color }, (pressed || disabled) && { opacity: 0.8 }]}
    >
      {icon ? <Icon name={icon} size={22} color="#fff" /> : null}
      <Text style={s.primaryText}>{label}</Text>
    </Pressable>
  );
}

export function clock(iso: string | null | undefined) {
  if (!iso) return "";
  const d = new Date(iso);
  const h = d.getHours();
  return `${h % 12 || 12}:${String(d.getMinutes()).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}

export function hhmmLabel(hhmm: string) {
  const [h, m] = hhmm.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}

export function Input(props: TextInputProps) {
  return <TextInput placeholderTextColor={colors.faint} {...props} style={[s.input, props.style]} />;
}

export function SecondaryButton({ label, onPress, icon, disabled }: { label: string; onPress: () => void; icon?: IconName; disabled?: boolean }) {
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      accessibilityRole="button"
      style={({ pressed }) => [s.secondary, (pressed || disabled) && { opacity: 0.7 }]}
    >
      {icon ? <Icon name={icon} size={20} color={colors.primary} /> : null}
      <Text style={s.secondaryText}>{label}</Text>
    </Pressable>
  );
}

export function ErrorText({ children }: { children: ReactNode }) {
  return children ? <Text style={s.error}>{children}</Text> : null;
}

const s = StyleSheet.create({
  input: {
    borderWidth: 1, borderColor: colors.line, borderRadius: radius.md, padding: 12, fontSize: 17,
    backgroundColor: colors.surfaceAlt, color: colors.ink,
  },
  secondary: {
    flexDirection: "row", gap: 8, alignItems: "center", justifyContent: "center", paddingVertical: 12, paddingHorizontal: 16,
    borderRadius: radius.md, borderWidth: 1, borderColor: colors.primary, backgroundColor: colors.primarySoft,
  },
  secondaryText: { color: colors.primary, fontWeight: "700", fontSize: 16 },
  error: { color: colors.danger, fontSize: 14 },
  header: {
    flexDirection: "row", alignItems: "center", gap: 10, paddingHorizontal: 16, paddingVertical: 12,
    borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.line, backgroundColor: colors.bg,
  },
  headerBtn: { padding: 4 },
  brand: { flexDirection: "row", alignItems: "center", gap: 8 },
  brandText: { fontSize: 17, fontWeight: "700", color: colors.ink, letterSpacing: 0.2 },
  card: { backgroundColor: colors.surface, borderRadius: radius.lg, padding: 16, borderWidth: 1, borderColor: colors.line, gap: 12 },
  labelRow: { flexDirection: "row", alignItems: "center", gap: 6 },
  label: { fontSize: 13, fontWeight: "600", color: colors.muted, letterSpacing: 0.3, textTransform: "uppercase" },
  chip: {
    flexDirection: "row", alignItems: "center", gap: 6, paddingVertical: 9, paddingHorizontal: 14,
    borderRadius: 999, borderWidth: 1, borderColor: colors.line, backgroundColor: colors.surfaceAlt,
  },
  chipActive: { borderColor: colors.primary, backgroundColor: colors.primarySoft },
  chipText: { fontSize: 14, color: colors.ink },
  placeholder: {
    borderRadius: radius.sm, backgroundColor: colors.primarySoft, alignItems: "center", justifyContent: "center", gap: 2, padding: 4,
  },
  placeholderText: { fontSize: 11, color: colors.primary, fontWeight: "600" },
  primary: { flexDirection: "row", gap: 10, alignItems: "center", justifyContent: "center", borderRadius: radius.md, paddingVertical: 16, paddingHorizontal: 18 },
  primaryText: { color: "#fff", fontSize: 18, fontWeight: "700" },
});
