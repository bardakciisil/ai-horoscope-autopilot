# Builds the container and deploys two Cloud Run Jobs + their Cloud Scheduler triggers (Europe/Istanbul):
#   horoscope-posts : starts 10:50, publishes the 2 general-horoscope image posts at 11:00
#   horoscope-reel  : starts 13:30, publishes the love-horoscope Reel at 14:00
# Usage (PowerShell):  .\scripts\deploy.ps1
$ErrorActionPreference = "Continue"
$g = "$env:LOCALAPPDATA\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"
$env:Path = "$env:LOCALAPPDATA\Google\Cloud SDK\google-cloud-sdk\bin;" + $env:Path  # for docker-credential-gcloud
$root = Split-Path $PSScriptRoot -Parent
$cfg = @{}; Get-Content "$root\.env" | Where-Object { $_ -match '^(GCP_PROJECT|GCS_BUCKET)=' } | ForEach-Object { $k, $v = $_ -split '=', 2; $cfg[$k] = $v.Trim() }
$p = $cfg.GCP_PROJECT; $bucket = $cfg.GCS_BUCKET
if (-not $p -or -not $bucket) { throw "GCP_PROJECT / GCS_BUCKET missing in .env" }
$r = "us-central1"
$sa = "horoscope-runner@$p.iam.gserviceaccount.com"
$image = "$r-docker.pkg.dev/$p/horoscope/daily:latest"
$secrets = "ANTHROPIC_API_KEY=ANTHROPIC_API_KEY:latest,IG_ACCESS_TOKEN=HORO_IG_ACCESS_TOKEN:latest,IG_USER_ID=HORO_IG_USER_ID:latest,TELEGRAM_BOT_TOKEN=HORO_TELEGRAM_BOT_TOKEN:latest,TELEGRAM_CHAT_ID=HORO_TELEGRAM_CHAT_ID:latest"
$envs = "GCP_PROJECT=$p,GCS_BUCKET=$bucket"

& $g auth configure-docker "$r-docker.pkg.dev" --quiet
docker build -t $image $root
if ($LASTEXITCODE) { throw "docker build failed" }
docker push $image
if ($LASTEXITCODE) { throw "docker push failed" }

$jobs = @(
  @{ name = "horoscope-posts"; args = "posts"; timeout = "40m"; memory = "1Gi"; cpu = "1"; cron = "50 10 * * *" },
  @{ name = "horoscope-reel";  args = "reel";  timeout = "60m"; memory = "4Gi"; cpu = "2"; cron = "30 13 * * *" }
)
foreach ($j in $jobs) {
  & $g run jobs deploy $j.name --image $image --region $r --project $p --args $j.args `
    --service-account $sa --task-timeout $j.timeout --max-retries 1 --memory $j.memory --cpu $j.cpu `
    --set-env-vars $envs --set-secrets $secrets
  if ($LASTEXITCODE) { throw "job deploy failed: $($j.name)" }

  $uri = "https://run.googleapis.com/v2/projects/$p/locations/$r/jobs/$($j.name):run"
  & $g scheduler jobs describe "$($j.name)-daily" --location $r --project $p *> $null
  $verb = if ($LASTEXITCODE -eq 0) { "update" } else { "create" }
  & $g scheduler jobs $verb http "$($j.name)-daily" --location $r --project $p `
    --schedule $j.cron --time-zone "Europe/Istanbul" --http-method POST --uri $uri `
    --oauth-service-account-email $sa
  if ($LASTEXITCODE) { throw "scheduler failed: $($j.name)" }
}
"Deploy tamam: gönderiler 11:00, Reels 14:00 (Europe/Istanbul)."
