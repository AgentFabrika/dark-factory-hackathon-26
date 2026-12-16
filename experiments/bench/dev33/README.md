# Exposure · 3.3 geliştirme deneyi · 16 Aralık 2026

Bu çalışma, ilk aşamanın açık simülatöründe karar kalitesini ve aynı serviste iki hata düzeltmesini ölçüyor. Yarışma koşusunda kullanmak için yeni oda, temiz depo ve sıfır geçmiş gerekiyor. Bu dizini, eski kodları veya ölçüm sonuçlarını yeni ajanlara vermeyin.

## Karar kalitesi

Her senaryoda başlangıç kaybına göre yüzde azalmayı önce bir ondalığa yuvarladık, sonra ortalama aldık. Her dünya 90 gün. Tüm çeyrekler sonunda durum denetimi geçti. Bunlar yerel simülatör puanları. Diğer aşamaları ve jüri değerlendirmesini kapsamıyor.

| Politika | Geliştirme, 12 dünya | Ayrı 12 dünya |
|---|---:|---:|
| 3.2 · `d68a843` | 47,975 | — |
| 3.3 · `84b59e2` ve bileşen değişikliği `86ffb52` | 51,033 | 49,000¹ |
| Sonraki bakım gününe kadar bekleme ağırlığı | 44,275 | — |
| Bekleme ve son tarih | 44,458 | — |
| Bekleme ve öngörülen risk | 43,475 | — |
| Bekleme, risk ve günlük iskonto | 49,908 | — |
| Yalnız hafta sonu erişilebilen kurulumlara öncelik | 52,267 | — |
| Artık risk taşıyan hedeflere daha düşük öncelik | 53,142 | — |
| Son iki kural birlikte | 54,258 | 51,875 |
| İki kural ve 14 günlük risk hesabı | **55,058** | **53,158** |
| Önceki laboratuvar referansı v4+ | 58,025² | 56,000 |

¹ Ayrı panelde yalnız `86ffb52` çalıştı. İki 3.3 sürümünün 12 geliştirme ve iki kalibrasyon dünyasındaki günlük karar özetleri ve kayıpları aynı. ² Önceki [Exposure-72.csv](../../ascent/Exposure-72.csv) tablosunun `fresh_http` satırlarından. Ayrı panelde v4+ yeniden çalıştı.

- Geliştirme tohumları 340001–340012. Dört ilk varyantın her biri 12/12 kaybetti. Hafta sonu kapasitesinin düşük olması ve bazı sürümlerin bilinen açıkları taşımaya devam etmesi daha açıklayıcı oldu. Bunlar bu simülatörün koşullarına bağlı sonuçlar.
- Ayrı panel 962241–962252. İki kural, iki kural artı 14 gün, 3.3, başlangıç ve v4+ birlikte donduruldu. Sonuç görüldükten sonra ayar yapılmadı. 14 günlük sürüm 3.3'e karşı 12/12 kazandı. Fark +1,0 ile +7,6 arasında. İki kurala göre 9/12 kazandı, en kötü fark −0,8. v4+ 12/12 önde kaldı.
- Tohumlar 1 ve 4242 yalnızca kalibrasyon için. [198 satır](worlds.csv) toplamı 42 temel karşılaştırma, 96 varyant ve 60 ayrı panel koşusundan oluşuyor. Karar özeti, 90 günün planlarının anahtara göre sıralanmış sıkıştırılmamış JSON metni üzerinden SHA-256. Ayraçlar virgül ve iki nokta, ek boşluk yok.
- [İlk varyantlar](ablate.py) ve [ikinci grup](scarcity.py) aynı sürümün geçici kopyalarını kullanıyor. Bütün kararlar o anda erişilebilen bilgilerle üretildi. 14 günlük hesap, yayımdan beri geçen süreyi ve henüz gerçekleşmemiş olayların koşullu olasılığını kullanıyor. Gelecekteki olaylar ve tohumlar karar fonksiyonuna verilmedi.

## Servis ve inceleme

3.3 geliştirme odasında `84b59e2` için BUILD ve MEASURE doğru kişilere ulaştı. İnceleme 17.21 Melbourne saatinde revizyonu reddetti. Örnek izole testler iki hatayı kaçırmıştı. Oda ilerlemesi durunca 18.12'de tek operatör mesajıyla çalışmaya devam edildi. Bu odanın otonom teslim iddiası yok.

[Ölçüm özeti](evidence.json) yalnızca yapılandırılmış sonuçları içerir. Aynı 180.000 açık kaydı olan kopyada, üç isteğin her biri 300 işlem döndürdü. Aşağıdaki süreler tek makinedeki üç ayrı ölçüm. Yüzdelik dilim tahmini yapılmadı.

