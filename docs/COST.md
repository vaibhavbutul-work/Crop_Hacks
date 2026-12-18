# What it costs: 1,000 farmers for one winter

A rough estimate to show the order of magnitude, not a quote. Prices are AWS list prices
(ap-south-1 where it differs), checked December 2026; confirm in the
[AWS Pricing Calculator](https://calculator.aws/) before budgeting. Exchange rate assumed: **$1 = ₹85**.

## Assumptions

| | |
|---|---|
| Farmers | 1,000, in ~67 village groups of 15 |
| Season | 120 nights (October to March) |
| App use | half the farmers open the app on an average night, ~4 API calls each |
| Alert nights | 15 red/yellow nights per farmer per winter, one message each |
| Listen button | 15,000 plays a winter, ~150 characters each |
| Damage photos | 5 % of farmers, 3 photos of ~300 KB |

## Estimate

| Service | Usage per winter | Price used | Cost |
|---|---|---|---|
| API Gateway (HTTP API) | 240,000 requests | $1.00 / million | $0.24 |
| Lambda (arm64, 256 MB) | 240,000 requests, ~0.6 s each, plus 8,000 pipeline runs | $0.20 / million requests + $0.0000133 / GB-s | ~$0.70 |
| Step Functions (standard) | ~24,000 state transitions (6 PM run, 67 groups) | $0.025 / 1,000 | $0.60 |
| EventBridge Scheduler | 120 runs | free tier (14 million / month) | $0 |
| DynamoDB (on-demand) | ~70,000 writes, ~400,000 reads, < 1 GB | $1.25 / million writes, $0.25 / million reads | ~$0.20 |
| S3 | ~50 MB photos and voice clips | $0.025 / GB-month | < $0.01 |
| Amazon Polly (neural) | 2.25 million characters | $16 / million characters | $36 |
| SMS via Amazon SNS, India local route | 15,000 messages | ~$0.0028 / message (needs TRAI DLT registration) | $42 |
| **Total** | | | **≈ $80 ≈ ₹6,800** |

**About ₹7 per farmer per winter.** For comparison, the app's own estimate of the loss avoided on a single
protected frost night for one acre of flowering mustard is several thousand rupees.

## Where the money goes, and how to cut it

- **SMS is half the bill**, and only if Indian DLT registration is done. Without it, SNS uses international
  routes at roughly $0.04 per message: about **15× more** (~$600). Register the sender ID and templates first.
- **WhatsApp instead of SMS:** Meta charges about **₹0.115 per utility message** in India (before 18 % GST):
  15,000 messages ≈ ₹1,725 (≈ $20), plus AWS End User Messaging fees. It is cheaper than SMS and can carry the
  picture card, but needs a smartphone.
- **Polly is the other big item** because every spoken message contains the farmer's name, so each clip is
  unique. Speaking the advice without the name lets one clip serve every farmer with the same crop and times;
  the server already caches clips in S3 by their text, so this would cut Polly cost by roughly 90 %.
- **Everything else (API, Lambda, Step Functions, DynamoDB, S3) is about $2 a winter** for 1,000 farmers and
  grows roughly in a straight line. The nightly pipeline makes one weather fetch per village, not per farmer.

## Not included

- **Weather data:** Open-Meteo is free for non-commercial use. Commercial use at scale needs an Open-Meteo API
  subscription.
- Amplify Hosting for the website (small at this scale; build minutes and data transfer).
- Bedrock (only used for crops not in the table: a few calls a season).
- Staff, DLT registration fees, and the WhatsApp Business account setup.

## Sources

- [Amazon SNS SMS pricing](https://aws.amazon.com/sns/sms-pricing/); India local-route rate as reported on
  [AWS re:Post](https://www.repost.aws/questions/QUbggQc5guRoiZXuoxVjJ3aw/aws-sns-sms-pricing) and the
  [2020 AWS price notice for India](https://aws.amazon.com/about-aws/whats-new/2020/08/price-change-notice-for-customers-using-amazon-pinpoint-to-send-sms-messages-to-india)
- [Pricing on the WhatsApp Business Platform (Meta)](https://developers.facebook.com/docs/whatsapp/pricing); India utility rate as reported by
  [Business Standard](https://www.business-standard.com/world-news/whatsapp-business-pricing-changes-from-today-what-indian-firms-should-know-126100100165_1.html)
- AWS pricing pages for API Gateway, Lambda, Step Functions, DynamoDB, S3, Polly, EventBridge Scheduler
