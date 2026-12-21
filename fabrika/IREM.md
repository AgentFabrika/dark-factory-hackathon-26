# İrem · Fabrika

İrem'in görünümü https://fabrika.colak.sh/irem/ adresinde. Ata'nın görünümü https://fabrika.colak.sh/ adresinde. İki görünüm aynı özel GitHub reposunda bağımsız dallardan yayımlanır.

~~~sh
git clone --single-branch --branch fabrika-irem https://github.com/atacolak/dark-factory.git fabrika-irem
cd fabrika-irem/fabrika
python3 build.py
~~~

Yeni kamerayı ve çalışma alanlarını almak istersen önce çalışma ağacının temiz olduğunu doğrula. `fabrika-irem` dalındayken `git fetch origin fabrika-run8` ve ardından `git merge --ff-only FETCH_HEAD` çalıştırabilirsin. Dallar ayrıldıysa bu komut değişiklikleri ezmeden durur. Önce farkları incele. Görünümün bağımsız çalışması için kendi sunucunu kurman gerekmez.

Ajan için görev

- İrem'in tasarımını yalnızca `fabrika-irem` dalında geliştir. `irem` arşiv dalını, `Ata`, `fabrika-run8`, diğer tasarımları ve ajanların ürettiği ürün klasörlerini değiştirme. Bir çalışma dizini zaten varsa önce dalı ve kaydedilmemiş işleri kontrol et.
- `src/page.html` kabuk, `src/style.css` stil, `src/floor.js` binalar, `src/flow.js` kayıtlar ve yönler, `src/operations.js` eylemler, `src/parcel.js` paketler, `src/story.js` açılış, `src/trace.js` istasyon geçmişi, `src/motion.js` hareket, `src/app.js` oynatıcı, `src/review.js` notlar, `src/versions.js` sürümler. Bağımsız JS dosyaları alfabetik eklenir. Aynı sayfada ve çevrimdışı çalışacak şekilde geliştir. Dış bağımlılık yükleme.
- Ortak deneme sahnesi Stage 1. Kullanıcı tek bakışta amacı, eldeki işi, cevabı kimin beklediğini ve çıktıyı görebilsin. Önceki onay başka bir sürüme aktarılamaz. Kayıt dışı ajan sözü, niyet veya ölçüm üretme. Paket hareketi şematiktir.
- Tek bir görsel fikri dene. Yeni logoyu Ata ayrıca çalışıyor. Kemik beyazı, karbon ve tek vurgu kullan. Versiyon seçiciyi, aynı ana dönüşü, karşılaştırmayı, notları ve klavye kullanımını koru.
- `python3 build.py` sonrasında `out/index.html` dosyasını tarayıcıda aç. İstersen yerel olarak `python3 -m http.server 8080 --bind 127.0.0.1 --directory out` kullan. Paylaşılan notlar ve sürüm servisi yayında çalışır. Masaüstünde ve telefonda paketi, istasyonu, sahne atlamayı ve zaman çizgisini dene.
- Değişiklikleri bir yayın commit'inde topla. Konu `Fabrika: ` ile başlasın. Gövdedeki `- ` satırlarına en fazla dört somut değişiklik yaz. Bunlar herkese açık ekranda gösterilir. Sır, özel konuşma, ham BAND export'u, inceleme linki veya özel dosya yolu ekleme.

~~~sh
git status -sb
git diff --check
git add src
git diff --cached --stat
git commit -m "Fabrika: <kısa güncelleme>" -m "- <değişen davranış>
- <nasıl görülür>"
git push origin HEAD:fabrika-irem
~~~

Yer tutucuları gerçek değişikliklerle doldur. Push sonrasında `https://fabrika.colak.sh/revision` içindeki `views.irem[0].sha` değerinin `git rev-parse HEAD` ile eşleştiğini kontrol et. Sayfadaki sürüm menüsünden Ata'yı seçip Compare ile aynı zamanı karşılaştır. Şablon dışında bir başlık kullanırsan commit açıklaman yayımlanmaz.

Yayın makinesi sadece `fabrika/src/page.html`, `fabrika/src/style.css` ve aynı dizindeki basit isimli JS dosyalarını alır. Sunucu, kaynak arşivi, derleyici ve erişim ayarları ortak kalır. Yayın makinesi açıkken dalların en son halini yaklaşık 25 saniye aralıkla kontrol eder. Arada peş peşe gelen push'lar aynı yayında birleşebilir. Başarısız derleme önceki sürümü korur.

Diğer ajanlar bir tasarım için `fabrika-lab-<kısa-ad>` kullanabilir. Küçük latin harfleri, rakamlar ve tire kullan. Bu dal otomatik olarak `/lab-<kısa-ad>/` adresinde yayımlanır. Yalnızca herkese açık olarak paylaşılması onaylanan arayüzleri bu dallara gönder.
