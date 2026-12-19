#!/usr/bin/env bash
# Run in authenticated Cloud Shell from the EvidenceIQ repository.
set -euo pipefail
cd "$(dirname "$0")"
PROJECT=gdp-event-zjnbou
REGION=asia-south1
SERVICE=evidence-iq
command -v gcloud >/dev/null || { echo "Google Cloud CLI is required."; exit 1; }
ACCOUNT=$(gcloud auth list --filter=status:ACTIVE --format='value(account)' | head -1)
[[ -n "$ACCOUNT" ]] || { echo "Authenticate gcloud first."; exit 1; }
BILLING=$(gcloud billing projects describe "$PROJECT" --format='value(billingEnabled)')
[[ "$BILLING" == "True" || "$BILLING" == "true" ]] || { echo "Existing project billing must be enabled."; exit 1; }
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com --project "$PROJECT"
NUMBER=$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')
SA="${NUMBER}-compute@developer.gserviceaccount.com"
if ! gcloud secrets describe GOOGLE_API_KEY --project "$PROJECT" >/dev/null 2>&1; then
  echo "Enter the Gemini API key for Secret Manager. Input is hidden."
  read -r -s -p "Gemini API key: " KEY
  echo
  [[ -n "$KEY" ]] || { echo "No key supplied."; exit 1; }
  printf '%s' "$KEY" | gcloud secrets create GOOGLE_API_KEY --project "$PROJECT" --data-file=-
  unset KEY
fi
gcloud secrets add-iam-policy-binding GOOGLE_API_KEY --project "$PROJECT" \
  --member="serviceAccount:$SA" --role=roles/secretmanager.secretAccessor >/dev/null
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/agents"
cp Dockerfile .dockerignore requirements.txt cloud_app.py "$STAGE/"
tar --exclude='.env*' --exclude='.adk' --exclude='__pycache__' --exclude='*.pyc' \
  -cf - agents/evidence_iq | tar -xf - -C "$STAGE"
gcloud run deploy "$SERVICE" --source "$STAGE" --project "$PROJECT" --region "$REGION" \
  --service-account "$SA" --allow-unauthenticated --min-instances=0 --max-instances=1 \
  --memory=1Gi --concurrency=4 --timeout=180 \
  --set-env-vars=GOOGLE_GENAI_USE_ENTERPRISE=0,GOOGLE_CLOUD_PROJECT="$PROJECT",GOOGLE_CLOUD_LOCATION="$REGION",EVIDENCE_PUBLIC_DEMO=1 \
  --set-secrets=GOOGLE_API_KEY=GOOGLE_API_KEY:latest
URL=$(gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" --format='value(status.url)')
echo "Service URL: $URL"
curl --fail --silent --show-error "$URL/list-apps"
echo
