# Daily Horoscope Turkey — Kurulum Rehberi

Bu rehber, otomasyonu sıfırdan kendi Google Cloud projende ve kendi Instagram hesabında çalıştırmak için gereken adımları anlatır.

## Ne yapar?

| Saat (İstanbul) | Paylaşım | Üretim |
|---|---|---|
| **11:00** | **2 görsel gönderi** (1080×1350): 1. gönderi Koç, Boğa, İkizler, Yengeç, Aslan, Başak · 2. gönderi Terazi, Akrep, Yay, Oğlak, Kova, Balık. Her burcun günlük genel yorumu görselin içinde, caption'da da tam metin. | Claude 12 burcun yorumunu o günün gerçek gökyüzü verisiyle yazar. Arka plan sanatını **Gemini 3.1 Flash-Lite Image** üretir; kartlar ve Türkçe metinler kodla (Pillow) yazılır. |
| **14:00** | **Konulu Reels** (~72 sn, 1080×1920, sesli): giriş kartı + 12 burç + kapanış. Konu her gün sırayla değişir: **aşk → para ve zenginlik → sağlık** → aşk … (8 Aralık 2026 aşk günüydü; sıra `src/topics.py`). | **Veo 3.1 Lite** her gün konuya uygun yeni bir kozmik arka plan videosu ve ambient ses üretir; FFmpeg yazı kartlarını üstüne bindirir. |

İşler 10:50 ve 13:30'da başlar, her şeyi hazırlar ve tam 11:00 / 14:00'te paylaşır. Telegram'a 🔮/🎬 başladı → ✅ link (veya ⚠️ yedek kullanıldı / ❌ hata) mesajı gelir.

**Yedekler:** Gemini görsel üretemezse yıldızlı arka plan çizilir; Veo video üretemezse Gemini'nin dikey görseli (o da olmazsa yıldızlı arka plan) kullanılır. Paylaşım hiçbir zaman bu yüzden atlanmaz.

**Tekrar çalıştırma güvenli:** Her günün tüm adımları Firestore'da (`horoscope_runs/YYYY-MM-DD`) tutulur. Aynı gün iş tekrar çalışırsa paylaşılmış olanı tekrar paylaşmaz, yarım kalanı kaldığı yerden tamamlar.

## Gerekenler

- Faturalandırması açık bir **Google Cloud** projesi, bilgisayarda `gcloud` CLI (`gcloud auth login`) ve **Docker**
- **Anthropic (Claude) API** anahtarı
- **Instagram Profesyonel hesap** (İşletme veya İçerik Üreticisi) + Meta Developer uygulaması
- **Telegram botu**

## 1) Google Cloud

```powershell
gcloud services enable aiplatform.googleapis.com run.googleapis.com cloudscheduler.googleapis.com `
  storage.googleapis.com secretmanager.googleapis.com firestore.googleapis.com artifactregistry.googleapis.com
