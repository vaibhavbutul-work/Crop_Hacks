# 🛡️🌾 Paala Pehredaar: frost guard for every Indian farmer

> Built for **WeMakeDevs Winter Hacks 2026** (Bharat Builds Tour × AWS Builder Center).
> Theme: *make winter easier for someone*.

A few frost (*paala*) nights each winter can wipe out a farmer's mustard, potato, chickpea or vegetables.
Cheap protections (a light evening irrigation, smoke along the field edge) only work if they are done
**on the right night, at the right hour**. Today's warnings are district-level, text-only, in one or two
languages, and they ignore the farmer's crop, its growth stage, and the hours they actually have electricity.

**Paala Pehredaar gives one clear decision every evening, in the farmer's own language, as voice and pictures:**
*protect tonight or not, how, and exactly when.*

## What makes it different
| | |
|---|---|
| 🎯 **A decision, not a warning** | Frost *probability* from 30–50 ensemble forecast runs × crop-stage sensitivity × cost of protecting → "protect" or "sleep well". |
| 🔌 **Fits the farmer's electricity slot** | Irrigation advice is scheduled inside the hours their pump actually has power (rotating farm-power shifts are often at night). |
| ⏰ **Wake-up at the critical hour** | On red nights one tap sets a "Jaago" alarm about 15 minutes before smoke is needed: a scheduled phone alarm on a high-priority channel (rings with the app closed), or a browser alarm while the page is open. |
| ⛰️ **Knows low-lying fields** | Fields lower than the land around them (checked against 8 points ~3 km away) get up to 2 °C extra cooling on clear, still nights, when cold air drains downhill and pools. |
| 👥 **Learns from villagers** | Farmers' one-tap morning reply ("frost came / didn't") builds a per-village correction. Coarse weather models run warm on clear calm nights, and this fixes it. |
| 🗣️ **13 languages, built for farmers who can't read** | Hindi, Bengali, Marathi, Telugu, Tamil, Gujarati, Urdu, Kannada, Odia, Malayalam, Punjabi, Assamese, English. Big icons, colors, and a 🔊 Listen button using the phone's own voices. |
| 🇮🇳 **All of India, any crop** | GPS or village search. The app detects the state and elevation and shows the crops actually grown there first (e.g. mustard in Rajasthan, tea in the Nilgiris, apple in Shimla), with all 41 crops one tap away and an AI fallback for any other crop. |
| 🖼️ **Picture card** | Tonight's advice as one image: a traffic light, a drawing for each job (water, smoke, cover, wake up) and a clock face for its time. Understood without reading; share it on WhatsApp or print it. |
| 🤝 **Paala Mitra (village volunteer)** | One person with a smartphone registers 10–20 farmers who have none, checks tonight for all of them in one go (one weather fetch per village), and reads out or shows each farmer's card in that farmer's own language. A counter shows the estimated crop value protected this winter. Each farmer's crop, sowing day and mobile number can be edited later, and one button sends every at-risk farmer their own message by SMS / WhatsApp. |
| 🔥 **Saanjha Dhuaan (shared smoke night)** | Smoke from one field drifts away; smoke from the whole village at the same hour stays. One person sets the start time (suggested: 90 min before the coldest hour), the others confirm, and everyone sees who is in and who hasn't confirmed yet. |
| 📄 **Nuksaan ka Saboot (damage record)** | A dated record of frost damage with that night's measured weather (ERA5) attached, in the farmer's language with English alongside, to show the Patwari during the crop-loss survey (*girdawari*). The farmer adds their own photos of the damage (camera or gallery), stamped with the time and place they were taken. |

## Proof on a real night: Sikar, Rajasthan, 15 January 2023 (cold wave)
Replay mode runs the full system on ERA5 reanalysis weather for a past night:

| | Risk | Advice (mustard, flowering, power 10 PM–4 AM) |
|---|---|---|
| Raw model | 🟡 5/10 | Light irrigation 10:00–11:30 PM |
| With an example village correction (+1.5 °C colder) | 🔴 8/10 | Irrigate 10:00–11:30 PM, smoke at 5:30 AM, ⏰ wake-up 5:15 AM |

