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
| ⏰ **Wake-up at the critical hour** | On red nights a "Jaago" alert comes about 15 minutes before smoke is needed. |
| 👥 **Learns from villagers** | Farmers' one-tap morning reply ("frost came / didn't") builds a per-village correction. Coarse weather models run warm on clear calm nights, and this fixes it. |
| 🗣️ **13 languages, built for farmers who can't read** | Hindi, Bengali, Marathi, Telugu, Tamil, Gujarati, Urdu, Kannada, Odia, Malayalam, Punjabi, Assamese, English. Big icons, colors, and a 🔊 Listen button using the phone's own voices. |
| 🇮🇳 **All of India, any crop** | GPS or village search. The app detects the state and elevation and shows the crops actually grown there first (e.g. mustard in Rajasthan, tea in the Nilgiris, apple in Shimla), with all 41 crops one tap away and an AI fallback for any other crop. |
| 🖼️ **Picture card** | Tonight's advice as one image: a traffic light, a drawing for each job (water, smoke, cover, wake up) and a clock face for its time. Understood without reading; share it on WhatsApp or print it. |
| 🤝 **Paala Mitra (village volunteer)** | One person with a smartphone registers 10–20 farmers who have none, checks tonight for all of them in one go (one weather fetch per village), and reads out or shows each farmer's card in that farmer's own language. Each farmer's crop, sowing day and mobile number can be edited later, and one button sends every at-risk farmer their own message by SMS / WhatsApp. |
| 🔥 **Saanjha Dhuaan (shared smoke night)** | Smoke from one field drifts away; smoke from the whole village at the same hour stays. One person sets the start time (suggested: 90 min before the coldest hour), the others confirm, and everyone sees who is in and who hasn't confirmed yet. |
| 📄 **Nuksaan ka Saboot (damage record)** | A dated record of frost damage with that night's measured weather (ERA5) attached, in the farmer's language with English alongside, to show the Patwari during the crop-loss survey (*girdawari*). The farmer adds their own photos of the damage (camera or gallery), stamped with the time and place they were taken. |

## Proof on a real night: Sikar, Rajasthan, 15 January 2023 (cold wave)
Replay mode runs the full system on ERA5 reanalysis weather for a past night:

| | Risk | Advice (mustard, flowering, power 10 PM–4 AM) |
|---|---|---|
| Raw model | 🟡 5/10 | Light irrigation 10:00–11:30 PM |
| With village correction (+1.5 °C colder, learned from feedback) | 🔴 8/10 | Irrigate 10:00–11:30 PM, smoke at 5:30 AM, ⏰ wake-up 5:15 AM |

## Architecture (AWS)
```
Expo app (Android + Web on Amplify)
        │ HTTPS
API Gateway (HTTP API) ──► Lambda: paala.api  ──► Open-Meteo forecast + ensemble + ERA5 archive
                                    │
                                    ├─ frost engine (leaf-temperature model, ensemble probability)
                                    ├─ advisor (crop stage, cost vs loss, power-slot fitting)
                                    ├─ messages (reviewed templates, 13 languages)
                                    ├─ card (SVG picture card)
                                    ├─ village (volunteer groups, smoke nights, damage records) ──► DynamoDB (single table)
                                    ├─ damage photos ──► S3 (private bucket, served through the API)
                                    ├─ notify (SMS via Amazon SNS, WhatsApp via AWS End User Messaging Social)
EventBridge Scheduler (6 PM IST) ──► Lambda: paala.notify.nightly ──► every group: check + message at-risk farmers
                                    └─ Strands Agents + Amazon Bedrock (unknown-crop classification)
```
Locally the same storage code writes a JSON file (`backend/.data/`); on Lambda `TABLE_NAME` switches it to DynamoDB
and `BUCKET_NAME` sends photos to S3.

**Messaging today vs. after AWS is switched on.** Until `NOTIFY_CHANNELS` is set, nothing is sent automatically: each
message is saved to an outbox and the volunteer gets a WhatsApp and an SMS button per farmer that opens the app with the
message already typed. With `NOTIFY_CHANNELS=sms` (Amazon SNS; Indian SMS also needs a DLT-registered sender and template)
and/or `whatsapp` (a Meta-approved template), the same button, and the 6 PM nightly job, send automatically, once per
farmer per night.

In progress: feedback and village corrections in DynamoDB, Step Functions
(nightly run grouped by ~11 km forecast cell, 4 AM wake-up), Amazon Polly / Transcribe,
Amplify Hosting, Cognito. Everything is defined in [`infra/template.yaml`](infra/template.yaml) (AWS SAM).

## Run locally
```bash
# backend (Python 3.12, no dependencies beyond the standard library)
cd backend
python -m pytest -q          # 63 tests
python local_server.py       # http://localhost:8787

# app
cd app
npm install
npx expo start --web         # or scan the QR code with Expo Go on Android
```
Set `EXPO_PUBLIC_API_URL` to point the app at a deployed API.

## Deploy
```bash
sam build -t infra/template.yaml
sam deploy --guided
```

## Data sources
- [Open-Meteo](https://open-meteo.com/) forecast, ensemble (ECMWF IFS 0.25°, GFS) and historical (ERA5) APIs, CC BY 4.0.
- Place search: Open-Meteo geocoding (GeoNames). State lookup: OpenStreetMap Nominatim, with an offline fallback.
- Crop photos: Wikimedia Commons under free licences. Authors and licences are in [`app/assets/crops/CREDITS.md`](app/assets/crops/CREDITS.md); [`tools/fetch_crop_photos.py`](tools/fetch_crop_photos.py) re-creates them.
- Crop critical temperatures: v1 values compiled from general agronomy literature. **To be validated against ICAR / KVK advisories.**
- Crops grown at a place: **official district-level area sown** from *Crop-wise Area, Production & Yield*, Directorate of Economics & Statistics, Ministry of Agriculture & Farmers Welfare, Govt. of India, via the [India Data Portal](https://indiadataportal.com/) (Open Data Commons Attribution License). We rank crops by average area over the latest five crop years (2018-19 to 2022-23) for the current season (rabi or kharif). [`tools/build_region_crops.py`](tools/build_region_crops.py) rebuilds `backend/paala/data/region_crops.json` from the CSV. Hill orchards and plantations, plus crops the series does not track (cumin, fenugreek, …), come from a smaller curated list and are labelled as such.
- Approximate location when GPS fails: city-level IP lookup via ipapi.co, only ever offered for the farmer to confirm.
- Translations other than English and Hindi are drafts awaiting native-speaker review.

## Limitations (honest list)
- Forecast cells are ~9–25 km; low-lying fields can be colder. That is what the village correction is for.
- The frost model is a physically-motivated heuristic, not a trained model, and it needs field validation.
- Advice is decision support; farmers should follow local KVK guidance.

## AI tools used
Claude Code (Anthropic) was used as a coding assistant during the hackathon.

## License
MIT
