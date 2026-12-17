// Share or save the picture card. Web: SVG -> PNG via canvas, then the share sheet (phones) or a download.
// Native: the system share sheet with the spoken text (image sharing needs a file module; added with the S3 link later).
import { Platform, Share } from "react-native";

async function svgToPngBlob(svg: string, width = 1080): Promise<Blob> {
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml;charset=utf-8" }));
  try {
    const img = new window.Image();
    await new Promise<void>((resolve, reject) => {
      img.onload = () => resolve();
      img.onerror = () => reject(new Error("could not draw the card"));
      img.src = url;
    });
    const scale = width / img.width;
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = Math.round(img.height * scale);
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("canvas unavailable");
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    return await new Promise<Blob>((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("png failed"))), "image/png"));
  } finally {
    URL.revokeObjectURL(url);
  }
}

export async function shareCard(svg: string, filename: string, text: string): Promise<"shared" | "downloaded" | "text"> {
  if (Platform.OS !== "web") {
    await Share.share({ message: text });
    return "text";
  }
  const blob = await svgToPngBlob(svg);
  const file = new File([blob], `${filename}.png`, { type: "image/png" });
  const nav = navigator as Navigator & { canShare?: (d: ShareData) => boolean };
  if (nav.canShare?.({ files: [file] })) {
    try {
      await nav.share({ files: [file], text });
      return "shared";
    } catch {
      /* cancelled: fall through to download */
    }
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${filename}.png`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  return "downloaded";
}

// Remember small things (group code, smoke night code) on this device.
export const remember = {
  get(key: string): string | null {
    try {
      return Platform.OS === "web" ? window.localStorage.getItem(`paala.${key}`) : null;
    } catch {
      return null;
    }
  },
  set(key: string, value: string | null) {
    try {
      if (Platform.OS !== "web") return;
      if (value == null) window.localStorage.removeItem(`paala.${key}`);
      else window.localStorage.setItem(`paala.${key}`, value);
    } catch {
      /* private mode */
    }
  },
};