| Sürüm | Üç istek, saniye | Bozuk içe aktarma |
|---|---|---|
| İlk 3.3 | 1,495 / 1,476 / 1,471 | 4 × 500 |
| Yalnız bileşen değişimi | 1,571 / 1,435 / 1,369 | 4 × 500 |
| Core düzeltmesi [8baf290](8baf290.patch) | 0,900 / 0,614 / 0,592 | 4 × 422 |
| Core ek indeks [ab64767](ab64767.patch) | 0,482 / 0,513 / 0,475 | 4 × 422 |
| Servis laboratuvar düzeltmesi | 0,481 / 0,463 / 0,471 | 4 × 422 |
| Düzeltilmiş servis ve 14 gün | 0,442 / 0,438 / 0,495 | 4 × 422 |

Bu stres örneğinde her günün yanıt özeti tüm sürümlerde aynı kaldı. İçe aktarma denemelerinde belge sağlama toplamı yeniden hesaplandı. Dört alanın her biri yanlış türle gönderildi. Hiçbiri mevcut durumu değiştirmedi.

Servis düzeltmesi ihtiyaç duyulan alanları bir kez okur, fazladan derin kopyayı önler ve hatalı kimlik türlerini sözlük aramasından önce denetler. Kalıcı bağlantılarda küçük yanıtları geciktirmemek için TCP_NODELAY kullanır. Yalnız bu soket değişikliği 1 numaralı çeyreği 224,19 saniyeden 23,04'e indirdi fakat yoğun isteği bir saniyenin altına çekemedi. Tam servis düzeltmesinde aynı iki çeyrek 24,18 ve 24,48 saniye sürdü. İstek sayıları ve kayıplar korundu.

Her iki laboratuvar servisi için ayrı izole raporda aşama 1 ve 8/8 görüldü. 14 günlük adayın gerçek HTTP kayıpları 340001, 962241 ve 962242'de çevrimdışı değerlerle eşleşti. Bu üç nokta diğer dünyalarda HTTP eşitliğini kanıtlamaz. Laboratuvar testi bir BAND kapanışı oluşturmaz.

## Yeniden üretim

[stage-1](stage-1) dizininde `86ffb52` servis kodu ve testleri var. İlk iki karşılaştırıcının kaynağı [dev32.py](dev32.py) ve [initial.py](initial.py). [Laboratuvar yaması](horizon.patch) yalnızca bu kopya için üretildi. Aşağıdaki komutları bu dizinden, Linux üzerinde çalıştırın. İlk iki komut geçici dizinlerde simülasyon yapar. Varsayılan örnek 19 çeyrek oynatır. Tam deneme CPU zamanına göre birkaç dakika sürebilir.

```bash
python3 -B replay.py --jobs 4
python3 -B replay.py --jobs 4 --all
tmp=$(mktemp -d)
cp -R stage-1 "$tmp/"
patchfile="$PWD/horizon.patch"
(cd "$tmp" && git apply --unidiff-zero "$patchfile" &&
  cd stage-1 && PYTHONPATH=. python3 -B -m unittest discover -s tests -q)
```

Yama, deneydeki servis dosyalarını yeniden oluşturur. Test dizini son bileşen sürümündeki ek yük testini de içerir. Yerelde 26 test çalışır. İzole laboratuvar kaydındaki kopyada 25 test vardı. Çalıştırma süreleri VM yüküne bağlıdır. Rapor özetleri özel VM kayıtlarından alındı. Özgün oda geçmişi, anahtarlar, kullanıcı verileri ve veritabanı bu arşivde bulunmaz.

## Boş veritabanından tam yükleme

Hazır veriyle üç planın süre sınırı içinde kalması tüm servisin güvenilir olduğunu kanıtlamaz. [Tam yük testi](cold.py) boş bir veritabanına 3.000 sürüm, 300 tarama ve 600 duyuru gönderir. 180 bin açık oluşur. Özet ve liste sorgularından sonra 300 yükseltmeli ilk planı ister. İstek başına eşik 1 saniye. Aracın zaman aşımı daha uzun tutulur ki geç yanıtları ölçebilelim. Gecikmeler saniye cinsinden, listeler aynı sırada eşleşir.

| Uygulama ve ortam | Yükleme başına en yavaş yazma | İlk plan |
|---|---|---|
| 8baf290 · geliştirme VM | 1,062 | 1,022 |
| 8baf290 · ağsız Docker, 1,5 CPU | 3,843 / 1,526 / 0,454 | 0,790 / 0,769 / 0,794 |
| Ek indeks denemesi · geliştirme VM | 1,798 / 0,180 | 0,363 / 0,373 |
| Sade düzen · laboratuvar VM | 0,169 / 0,153 / 0,107 | 0,423 / 0,417 / 0,395 |

