<div align="center">

# BİST Araştırma Botu

**Borsa İstanbul şirketleri için ücretsiz, Türkçe Telegram araştırma botu**

[![Telegram'da aç: @bist5_bot](https://img.shields.io/badge/Telegram-%40bist5__bot-26A5E4?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/bist5_bot)

### 👉 [Botu Telegram'da başlat: t.me/bist5_bot](https://t.me/bist5_bot)

</div>

Botu açıp **Başlat** düğmesine dokunman yeterli. Kurulum, üyelik veya ücret yok.

## Neler yapar?

- **Sektör seçimi:** 12 ana sektörde finansal olarak öne çıkan şirketler.
- **Örnek portföyler:** dengeli, güçlü bilanço ve büyüme odaklı seçimler.
- **Şirket taraması:** güçlü yanlar, riskler ve 12 aylık fiyat senaryoları.
- **Haberler:** önemli KAP bildirimleri ve genel piyasa gündemi.
- **Sade sunum:** gerekçeler kısa maddelerle, seçimler mesaj içi düğmelerle.

## Komutlar

| Komut | Ne yapar |
| --- | --- |
| `/start` | Menüyü açar |
| `/komutlar` | Sektör ve portföy düğmeleri |
| `/sektor` | 12 ana sektör arasından seçim |
| `/portfoy` | Örnek portföy seçimi |
| `/tara THYAO` | Şirketin güçlü yanları, riskleri ve fiyat senaryoları |
| `/haber THYAO` | Şirket bildirimleri; yalnız `/haber` genel gündem |

Raporlar her iş günü akşamı yenilenir ve başlıkta tarama zamanı yazar.

## Önemli not

Bu bot yatırım tavsiyesi vermez; yalnızca araştırma özeti sunar.
Fiyatlar anlık değildir. 12 aylık seviyeler geçmiş oynaklığa dayalı
senaryolardır; model tahmini, adil değer veya garanti edilmiş sınır değildir.
Yatırım kararlarını kendi araştırmanla ve gerekirse yetkili bir danışmanla ver.

<div align="center">

[![Telegram'da aç](https://img.shields.io/badge/Hemen%20dene-t.me%2Fbist5__bot-26A5E4?style=flat-square&logo=telegram&logoColor=white)](https://t.me/bist5_bot)

</div>

---

## Geliştiriciler için

Python günlük raporları üretir; GitHub Actions yenilemeyi çalıştırır;
Cloudflare Worker Telegram isteklerini hazır raporlardan yanıtlar.

- `src/bist_ai_radar/`: veri kaynakları, araştırma ve rapor üretimi.
- `cloudflare/`: Telegram menüleri ve Worker.
- `.github/workflows/`: günlük yayın ve güvenlik kontrolleri.
- `tests/`: testler.

```sh
python -m unittest discover -s tests
node --test cloudflare/worker.test.mjs
python scripts/check_public_safety.py
```

Gizli anahtarlar depoda tutulmaz. Ayrıntılar: [SECURITY.md](SECURITY.md),
[proje kuralları](AGENTS.md), [devir özeti](docs/PROJECT_HANDOFF.md).
