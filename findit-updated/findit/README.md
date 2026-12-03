# FindIt – AI-Powered College Lost & Found (credits-optimised AWS)

Next.js (TS/Tailwind) · Python Lambda + API Gateway · AWS CDK (Python) · Cognito · DynamoDB · S3 · Bedrock · SQS+DLQ · EventBridge · SES.
No OpenSearch, no Rekognition, no always-on compute: every service is pay-per-request / serverless.

```
frontend/        Next.js app (21 pages)          backend/common|services|handlers   Lambda code
cdk/             CDK stack (Python)              ai/matching/                       scoring + Bedrock client
tests/unit|integration                           sample_data/  scripts/             seed, admin, Bedrock check
```

## Setup & deploy (commands)
```bash
# 0. prerequisites: AWS CLI configured, Node 18+, Python 3.12, `npm i -g aws-cdk`
cp .env.example .env && nano .env            # set SES_SENDER (a verified SES address), region, models
set -a; source .env; set +a

# 1. check Bedrock models in your region / enable access in the Bedrock console first
pip install boto3 && python scripts/check_bedrock.py

# 2. deploy infra
cd cdk && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cdk bootstrap && cdk deploy            # prints ApiUrl, UserPoolId, UserPoolClientId ...
cd ..

# 3. frontend
cd frontend && cp .env.local.example .env.local   # paste the 3 CDK outputs
npm install && npm run dev                          # http://localhost:3000

# 4. first admin: register + verify in the UI, then
scripts/create_admin.sh <UserPoolId> you@college.edu   # log out/in again
# 5. optional demo data:  TABLE_NAME=<TableName> python scripts/seed.py <your-cognito-sub>
```
Tests: `PYTHONPATH=. python -m unittest discover -s tests/unit -t . -v` (no AWS needed).
Integration (moto): `pip install -r backend/requirements-dev.txt && PYTHONPATH=. pytest tests/integration`.
Destroy: `cd cdk && cdk destroy` (table/bucket/pool are RETAINed – delete manually if wanted).
Frontend hosting: `npm run build` then AWS Amplify Hosting (free tier) or any Node host; set `CORS_ORIGIN` on the API Lambda to your site URL for production.

## DynamoDB model (single table `PK/SK` + 3 GSIs; audit log in its own table)
Single-table was chosen: all access patterns are key-based, one table = one set of capacity/alarms, and transactions span entities.
AdminAuditLogs live in a **separate table** so the API role gets only `PutItem`+`Query` on it → truly immutable.

| Entity | PK | SK | GSI keys | Notes |
|---|---|---|---|---|
| User | `USER#id` | `PROFILE` | GSI3 `USERS` | role, status, restrictedUntil, email (never exposed) |
| Report | `REPORT#id` | `META` | GSI1 `ACTIVE#type#category`/createdAt (removed when not ACTIVE); GSI2 `USER#id`/`REPORT#ts`; GSI3 `REPORTS` | embeddings, imageHash |
| DailyCounter | `USER#id` | `QUOTA#yyyy-mm-dd#TYPE` | – | TTL; college-timezone day |
| Match | `REPORT#lostId` | `MATCH#foundId` | GSI2 `USER#lostUser`/`MATCH#..`; GSI3 `MATCHES` | label always "Possible Match" |
| ContactRequest / messages | `CONTACT#lostId_foundId` | `META`, `MSG#ts` | pointer rows `USER#id`/`CONTACT#ts#id` | deterministic id = dedupe |
| ReturnHistory | `RETURN#id` | `META` | GSI3 `RETURNS`; pointer rows `USER#id`/`RET#ts#id` | permanent |
| LeaderboardStatistics | `USER#id` / `LBM#yyyy-mm` | `STATS` / `USER#id` | GSI1 `LB#ALL` | only verified returns |
| Notification | `USER#id` | `NOTIF#ts#hash` | – | TTL 90d, idempotent put; `IDEM#key` claims for email |
| FraudFlag | `FLAG#rule.subject` | `META` | GSI3 `FLAGS` | review-only |
| AdminAuditLog | `AUDIT#yyyy-mm` | `ts#id` | – | separate table |

Key conditional logic
* **Quota**: one `TransactWriteItems` = `Update QUOTA (count < 2 or absent)` + `Put REPORT (not exists)` → atomic, race-safe, quota consumed only if the report is stored. LOST/FOUND counters are independent.
* **Return**: one transaction: lost `ACTIVE & userId = caller` → RETURNED, found `ACTIVE` → RETURNED, ReturnHistory, +1 all-time & monthly point for the FOUND reporter. A second confirmation fails the condition.
* **Expiry**: EventBridge (18:30 UTC = midnight IST) queries GSI1 `createdAt < now-30d`, conditional `ACTIVE → EXPIRED`, removes GSI keys. Matching also revalidates from the table, so it never depends on TTL.

