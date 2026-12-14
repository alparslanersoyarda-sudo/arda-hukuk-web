# ARDA WEB V1.0 — yayın ve bakım standardı

Başlangıç: 2026-12-12 / 3fa22d9f4286a234e8a838780505744950d192d3.
Kapsam: 21 örnek bürodan derlenen 48 önerinin 12 iş paketine indirgenmesi.
Mevcut mimari: statik HTML/CSS/JS, beş dil. Yeni framework veya gereksiz dil eklenmez.

## Yayın öncesi zorunlu kontroller
- Avukatlık Kanunu m.55, m.36, TBB Meslek Kuralları ve Reklam Yasağı Yönetmeliği m.7; 09.08.2024 değişikliği ve 02.05.2026 m.12/A.
- İş elde etme amacıyla genel/soyut içerik, reklam niteliğinde dosya anlatımı, üstünlük ve sonuç taahhüdü, yönlendirme ve sıralama manipülasyonu yapılmaz.
- Bilimsel yayınların, rehberlerin ve bağlantıların kamuya açık sunumu ayrıca incelenir; tereddüt varsa baro görüşü alınır. Genel uyarı tek başına uygunluk kanıtı değildir.
- Müvekkil ve dosya bilgileri, kişisel veri ve meslek sırrı depoya konmaz; örnekler kurgusal ve anonim olmalıdır.
- Mevzuat resmi kaynaktan, yürürlük/geçiş hükümleri ve olay tarihiyle doğrulanır. Kararlar tam metin, merci, tarih, E/K veya başvuru no ve ilgili paragraf ile doğrulanır. Karşıt içtihatlar ve belirsizlik ayrılır.
- Yapay zekâ taslağı, avukatın içerik bazlı kontrolü ve yayın uygunluğu değerlendirmesi tamamlanmadan yayına geçirilmez. Otomatik yayın yoktur.
- Kaynağı, editoryal kontrol tarihi, yayın tarihi (biliniyorsa), değişiklik özeti ve yazar (doğrulanmışsa) kaydedilir. Bilinmeyen tarih/yazar uydurulmaz.
- Çeviri Türkçe kaynakla karşılaştırılır; çevirisi olmayan URL için sahte hreflang oluşturulmaz.

## Şablon
Başlık; kısa özet; hukuki mesele; mevzuat; şartlar; ispat ve deliller; varsa doğrulanmış içtihatlar; karşıt görüş; uygulama sınırları; sonuç; kaynak ve kontrol tarihi.
Bülten: değişiklik, dayanak, yayım/yürürlük, eski-yeni hüküm, geçiş, etkisi, resmi kaynak.

## Teknik kabul
- Sitedeki mevcut URL, canonical, dil ve menü yapısı korunur.
- Yeni URL ancak gerçekten mevcutsa sitemap ve uygun dizine eklenir.
- python3 .github/scripts/arda_web_audit.py ile salt okunur denetim.
- Tarayıcıda mobil/masaüstü, klavye, filtreler ve dil geçişleri test edilir.
- GitHub Pages yayını, GSC/Bing indeks durumu ayrı ayrı doğrulanır. Sitemap bildirimi indeks garantisi değildir.
- Ölçüm: kırık bağlantı, hukuki kaynak hatası, eksik çeviri, güncelleme bekleyen yayın ve erişilebilirlik sorunu. Sıralama hedefi yok.

## İlk iş sırası
P0 envanter, hukuki ve teknik denetim, yayın standardı.
P1 mevcut ceza içerikleri, tehdit ve hukuka aykırı delil pilotları; ardından dijital delil, iddianame, taksir, hakaret, beraat, meşru savunma.
P2 medeni usul/ispat; taşınmaz/imar/kamulaştırma; icra/konkordato; aile/mal rejimi; kira/borçlar; iş kazaları; arabuluculuk.
P3 güncelleme takibi, çeviri kalite kontrolü, erişilebilirlik.
Kamuya açık hesaplayıcı, yeni diller, video/podcast ve gereksiz tema değişikliği kapsam dışıdır.

## Durum
Bu belge çalışma standardıdır; hukuki uygunluk belgesi veya tamamlanmış yayın denetimi değildir.

## Bilgi Bankası bakım kuralı
- Kavram dizini mevcut yayımlanmış içeriklere okuma bağlantısı verir. Yeni hukuki tanım ve doğrulanmamış yazar eklenmez.
- Konu grupları yayın envanteriyle birlikte güncellenir. Bağlantılar, mobil tarayıcı davranışı, RSS ve sitemap tutarlılığı denetlenir.
- Mobil laboratuvar ölçümleri gerçek kullanıcı Core Web Vitals ölçümü değildir.

## Canlı yayın kabulü
- Yayın sonrası HTTP denetiminde kök robots.txt, ana ve dil sitemap'leri, RSS ile öncelikli sayfalar doğrulanır. Sonuç kaydı yoksa canlı HTTP kabulü tamamlanmış sayılmaz.
- Kaynak kontrol tarihi ve bütün sayfanın editoryal inceleme tarihi ayrı tutulur.
