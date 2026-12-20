# ARDA HUKUK WEB — Hukuki yayın ve teknik kalite standardı
Sürüm 1.0 · 14.12.2026

Bu standart yeni veya revize edilen makale, dava rehberi ve bilgi bankası içeriği için uygulanır. Amaç doğru, erişilebilir, kaynaklandırılmış kamusal hukuki bilgilendirmedir; SEO ve AI görünürlüğü bunun yerine geçmez.

## Hukuki araştırma
- Yürürlükteki mevzuat, olay tarihindeki metin, yürürlük ve geçiş hükümlerini kontrol et. Resmî Gazete, TBMM, Mevzuat Bilgi Sistemi, AYM, Yargıtay ve Danıştay gibi birincil kaynaklara öncelik ver.
- Kararların mahkeme/daire, tarih, E./K. veya başvuru numarası, gerekçe ve bağlantılarını doğrula. Tam metni okunamayan kararı doğrulanmış gibi gösterme. Karşıt görüş, istisna, ispat yükü, hukuki belirsizlik ve uygulama farklarını ayır.
- Olgu, yorum ve öneriyi ayır. Gerçek dışı yazar, tarih, karar, uzmanlık veya sonuç iddiası ekleme. Hukuki ve mesleki kontrol ile sorumlu avukatın yayın onayı olmadan taslağı yayımlama.

## İçerik
- Açıklayıcı tek H1, kısa doğrudan cevap, hukuki dayanak; konuyla ilgili şartlar, istisnalar, ispat, usul, süre, örnekler ve farklı içtihatlar. H2/H3 hiyerarşisi, kalıcı benzersiz ASCII bölüm id'leri; mevcut id'leri koru.
- Görünür, açıklayıcı kaynakça ve ilgili içerik bağlantıları. Yazar ve yayın/inceleme tarihi yalnızca gerçek ve teyitliyse kullanılır. Sırf teknik düzenleme nedeniyle hukuki inceleme tarihini değiştirme.
- TBB reklam yasağı, meslek kuralları, KVKK ve sır saklama sınırlarına uy. Genel bilgilendirme uyarısını koru; üstünlük iddiası, sonuç taahhüdü, yapay değerlendirme ve anahtar kelime doldurma yok.

## Teknik standart
- Özgün doğru title ve description, HTML lang, self-canonical, HTTP 200 ve indexlenebilir semantik HTML. Tasarım ve vanilla HTML/CSS/JS altyapısını koru.
- Article JSON-LD: headline, description, inLanguage, url, benzersiz @id, mainEntityOfPage ve gerçek publisher. author/datePublished/dateModified ancak gerçek ve görünür metinle tutarlıysa.
- citation yalnızca makalede gerçekten görünen kaynak URL'lerinden oluşur; tekrarları kaldır, HTML entity kodlamasını çöz. Kaynak bağlantısının mevcut olması canlı erişim veya hukuki doğrulama anlamına gelmez.
- Gerçek karşılıklı dil eşdeğerlerine self-canonical ve hreflang; olmayan çeviriye işaret etme. Makale dizini/bilgi bankası ve ilgili içerikler üzerinden normal HTML bağlantısı sağla.
- Sitemap XML/TXT eşit kanonik envanter; lastmod yalnızca önemli gerçek değişiklikte. Robots.txt, meta robots, HTTP ve varsa X-Robots-Tag uyumunu kontrol et. OAI-SearchBot'u engelleme; gerçek robot kaydı olmadan erişimi kesin sayma. llms.txt veya özel AI şeması indeks/atıf garantisi değildir.

## Yayın kontrolü
- Hukuki doğrulama, karşı görüş, meslek kuralları ve yayın onayı. HTML/JSON-LD, benzersiz id, canonical/hreflang, iç bağlantı, sitemap ve metin/tasarım korunumu denetimi.
- GitHub diff, dosyanın yeniden okunması, statik test ve canlı dağıtım sonucunu ayrı doğrula. Search Console URL Inspection canlı test veya indeksleme talebi değildir. IndexNow yalnızca gerçekten yeni/değişen URL'ler içindir, Google'ı kapsamaz.
- AI gösterimi, tıklaması, gerçek kaynak atfı ve organik indeksleme ayrı metriklerdir. Ücretli izleme/reklam başlatma. Kapsam, tarih, kanıt ve sınırları raporla.

Bu belge gelecekteki her yeni makale ve revizyon için kontrol listesidir. Önce hukuki doğruluk, sonra içerik mimarisi, teknik işaretleme, yayın ve doğrulama. Teknik iyileştirmelerde hukuki metnin esasına müdahale etme.
## RSS publication gate

When a Turkish publication card or its sitemap metadata is added or changed, treat RSS as a generated publication artifact. Before commit or publication, run this sequence:

1. Update Bilgi Bankası / sitemap publication metadata.
2. Run `python3 .github/scripts/arda_web_rss.py --write`.
3. Run `python3 .github/scripts/arda_web_audit.py`.
4. Run `python3 .github/scripts/arda_web_discoverability.py`.
5. Verify the intended diff is clean and commit `rss.xml` together with the publication changes.

The GitHub Actions audit regenerates RSS and fails if that generation changes the committed `rss.xml`. Do not hand-edit generated RSS entries when the generator can produce them.
