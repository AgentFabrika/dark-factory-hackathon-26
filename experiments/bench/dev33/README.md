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
