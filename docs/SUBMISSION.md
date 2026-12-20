# Paala Pehredaar

Winter Hacks 2026 (WeMakeDevs and AWS Builder Center). Theme: make winter easier for someone.
Repo: https://github.com/vaibhavbutul-work/Crop_Hacks

I'm Vaibhav Kumar, a 3rd year Computer Science (AI) student at KLE Technological University. This is what I built
for Winter Hacks, and why.

## Why frost

I wanted someone for whom winter is actually dangerous. For a lot of farmers in north India, it is. In January 2023 one cold wave brought ground frost (paala) to Punjab, and in some areas the
potato crop lost 30 to 80 percent of its yield. Mustard in Rajasthan got hit the same month.

What got me is that saving the crop is cheap. You give the field a light watering in the evening, or you make
smoke along the edge before sunrise. But it only works if you do it on the right night and at the right time.

Today's warnings are for a whole district, in text, in one or two languages. They don't know your crop or when
your pump gets electricity. And many farmers at risk can't read them or don't have a smartphone.

## What a farmer needs at 6 PM

So I kept the app to one question: do I need to protect my crop tonight, and if yes, how and when?

The farmer picks their village (the app shows the crops grown in that district, from Government of India data),
their crop, the sowing date, and the hours their pump has power. Every evening the app gives
one answer, as a risk out of 10 and a plain instruction like "water between 10 and 11:30 at night, make smoke at
5:30". There is a Listen button, a wake-up alarm before the smoke time, and a picture card with a traffic light
and clock faces for someone who can't read. It works in 13 Indian languages.

Behind that answer, the app estimates the temperature of the leaf, not the air. On a clear, still night the leaf
can be 2 to 4 degrees colder than the air thermometer, and that's what decides if the crop freezes. It uses a
forecast that is run 51 times, so I get a real chance of frost, and weighs that against how sensitive the crop is
at its age.

Some parts are for the whole village:

- A village volunteer with a smartphone can look after farmers who don't have one. One tap checks all of them,
  and each farmer gets an SMS in their own language, or the volunteer can send it on WhatsApp.
- A shared smoke night. Smoke from one field just drifts away, but if the whole village makes smoke at the same
  time, it stays like a blanket. One person sets the time and everyone confirms.
- A damage record. After a frost, the farmer can save a dated record with that night's measured weather and their
  photos, to show the Patwari during the crop loss survey.

The app also learns from the village. Each area of about 11 km runs a bit colder or warmer than the forecast, and
the server learns by how much from farmers' answers about past nights. In the video, when I replay the 15 January
2023 night, the raw forecast says 5/10. With the village correction on, it goes to a red 8/10.

## Does it actually work?

This was the part that surprised me. I tested the model on 8 real frost nights reported in the news, in
Rajasthan, Haryana and Punjab. The raw model only caught 3. The weather data it uses runs warm in cold pockets, so
it misses exactly the nights that matter. With the village correction (learned from the other nights) it caught 7
of 8, and gave no false alarm on 10 nights without frost.

To be honest, that's only 18 nights, so take 7 of 8 as the best case and not a promise. The full details are in
[docs/backtest.md](backtest.md).

## Where AWS fits

My AWS account activation got stuck during the hackathon, so I ran the same setup on my laptop with AWS's own
free tools: SAM CLI, Step Functions Local, DynamoDB Local, and moto for S3 and SNS. Everything is in one SAM template ([infra/template.yaml](../infra/template.yaml)), and the same
template goes to AWS with `sam deploy` once the account is ready. The video shows all of this running.

What each service does here:

- SAM: one file that describes every AWS part, so the whole backend is set up with one command.
- Lambda: runs my Python code only when it's needed.
- API Gateway: the web address the app talks to; it passes each request to Lambda.
- DynamoDB: stores villages, farmers, smoke nights, damage records and the message log.
- S3: stores the damage photos, kept private.
- SNS: sends the SMS to each farmer.
- EventBridge: a timer that starts the nightly check at 6 PM.
- Step Functions: runs that nightly check step by step, checking every village group at the same time.
- Strands Agents: an AI agent for crops that aren't in my table. It makes a careful guess and the app marks it as
  "estimated". On AWS it would use Bedrock; on my laptop it uses a small open model through Ollama.

To try it: `python tools/local_aws.py nightly 2023-01-15` replays that cold night through the whole pipeline
([docs/LOCAL_AWS.md](LOCAL_AWS.md)). On AWS it would cost about ₹7 per farmer for the whole winter
([docs/COST.md](COST.md)).

## Also built (in the repo, not shown in the video)

These are in the code, but the video doesn't show them, so I'm not counting them as demo features:

- Extra cooling for fields lower than the land around them, where cold air collects.
- The morning question, "Did frost fall on your field last night?", with Yes and No buttons. These answers are
  what the village correction learns from.
- For the volunteer: editing a farmer's details later, and a counter of crop value protected this winter.
- Amazon Polly for a natural Hindi voice, WhatsApp through AWS End User Messaging, and the website on Amplify. They
  are set up in the template for when the account works. In the video, the phone's own voice speaks and WhatsApp
  opens as a link.

## AI tools I used

I used Claude Code (Anthropic) as a coding assistant while building this. Inside the app, a Strands agent handles
crops that aren't in my table.

## What I'm not sure about yet

- Translations other than English and Hindi are drafts. They need a native speaker to check them.
- The freezing temperatures for crops other than wheat and barley come from papers, and I still want ICAR or a
  KVK to confirm them.
- Sending SMS automatically in India needs TRAI DLT registration, and WhatsApp needs a template approved by Meta.
- I haven't built sign-in or voice answers yet.

## What I want to do next

My goal is simple: that no farmer loses a crop to frost just because the warning came late, or came in a language
they can't read.

Here is what I'd do next, roughly in this order:

- Put it on AWS with `sam deploy` as soon as my account is active, and switch on the Polly voice and WhatsApp
  sending that are already in the template.
- Try it for one winter with a real village volunteer, maybe 10 to 20 farmers near a KVK, and see where people
  get stuck.
- Get the translations checked by native speakers, and the crop freezing temperatures checked by ICAR or a KVK.
- Make the backtest bigger. 18 nights is not enough to trust it fully, so I want more frost reports from more
  states.
- Let farmers answer by voice instead of tapping, using Amazon Transcribe, so even the morning question needs no
  reading.
- Do the TRAI DLT registration and get the WhatsApp template approved, so real messages can go out.

Later, the same idea could work for heat waves in summer, which hurt the same farmers.

## Data and credits

Weather, ensemble forecast, ERA5 history and elevation from Open-Meteo (CC BY 4.0). District crop data from DES
through India Data Portal (ODC-By). Crop photos from Wikimedia Commons ([credits](../app/assets/crops/CREDITS.md)).
Wheat freeze thresholds from K-State Research and Extension C646. The frost news reports are linked in the
backtest.
