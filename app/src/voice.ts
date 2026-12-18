// Listen button: a natural Amazon Polly voice when the server has one (Hindi, Indian English on AWS),
// otherwise the phone's own text-to-speech voice. Many low-cost Android phones have no Hindi voice installed,
// which is why the server voice comes first when it is available.
import { createAudioPlayer, type AudioPlayer } from "expo-audio";
import * as Speech from "expo-speech";

import { API_URL } from "./api";
import { speechCode } from "./theme";

const POLLY_LANGS = new Set(["hi", "en"]);
let serverVoice: boolean | null = null; // null = not tried yet; false = not available here, stop asking
let player: AudioPlayer | null = null;

export type VoiceSource = "server" | "phone";

function phone(text: string, lang: string, onDone: () => void) {
  Speech.speak(text, { language: speechCode[lang], rate: 0.9, onDone, onStopped: onDone, onError: onDone });
}

export async function speak(text: string, lang: string, onDone: () => void): Promise<VoiceSource> {
  stop();
  if (POLLY_LANGS.has(lang) && serverVoice !== false) {
    const url = `${API_URL}/speak?${new URLSearchParams({ text, lang }).toString()}`;
    try {
      const res = await fetch(url);
      if (res.ok && (res.headers.get("content-type") ?? "").startsWith("audio/")) {
        serverVoice = true;
        player = createAudioPlayer(url);
        player.addListener("playbackStatusUpdate", (st) => {
          if (st.didJustFinish) {
            stop();
            onDone();
          }
        });
        player.play();
        return "server";
      }
      serverVoice = false;
    } catch {
      serverVoice = false;
    }
  }
  phone(text, lang, onDone);
  return "phone";
}

export function stop() {
  void Speech.stop();
  if (player) {
    try {
      player.pause();
      player.remove();
    } catch {
      /* already released */
    }
    player = null;
  }
}