## How well does it work? (backtest on 18 real nights)
[`tools/backtest.py`](tools/backtest.py) runs the engine on 8 nights with frost reported in Rajasthan, Haryana and Punjab
(news and research-station reports, each linked) and 10 frost-free control nights across India.
Full table and limits: [`docs/backtest.md`](docs/backtest.md).

| | Frost nights caught (red or yellow) | False alarms on control nights |
|---|---|---|
| Raw model, new village | **3 of 8** | 0 of 10 |
| With a correction learned from the *other* nights (leave-one-out) | **7 of 8** | 0 of 10 |

Honest reading: on its own, ~25 km reanalysis weather runs warm in the cold pockets where frost forms, so the raw model
misses most reported frost. The learned correction fixes much of that, but this sample is small and almost all
"yes, frost", so the corrected number is an upper bound. That is why every village learns its own correction
from farmers' morning answers.

## The village learns (feedback → correction)
Every morning the app asks *"Did frost fall on your field last night?"* (two big buttons). The server compares each answer
with what the model said for that night and fits one number per ~11 km forecast cell: how many degrees colder
(or warmer) the village runs than the forecast ([`backend/paala/learning.py`](backend/paala/learning.py)). It starts at 0,
moves only as answers arrive (a prior keeps one answer from swinging it), is capped at ±4 °C, and is applied automatically
to every later forecast, group check and nightly message for that place.

## Architecture (AWS)
```mermaid
flowchart LR
  subgraph Users
    F[Farmer app<br/>Android / Expo] 
    W[Website<br/>Amplify Hosting]
    V[Village volunteer]
  end
  F & W & V -->|HTTPS| G[API Gateway<br/>HTTP API]
  G --> L[Lambda: paala.api]
  L --> OM[(Open-Meteo<br/>forecast + 51-member ensemble<br/>+ ERA5 archive)]
  L --> D[(DynamoDB<br/>groups, farmers, smoke nights,<br/>damage records, morning answers)]
  L --> S3[(S3<br/>damage photos, voice clips)]
  L --> P[Amazon Polly<br/>Hindi / Indian English voice]
  L --> B[Amazon Bedrock<br/>unknown-crop classification]
  EB[EventBridge Scheduler<br/>6 PM IST] --> SF[Step Functions<br/>NightlyPipeline]
  SF --> LG[Lambda: list groups]
  SF -->|Map, parallel| NG[Lambda: check + notify group]
  NG --> D
  NG --> SNS[Amazon SNS<br/>SMS]
  NG --> WA[End User Messaging Social<br/>WhatsApp]
```

Inside `paala.api`: frost engine (leaf temperature, ensemble probability) → advisor (crop stage, cost vs loss,
electricity slot) → messages (13 languages) → picture card (SVG). Locally the same code writes a JSON file
(`.localdata/`, kept outside `backend/` so it is never uploaded to Lambda); on AWS `TABLE_NAME` and `BUCKET_NAME`
switch it to DynamoDB and S3.

**Messaging today vs. after AWS is switched on.** Until `NOTIFY_CHANNELS` is set, nothing is sent automatically: each
message is saved to an outbox and the volunteer gets an "Open WhatsApp" button per farmer (and SMS on phones) that opens
with the message already typed. With `NOTIFY_CHANNELS=sms` (Amazon SNS; Indian SMS also needs a DLT-registered sender
and template) and/or `whatsapp` (a Meta-approved template), the same button and the 6 PM pipeline send automatically,
once per farmer per night.

Not built yet: Cognito sign-in, Amazon Transcribe voice answers, voice clips for languages Polly does not cover.

## Runs on AWS open-source tools today, on AWS unchanged tomorrow
While the AWS account is being activated, the whole serverless stack runs on the laptop with **no AWS account**, from
the same `infra/template.yaml`: **AWS SAM CLI** runs the Lambda functions, the nightly run executes on **Step Functions
Local**, data goes into **DynamoDB Local**, photos into S3 and SMS into SNS (moto), and unknown crops go to a
**Strands Agents** agent on a local open model. One script starts it all:
```powershell
python tools/local_aws.py up; python tools/local_aws.py lambda   # then: api, nightly 2023-01-15, show
```
Step by step: [`docs/LOCAL_AWS.md`](docs/LOCAL_AWS.md). Once the account is active, `sam deploy` puts the same thing on AWS.