Core'un son sürümü `ab6476791b63845afca54f586fd635049d28f83d` host modunda 8/8 geçti. Aynı commit'in temiz klonunda operatörün izole çalıştırması da 8/8 geçti. [Kanıt](evidence.json) içinde ab64767 raporunun özeti ve dosya özeti var. Bu kayıt bağımsız ajan kabulü veya aşama kapanışı sağlamaz.

İlk VM satırı ve ek indeks denemeleri Core tarafından ölçüldü. İndeks denemeleri ab64767 kaydından önceki çalışma kopyasında yapıldı. Kesin commit üzerinde bağımsız tekrarladığımız ölçüm yukarıdaki hazır veritabanı testidir. Docker ortamı organizatörün ayarlarından farklı. VM ile aynı fiziksel makineyi paylaştı. Önbellek, disk ve diğer işler süreleri etkiler. Tek başına bu gözlemden indeksin bir yavaşlamaya neden olduğu çıkarılamaz. Gerçek koşuda 50 eşzamanlı istemciyle aynı sonuç garantisi yok.

[Yazma deneyi](pages.py) 600 ayrı işlemde 300'er satır ekledi. Her 12 işlemde SQLite günlüğünü denetledi. Çerçeve sayısı ile sayfa başına bayt sayısından bulunan mantıksal günlük hacmi, 4 KiB iki indeksle 1.295.760.600 bayt, ek indeksle 2.109.341.120, tek indeksle 698.694.320 ve 1 KiB tek indeksle 280.127.256 bayt. Fiziksel disk yazma miktarı ve süre ayrıca ölçülmeli.

[Sade düzen](lean.patch) tekrar eden iki sütunlu indeksi kaldırıyor ve yeni veritabanında sayfa boyutunu 1 KiB yapıyor. WAL ve synchronous=FULL korundu. İlk yüklemeden sonra veritabanını yeniden açıp bütünlüğü, 180 bin satırı ve saklanan planı doğruladık. 27 yerel test geçti. Var olan veritabanlarındaki sayfaları ve indeksleri dönüştürmüyor. Bu değişiklik çalışma odasına aktarılmadı. 14 günlük politika deneyiyle birleştirilmiş puanı ölçülmedi.

Aşağıdaki komutlar bu dizinden yeni bir geçici kopya oluşturur. Önceki laboratuvar yamasını bu kopyaya uygulamayın. Seçimi `ab64767.patch` veya `lean.patch` olarak değiştirin. İlk düzeltme tek başına denenecekse ikinci yama satırını atlayın.

```bash
base="$PWD"
tmp=$(mktemp -d)
cp -R stage-1 "$tmp/"
(
  set -e
  cd "$tmp"
  git apply --unidiff-zero "$base/8baf290.patch"
  python3 -B "$base/pages.py"
  git apply --unidiff-zero "$base/lean.patch"
  python3 -B "$base/cold.py"
  cd stage-1
  PYTHONPATH=. python3 -B -m unittest discover -s tests -q
)
```

## Geliştirme odasının kapanış kanıtı

16 Aralık 2026 Melbourne saatiyle ilk görev 16.06.17'de verildi. 17.21.33'te inceleme `84b59e2` sürümünü reddetti. 18.12.07'de operatör tek devam mesajı gönderdi. İlk teslim `46381dc` de değiştirildiği için son commit'in geçmişinde yok. Bu iki nedenle koşuyu yalnızca geliştirme verisi olarak saklıyoruz.

| Kayıt | Rol | Melbourne | Sürüm |
|---|---|---|---|
| BUILD | R3Core | 18.44.18 | ab64767 |
| MEASURE | R3Tune | 19.04.16 | ab64767 |
| ACCEPT | R3Proof | 19.05.16 | ab64767 |
| CLOSE | R3Flow | 19.05.18 | ab64767 |

İzole rapor 8/8, bağımsız davranış kontrolleri 1.174/1.174, kalıcılık 62/62. Aşama 2 görevinin üç parçası 19.05.19–22 arasında gönderildi ve eksiksiz doğrulandı. Bu aşamanın ürün sonucu henüz ölçülmedi.

[Özet](closure.json) gerçek odanın karar, süre, Git ve kullanım verilerini içerir. Tüm yönlerde karşılıklı etiketleme görüldü. Bir etiket tek başına katkının niteliğini göstermez. Gönderici kimliklerini ve tartışmaları doğrulamak için özgün BAND kaydı gerekir. Özet, yarışma için gereken tam oturum indirmesinin yerini tutmaz.

Kök dizindeki `python3 -B verify.py`, `stage-1` kopyasına [çalıştırma belgesini](RUN-ab64767.md) ve iki Core yamasını ekler. Git ağacı `489a5e3b3a60c5d2d2a484ca32d8dac1e4b85dff` ile eşleşmelidir. Ayrıca aynı sürümdeki dört kaydı, 12 yönlü ilişkiyi ve rapor sayaçlarını denetler.
