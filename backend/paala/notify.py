"""Send tonight's advice to farmers: SMS and WhatsApp.

Providers sit behind one small interface and are switched on by environment variables:

  NOTIFY_CHANNELS=sms,whatsapp       which channels to send automatically (empty = none)
  SMS via Amazon SNS                 needs an active AWS account; for India also a DLT-registered
                                     sender ID and message template (TRAI rules)
  WhatsApp via Meta's Cloud API      WHATSAPP_CLOUD_TOKEN and WHATSAPP_CLOUD_PHONE_ID (docs/WHATSAPP.md); works today,
                                     without the AWS account
  WhatsApp via AWS End User Messaging Social
                                     WHATSAPP_PHONE_NUMBER_ID (origination id) and WHATSAPP_TEMPLATE
                                     (a Meta-approved template with one text parameter)

With no channel configured nothing is sent automatically: every message is still written to the
outbox (so the volunteer sees exactly what would go out) and the API returns ready-made WhatsApp
and SMS links the volunteer can tap to send from their own phone.
"""
from __future__ import annotations

import json
import os
import urllib.parse
from datetime import date
from typing import Protocol

from . import village
from .store import get_store


class Provider(Protocol):
    channel: str

    def send(self, phone: str, text: str, lang: str) -> dict: ...


class SnsSms:
    channel = "sms"

    def __init__(self):
        import boto3  # Lambda runtime

        self.client = boto3.client("sns")
        self.sender_id = os.environ.get("SMS_SENDER_ID")

    def send(self, phone: str, text: str, lang: str) -> dict:
        attrs = {"AWS.SNS.SMS.SMSType": {"DataType": "String", "StringValue": "Transactional"}}
        if self.sender_id:
            attrs["AWS.SNS.SMS.SenderID"] = {"DataType": "String", "StringValue": self.sender_id}
        res = self.client.publish(PhoneNumber=phone, Message=text, MessageAttributes=attrs)
        return {"status": "sent", "provider": "sns", "id": res.get("MessageId")}


class WhatsAppSocial:
    """AWS End User Messaging Social. Business-initiated WhatsApp messages must use an approved template."""

    channel = "whatsapp"

    def __init__(self):
        import boto3

        self.client = boto3.client("socialmessaging")
        self.origin = os.environ["WHATSAPP_PHONE_NUMBER_ID"]
        self.template = os.environ.get("WHATSAPP_TEMPLATE", "frost_alert")

    def send(self, phone: str, text: str, lang: str) -> dict:
        message = {
            "messaging_product": "whatsapp", "to": phone, "type": "template",
            "template": {
                "name": self.template, "language": {"code": lang},
                "components": [{"type": "body", "parameters": [{"type": "text", "text": text[:1000]}]}],
            },
        }
        res = self.client.send_whatsapp_message(
            originationPhoneNumberId=self.origin, message=json.dumps(message).encode("utf-8"), metaApiVersion="v20.0",
        )
        return {"status": "sent", "provider": "whatsapp", "id": res.get("messageId")}


class SendError(Exception):
    """A provider refused one message; `hint` says in plain words how to fix it."""

    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message)
        self.hint = hint