## See it working: the live system drawing
Open **`/viz`** on the backend (for example http://localhost:8787/viz). It is the architecture drawn like an engineering
assembly sheet: a numbered parts list, drafting line conventions and a title block. It is **driven by the running
system**: every API request and every step of the nightly Step Functions run records which parts it really touched
(DynamoDB, S3, Open-Meteo, the frost engine, SNS ...). A packet then travels that exact path on the drawing, and the
activity log says what happened. Nothing personal is recorded.

- **Zoom**: scroll, or click a part. Close up, each part shows its inner detail, such as the frost formula, the Step Functions states, or the DynamoDB item types.
- **Exploded view** (`E`): the parts lift apart along assembly lines and show their layers, then snap back together.
- **Replay recent** (`R`): plays the last events again, which is useful for the video.

One HTML file with no libraries ([`backend/paala/viz/index.html`](backend/paala/viz/index.html)). It works offline and is served by the same Lambda.

## Documents
- [Submission writeup](docs/SUBMISSION.md) · [Demo video script](docs/VIDEO_SCRIPT.md) · [Cost per 1,000 farmers](docs/COST.md) (≈ ₹7 per farmer per winter)
- [Backtest](docs/backtest.md) · [Try it on a phone](docs/PHONE.md) · [Deploy to AWS](docs/DEPLOY.md) · [AWS stack on the laptop](docs/LOCAL_AWS.md)

## Run locally
```bash
# backend (Python 3.12, standard library only)
cd backend
python -m pytest -q          # 109 tests
python local_server.py       # http://localhost:8787

# app
cd app
npm install
npx expo start               # press w for the website, or scan the QR with Expo Go
```
On a phone: see [`docs/PHONE.md`](docs/PHONE.md) (same Wi-Fi, scan the QR, nothing to type).
Set `EXPO_PUBLIC_API_URL` to point the app at a deployed API.

## Deploy
```bash
cd infra
sam build; sam deploy        # settings saved in infra/samconfig.toml
```
Step by step, including the website on Amplify: [`docs/DEPLOY.md`](docs/DEPLOY.md).

## Data sources
- [Open-Meteo](https://open-meteo.com/) forecast, ensemble (ECMWF IFS 0.25°, GFS) and historical (ERA5) APIs, CC BY 4.0.
- Place search: Open-Meteo geocoding (GeoNames). State lookup: OpenStreetMap Nominatim, with an offline fallback.
- Crop photos: Wikimedia Commons under free licences. Authors and licences are in [`app/assets/crops/CREDITS.md`](app/assets/crops/CREDITS.md); [`tools/fetch_crop_photos.py`](tools/fetch_crop_photos.py) re-creates them.
- Crop critical temperatures: wheat and barley follow K-State Research and Extension C646 (freeze injury by growth stage). Mustard, pulses, potato and vegetables: sensitivity confirmed by IMD cold-wave advisories and reported 2023 damage, exact temperatures still literature estimates. Every crop in [`crops.json`](backend/paala/data/crops.json) lists its sources and how far it has been checked. **Still to do: check each crop against ICAR / KVK advisories.**
- Crops grown at a place: **official district-level area sown** from *Crop-wise Area, Production & Yield*, Directorate of Economics & Statistics, Ministry of Agriculture & Farmers Welfare, Govt. of India, via the [India Data Portal](https://indiadataportal.com/) (Open Data Commons Attribution License). We rank crops by average area over the latest five crop years (2018-19 to 2022-23) for the current season (rabi or kharif). [`tools/build_region_crops.py`](tools/build_region_crops.py) rebuilds `backend/paala/data/region_crops.json` from the CSV. Hill orchards and plantations, plus crops the series does not track (cumin, fenugreek, …), come from a smaller curated list and are labelled as such.
- Approximate location when GPS fails: city-level IP lookup via ipapi.co, only ever offered for the farmer to confirm.
- Translations other than English and Hindi are drafts awaiting native-speaker review.

## Limitations (honest list)
- Forecast cells are ~9–25 km; low-lying fields can be colder. That is what the village correction is for.
- The frost model is a physically-motivated heuristic, not a trained model. The backtest is small (8 reported frost nights, all north-west India) and needs many more nights, ideally with IMD station data.
- Advice is decision support; farmers should follow local KVK guidance.

## AI tools used
Claude Code (Anthropic) was used as a coding assistant during the hackathon.

## License
MIT
