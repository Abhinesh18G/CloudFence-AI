# Optional AWS Deployment Guide

**The local version is complete. AWS is optional. Do not deploy unless you understand the costs.**

## Possible costs (check the current AWS pricing pages; I did not verify prices)
* New AWS accounts may have a free tier or credits, but terms change - check your Billing console.
* Potentially billable: EC2 instance hours, EBS storage, public IPv4 addresses, data transfer, DynamoDB on-demand reads/writes and storage, CloudWatch logs.
* Protect yourself: create a **budget alert** (Billing -> Budgets -> $1-5), use one region (e.g. `ap-south-1`), and delete everything when finished.

## Option A (simplest): one EC2 instance running Docker
1. Create an AWS account; sign in as an IAM user (not root).
2. EC2 -> Launch instance -> smallest/free-tier-eligible type, Amazon Linux or Ubuntu, key pair, security group allowing SSH (your IP only) and TCP 8000 (your IP only).
3. SSH in, install Docker, copy the project (`git clone` your GitHub repo or `scp`).
4. `docker build -f docker/Dockerfile -t cloudfence-ai .` then `docker run -d -p 8000:8000 -e CLOUDFENCE_SECRET=<long random> -v cfdata:/data cloudfence-ai`.
5. Open `http://<public-ip>:8000/docs`.
6. **Terminate the instance** after the demo.

## Option B: DynamoDB instead of SQLite (advanced)
See `dynamodb_design.md` and `dynamodb_store.py` (untested adapter). Steps: create the tables, set `AWS_REGION`, configure credentials with `aws configure` (never commit keys), `pip install boto3`.

## Environment variables
`CLOUDFENCE_DB`, `CLOUDFENCE_SECRET` (use a long random value in any shared environment), `CLOUDFENCE_PENDING_TIMEOUT_SECONDS`, `AWS_REGION`, `CLOUDFENCE_DYNAMODB_TABLE_PREFIX`.

## Security notes
Do not expose the demo API publicly without authentication (it has no login, and `/admin/reset` deletes data). Restrict the security group to your IP.
