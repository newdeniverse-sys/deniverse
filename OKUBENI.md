# Otomatik dikey video fabrikası (Shorts / Reels / TikTok)

## Kurulum (bir kez)
1. Python 3.10+ ve ffmpeg kurun.
2. `pip install -r requirements.txt` ve `playwright install chromium`
3. Google Cloud'da "Cloud Text-to-Speech API"yi açıp API anahtarı oluşturun (faturalandırma hesabı gerekebilir).
4. Gemini API anahtarını Google AI Studio'dan alın (yalnızca otomatik senaryo için).
5. Anahtarları ortam değişkeni yapın: GOOGLE_TTS_API_KEY, GEMINI_API_KEY
   (Windows PowerShell: `$env:GOOGLE_TTS_API_KEY="..."`)

## Kullanım
- İlk videoyu seslendirmeli üret:  `python uret.py konular/zehirli_bitkiler.json`
- Anahtarsız deneme:               `python uret.py konular/zehirli_bitkiler.json --sessiz`
- Kuyruktan otomatik üret:         `python otomatik.py`
- Ses/hız: TTS_SES (varsayılan tr-TR-Chirp3-HD-Charon), TTS_HIZ (1.12)

## Her gün otomatik (bilgisayar kapalıyken)
Klasörü özel bir GitHub deposuna yükleyin (.github dahil). Settings > Secrets and variables > Actions
altına iki anahtarı ekleyin. Her sabah 09:00'da bir video üretilir; Actions sayfasından "video" paketini indirin.

## Bilmeniz gerekenler
- Yayınlamadan önce senaryodaki bilgileri kontrol edin; yapay zekâ hata yapabilir.
- Platformlara otomatik yükleme yoktur.
- 3D model kütüphanesi: 10 zehirli bitki + mantar, kristal, gezegen. Başka konularda uygun model yoksa
  kristal kullanılır; yeni modeller motor/sahne.html içindeki M nesnesine eklenir.
- Süre seslendirme uzunluğuna göre ayarlanır.
- Yazı tipi: Montserrat (SIL Open Font License).
