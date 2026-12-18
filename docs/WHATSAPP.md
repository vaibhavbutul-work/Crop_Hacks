# Send WhatsApp alerts straight from the website

With this set up, the volunteer presses **Send to farmers at risk** and each farmer's phone gets their own WhatsApp
message in their own language. Nobody has to press Send in WhatsApp.

It uses **Meta's WhatsApp Cloud API** with Meta's free **test number**. That needs no AWS account and no business
verification. On AWS the same button uses AWS End User Messaging Social (WhatsApp) and Amazon SNS (SMS), which are
already in the code and switch on with the AWS account.

**Time:** about 30–60 minutes. **Cost:** free for the test number.

## What only you can do (about 30 minutes)

You need a Facebook account. Claude cannot create accounts or handle your keys.

1. Go to **developers.facebook.com** → **My Apps** → **Create app**.
   Use case: **Connect with customers through WhatsApp**. Pick or create a business portfolio when asked.
2. In the app, open **WhatsApp → API Setup**. You will see:
   - a **test phone number** (the alert number, "From");
   - its **Phone number ID**: copy it;
   - **Generate access token**: copy the token. It works for **24 hours**; see "A token that lasts" below.
3. Under **To**, choose **Manage phone number list** and add the phones that should get alerts (up to **5**:
   yours and the demo farmers'). Each gets a code on WhatsApp to confirm.
4. **On each of those phones, send any WhatsApp message** (for example `hi`) **to the test number.** This is
   WhatsApp's rule: a business may send free text only within 24 hours after the person last wrote to it.
   Do it again if more than 24 hours have passed.

## Put the keys in the project (2 minutes)

1. In the repository folder, copy `.env.example` to a new file named **`.env`** (same folder).
2. Fill in:
   ```
   WHATSAPP_CLOUD_TOKEN=the token from step 2
   WHATSAPP_CLOUD_PHONE_ID=the phone number ID from step 2
   ```
   `.env` is in `.gitignore`: it never goes to GitHub. Never paste the token into chat or into code.
3. Restart the backend (`python local_server.py`, or `python tools/local_aws.py api`). It prints
   `Settings from .env: WHATSAPP_CLOUD_TOKEN, WHATSAPP_CLOUD_PHONE_ID` (names only, never the values).

## Try it

1. Website → **Village volunteer** → your group. Each demo farmer's phone number must be one from step 3, written
   with +91.
2. Turn on **Replay a past frost night** (15 Jan 2023), so they are at risk.
3. Press **Send to farmers at risk**. Each phone gets its message within seconds. The list shows
   **WHATSAPP: Sent ✓** for each farmer.

If a farmer shows **Sending failed**, the reason is written under the name in plain words:

| Message | What to do |
|---|---|
| has not messaged the alert number in the last 24 hours | send `hi` from that phone to the test number, press Send again |
| not on the test number's allowed list | add the number in step 3 |
| access token is wrong or has expired | make a new token (step 2), put it in `.env`, restart the backend |

Pressing Send again retries only the farmers that failed. A farmer who already got tonight's message is not messaged
twice.

## Optional: reach farmers who have not written first

Approved **message templates** can be sent outside the 24-hour window. In **WhatsApp Manager → Message templates →
Create template**: category **Utility**, name `frost_alert`, language English, body:

```
Paala Pehredaar frost alert: {{1}} Stay safe.
```

(A template may not start or end with a variable.) Approval often takes minutes, but can take longer. When it shows
**Active**, add to `.env`:

```
WHATSAPP_CLOUD_TEMPLATE=frost_alert
WHATSAPP_CLOUD_TEMPLATE_LANG=en
```

The app then sends free text when it can, and the template when the 24-hour window is closed.

## A token that lasts

The token from API Setup expires after 24 hours. For the demo day, either make a fresh one that morning, or create a
long-lived one: **Business Settings → Users → System users → Add**, give it the app and the WhatsApp account, then
**Generate new token** with `whatsapp_business_messaging` permission.

## Honest limits

- The test number sends to at most 5 verified numbers. Real farmers at scale need a verified business and a real
  number (or AWS End User Messaging Social once the AWS account is active).
- WhatsApp needs a smartphone. For basic phones, SMS (Amazon SNS) needs TRAI DLT registration, which takes days.
- Meta charges per template message outside the free test setup (about ₹0.115 per utility message in India,
  [COST.md](COST.md)).
