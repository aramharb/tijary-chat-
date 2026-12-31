#!/usr/bin/env bash
# Puts the chatbot server online on Google Cloud Run, or updates it. Run by hand in Google
# Cloud Shell, never by CI: bash tool/launch_cloud_run.sh
# The steps before and after are in docs/hosting-guide.md. It reads no key: it only gives the
# server the right to read the ones saved in Secret Manager.
set -euo pipefail
cd "$(dirname "$0")/.."

SERVICE=tijary-chat
REGION=europe-west1
RUNNER=tijary-chat-server
# The free AI providers. The paid ones are left out on purpose (Dockerfile, LLM_PROVIDERS).
KEYS=(GEMINI_API_KEY GROQ_API_KEY OPENROUTER_API_KEY CEREBRAS_API_KEY MISTRAL_API_KEY)

say() { printf '\n== %s\n' "$1"; }

project=$(gcloud config get-value project 2>/dev/null || true)
if [ -z "$project" ] || [ "$project" = "(unset)" ]; then
  echo "Choose your project first: gcloud config set project YOUR-PROJECT-ID" >&2
  exit 1
fi
say "Project: $project"

say "Turning on the Google services (about a minute the first time)"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com

saved=$(gcloud secrets list --format='value(name)' | sed 's|.*/||')
secrets=""
found=()
for key in "${KEYS[@]}"; do
  if grep -qx "$key" <<<"$saved"; then
    found+=("$key")
    secrets="${secrets:+$secrets,}$key=$key:latest"
  fi
done
if [ -z "$secrets" ]; then
  echo "No AI key found in Secret Manager. Save at least one, named exactly like one of: ${KEYS[*]}" >&2
  exit 1
fi
say "Keys found: ${found[*]}"

say "Preparing the rights"
runner="$RUNNER@$project.iam.gserviceaccount.com"
if ! gcloud iam service-accounts describe "$runner" >/dev/null 2>&1; then
  gcloud iam service-accounts create "$RUNNER" --display-name="Chatbot server"
  sleep 15 # Google needs a moment before the new account can be used
fi
# The server may read these keys and nothing else in the project.
for key in "${found[@]}"; do
  gcloud secrets add-iam-policy-binding "$key" --member="serviceAccount:$runner" \
    --role=roles/secretmanager.secretAccessor --condition=None >/dev/null
done
# Google's builder makes the image from this folder. This right can take a few minutes to work.
number=$(gcloud projects describe "$project" --format='value(projectNumber)')
gcloud projects add-iam-policy-binding "$project" --condition=None --role=roles/run.builder \
  --member="serviceAccount:$number-compute@developer.gserviceaccount.com" >/dev/null

say "Building and starting the server (15 to 30 minutes, keep this page open)"
# One small copy at most, and none when nobody uses it. The limits are in the Dockerfile.
# concurrency: the same number as THREADS in server/run.py.
gcloud run deploy "$SERVICE" --source . --region "$REGION" --quiet \
  --service-account "$runner" --set-secrets "$secrets" --allow-unauthenticated \
  --cpu 1 --memory 2Gi --min-instances 0 --max-instances 1 --concurrency 16 --timeout 300 \
  --cpu-throttling --cpu-boost

say "Keeping only the 2 latest images"
policy=$(mktemp)
cat >"$policy" <<'JSON'
[
  {"name": "keep-2-latest", "action": {"type": "Keep"}, "mostRecentVersions": {"keepCount": 2}},
  {"name": "delete-older", "action": {"type": "Delete"}, "condition": {"tagState": "any", "olderThan": "1d"}}
]
JSON
gcloud artifacts repositories set-cleanup-policies cloud-run-source-deploy \
  --location="$REGION" --policy="$policy" --no-dry-run >/dev/null ||
  echo "Not done: remove old images by hand (docs/hosting-guide.md). The server is online anyway."
rm -f "$policy"

url=$(gcloud run services describe "$SERVICE" --region "$REGION" --format='value(status.url)')
say "Checking the server"
python3 tool/check_online.py "$url"
say "The address of the server: $url"