gcloud firestore databases create --location=us-central1   # projede Firestore yoksa
```

`.env.example` dosyasını `.env` olarak kopyala ve `GCP_PROJECT`, `GCS_BUCKET` (benzersiz bir bucket adı) satırlarını doldur. Sonra:

```powershell
.\scripts\setup_gcp.ps1
```

Bu script `horoscope-runner` servis hesabını ve gerekli rolleri, 30 günde dosyaları otomatik silen medya bucket'ını ve `horoscope` Docker deposunu oluşturur. Tekrar çalıştırmak güvenlidir.

> Not: Veo 3.1 Lite `us-central1`'de, Gemini 3.1 Flash-Lite Image ise Vertex AI'ın `global` uç noktasında çalışır; kod bunu otomatik ayarlar.

## 2) Telegram botu

1. Telegram'da **@BotFather** → `/newbot` → ad: `Daily Horoscope Turkey`, kullanıcı adı ör. `dailyhoroscopeturkey_bot`.
2. Verilen token'ı `.env` → `TELEGRAM_BOT_TOKEN=` satırına yaz.
3. Botu aç ve **/start** yaz. `TELEGRAM_CHAT_ID` boş bırakılabilir; kurulum scripti senin sohbet ID'ni otomatik bulur. (Botun kendi ID'sini yazma — bot kendine mesaj atamaz.)

## 3) Instagram / Meta uygulaması

1. Instagram → Ayarlar → Hesap türü → **Profesyonel hesap**.
2. [developers.facebook.com/apps](https://developers.facebook.com/apps) → **Uygulama oluştur** → Instagram kullanım durumu.
3. İki yoldan biri:
   - **Instagram Login:** *API setup with Instagram login* → hesabı ekle → **Generate token** (IG... ile başlar). İzinler: `instagram_business_basic`, `instagram_business_content_publish`. Token 60 gün geçerlidir; sistem 7 günde bir otomatik yeniler ve Secret Manager'a yazar.
   - **Facebook Login:** Instagram hesabı bir Facebook Sayfasına bağlıysa EA... ile başlayan kullanıcı token'ı + `META_APP_ID` / `META_APP_SECRET`. Kurulum scripti bunu **süresiz Page token**'a çevirir.
4. Token'ı `IG_ACCESS_TOKEN=`, Instagram hesap ID'sini `IG_USER_ID=` satırına yaz.
5. Uygulamaya bir Gizlilik Politikası URL'si eklemeyi unutma.

## 4) Anahtarları yükle ve deploy et

```powershell
python scripts\setup_secrets.py   # her anahtarı gerçek servisine karşı doğrular, sonra Secret Manager'a yükler (değer yazdırmaz)
.\scripts\deploy.ps1              # imaj → 2 Cloud Run Job → 2 Cloud Scheduler tetikleyicisi
```

Secret Manager'daki isimler: `ANTHROPIC_API_KEY`, `HORO_IG_ACCESS_TOKEN`, `HORO_IG_USER_ID`, `HORO_TELEGRAM_BOT_TOKEN`, `HORO_TELEGRAM_CHAT_ID`.

## 5) Test

```powershell
# paylaşmadan: her şey üretilir, Telegram'a önizleme linkleri gelir
gcloud run jobs execute horoscope-posts --region us-central1 --args="posts,--dry-run"
gcloud run jobs execute horoscope-reel  --region us-central1 --args="reel,--dry-run"

# saatini beklemeden hemen gerçek paylaşım
gcloud run jobs execute horoscope-posts --region us-central1 --args="posts,--no-wait"
gcloud run jobs execute horoscope-reel  --region us-central1 --args="reel,--no-wait"
```

Reels işini gönderi işi bittikten sonra başlat: Reels, gönderi işinin ürettiği yorumları kullanır.

### Yerel önizleme (Google Cloud gerekmez)

```powershell
docker build -t horoscope-local .
docker run --rm -v ${PWD}\output:/app/output horoscope-local preview --sample                        # örnek metinle
docker run --rm -e ANTHROPIC_API_KEY=... -v ${PWD}\output:/app/output horoscope-local preview          # Claude ile
```

Çıktılar `output/preview/<tarih>/` altında: `post1.jpg`, `post2.jpg`, `reel/reel.mp4` ve caption metinleri.

## Ayarlar

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `POSTS_TIME` / `REEL_TIME` | `11:00` / `14:00` | Paylaşım saatleri (zamanlayıcıyı da `deploy.ps1`'de değiştir) |
| `REEL_SIGN_S` | `5.5` | Reels'te her burcun ekranda kalma süresi (sn) |
| `USE_AI_IMAGES` | `1` | `0` → Gemini kapalı, kodla çizilen yıldızlı arka plan |
| `USE_VEO` | `1` | `0` → Veo kapalı, durağan arka plan |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Yorumları yazan model |
| `IMAGE_MODEL` | `gemini-3.1-flash-lite-image` | Arka plan görsel modeli |
| `VEO_MODEL` | `veo-3.1-lite-generate-001` | Reels arka plan video modeli |

- Gönderi arka plan sahneleri: `data/post_backgrounds.yaml`
- Reels video sahneleri: `data/reel_backgrounds.yaml`
- Yorumların üslubu: `src/content.py` içindeki sistem prompt'u
- `assets/music/` klasörüne **telifsiz** bir müzik koyarsan Reels'te Veo sesi yerine o kullanılır.

Değişikliklerden sonra `.\scripts\deploy.ps1` ile yeniden deploy et.

## Maliyet (günlük)

Claude: 1 çağrı · Gemini 3.1 Flash-Lite Image: 2 görsel · Veo 3.1 Lite: 1 adet 8 sn video · Cloud Run / Storage / Scheduler / Firestore: kuruşlar. Bütçe uyarısı (Billing → Budgets) kurman önerilir.
