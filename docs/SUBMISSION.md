# Paala Pehredaar: submission writeup

**Winter Hacks 2026 (WeMakeDevs × AWS Builder Center).** Theme: *make winter easier for someone.*
Repository: https://github.com/vaibhavbutul-work/Crop_Hacks

## The problem

A few frost (*paala*) nights each winter can wipe out a farmer's mustard, potato, chickpea or vegetables. In
January 2023 alone, ground frost cut potato yields by 30–80 % in parts of Punjab and damaged mustard across
Rajasthan. Protection is cheap (a light evening irrigation, smoke along the field edge, covering nurseries), but it
only works **on the right night, at the right hour**.

Today's warnings are district-level, text-only and in one or two languages. They ignore the farmer's crop, its
growth stage, the field's position, and the hours the farmer actually has electricity for the pump. Many of the
farmers most at risk cannot read them, and many do not own a smartphone.

## What we built

**One clear decision every evening, in the farmer's own language, as voice and pictures:** protect tonight or not,
how, and exactly when.

- **Frost engine:** estimates **leaf** temperature (it is 2–4 °C colder than the 2 m air on clear, still nights)
  from 51-member ensemble forecasts. Frost *probability* × crop-stage sensitivity × cost of protecting gives
  "protect" or "sleep well".
- **Fits the farmer's electricity slot:** irrigation is scheduled inside the hours their pump has power.
- **Jaago alarm:** on red nights, an alarm about 15 minutes before smoke is needed.
- **The village learns:** the server learns how much colder or warmer each ~11 km area runs than the forecast,
  from farmers' answers about past nights, and applies it to every later forecast. (In the video: the 15 Jan 2023
  replay goes from 5/10 to a red 8/10 with the village correction.)
- **13 languages** (Hindi, Bengali, Marathi, Telugu, Tamil, Gujarati, Urdu, Kannada, Odia, Malayalam, Punjabi,
  Assamese, English), big tiles, a Listen button, and a **picture card** (traffic light, drawings, clock faces)
  that needs no reading.
- **All of India, any crop:** GPS or village search; the crops actually sown in that district come first, from
  official Government of India data (DES, 737 districts).
- **Paala Mitra (village volunteer):** one person with a smartphone looks after 10–20 farmers who have none. One
  check covers everyone; each farmer gets their own message in their own language, by SMS (sent automatically)
  or a WhatsApp link.
- **Saanjha Dhuaan (shared smoke night):** smoke from one field drifts away; smoke from the whole village at
  the same hour stays like a blanket. One person sets one time, and everyone confirms.
- **Nuksaan ka Saboot (damage record):** a dated record of frost damage with that night's measured weather
  (ERA5) and the farmer's own photos (time and place stamped), in their language with English alongside, to
  show the Patwari during the crop-loss survey.

## Also built (in the repo, not shown in the video)

These are in the code (most with tests), but the demo video does not show them, so they are not demo claims:

- **Low-lying fields:** fields lower than the land around them get extra cooling on clear, still nights
  (cold-air pooling, from elevation data).
- **Morning question:** two big buttons, "Did frost fall on your field last night? Yes / No". The answers feed the
  village correction.
- **Volunteer extras:** edit a farmer's crop, sowing day and phone later; a counter of the estimated crop value
  protected this winter.
- **Amazon Polly voice** (Hindi and Indian English), **WhatsApp sending through AWS End User Messaging**, and the
  website on **Amplify Hosting**: in the SAM template and config, ready for when the AWS account is active. In the
  video, the Listen button uses the phone's own voice and WhatsApp opens as a link.

## Does it work?

[`docs/backtest.md`](backtest.md): on 8 frost nights reported in Rajasthan, Haryana and Punjab, the raw model
catches 3 (it runs warm in cold pockets, like the reanalysis it uses). With a correction learned from the other
nights it catches 7, with no false alarms on 10 frost-free control nights. The sample is small and the corrected
figure is an upper bound; we say so in the report.

## How AWS fits

Everything is defined as code in [`infra/template.yaml`](../infra/template.yaml) (AWS SAM) and deploys with
`sam build; sam deploy` ([`docs/DEPLOY.md`](DEPLOY.md)).

| Need | AWS service |
|---|---|
| The app's API | **API Gateway (HTTP API) + Lambda** (Python 3.12, arm64) |
| Village groups, farmers, smoke nights, damage records, morning answers, message log | **DynamoDB** (single table, on-demand, point-in-time recovery) |
| Damage photos, cached voice clips | **S3** (private, encrypted, served only through the API) |
| 6 PM nightly check of every village | **EventBridge Scheduler → Step Functions** (Map state, one Lambda per village group in parallel) |
| SMS alerts | **Amazon SNS** |
| WhatsApp alerts | **AWS End User Messaging Social** · *in the template, not shown in the video* |
| Natural Hindi and Indian-English voice | **Amazon Polly** (neural), cached in S3 · *in the template, not shown in the video* |
| Crops not in our table | **Strands Agents** on Amazon Bedrock (or a local open model), labelled "estimated" |
| Website | **Amplify Hosting** ([`amplify.yml`](../amplify.yml)) · *config only, not shown in the video* |

**Runs on AWS open-source tools with no AWS account** ([`docs/LOCAL_AWS.md`](LOCAL_AWS.md)). Our AWS account
was still waiting for activation during the hackathon, so the same template runs on the laptop:

- AWS SAM CLI serves the real Lambda functions;
- Step Functions Local executes the nightly state machine from `template.yaml`;
- DynamoDB Local stores the data;
- moto stands in for S3 and SNS;
- Strands Agents runs on a local open model (Ollama) instead of Bedrock.

`python tools/local_aws.py nightly 2023-01-15` replays a real cold wave through the pipeline. It sends Hindi and
Punjabi SMS to at-risk farmers through SNS and records them in DynamoDB. `sam deploy` puts the same stack on AWS. Cost: about ₹7 per farmer per winter ([`docs/COST.md`](COST.md)).

## AI tools used

- **Claude Code (Anthropic)** as a coding assistant throughout the hackathon: writing and testing the backend and
  app, the SAM template, data tools, research for data sources, and these documents.
- **In the product:** Amazon Bedrock (through Strands Agents) classifies crops that are not in the table;
  Amazon Polly speaks the advice once deployed (not shown in the video).

## Data and credits

Open-Meteo (forecast, ensemble, ERA5 archive, elevation; CC BY 4.0) · DES crop statistics via India Data Portal
(ODC-By) · Crop photos from Wikimedia Commons ([credits](../app/assets/crops/CREDITS.md)) · Wheat freeze
thresholds from K-State Research and Extension C646 · Frost reports linked in the backtest.

## Honest limits

- Translations other than English and Hindi are drafts that need native-speaker review.
- Crop critical temperatures beyond wheat and barley are literature estimates, still to be checked with ICAR / KVK.
- The backtest is small. Automatic SMS needs TRAI DLT registration; WhatsApp needs a Meta-approved template.
- Not built yet: Cognito sign-in, voice answers (Transcribe), voice for languages Polly does not cover.
