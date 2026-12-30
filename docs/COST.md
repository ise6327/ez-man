# Cost Guardrails

**Target: < US$5/month while idle or demoed occasionally.** Prices change, so check the official pricing pages
before writing final numbers into the README.

## Expected monthly cost (demo traffic: a few hundred questions)
| Service | Expected | Notes |
|---|---|---|
| Gemini API (Flash-Lite + embeddings) | ~US$0–1 | Free tier for dev; paid tier costs cents at this volume |
| Lambda + API Gateway | ~US$0 | Within free tier / pennies |
| S3 + CloudFront | ~US$0–0.50 | A few MB of PDFs + static site |
| ECR | ~US$0–0.20 | Keep only the last 3 images (lifecycle policy) |
| SSM Parameter Store | US$0 | Standard parameters are free |
| CloudWatch Logs | ~US$0 | 14-day retention |
| Neon Postgres | US$0 | Free tier |
| Route 53 (optional) | ~US$0.50 | Only if using a custom domain |

Estimate from the AWS Singapore price lists, 2026-12-30, for 500 questions/month without any AWS free tier: ECR $0.15
(1.5 GB), logs + one alarm $0.11, API Lambda $0.03 (1 GB, 3 s), ingest Lambda $0.02, API Gateway / S3 / state bucket under
$0.01 each. About $0.30 in total, plus about $0.62 for Gemini on a paid key ($0.00123/question).

**Throttling does not cap spending.** 5 requests/s sustained is about 13 million questions a month, roughly $16,000 on a paid
Gemini key. The free key stops at its daily quota instead. Add a daily question cap before switching to a paid key.

## Do not add without asking (always-on or surprise-cost services)
- OpenSearch / OpenSearch Serverless
- Vertex AI Vector Search, Pinecone paid tiers
- RDS / Aurora (non-serverless), ElastiCache
- NAT Gateway (keep Lambdas **out of a VPC**; Neon is reached over the public internet with TLS)
- Fargate services, EC2, load balancers

## Safety nets (Phase 3)
- AWS Budget: US$5 monthly, email alerts at 50% / 80% / 100%
- API Gateway throttling + 500-char question limit
- Refusal path skips the LLM call when retrieval confidence is low
- Log tokens per request so eval reports can show cost/question
- Set a spending cap / billing alert on the Gemini (Google Cloud) project too
