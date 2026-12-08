"""Reads .env, checks every key against its service, and stores them in Secret Manager (HORO_* secrets).
Never prints secret values.  Usage:  python scripts/setup_secrets.py
"""
import datetime
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ""  # filled from GCP_PROJECT in .env
ACCOUNT = "dailyhoroscopeturkey"
GCLOUD = str(Path.home() / "AppData/Local/Google/Cloud SDK/google-cloud-sdk/bin/gcloud.cmd")
# .env name -> Secret Manager name
SECRETS = {
    "IG_ACCESS_TOKEN": "HORO_IG_ACCESS_TOKEN",
    "IG_USER_ID": "HORO_IG_USER_ID",
    "TELEGRAM_BOT_TOKEN": "HORO_TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID": "HORO_TELEGRAM_CHAT_ID",
}


class _Resp:
    def __init__(self, status, body):
        self.status_code, self.text = status, body
        self.ok = 200 <= status < 300

    def json(self):
        try:
            return json.loads(self.text)
        except ValueError:
            return {}


def get(url, params=None, headers=None, timeout=30) -> _Resp:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return _Resp(r.status, r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return _Resp(e.code, e.read().decode("utf-8", "replace"))


def load_env() -> dict:
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def ok(msg):
    print("  OK  ", msg)


def fail(msg):
    print("  HATA", msg)
    return False


def check(env: dict) -> bool:
    good = True
    for k in ("IG_ACCESS_TOKEN", "IG_USER_ID", "TELEGRAM_BOT_TOKEN"):
        if not env.get(k):
            good = fail(f"{k} boş")
    if not good:
        return False

    if env.get("ANTHROPIC_API_KEY"):
        r = get("https://api.anthropic.com/v1/models", headers={"x-api-key": env["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"})
        if r.ok:
            ok("Claude API anahtarı geçerli (Secret Manager'daki ortak ANTHROPIC_API_KEY değiştirilmez)")
        else:
            good = fail(f"Claude API anahtarı reddedildi (HTTP {r.status_code})")
    else:
        print("  ..   ANTHROPIC_API_KEY boş: Secret Manager'daki mevcut (pinkworld ile ortak) anahtar kullanılacak")

    tok = env["IG_ACCESS_TOKEN"]
    if not tok.startswith("IG"):
        tok = make_permanent_fb_token(env)
        if not tok:
            return False
        env["IG_ACCESS_TOKEN"] = tok
    host = "graph.instagram.com" if tok.startswith("IG") else "graph.facebook.com"
    print(f"  ..   Instagram token tipi: {'Instagram Login (IG...)' if host.startswith('graph.insta') else 'Facebook Login (EA...)'}")
    r = get(f"https://{host}/v23.0/{env['IG_USER_ID']}", params={"fields": "id,username", "access_token": tok})
    d = r.json()
    if r.ok and d.get("username"):
        ok(f"Instagram hesabı: @{d['username']} (id {d['id']})")
        if d["username"].lower() != ACCOUNT:
            good = fail(f"Bu ID @{ACCOUNT} hesabına ait değil!")
    else:
        good = fail(f"Instagram: {d.get('error', {}).get('message', r.text)[:200]}")
        r2 = get(f"https://{host}/v23.0/me", params={"fields": "id,username,user_id", "access_token": tok}).json()
        if "error" not in r2:
            print(f"       Token'ın ait olduğu hesap: {r2}  -> IG_USER_ID olarak bu id'yi (user_id varsa onu) kullan")

    tg = env["TELEGRAM_BOT_TOKEN"]
    me = get(f"https://api.telegram.org/bot{tg}/getMe").json()
    if not me.get("ok"):
        return fail("Telegram bot token geçersiz")
    ok(f"Telegram bot: @{me['result']['username']}")
    if env.get("TELEGRAM_CHAT_ID") == tg.split(":")[0]:
        print("  ..   TELEGRAM_CHAT_ID botun kendi ID'si; senin sohbet ID'n aranıyor")
        env["TELEGRAM_CHAT_ID"] = ""
    if not env.get("TELEGRAM_CHAT_ID"):
        upd = get(f"https://api.telegram.org/bot{tg}/getUpdates").json().get("result", [])
        chats = [u["message"]["chat"]["id"] for u in upd if "message" in u and u["message"]["chat"].get("type") == "private"]
        if chats:
            env["TELEGRAM_CHAT_ID"] = str(chats[-1])
            ok("Telegram sohbet ID'si bulundu")
        else:
            good = fail(f"Telegram'da t.me/{me['result']['username']} botuna /start yaz, sonra bu scripti tekrar çalıştır")
    return bool(good)


def make_permanent_fb_token(env: dict) -> str | None:
    """Facebook-Login token (EA...) -> long-lived user token -> Page token of the page linked to the IG account."""
    app_id, secret = env.get("META_APP_ID"), env.get("META_APP_SECRET")
    if not app_id or not secret:
        fail(".env'e META_APP_ID ve META_APP_SECRET ekle (EA... token'ını süresiz hale getirmek için gerekli)")
        return None
    g = "https://graph.facebook.com/v23.0"
    app_token = f"{app_id}|{secret}"

    def debug(t):
        return get(f"{g}/debug_token", params={"input_token": t, "access_token": app_token}).json().get("data", {})

    info = debug(env["IG_ACCESS_TOKEN"])
    if not info.get("is_valid"):
        fail(f"Token geçersiz: {info.get('error', {}).get('message', info)}")
        return None
    if info.get("type") in ("PAGE", "SYSTEM_USER"):
        return env["IG_ACCESS_TOKEN"]
    r = get(f"{g}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": secret,
        "fb_exchange_token": env["IG_ACCESS_TOKEN"]}).json()
    if "access_token" not in r:
        fail(f"Uzun süreli token alınamadı: {r.get('error', {}).get('message', r)}")
        return None
    user_long = r["access_token"]
    pages = get(f"{g}/me/accounts", params={
        "fields": "id,name,access_token,instagram_business_account", "access_token": user_long}).json().get("data", [])
    for pg in pages:
        if (pg.get("instagram_business_account") or {}).get("id") == env["IG_USER_ID"]:
            ok(f"Facebook sayfası '{pg['name']}' üzerinden süresiz Page token alındı")
            return pg["access_token"]
    exp = debug(user_long).get("expires_at")
    print(f"  ..   Bağlı Facebook sayfası bulunamadı; uzun süreli kullanıcı token'ı kullanılacak "
          f"(bitiş: {datetime.datetime.fromtimestamp(exp) if exp else 'bilinmiyor'})")
    return user_long


def gcloud(*args, data: str | None = None):
    return subprocess.run([GCLOUD, *args, f"--project={PROJECT}"], input=data, capture_output=True, text=True)


def upload(env: dict):
    sa = f"serviceAccount:horoscope-runner@{PROJECT}.iam.gserviceaccount.com"
    items = dict(SECRETS)  # ANTHROPIC_API_KEY is shared with pinkworld and left untouched
    for env_key, secret in items.items():
        if gcloud("secrets", "describe", secret).returncode != 0:
            gcloud("secrets", "create", secret, "--replication-policy=automatic")
        res = gcloud("secrets", "versions", "add", secret, "--data-file=-", data=env[env_key])
        if res.returncode != 0:
            sys.exit(f"Secret {secret} yüklenemedi: {res.stderr[:300]}")
        gcloud("secrets", "add-iam-policy-binding", secret, f"--member={sa}", "--role=roles/secretmanager.secretAccessor")
        ok(f"Secret Manager: {secret}")
    # the job writes refreshed Instagram tokens back as new versions
    gcloud("secrets", "add-iam-policy-binding", "HORO_IG_ACCESS_TOKEN", f"--member={sa}", "--role=roles/secretmanager.secretVersionAdder")


if __name__ == "__main__":
    env = load_env()
    PROJECT = env.get("GCP_PROJECT") or sys.exit("GCP_PROJECT missing in .env")
    print("Anahtarlar kontrol ediliyor...")
    if not check(env):
        sys.exit("\nDüzeltip tekrar çalıştır. Hiçbir şey yüklenmedi.")
    print("Secret Manager'a yükleniyor...")
    upload(env)
    print("\nTamam. Sıradaki adım:  .\\scripts\\deploy.ps1")
