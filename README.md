# SlenderEngine Static Site (Hugo + AWS S3/CloudFront/Route 53)

Static website for SlenderEngine featuring:
- Single-command install & bootstrap hero with non-privacy-invasive, spoof-resilient OS detection, prominent OS switcher buttons, zero-`curl`/`wget` fallbacks (`/install`, `/install.ps1`, `/install.py`), and AI-agent instructions (`/llms.txt`, `/install.md`).
- Complete explanation of SlenderEngine's bare-metal GitLab Merge Request & automated quality gates (Gates 0–6) with interactive hover/focus/tap tooltips on technical terms and sanitized real failure catches.
- AWS CloudFormation Infrastructure-as-Code (`infra/aws/static-site.yaml`) deploying a single private S3 bucket (`/prod` and `/dev` prefixes), two low-cost CloudFront distributions (`PriceClass_100`, OAC SigV4, ACM HTTPS TLS 1.2+, OWASP security headers, **no WAF**), Route 53 DNS, and least-privilege GitHub OIDC deploy roles.
- Exactly two GitHub Actions workflows:
  - `.github/workflows/staging.yml` — runs Gitleaks, SAST, `cfn-lint`, Hugo build, and site validation on PRs and pushes to `main`; deploys `push` to `main` into `s3://<bucket>/dev/` and invalidates the staging CloudFront distribution.
  - `.github/workflows/prod.yml` — runs the same security & build gates on GitHub Release `published`; deploys to `s3://<bucket>/prod/` and invalidates the production CloudFront distribution.

## Local Build & Validation

```bash
hugo --gc --minify
python3 scripts/validate_site.py --public-dir public
cfn-lint infra/aws/static-site.yaml
shellcheck -S error static/install
```

## Deploying AWS Infrastructure (After Swapping Real AWS Credentials & Registering Route 53 Domain)

Deploy `infra/aws/static-site.yaml` in **`us-east-1`** (required by CloudFront for ACM certificates):

```bash
aws cloudformation deploy \
  --region us-east-1 \
  --stack-name slenderengine-site \
  --template-file infra/aws/static-site.yaml \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
    DomainName="<your-domain>" \
    HostedZoneId="<your-route53-hosted-zone-id>" \
    StagingSubdomain="dev" \
    GitHubOrg="hotdoghotdog5" \
    GitHubRepo="slenderengine-site" \
    CreateGitHubOidcProvider="true"
```

Then configure these GitHub repository variables (`Settings -> Secrets and variables -> Actions -> Variables`) from the CloudFormation stack outputs (and create a GitHub Environment named `production`):
- `S3_BUCKET`
- `PROD_DISTRIBUTION_ID`
- `STAGING_DISTRIBUTION_ID`
- `AWS_PROD_ROLE_ARN`
- `AWS_STAGING_ROLE_ARN`
- `PROD_BASE_URL` (e.g. `https://<your-domain>/`)
- `STAGING_BASE_URL` (e.g. `https://dev.<your-domain>/`)
