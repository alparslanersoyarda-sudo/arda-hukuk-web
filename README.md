# Arda Hukuk Bürosu Statik Site Paketi

Bu paket, tek dosyalık HTML prototipin Codex veya geliştirici tarafından kolayca işlenebilmesi için çok sayfalı statik site yapısına dönüştürülmüş halidir.

## Yapı

- `index.html`
- `hakkimizda.html`
- `calisma-alanlari.html`
- `dava-rehberleri.html`
- `makaleler.html`
- `iletisim.html`
- `kvkk-aydinlatma-metni.html`
- `gizlilik-politikasi.html`
- `cerez-politikasi.html`
- `kullanim-sartlari.html`
- `etik-ve-bilgilendirme-notu.html`
- `calisma-alanlari/*.html` (33 sayfa)
- `dava-rehberleri/*.html` (12 sayfa)
- `makaleler/*.html` (22 sayfa)
- `assets/css/style.css`
- `assets/js/main.js`
- `robots.txt`
- `sitemap.xml`

## Codex'e verilecek kısa görev

Mevcut çok sayfalı statik siteyi incele. İçerik kaybı yapmadan sayfa şablonlarını iyileştir, gerçek metinleri ilgili sayfalara genişlet, navigasyon ve footer tutarlılığını koru, teknik SEO title/meta/canonical/schema/breadcrumb yapılarını geliştir. Framework kullanma; vanilla HTML/CSS/JS yapısını koru.

## Yayın öncesi doldurulacaklar

- Gerçek domain
- E-posta adresi
- Google Maps karar/link/iframe
- Google Analytics/Search Console kodları
- reCAPTCHA kararı
- Çerez tercih paneli
- Hakkımızda/Ekip bilgileri ve fotoğraflar
- İletişim formu backend/alıcı e-posta

## RSS yayın akışı

- `rss.xml`: Türkçe Bilgi Bankası'ndaki makale ve rehber kartlarının RSS 2.0 akışı.
- Yeni yayın veya sitemap güncellemesinden sonra `python3 .github/scripts/arda_web_rss.py --write` çalıştırın; XML dosyasını aynı commit'e ekleyin.
- Otomatik keşif denetimi güncel RSS içeriğini doğrular. Sitemap `lastmod` değeri değişiklik tarihi olarak aktarılır; doğrulanmamış yayın tarihi üretilmez.
