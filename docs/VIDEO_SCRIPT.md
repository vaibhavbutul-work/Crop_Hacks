# Demo video script (under 3 minutes)

Record the website at 1280×720 (or a phone in Expo Go). Use the **15 Jan 2023 replay** so the demo always shows a
real red night. Speak slowly; on-screen text is in brackets. Judges must *see* AWS (rule): keep 2:05–2:35. Start the local AWS stack first ([LOCAL_AWS.md](LOCAL_AWS.md)): `up`, `lambda`, `api`.

| Time | Screen | Say |
|---|---|---|
| 0:00–0:12 | Photo of a frost-burnt mustard field (Commons) → app logo | "One frost night in January 2023 burnt 30 to 80 percent of potato fields in Punjab. The fix costs almost nothing: water the field in the evening, make smoke before dawn. But only on the right night, at the right hour." |
| 0:12–0:25 | Language screen → tap हिन्दी, then English | "Paala Pehredaar gives every farmer one decision each evening, in their own language. Thirteen Indian languages." |
| 0:25–0:35 | Home: four big tiles | "Four big buttons. No reading needed." |
| 0:35–0:55 | My field: search "Sikar" → crops list with hectares → mustard, 60 days, 10 PM–4 AM power | "It finds the village and shows the crops really sown in that district, from Government of India data. Mustard, sown 60 days ago, power from 10 at night." |
| 0:55–1:20 | Tonight → Replay 15 Jan 2023 + village correction → red 8/10 → actions | "On the real cold wave of 15 January 2023: red, 8 out of 10. Water between 10 and 11:30, inside the power slot. Smoke at 5:30. Wake-up at 5:15." |
| 1:20–1:30 | Tap "Hear the wake-up alarm now" → red Jaago screen → Stop | "On a red night, Jaago wakes the farmer at exactly the right minute." |
| 1:30–1:40 | Picture card | "The same advice as one picture: traffic light, drawings, clocks. Share it on WhatsApp." |
| 1:40–2:05 | Village volunteer: group of 3 → Replay → coloured rows in Punjabi, Hindi, Marathi → Send to farmers at risk → Open WhatsApp | "Most at-risk farmers have no smartphone. One volunteer looks after twenty. One tap checks everyone, each in their own language, and sends each farmer their message." |
| 2:05–2:35 | **Live system drawing** (`http://localhost:8787/viz`), terminal beside it. Run `python tools/local_aws.py nightly 2023-01-15`: packets go Scheduler → Step Functions → Lambda → Open-Meteo / frost engine → DynamoDB → SNS → farmers' phones, and the activity log fills. Press `E` (exploded view), click Step Functions to zoom into its states, press `E` again (snaps together). | "On AWS: Lambda, DynamoDB, S3, Step Functions, SNS, Polly, all in one SAM template. Our account is still being activated, so here it runs on AWS's open-source tools with no account. This drawing is live. When the 6 PM job runs, Step Functions checks every village in parallel, and you see each message go out through SNS. Same template, `sam deploy` when the account is live." |
| 2:35–2:50 | Damage record with photo → backtest table | "After a frost, a dated damage record with that night's measured weather and the farmer's photos, for the crop-loss survey. And every morning's yes or no teaches the village its own correction: on real frost nights, that took us from 3 out of 8 caught to 7 out of 8." |
| 2:50–2:58 | Logo + "₹7 per farmer per winter" | "About seven rupees per farmer per winter. Paala Pehredaar: the frost guard for every Indian farmer." |

## Before recording

- Restart the backend and Expo; open the website at `http://localhost:8081`.
- Create the village group (Sikar) with Ramesh (mustard, Hindi, a phone number), Gurpreet (gram, Punjabi), Meena (onion, Marathi).
- Allow notifications in the browser if you show the alarm. Turn the sound up for the alarm tone.
- Close other tabs; turn off desktop notifications from other apps.