## AI matching
SQS(`MatchQueue`) → Lambda: load report → embed (text; image if present) → query GSI1 (opposite type, same category, ACTIVE, ≤30 days) → **revalidate each candidate with a consistent read** → cosine/structured scoring in Lambda → top 5 → Bedrock LLM review (structured JSON) → store `Possible Match` + notify.
Score = `W_IMAGE·image + W_DESCRIPTION·description + W_STRUCTURED·structured` (defaults 35/40/25). If a component is unavailable (no photo, image model off) it is **skipped and weights renormalised** – visual similarity is never faked. Contradicting colour/brand/model lower the structured score; missing optional fields are ignored. Mandatory filters are enforced in the query and again on revalidation. Own reports are never matched.
Bedrock fallbacks: text embedding fails → token-overlap; image model unavailable/`ENABLE_IMAGE_EMBEDDINGS=false` → text + attributes only; LLM unavailable/`ENABLE_LLM_EVAL=false` → deterministic rule-based review (`evaluator: "rules"`). Run `scripts/check_bedrock.py`; for Nova in some regions use an inference-profile ID (e.g. `us.amazon.nova-micro-v1:0`). `BEDROCK_REGION` is separate from the stack region.
Embeddings are 256-d (`EMBED_DIM`) stored on the report item; with ≤200 candidates per category cosine in Lambda is milliseconds. A vector DB is unnecessary at college scale.

## Notifications / SES
Everything goes through `NotifyQueue` (3 retries → DLQ + CloudWatch alarm). In-app notification is an idempotent put; email uses an `IDEM#` claim (released on SES failure so SQS retries). No email on LOST creation; email on FOUND-triggered matches, contact requests, confirmed returns, admin warnings and account blocks. **SES sandbox**: verify `SES_SENDER` *and* every recipient (or request production access). Cognito's default email sender is capped (~50/day) – plug in SES for Cognito for real use.

## Security summary
Cognito JWT on every route (API Gateway authorizer) · userId only from claims · roles from Cognito groups, ADMIN impossible at signup (post-confirm Lambda only accepts STUDENT/FACULTY; `custom:requested_role` is immutable) · admin routes re-checked server-side · blocked users rejected on every call and disabled in Cognito · private S3 (presigned POST, 5 MB, image types, key bound to userId) · least-privilege IAM · stage throttling 20 rps/40 burst · server-side validation · safe error messages · statuses only change via server transactions · emails/phones never returned to other users.

## Cost / credit notes
All PAY_PER_REQUEST/serverless (DynamoDB on-demand, Lambda, SQS, API GW, S3, EventBridge ≈ free tier at college scale). Main variable cost = Bedrock: one text embedding per report (+1 per photo) and ≤5 Nova-Micro calls per submitted report; set `ENABLE_LLM_EVAL=false` or lower `MATCH_TOP_K` to cut spend. Avoid: OpenSearch Serverless, Rekognition, NAT gateways, provisioned capacity. Set an AWS Budget alert. Log retention is 1 month. PITR on the main table has a small cost – remove `point_in_time_recovery` if you want zero.
Known scale limits (documented trade-offs): admin analytics/fraud scans read the whole `REPORTS`/`RETURNS` GSI3 partitions – fine for thousands of rows; leaderboard sorts in Lambda; GSI3 admin partitions are "hot" keys but low traffic.

## Status of this delivery
Backend scoring/validation unit tests pass locally (9 tests). The CDK stack, AWS-dependent code, moto integration tests and the Next.js app could not be executed in the build sandbox (no network/AWS) – expect to fix small issues on first `cdk deploy` / `npm run build`.


## Personal Drive (added)

The authenticated application includes a private **My files** area. Each account can create nested folders, upload individual files or a selected folder, download files, rename items, and delete files or folders (folder deletion removes its contents). Files are stored as private S3 objects and per-user metadata is stored in the existing DynamoDB table. The browser receives short-lived presigned upload/download URLs; the bucket remains private. Upload limit: 25 MB per file.

After updating the project, redeploy the CDK stack from the `cdk` directory with `cdk deploy` so the API Lambda receives S3 delete permission and the API Gateway CORS configuration includes DELETE. No new AWS storage service is created; the feature reuses the existing bucket and table. Existing uploaded report images retain their one-year lifecycle; personal Drive objects are not covered by that expiry rule.
