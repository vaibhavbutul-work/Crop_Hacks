"""WhatsApp Cloud API sender (Meta), with the network faked."""
import pytest

from paala import envfile, notify


@pytest.fixture
def cloud(monkeypatch):
    for k in ("NOTIFY_CHANNELS", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_CLOUD_TEMPLATE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("WHATSAPP_CLOUD_TOKEN", "test-token")
    monkeypatch.setenv("WHATSAPP_CLOUD_PHONE_ID", "1234")
    sent = []

    def fake_post(self, payload):
        sent.append(payload)
        if payload["type"] == "text" and payload["to"].endswith("0047"):
            raise notify.SendError("WhatsApp error 131047: Re-engagement message", notify.WhatsAppCloud.HINTS[131047])
        return {"messages": [{"id": f"wamid.{len(sent)}"}]}

    monkeypatch.setattr(notify.WhatsAppCloud, "_post", fake_post)
    return sent


def test_keys_switch_it_on(cloud, monkeypatch):
    assert [p.channel for p in notify.providers()] == ["whatsapp"]
    monkeypatch.delenv("WHATSAPP_CLOUD_TOKEN")
    assert notify.providers() == []


def test_sends_plain_text_without_plus(cloud):
    r = notify.WhatsAppCloud().send("+919000000001", "Frost tonight", "hi")
    assert r == {"status": "sent", "provider": "whatsapp-cloud", "id": "wamid.1"}
    assert cloud[0]["to"] == "919000000001" and cloud[0]["text"]["body"] == "Frost tonight"


def test_outside_24h_without_template_gives_a_plain_hint(cloud):
    with pytest.raises(notify.SendError) as e:
        notify.WhatsAppCloud().send("+919000000047", "Frost tonight", "hi")
    assert "24 hours" in e.value.hint


def test_outside_24h_falls_back_to_template(cloud, monkeypatch):
    monkeypatch.setenv("WHATSAPP_CLOUD_TEMPLATE", "frost_alert")
    r = notify.WhatsAppCloud().send("+919000000047", "Frost\ntonight", "hi")
    assert r["status"] == "sent"
    tpl = cloud[-1]["template"]
    assert tpl["name"] == "frost_alert" and tpl["components"][0]["parameters"][0]["text"] == "Frost tonight"


def test_group_notify_reports_hint_per_farmer(cloud):
    from datetime import date

    from paala import village

    g = village.create_group({"village": "A", "volunteer": "S", "lat": 27.6, "lon": 75.1, "lang": "hi"})
    village.add_farmer(g["code"], {"name": "Ok", "crop": "tomato", "sown_days": 50, "phone": "+919000000001"})
    village.add_farmer(g["code"], {"name": "Late", "crop": "tomato", "sown_days": 50, "phone": "+919000000047"})
    import paala.notify as n

    real = n.village.check_group
    n.village.check_group = lambda code, night=None, corr=None: _all_red(real(code, night, corr))
    try:
        r = notify.notify_group(g["code"], date(2023, 1, 15), 1.5)
    finally:
        n.village.check_group = real
    by = {m["name"]: m["deliveries"][0] for m in r["messages"]}
    assert by["Ok"]["status"] == "sent"
    assert by["Late"]["status"] == "failed" and "24 hours" in by["Late"]["hint"]
    # pressing Send again retries the failed one but not the sent one
    r2 = notify.notify_group(g["code"], date(2023, 1, 15), 1.5, only_at_risk=False)
    by2 = {m["name"]: m["deliveries"][0]["status"] for m in r2["messages"]}
    assert by2 == {"Ok": "already_sent", "Late": "failed"}


def _all_red(check):
    for r in check["results"]:
        r["advisory"]["risk"] = "red"
    return check


def test_envfile_loads_without_overriding(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text('# comment\nPP_A=1\nexport PP_B="two"\nPP_C=\nPP_D=keep\n', encoding="utf-8")
    monkeypatch.setenv("PP_D", "already")
    for k in ("PP_A", "PP_B", "PP_C"):
        monkeypatch.delenv(k, raising=False)
    assert envfile.load(f) == ["PP_A", "PP_B"]
    import os

    assert os.environ["PP_A"] == "1" and os.environ["PP_B"] == "two" and os.environ["PP_D"] == "already"
    for k in ("PP_A", "PP_B"):
        monkeypatch.delenv(k)
