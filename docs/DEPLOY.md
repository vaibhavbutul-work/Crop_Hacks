# Deploy to AWS

Everything is in [`infra/template.yaml`](../infra/template.yaml) (AWS SAM), with saved settings in
[`infra/samconfig.toml`](../infra/samconfig.toml) (stack `paala-pehredaar`, region `ap-south-1` Mumbai).

## Once: sign in

```powershell
aws configure
```

Enter your own access key, secret, and `ap-south-1`. (Never paste keys into chat or commit them.)

## Deploy the backend (one command)

```powershell
cd paala-pehredaar\infra
sam build; sam deploy
```

It shows the change set; type `y`. At the end it prints **ApiUrl**: keep it.

What gets created:

| Resource | What it does |
|---|---|
| API Gateway (HTTP API) + Lambda `ApiFunction` | every app request: advice, replay, groups, smoke nights, damage records, picture cards, feedback, voice |
| DynamoDB `PaalaTable` (on-demand, point-in-time recovery) | village groups, farmers, smoke nights, damage records, morning answers, message log |
| S3 `PhotoBucket` (private, encrypted) | damage photos, cached voice clips |
| Step Functions `NightlyPipeline` + EventBridge Scheduler (6 PM IST) | lists every village group, checks each in parallel, messages at-risk farmers |
| Lambdas `ListGroupsFunction`, `NotifyGroupFunction` | the two pipeline steps |
| Amazon Polly (permission only) | Hindi / Indian English voice for `/speak` |
| Amazon SNS, AWS End User Messaging Social (permission only) | SMS and WhatsApp, switched on by parameters below |
| Amazon Bedrock (permission only when `BedrockModelId` is set) | crop classification for crops not in the table |

## Deploy the website (Amplify Hosting)

1. AWS console → **Amplify** → **Create new app** → **GitHub** → pick this repository, branch `main`.
2. Amplify finds [`amplify.yml`](../amplify.yml) (it builds `app/` with `npx expo export --platform web`).
3. Under **Environment variables** add `EXPO_PUBLIC_API_URL` = the **ApiUrl** from above.
4. Save and deploy. The site URL appears on the Amplify page.

## Switch features on later

Add to `parameter_overrides` in `infra/samconfig.toml`, then run `sam deploy` again:

- AI helper: `BedrockModelId="amazon.nova-lite-v1:0"` (first enable the model in Bedrock → Model access).
- Automatic SMS: `NotifyChannels="sms" SmsSenderId="<your DLT sender ID>"`. India requires a DLT-registered
  sender ID and message template (TRAI); SNS also starts in a sandbox that only sends to verified numbers.
- WhatsApp: `NotifyChannels="sms,whatsapp" WhatsAppPhoneNumberId="<id>"` after linking a WhatsApp Business
  account in AWS End User Messaging Social and getting a template approved by Meta.

## Check it works

```powershell
curl.exe "<ApiUrl>/health"
```

should print `{"ok": true}`. In the console, **Step Functions → NightlyPipeline → Start execution** runs
tonight's check at once.

## Remove everything

```powershell
cd paala-pehredaar\infra
sam delete
```

(Empty the photo bucket first if it has photos; S3 will not delete a bucket that still holds files.)