class WhatsAppCloud:
    """Meta's WhatsApp Cloud API, called directly (no AWS needed).

    WHATSAPP_CLOUD_TOKEN      access token from the Meta app (keep it in .env, never in git)
    WHATSAPP_CLOUD_PHONE_ID   the sending phone number's id (Meta app > WhatsApp > API Setup)
    WHATSAPP_CLOUD_TEMPLATE   optional: an approved template with one {{1}} body parameter, used when the farmer
                              has not written to the number in the last 24 hours (WhatsApp's rule)
    WHATSAPP_CLOUD_TEMPLATE_LANG  that template's language code (default en)
    """

    channel = "whatsapp"
    API = "https://graph.facebook.com/v21.0"
    HINTS = {
        131047: "This farmer has not messaged the alert number in the last 24 hours. Ask them to send any WhatsApp "
                "message (for example \"hi\") to the alert number, then press Send again.",
        131030: "This number is not on the test number's allowed list. Add and verify it in the Meta app "
                "(WhatsApp > API Setup > To), then press Send again.",
        190: "The WhatsApp access token is wrong or has expired. Make a new one in the Meta app, put it in .env and restart "
             "the server.",
        131026: "This number cannot receive WhatsApp messages (not on WhatsApp?).",
    }

    def __init__(self):
        self.token = os.environ["WHATSAPP_CLOUD_TOKEN"]
        self.phone_id = os.environ["WHATSAPP_CLOUD_PHONE_ID"]
        self.template = os.environ.get("WHATSAPP_CLOUD_TEMPLATE") or None
        self.template_lang = os.environ.get("WHATSAPP_CLOUD_TEMPLATE_LANG", "en")

    def _post(self, payload: dict) -> dict:
        import urllib.error
        import urllib.request

        req = urllib.request.Request(
            f"{self.API}/{self.phone_id}/messages", data=json.dumps(payload).encode("utf-8"), method="POST",
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json",
                     "User-Agent": "paala-pehredaar/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            try:
                err = json.load(e).get("error", {})
            except Exception:  # noqa: BLE001
                err = {}
            code = err.get("code")
            raise SendError(f"WhatsApp error {code}: {err.get('message', e.reason)}"[:200], self.HINTS.get(code)) from e

    def send(self, phone: str, text: str, lang: str) -> dict:
        to = phone.lstrip("+")
        try:
            res = self._post({"messaging_product": "whatsapp", "to": to, "type": "text",
                              "text": {"body": text[:4096], "preview_url": False}})
        except SendError as e:
            if not (self.template and str(e).startswith("WhatsApp error 131047")):
                raise
            # Outside the 24-hour window: only an approved template may start the conversation.
            body = " ".join(text.split())[:1000]  # template parameters may not contain new lines
            res = self._post({"messaging_product": "whatsapp", "to": to, "type": "template", "template": {
                "name": self.template, "language": {"code": self.template_lang},
                "components": [{"type": "body", "parameters": [{"type": "text", "text": body}]}]}})
        msg_id = (res.get("messages") or [{}])[0].get("id")
        return {"status": "sent", "provider": "whatsapp-cloud", "id": msg_id}


def providers() -> list[Provider]:
    """AWS first (SNS SMS, End User Messaging Social WhatsApp); Meta's Cloud API when its keys are in the environment."""
    wanted = {c.strip() for c in os.environ.get("NOTIFY_CHANNELS", "").split(",") if c.strip()}
    out: list[Provider] = []
    if "sms" in wanted:
        out.append(SnsSms())
    if "whatsapp" in wanted and os.environ.get("WHATSAPP_PHONE_NUMBER_ID"):
        out.append(WhatsAppSocial())
    elif os.environ.get("WHATSAPP_CLOUD_TOKEN") and os.environ.get("WHATSAPP_CLOUD_PHONE_ID"):
        out.append(WhatsAppCloud())  # keys present = switched on
    return out


def links(phone: str, text: str) -> dict:
    """Tap-to-send links: open WhatsApp or the SMS app with the message already typed."""
    q = urllib.parse.quote(text)
    return {"whatsapp": f"https://wa.me/{phone.lstrip('+')}?text={q}", "sms": f"sms:{phone}?body={q}"}


def message_text(result: dict) -> str:
    return result["message"]["text"] + (f" {result['message']['wake_text']}" if result["message"].get("wake_text") else "")


def mask(phone: str) -> str:
    return phone[:3] + "•••••" + phone[-4:]


def notify_group(code: str, night_of: date | None = None, correction_c: float | None = None, only_at_risk: bool = True,
                 send: list[Provider] | None = None) -> dict:
    """Check the group and message every farmer who needs to act tonight (or everyone)."""
    check = village.check_group(code, night_of, correction_c)
    active = providers() if send is None else send
    store = get_store()
    gcode = check["group"]["code"]
    out = []
    for r in check["results"]:
        f = r["farmer"]
        at_risk = r["advisory"]["risk"] in ("red", "yellow")
        if only_at_risk and not at_risk:
            continue
        text = message_text(r)
        entry = {"farmer_id": f["id"], "name": f["name"], "risk": r["advisory"]["risk"], "lang": f["lang"], "text": text,
                 "phone": mask(f["phone"]) if f.get("phone") else None, "deliveries": []}
        if f.get("phone"):
            entry["links"] = links(f["phone"], text)
            for p in active:
                key = f"MSG#{check['night_of']}#{f['id']}#{p.channel}"
                done = store.get(f"GROUP#{gcode}", key)
                if done and done.get("status") == "sent":
                    entry["deliveries"].append({"channel": p.channel, "status": "already_sent"})
                    continue
                try:
                    result = p.send(f["phone"], text, f["lang"])
                except Exception as e:  # noqa: BLE001 - one failed farmer must not stop the rest
                    result = {"status": "failed", "error": str(e)[:200]}
                    if getattr(e, "hint", None):
                        result["hint"] = e.hint
                store.put({"pk": f"GROUP#{gcode}", "sk": key, "kind": "message", "channel": p.channel,
                           "farmer_id": f["id"], "night_of": check["night_of"], "at": village.now_ist().isoformat(timespec="seconds"),
                           **{k: v for k, v in result.items() if k in ("status", "provider", "id", "error", "hint")}})
                entry["deliveries"].append({"channel": p.channel, **{k: v for k, v in result.items() if k != "id"}})
        if not active or not f.get("phone"):
            # Outbox: what would be sent, so nothing is silently lost.
            store.put({"pk": f"GROUP#{gcode}", "sk": f"MSG#{check['night_of']}#{f['id']}#outbox", "kind": "message",
                       "channel": "outbox", "farmer_id": f["id"], "night_of": check["night_of"], "status": "not_sent",
                       "reason": "no phone number" if not f.get("phone") else "automatic sending not set up",
                       "at": village.now_ist().isoformat(timespec="seconds")})
        out.append(entry)
    return {
        "night_of": check["night_of"],
        "automatic": [p.channel for p in active],
        "counts": check["counts"],
        "messages": out,
        "without_phone": [m["name"] for m in out if not m["phone"]],
    }


def nightly(event=None, context=None) -> dict:  # noqa: ARG001
    """EventBridge Scheduler target (6 PM IST): message every registered group."""
    store = get_store()
    summary = []
    for g in store.query("GROUPS", "GROUP#"):
        try:
            r = notify_group(g["code"])
            summary.append({"group": g["code"], "messages": len(r["messages"])})
        except Exception as e:  # noqa: BLE001
            summary.append({"group": g["code"], "error": str(e)[:200]})
    print(json.dumps({"nightly": summary}))
    return {"groups": len(summary)}


# ---------------------------------------------------------------- Step Functions steps (infra/template.yaml)

def list_groups(event=None, context=None) -> dict:  # noqa: ARG001
    """Step 1 of the nightly state machine: every registered village group.

    The 6 PM schedule starts the run with {}. A demo run can pass {"night_of": "2023-01-15", "correction_c": 1.5}
    to replay a past cold wave through the same pipeline.
    """
    event = event or {}
    extra = {k: event[k] for k in ("night_of", "correction_c") if event.get(k) is not None}
    return {"groups": [{"code": g["code"], **extra} for g in get_store().query("GROUPS", "GROUP#")]}


def notify_one(event, context=None) -> dict:  # noqa: ARG001
    """Step 2 (run in parallel by a Map state): check one group and message its at-risk farmers."""
    night = date.fromisoformat(event["night_of"]) if event.get("night_of") else None
    corr = float(event["correction_c"]) if event.get("correction_c") is not None else None
    r = notify_group(event["code"], night, corr)
    return {"group": event["code"], "night_of": r["night_of"], "messages": len(r["messages"]),
            "sent": sum(1 for m in r["messages"] for d in m["deliveries"] if d.get("status") == "sent")}
