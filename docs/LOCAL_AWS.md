# Run the AWS stack on your laptop (no AWS account)

Paala Pehredaar runs on AWS serverless services. The same code and the same `infra/template.yaml` also run on
your laptop, using **AWS open-source tools and the emulators AWS publishes**. Only the endpoints change. When
the AWS account is active, `sam deploy` ([DEPLOY.md](DEPLOY.md)) puts exactly this on real AWS.

| On AWS | On the laptop |
|---|---|
| Lambda (Python 3.12) | **AWS SAM CLI** `sam local start-lambda`: the same functions in AWS's Lambda containers |
| Step Functions (6 PM nightly run) | **Step Functions Local** (published by AWS), same definition from `template.yaml` |
| DynamoDB | **DynamoDB Local** (published by AWS) |
| S3 (damage photos), SNS (SMS) | **moto** (open-source AWS emulator) |
| Bedrock, through **Strands Agents** | **Strands Agents** with a local open model in **Ollama** (optional) |
| API Gateway + Lambda for the app | the same API code (`backend/local_server.py`) pointed at the emulators |
| EventBridge Scheduler (6 PM IST) | you start the run: `python tools/local_aws.py nightly` |

Why not LocalStack? Since March 2026, even LocalStack's free edition needs a LocalStack account and auth
token. The emulators above need no account of any kind.

## What you need

- Docker Desktop (running)
- AWS SAM CLI
- Python 3.12 with `pip install boto3 pyyaml` (add `"strands-agents[ollama]"` for the AI step)

The first start downloads the emulator images (about 3 GB) and the Lambda Python image.

## Start it (3 terminals, from the repository folder)

**Terminal 1: emulators, table, bucket and state machine**
```powershell
python tools/local_aws.py up
```

**Terminal 2: the real Lambda functions (leave it running)**
```powershell
python tools/local_aws.py lambda
```

**Terminal 3: the app's API on DynamoDB / S3 / SNS (leave it running)**
```powershell
python tools/local_aws.py api
```
Then start the app as usual (`npx expo start` in `app/`). It talks to port 8787 as before. Village groups,
farmers, smoke nights and damage records now go into DynamoDB Local, and damage photos go into S3.

## Run the 6 PM nightly job

```powershell
python tools/local_aws.py nightly
```
This starts the Step Functions run that EventBridge starts every evening on AWS. ListGroups lists every village
group, then a Map state runs NotifyGroup for each group in parallel. Each run checks tonight's forecast and sends
an SMS through SNS to every farmer at risk.

To see SMS go out on a real cold night, replay the 15 January 2023 cold wave through the same pipeline:
```powershell
python tools/local_aws.py nightly 2023-01-15
```

## See what happened

Live, as a drawing: open http://localhost:8787/viz while you run `nightly` (see the README).

As text:

```powershell
python tools/local_aws.py show
```
```
DynamoDB paala-local: 13 items  farmer 4, message 4, group_index 2, group 2, damage 1
S3 paala-local-photos: 1 objects
   damage/PP-20261218-ZZCS/DDEVQE  57215 bytes
SNS: 3 SMS published
   to +91*****0002: नमस्ते Dolma। खतरा! आज रात आपकी आलू की फसल पर पाला पड़ने की पूरी संभाव...
   to +91*****0003: ਸਤ ਸ੍ਰੀ ਅਕਾਲ Gurpreet ਜੀ। ਖ਼ਤਰਾ! ਅੱਜ ਰਾਤ ਤੁਹਾਡੀ ਸਰ੍ਹੋਂ ਦੀ ਫ਼ਸਲ 'ਤੇ ਕੋਰ...
```
No real SMS leaves the laptop; moto keeps them. The AWS CLI works too, for example
`aws dynamodb scan --table-name paala-local --endpoint-url http://localhost:8000`.

## Optional: the Strands agent on a local model

```powershell
python tools/local_aws.py ai
```
This starts Ollama, downloads a small open model (Qwen2.5 1.5B, about 1 GB, Apache-2.0), and asks the Strands
agent to sort a few crops into frost-sensitivity classes. After a restart, `api` uses it for crops that are not in
the table, labelled "estimated". On AWS the same agent uses Bedrock (template parameter `BedrockModelId`).

Tested: kalonji → moderate, oats → tolerant, isabgol (through the API) → very_sensitive. A 1.5B model is rough:
it called papaya "moderate" although papaya is very frost-sensitive. A larger model (Bedrock, or a bigger Ollama
model) is the better choice. The answer only picks one of three generic classes, and the advice says it is an estimate.

## Stop

```powershell
python tools/local_aws.py down
```
Stop terminals 2 and 3 with Ctrl+C. The data in DynamoDB Local is kept for next time.

## The local differences, honestly

- Step Functions Local is older than the `ItemProcessor` Map syntax in our template. The script rewrites it to
  the older equivalent (`Iterator`) for the local copy only.
- `sam local` runs x86_64 Lambda containers on the laptop's CPU; AWS runs arm64 (Graviton).
- No IAM permission checks, no EventBridge schedule, no Polly locally (the Listen button falls back to the phone's
  voice). These are all in `template.yaml` for the real deployment.
