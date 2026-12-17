# TaskFlow — application, CI and infrastructure

This is the source repository; Kubernetes desired state belongs exclusively to
[Taskflow-GitOps](https://github.com/Prem-krish-308/Taskflow-GitOps).
Do not add deployment manifests, environment image tags or GitHub Actions back here.

| Service | Source | Runtime | Port | Jenkins pipeline |
|---|---|---|---|---|
| frontend | src/frontend | Node.js/Express | 3000 | jenkins/frontend.Jenkinsfile |
| task-service | src/task-service | Python/Flask/Gunicorn | 5001 | jenkins/task-service.Jenkinsfile |
| analytics-service | src/analytics-service | Python/Flask/Gunicorn | 5002 | jenkins/analytics-service.Jenkinsfile |

## Local development

```bash
docker compose up --build -d
# Browser: http://localhost:3000
docker compose down
```

Unit tests run in the corresponding service folder: `npm ci && npm test` for
frontend; for either Python service, activate a venv, install
`requirements-test.txt`, then run `python -m pytest`.
Phase 14 functional smoke tests were removed from this baseline because that phase was skipped; they remain recoverable from Git history. Service unit tests are retained.

## CI / release management

Feature PR → develop → Jenkins tests, SonarQube quality gate, Docker, Trivy →
immutable SHA-tagged ECR image → digest recorded in GitOps Dev values.
The three CI Jenkinsfiles use agent label `taskflow-linux` and the existing
ECR account/region and `gitops-writer` credential. Features run tests; develop
updates Dev; release and hotfix branches may build and publish without updating
Dev. Release jobs run from source main and use the existing `source-reader`
and `gitops-writer` credentials. Configure the authorized release approver
in Jenkins; the lab currently uses `admin`.

1. Validate Dev and create `release/x.y.z` from the chosen source revision.
2. Run `prepare-release.Jenkinsfile` with VERSION and validated full GitOps
   Dev revision. It records the release source SHA and three image digests.
3. Promote that same snapshot with `promote-release.Jenkinsfile` to QA,
   Preprod and Prod in order, with approvals. Merge the release source into
   main before Prod.
4. `rollback-release.Jenkinsfile` restores an already recorded snapshot by
   changing the target environment's image values. Do not rebuild rollback images.

Keep develop, main and release/1.2.0 for the current exercise. New feature,
hotfix and release branches are temporary. Preserve tags and release snapshots.

## AWS infrastructure

`terraform/environments/nonprod` (my-eks-cluster) and
`terraform/environments/prod` (taskflow-prod-eks) use different VPCs and
remote state keys in ap-southeast-2. Reuse your existing state bucket/key,
cluster names, inputs and access. Never run apply against a new state key for
already existing resources. The shared modules define VPC/subnets/NAT, EKS,
managed nodes and OIDC. Actual prod backend/variable files were not in the
original archive, so examples are provided; use your existing local files.
Nonprod lock file is preserved; commit the generated prod lock file after init.

Scripts for the established tooling:
- install-argocd.sh: pinned Argo CD install; waits for CRDs and workloads.
- bootstrap-argocd.sh: registers GitOps SSH repo and AppProject/common apps.
  It requires a deploy key path; do not commit the key. If your live Applications
  use HTTPS, retain your existing authentication setup instead.
- install-alb.sh: installs ALB controller using the existing IRSA role.
- install-monitoring.sh: installs the pinned monitoring chart and applies
  dashboard and alerts from the GitOps checkout.
- gitops.py: used by Jenkins for digest update, freeze, promotion and rollback.
  Run only against a disposable dedicated checkout; it resets to origin/main.
- check-workspace.py: offline static and local GitOps logic checks.

The EKS node role pulls ECR images; no Docker Hub registry secret required.
Do not change IAM/OIDC, state or cluster resources just to apply this cleanup.

## Scope and production controls

This is a production-oriented training baseline, not a production service with
an availability SLA. Task data is in memory; task-service stays at one replica
and will lose tasks on restart. See the top-level handover for outstanding controls.
