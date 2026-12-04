# StadiumIQ — Deployment Architecture

## Environments

| Environment | GCP Project | Branch | Deploy Trigger |
|---|---|---|---|
| Development | `stadiumiq-dev` | any | Manual (`bash scripts/dev.sh`) |
| Staging | `stadiumiq-staging` | `develop` | Auto on push |
| Production | `stadiumiq-prod` | `v*.*.*` tag | Manual approval gate |

---

## Production Topology

```
Internet
    │
    ▼
Cloud Armor (WAF + DDoS)
    │
    ▼
Cloud Load Balancing (global anycast)
    │
    ├── /         → Cloud CDN → Firebase Hosting (fan-app static)
    ├── /operator → Cloud CDN → Firebase Hosting (command-center static)
    └── /api/*    → Apigee API Gateway
                        │
                        ▼
                  Cloud Run (stadiumiq-backend)
                  [us-central1, us-east1 — multi-region]
                  min: 2 instances, max: 200 per region
                        │
              ┌─────────┴──────────┐
              ▼                    ▼
        Firestore              Vertex AI
        (us-central1)         (us-central1)
              │                    │
              ▼                    ▼
          BigQuery           Cloud Pub/Sub
        (US multi-region)   (us-central1)
```

## CI/CD Flow

```
Developer → git push → GitHub
                │
        GitHub Actions CI
        ├── ruff lint
        ├── mypy type-check
        ├── pytest (60+ tests)
        ├── tsc --noEmit
        └── npm run build
                │ (all pass)
                ▼
        On develop branch push:
        ├── docker build (3 images)
        ├── docker push → GCR staging
        ├── gcloud run deploy (staging)
        └── smoke test GET /health
                │
        On v*.*.* tag:
        ├── Manual approval gate (GitHub Environments)
        ├── docker build + push → GCR production
        ├── Canary: 10% traffic → new revision (2 min)
        ├── Full rollout: 100% traffic
        ├── Smoke tests (3 endpoints)
        └── GitHub Release (auto-generated notes)
```

## Secrets Management

All secrets in **Cloud Secret Manager**, accessed at runtime via Workload Identity. No secrets in container images or environment variable literals.

| Secret Name | Used By | Rotation |
|---|---|---|
| `stadiumiq-jwt-secret` | backend | Manual, 90-day |
| `openweather-api-key` | backend | On provider rotation |
| `fifa-data-api-key` | backend | On provider rotation |
| `google-maps-api-key` | frontends (build arg) | On provider rotation |

## Disaster Recovery

| Scenario | RTO | RPO | Recovery Method |
|---|---|---|---|
| Cloud Run instance failure | < 30s | 0 (stateless) | Auto-restart |
| Region failure | < 5 min | < 30s (Firestore replication) | Traffic failover to secondary region |
| Firestore outage | < 5 min | < 1s (multi-region) | Automatic Firestore failover |
| Gemini API outage | < 2 min | N/A | ARIA returns cached/static responses |
| Full GCP outage | 30 min | < 1 min | Pre-deployed static fallback pages on Cloudflare |
