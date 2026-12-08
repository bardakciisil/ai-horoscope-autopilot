# One-time Google Cloud setup for @dailyhoroscopeturkey (same project as pinkworldturkey, region us-central1).
# Creates: service account horoscope-runner + roles, media bucket (30-day auto delete), Artifact Registry repo.
# Firestore is shared (collections horoscope_runs / horoscope_meta). Safe to run again.
# Usage (PowerShell):  .\scripts\setup_gcp.ps1
$ErrorActionPreference = "Continue"
$g = "$env:LOCALAPPDATA\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"
$root = Split-Path $PSScriptRoot -Parent
$cfg = @{}; Get-Content "$root\.env" | Where-Object { $_ -match '^(GCP_PROJECT|GCS_BUCKET)=' } | ForEach-Object { $k, $v = $_ -split '=', 2; $cfg[$k] = $v.Trim() }
$p = $cfg.GCP_PROJECT; $bucket = $cfg.GCS_BUCKET
if (-not $p -or -not $bucket) { throw "GCP_PROJECT / GCS_BUCKET missing in .env" }
$r = "us-central1"
$saName = "horoscope-runner"
$sa = "$saName@$p.iam.gserviceaccount.com"
$num = & $g projects describe $p --format="value(projectNumber)"

& $g iam service-accounts describe $sa --project $p *> $null
if ($LASTEXITCODE) {
  & $g iam service-accounts create $saName --project $p --display-name "Daily Horoscope Turkey runner"
  Start-Sleep 10
}
foreach ($role in "roles/aiplatform.user", "roles/datastore.user", "roles/logging.logWriter", "roles/run.invoker") {
  & $g projects add-iam-policy-binding $p --member "serviceAccount:$sa" --role $role --condition=None --quiet *> $null
  "role $role -> $LASTEXITCODE"
}
# signed URLs are signed through IAM signBlob on its own identity
& $g iam service-accounts add-iam-policy-binding $sa --project $p --member "serviceAccount:$sa" --role roles/iam.serviceAccountTokenCreator --quiet *> $null

# media bucket
& $g storage buckets describe "gs://$bucket" *> $null
if ($LASTEXITCODE) {
  & $g storage buckets create "gs://$bucket" --project $p --location $r --uniform-bucket-level-access
  $lc = Join-Path $env:TEMP "horoscope-lifecycle.json"
  '{"rule":[{"action":{"type":"Delete"},"condition":{"age":30}}]}' | Out-File -Encoding ascii $lc
  & $g storage buckets update "gs://$bucket" --lifecycle-file $lc
}
& $g storage buckets add-iam-policy-binding "gs://$bucket" --member "serviceAccount:$sa" --role roles/storage.objectAdmin *> $null
# Veo (Vertex AI service agent) writes the background clip straight into the bucket
& $g storage buckets add-iam-policy-binding "gs://$bucket" --member "serviceAccount:service-$num@gcp-sa-aiplatform.iam.gserviceaccount.com" --role roles/storage.objectAdmin *> $null

# the shared Claude key
& $g secrets add-iam-policy-binding ANTHROPIC_API_KEY --project $p --member "serviceAccount:$sa" --role roles/secretmanager.secretAccessor *> $null
"ANTHROPIC_API_KEY access -> $LASTEXITCODE"

& $g artifacts repositories describe horoscope --location $r --project $p *> $null
if ($LASTEXITCODE) { & $g artifacts repositories create horoscope --repository-format=docker --location $r --project $p }
"GCP kurulumu tamam: $sa, gs://$bucket, $r-docker.pkg.dev/$p/horoscope"
