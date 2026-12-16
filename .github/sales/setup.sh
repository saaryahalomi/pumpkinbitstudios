#!/usr/bin/env bash
set -euo pipefail
export CLOUDSDK_CORE_PROJECT=pumpkinbit-studios
project=$CLOUDSDK_CORE_PROJECT
repo=saaryahalomi/pumpkinbitstudios
pool=pumpkinbit-sales-v1
account=play-sales-alerts
email=$account@$project.iam.gserviceaccount.com
number=$(gcloud projects describe "$project" --format='value(projectNumber)')
[[ $number =~ ^[0-9]+$ ]]
gcloud pubsub subscriptions describe play-sales-sub --format='value(topic)' | grep -Fx "projects/$project/topics/play-sales"
gcloud services enable iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com androidpublisher.googleapis.com
if ! gcloud iam service-accounts describe "$email" >/dev/null 2>&1; then
  gcloud iam service-accounts create "$account" --display-name="PumpkinBit sales alerts"
fi
if ! gcloud iam workload-identity-pools describe "$pool" --location=global >/dev/null 2>&1; then
  gcloud iam workload-identity-pools create "$pool" --location=global --display-name="PumpkinBit sales"
fi
providers=(gcloud iam workload-identity-pools providers)
scope=(--location=global --workload-identity-pool="$pool")
condition="assertion.repository_id == '1475947129' && assertion.ref == 'refs/heads/main' && assertion.workflow_ref == '$repo/.github/workflows/sales.yml@refs/heads/main'"
if ! "${providers[@]}" describe github "${scope[@]}" >/dev/null 2>&1; then
  "${providers[@]}" create-oidc github "${scope[@]}" --issuer-uri=https://token.actions.githubusercontent.com --attribute-mapping=google.subject=assertion.sub,attribute.repository_id=assertion.repository_id --attribute-condition="$condition"
fi
[[ $("${providers[@]}" list "${scope[@]}" --format='value(name.basename())') == github ]]
[[ $("${providers[@]}" describe github "${scope[@]}" --format='value(attributeCondition)') == "$condition" ]]
[[ $("${providers[@]}" describe github "${scope[@]}" --format='value(oidc.issuerUri)') == https://token.actions.githubusercontent.com ]]
base=projects/$number/locations/global/workloadIdentityPools/$pool
gcloud iam service-accounts add-iam-policy-binding "$email" --member="principalSet://iam.googleapis.com/$base/attribute.repository_id/1475947129" --role=roles/iam.workloadIdentityUser >/dev/null
gcloud pubsub subscriptions add-iam-policy-binding play-sales-sub --member="serviceAccount:$email" --role=roles/pubsub.subscriber >/dev/null
echo "Setup complete"
echo "GCP_PROVIDER=$base/providers/github"
echo "GCP_ACCOUNT=$email"
echo "PLAY_SUB=projects/$project/subscriptions/play-sales-sub"
