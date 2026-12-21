# Fabrikanın eylem modeli

**Bir binayı seçtiğimde hangi girdinin hangi kararı mümkün kıldığını, kararın kimi beklettiğini ve sonucunun nerede kanıtlandığını görebilmeliyim.** Aynı soruları paketten, zaman çizgisinden veya bir nottan başlayarak da cevaplayabilmeliyim.

## İlk örnek · Evaluator

[Görevi aç](https://fabrika.colak.sh/lab-japan-time/#e=2&t=7530&r=4&c=2.4) · [Yanıta git](https://fabrika.colak.sh/lab-japan-time/#e=3&r=4) · [İlk ölçüm talebi](https://fabrika.colak.sh/lab-japan-time/#e=9&r=4&c=9.4)

| Aşama 1 · UTC | Gözlem | İş kuralı ve arayüzdeki karşılığı |
|---|---|---|
| 02:05:30 | Defterde aşama açıldı. | `OPEN` üzerinden `ASSIGN` işini canlandırıyoruz. Parçaların hepsi ulaşana kadar Evaluator beklemeli. Gerçek teslim anı bilinmiyor. |
| Aynı görev | Beklenen çıktı `CONTRACT`. | Evaluator durumu, izin verilen kararları, kısıtları, karar anında bilinenleri ve amacı tanımlar. Referans uygulamasını yalnızca şartnameden yola çıkarak kendisi yazar. Test örneklerini paylaşmaz. |
| 02:06:40 | Defter Evaluator sözleşmesini kaydetti. | Aradaki süre 70 saniye. 20 dakikalık pencere 02:25:30'da kapanır. İşlem süresi ve özgün mesaj metni bilinmiyor. |
| 02:17:48 | Builder, `3978722c` sürümünü bildirdi. | Aynı istasyon bu kez `BUILD` alır. Bu sürümü daha önce değerlendirmediyse ölçer. Beklenen çıktı `PASS` veya `FAIL`. |
| 02:21:27 | Verifier `ACCEPT` verdi. | Şartname denetimi tamam. Evaluator yanıtı hâlâ bekleniyor. |
| 02:30:30 | Evaluator aynı sürüm için `PASS` verdi. | İki bağımsız onay tamam. Entegrasyonun beklediği yeni bağımlılık `policy.py`. |
| 02:59:03 | Optimizer teslimi kayda geçti. | İkinci onaydan teslim kaydına kadar 28 dk 33 sn geçti. Bu süre tek başına darboğazın nedenini açıklamaz. |

## Bir istasyonun sözleşmesi

Mevcut [rol yönergeleri](../factory5/mandates) zaten **You see → You do → You post** tablosunu taşıyor. [handoff.py](../factory5/handoff.py) yetkili gönderenleri, geçerli fiilleri ve `next_action` kararını tanımlıyor. Fabrikanın iş kuralları orada kalmalı. İzleyici bu kaynaklarla gerçekleşmiş olayları ayrı okur.

Her istasyon için şu soruların cevabı yeterli bir başlangıç.

| Nesne | Kimliği ve bağı | Ne sağlar |
|---|---|---|
| Koşu ve aşama | Koşu, aşama, amaç, kapanma koşulu | Aynı rolün farklı aşamalardaki kararlarını ayırır. |
| İstasyon | Koşudaki aktör ve o andaki rolü | Hangi girdileri kabul edebilir, hangi eylemleri yapabilir, ne gönderebilir? |
| Eylem | Girdi türü, önkoşul, izin verilen işlem, olası çıktı ve alıcılar | Bir işin neden açıldığını, neden beklediğini ve hangi sonuçla kapanabileceğini gösterir. Boş yanıt da geçerli olabilir. |
| Paket | Kaynak olay, hedef istasyon, varsa parça, sürüm ve yanıt bağı | Bir görev dört alıcıya gittiğinde dört yanıt bağı korunur. Tek bir paketin içeriği kopyalanmaz. |
| Kanıt | Özgün kayda, defter satırına, commit'e, ölçüme veya dosyaya işaretçi | Özetin hangi gözleme dayandığını açar. Üst sınır ve kesin zaman ayrılır. |
| Yerleşim | İstasyon kimliğiyle eşlenen koordinat, giriş, çıkış ve ray | Kamerayı çevirmek veya binayı taşımak geçmişteki kararı, süresini ya da alıcıyı değiştirmez. |

**Aynı anda birden fazla iş açık kalabilir.** Alıcının son mesajını gelişigüzel yanıt olarak eşleme. Varsa doğrudan yanıt bağını kullan. Derleme kararlarında aşama, sürüm ve denetçi birlikte eşleşmeli. [Geç gelen onay](https://fabrika.colak.sh/#e=42) yeni sürümü onaylamaz. [Aynı sürümün tekrarı](https://fabrika.colak.sh/#e=104) yeni sayaç başlatmaz. `HANDOFF`, `FIX` ve `NUDGED` gibi etiketler bu protokolde `BLOCKED` kanıtından okunur.

## Harita neyi anlatmalı?

- **Hareket** bağın yönünü gösterir. Kapı, rayın istasyonla kesiştiği yerde görünür. Gerçek teslim kanıtı yoksa kutunun raydaki konumu yalnızca oynatıcı saatine bağlıdır. Aynı aşamada ölçüm ve üretim eşzamanlı olabilir.
- **Paket** neyin, neden, kime gittiğini ve beklenen yanıtı gösterir. Kayıt zamanı ilerleyince kart gerçek çıktıyı açar. Boşlukta ajan sözü uydurulmaz.
- **Binanın üstü** tek görev, beklenen çıktı ve bir sonraki kayıt için kısa bir önizlemedir. Tıklayınca sağda önkoşul, yönerge, alıcılar, son çıktı ve geçmiş açılır. Birden fazla iş varsa her birinin sürümü ve beklediği yanıt ayrı kalır.
- **Kanıt** ihtiyaca göre açılır. Bir ölçümde değer, birim, sınır ve sürüm gerekir. Dosya tesliminde dosya, değişiklik ve sonraki sürüm gerekir. Bir beklemede eksik bağımlılık ve onu sağlayan istasyon gerekir.
- **Zaman** için son tarih, tahmin, kayıttaki yanıt ve ölçülen işlem süresi ayrı alanlardır. Canlı bir çalışmada gelecekteki yanıt bilinmez. Kayıt tekrarında `Jump to reply` tüm fabrikayı aynı ana götürür.
- **Yetki** ayrıdır. `Inspect` ve `Jump` izleyicinin işlemleridir. Bu düğmeler `ACCEPT`, `PASS` veya `FIX` üretemez.
- **Not** özel inceleme panosunda sürümün derleme koduna, oynatma anına, kamera ayarına, nesneye ve nesnenin içindeki oransal konuma bağlanır. Bir binaya bırakılan not ile onun paketine bırakılan not ayrı hedeflerdir. Pano bağlantısı erişim anahtarı taşır. Notlar kendiliğinden ajana veya GitHub'a gönderilmez.

## Bugünkü sınır ve sonraki koşu

Run 08'de [flow.js](src/flow.js) defter ve Git kayıtlarını eşleştiriyor. [operations.js](src/operations.js) 44 iş aralığı için yönergelerin kısa okumasını sağlıyor. Gösterilen roller ve raylar bu koşuya özgü. Veri kaynağı ve kısıtlar [README](README.md) içinde.

Yeni fabrikada ilk iş, kurulumda zaten üretilen rol sözleşmelerinden girdi, koşul, olası çıktı ve alıcıları okunabilir hale getirmek. Bu bilgilerle istemci uygun kartı seçebilir. Eksik kuralda yalnızca gözlenen kayıt açılmalı. Üretici özel HTML veya çalıştırılacak betik göndermemeli. Bunu farklı kadrolu ikinci bir koşuda sınamadan genel bir şema derleyicisi kurmayalım.

İçerideki hareketi göstermek için gerçek `received`, `started`, `finished` ve varsa araç çağrısı ile sonucu gerekir. Her olay, ilgili paket ve kanıta bağlanmalı. Özgün BAND kaydı geldiğinde mesaj baytları ve yanıt bağları özel arşivde korunmalı. Açık sitede yalnızca yayımlanmasına izin verilen alanlar kullanılmalı. Bugünkü sürüm rol bazında her eylemi 3B canlandırmıyor.
