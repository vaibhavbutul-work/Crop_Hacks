"""Spoken advice with Amazon Polly (Hindi and Indian English voices), cached in S3.

The app speaks with the phone's own voices first; many cheap Android phones have no Hindi voice installed,
so on AWS the app can ask here for an MP3 instead. Languages without a Polly voice return 404 and the app
keeps using the phone's voice (or, later, clips stitched from pre-recorded audio).
"""
from __future__ import annotations

import hashlib

from . import messages
from .blobs import get_blobs
from .events import touch

POLLY_LANG = {"hi": "hi-IN", "en": "en-IN"}


class NoVoice(LookupError):
    pass


def _polly():
    import boto3

    return boto3.client("polly")


def speak(text: str, lang: str, client=None) -> bytes:
    text = (text or "").strip()[:1500]
    if not text:
        raise ValueError("text is required")
    voice = messages.lang_pack(lang).get("polly_voice")
    if not voice or lang not in POLLY_LANG:
        raise NoVoice(f"no Polly voice for {lang}")
    key = "speech/" + hashlib.sha256(f"{voice}|{lang}|{text}".encode()).hexdigest()[:32] + ".mp3"
    blobs = get_blobs()
    cached = blobs.get(key)
    if cached:
        return cached[0]
    touch("polly", "neural voice")
    res = (client or _polly()).synthesize_speech(Text=text, VoiceId=voice, Engine="neural", LanguageCode=POLLY_LANG[lang],
                                                 OutputFormat="mp3")
    audio = res["AudioStream"].read()
    blobs.put(key, audio, "audio/mpeg")
    return audio
