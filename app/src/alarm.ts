// Jaago: wake the farmer at the critical hour on a red night.
// Phone app: a scheduled local notification on a high-priority "jaago" channel (rings even when the app is closed).
// Website: a browser notification plus a repeating alarm tone, while the page stays open.
import { Platform } from "react-native";

import { remember } from "./share";

export type AlarmResult = { ok: true; at: Date } | { ok: false; reason: string };

const CHANNEL = "jaago";
let webTimer: ReturnType<typeof setTimeout> | null = null;
let ringing: { stop: () => void } | null = null;
let onRing: ((title: string, body: string) => void) | null = null;

/** The screen registers this to show its big "Jaago! / Stop" banner when the web alarm rings. */
export function setRingHandler(fn: ((title: string, body: string) => void) | null) {
  onRing = fn;
}

function tone(): { stop: () => void } {
  const Ctx = (window as unknown as { AudioContext?: typeof AudioContext; webkitAudioContext?: typeof AudioContext }).AudioContext
    ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctx) return { stop: () => {} };
  const ctx = new Ctx();
  let on = true;
  const beep = () => {
    if (!on) return;
    for (let i = 0; i < 3; i++) {
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.type = "square";
      o.frequency.value = 880;
      g.gain.value = 0.25;
      o.connect(g).connect(ctx.destination);
      const t = ctx.currentTime + i * 0.25;
      o.start(t);
      o.stop(t + 0.15);
    }
  };
  beep();
  const id = setInterval(beep, 1200);
  return { stop: () => { on = false; clearInterval(id); void ctx.close(); } };
}

export function stopRinging() {
  ringing?.stop();
  ringing = null;
}

/** For testing: ring now (web). */
export function ringNow(title: string, body: string) {
  stopRinging();
  ringing = tone();
  try {
    if (typeof Notification !== "undefined" && Notification.permission === "granted") new Notification(title, { body });
  } catch {
    /* some browsers only allow notifications from a service worker */
  }
  onRing?.(title, body);
}

export async function setWakeAlarm(at: Date, title: string, body: string): Promise<AlarmResult> {
  if (at.getTime() <= Date.now()) return { ok: false, reason: "That time has already passed." };
  if (Platform.OS === "web") {
    if (typeof Notification !== "undefined" && Notification.permission === "default") {
      try { await Notification.requestPermission(); } catch { /* the tone still plays */ }
    }
    if (webTimer) clearTimeout(webTimer);
    webTimer = setTimeout(() => ringNow(title, body), at.getTime() - Date.now());
    remember.set("alarm", at.toISOString());
    return { ok: true, at };
  }
  const N = await import("expo-notifications");
  const perm = await N.requestPermissionsAsync();
  if (!perm.granted) return { ok: false, reason: "Notifications are off for this app. Allow them in phone settings." };
  N.setNotificationHandler({
    handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: false }),
  });
  if (Platform.OS === "android") {
    await N.setNotificationChannelAsync(CHANNEL, {
      name: "Jaago (frost wake-up)",
      importance: N.AndroidImportance.MAX,
      sound: "default",
      vibrationPattern: [0, 800, 400, 800, 400, 800],
      bypassDnd: true,
      lockscreenVisibility: N.AndroidNotificationVisibility.PUBLIC,
    });
  }
  const previous = remember.get("alarm_id");
  if (previous) await N.cancelScheduledNotificationAsync(previous).catch(() => {});
  const id = await N.scheduleNotificationAsync({
    content: { title, body, sound: "default", priority: N.AndroidNotificationPriority.MAX },
    trigger: { type: N.SchedulableTriggerInputTypes.DATE, date: at, channelId: CHANNEL, delivery: "alarmClock" },
  });
  remember.set("alarm_id", id);
  remember.set("alarm", at.toISOString());
  return { ok: true, at };
}

export async function cancelWakeAlarm() {
  if (webTimer) clearTimeout(webTimer);
  webTimer = null;
  stopRinging();
  if (Platform.OS !== "web") {
    const id = remember.get("alarm_id");
    if (id) {
      const N = await import("expo-notifications");
      await N.cancelScheduledNotificationAsync(id).catch(() => {});
    }
  }
  remember.set("alarm", null);
  remember.set("alarm_id", null);
}

export const alarmSetFor = (): string | null => remember.get("alarm");
