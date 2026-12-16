# Memory Leak · Dark Factory

Dört BAND ajanı bir yazılım şartnamesini paylaşıyor, ürünü geliştiriyor ve her aşamayı bağımsız testlerle kontrol ediyor. **Exposure** bu ekibin geliştirdiği güncelleme servisi. **Toy** aynı iş akışını küçük bir sayaç uygulamasında sınadığımız prova. **Laboratuvar** güncelleme kararlarını aynı olay dizileri üzerinde karşılaştırıyor.

[Starfield Dark Factory Hackathon](https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon) · [Organizatörün katılımcı kılavuzu](https://github.com/band-ai/starfield-buildathon-2026/blob/4c874963df9ac43f06327dd9367e254a2c697dd1/docs/participant-guide.md) · [Aşama 1 şartnamesi](experiments/lab/stage-1.md)

## Nereden başlanır?

| Amaç | Başlangıç noktası |
|---|---|
| Önce sistemi görmek | [Çevrimdışı deney görüntüleyici](experiments/lab/basla.html) dosyasını yerel tarayıcıda aç. Üç kayıtlı senaryoyu gün gün incele. |
| Bir politika denemek | [deney.py](experiments/lab/deney.py) içindeki `Deney.plan(snapshot)` metodunu değiştir. [Deney rehberi](experiments/lab/README.md) |
| HTTP servisini çalıştırmak | [Exposure kaynak kodu](runs/exposure/stage-1) ve [çalıştırma talimatı](runs/exposure/stage-1/RUN.md) |
| Ajanların nasıl karar verdiğini incelemek | [Rol tanımları](factory/mandates), [geçiş kuralları](factory/advance.py) ve [prova sonuçları](runs/README.md) |
| En iyi planlayıcıyı incelemek | [v4+ karar fonksiyonu](experiments/ascent/plus/planning.py), [eğitim ve arama](experiments/ascent/README.md), [uzun dönem düzeltmesi](experiments/horizon/README.md) |
| Kurulumu tekrarlamak | [İzolasyon ve bağımlılıklar](infra/README.md), [yeni prova kurulumu](factory/FACTORY.md) |

## Hızlı başlangıç

Linux, Git ve Python 3.12 ile çalıştır. Bu komutlar BAND oturumu, Docker, GPU veya model anahtarı gerektirmez.

```bash
git clone --branch Ata https://github.com/atacolak/dark-factory.git
cd dark-factory
python3 -B verify.py
(cd factory && python3 -B -m unittest -q)
(cd runs/exposure/stage-1 && PYTHONPATH=. python3 -B -m unittest discover -s tests -q)
(cd experiments/lab && python3 -B run.py --mine 11 12 13)
```

`verify.py` arşivdeki izole raporların sürüm, kapsam ve test sayılarını kontrol eder. Aşama klasörlerini özgün Git ağaçlarıyla karşılaştırır ve deney puanlarını kayıplardan yeniden hesaplar. 3.3 teslimini iki yamadan yeniden kurup kapanan Git ağacıyla karşılaştırır. Yeni bir yarışma turu başlatmaz.

Son komut üç küçük dünyayı 20 gün oynatır. Başlangıç politikası **681.852**, ilk Exposure planlayıcısı **511.328** toplam kayıp üretti. `deney` başlangıçta aynı planlayıcıyı çağırır. Kod değişmeden iki sütun eşit çıkmalı.

## Ürün neyi çözüyor?

Her gün yeni paket sürümleri ve duyurular gelir. Her kurulumun bakım penceresi vardır. Günlük kapasite sınırlıdır. Servis hangi kurulumda hangi paketin hangi sürüme yükseltileceğine karar verir. Gün sonunda kalan her açık, kurulumun önemine, açığın şiddetine, aktif istismara ve gecikmeye göre kayıp yazar.

Örneğin bugün tek bakım hakkı varsa yarın da güncellenebilen bir kurulumla ancak bir hafta sonra tekrar güncellenebilen bir kurulum yarışır. İlk servis bugünkü net kazancı hesaplar. Laboratuvardaki planlayıcı, beklemenin maliyetini de hesaba katar.

- [HTTP katmanı](runs/exposure/stage-1/app.py) yetki, istek doğrulama ve tekrarlanan istekleri yönetir. [Durum ve depolama](runs/exposure/stage-1/exposure) SQLite kullanır.
- [İlk karar fonksiyonu](runs/exposure/stage-1/planning.py) her sürümün kapattığı riskten yeni oluşturduğu riski çıkarır. Uygun güncellemeleri bu farka göre sıralar.
- [Dünya simülatörü](experiments/lab/world_1.py) dış olayları üretir, eylemleri uygular ve sonunda gerçekleşen durumu denetler. Aynı tohum aynı dış olayları verir. Seçimler değiştikçe sonraki günlerin durumu da değişir.

## Fabrika nasıl ilerliyor?

| Rol | Sorumluluk | Aşama geçişindeki kayıt |
|---|---|---|
| MLFlow | Mevcut şartnameyi dağıtır, kanıtları karşılaştırır, sıradaki aşamayı açar | `PART`, `CLOSE` |
| MLCore | Servisi, arayüzü ve bileşenleri tek sürümde birleştirir | `BUILD` |
| MLTune | Karar bileşenini geliştirir, entegre sürümü alternatifle karşılaştırır | `MEASURE` |
| MLProof | Kabul ölçütlerini belirler, temiz kopyada izole test ve ek kontroller yapar | `ACCEPT` veya `REJECT` |

Koordinatör mesajı gönderen BAND kimliğini, üç kaydın aynı commit'i göstermesini, temiz Git durumunu, eski aşamaların değişmemesini ve kümülatif raporu denetler. Ret alan sürüm yeni bir commit gerektirir. Oda kapanışı görülmeden sonraki şartname okunmaz. İletim belirsizse araç önce oda geçmişini kontrol eder.

**İlk koşudan çıkan ders** · Exposure'da testler ve bağımsız kabul hazırken koordinatörün model çağrısı kesildi. Kapanış yayımlanmadı. Yeni akışta koordinatörün başlattığı komut eksik kayıtları bekleyebilir ve koşullar sağlandığında geçişi tamamlayabilir. [İlk sürüm](history/factory-v1) · [v2](history/factory-v2) · [v3](history/factory-v3) · [v3.6 adayı](factory)

**3.2'de teslim neden durdu?** Geliştirici `d68a843` sürümünü düz metinde duyurdu. Ölçümcü sonuçları diske yazdı. Odaya geçerli bir `BUILD` veya `MEASURE` kaydı ulaşmadı. Koordinatör 15 dakika bekleyip `WAIT_AUTHORS` durumunda kaldı. Önceki sürümün yerel testleri yeni sürümün bağımsız kabulü yerine geçmez.

3.3'te her rol kendi kanıtını ve kontrol ettiği commit'i `--post` ile bildirir. Araç göndericiyi doğrular, tam commit kimliğini ve alıcıları ekler, odayı yeniden okuyarak teslimi denetler. Koordinatör eksik kaydı sorumlusundan bir kez isteyebilir. Yeniden oynatma testinde 3.2'deki bildirimi gören araç yalnız geliştiriciye düzeltme isteği hazırladı. İkinci isteği engelledi ve aşamayı açık tuttu.

3.4 provasında koordinatör tek başlangıç mesajından sonra insan sorusu açtı. Yanıt gelmeden ekip devam etti. 3.5 adayı, yeni oturumların başlatıcısında bu aracı kapatıyor. Yerel ACP deneyi bu değişikliği doğruladı. [Operatör denetimi](factory/audit.py) BAND soru kayıtlarını ve insan etiketlerini ayrı inceliyor. Yeni sürümle dört aşamalı canlı Exposure tamamlanması henüz doğrulanmadı.

## Hangi sonuç neyi gösteriyor?

| Kapsam | Ölçüm | Kanıt |
|---|---|---|
| Exposure aşama 1 · `a8227c8` | 8/8 izole test, bağımsız kabul var. Koordinatör kapanışı eksik. | [Rapor](runs/exposure/report-1.json) · [Bağımsız inceleme](runs/exposure/checks/mlproof-stage1/run-a8227c8/REPORT.md) |
| Exposure geliştirme · `bdebe6f` | Aşama 1 kapandı. 8/8 izole, 922/922 ek kontrol. Süre sınırını aşan istekler 103/350 → 0/350. | [Ölçümler ve tekrar çalıştırma](experiments/bench/dev31/README.md) |
| Üçüncü sayaç provası | Dört aşama da kapandı. Son sürümde kümülatif 24/24 izole test geçti. | [Sürümler ve zamanlar](runs/README.md) |
| Exposure geliştirme · 3.3 | Aşama 1 kapandı. Operatör destekli koşu, `ab64767` üzerinde 8/8 izole, 1.174 davranış ve 62 kalıcılık kontrolü geçti. [Zamanlar ve kanıt](experiments/bench/dev33/closure.json) | [198 simülasyon ve servis ölçümleri](experiments/bench/dev33/README.md) |
| Aşama 2 laboratuvarı · `ea10a55` | Tek eşleştirmede 265,72 → 16,51 sn. Yalnızca ağ ayarı değiştirilmiş kopyada 6/6 denetim, ortalama 60,68 puan. Uzun kimliklerle telefonda yatay taşma var. | [Sınırlar ve yeniden çalıştırma](experiments/bench/dev33/stage2/README.md) |
| Fabrika v3.6 adayı | 75 yerel test geçti. Dört aşama, rol bazlı teslim, kesinti sonrası yeniden okuma ve yinelenen isteklerin engellenmesi denendi. Bu sayı ürün testlerini kapsamaz. | [Testlerin kapsamı](factory/FACTORY.md) |
| Planlayıcı · 36 yeni 90 günlük senaryo | v3 **54,78** → v4 **56,43** → v4+ **56,57**. İyimser sınır **70,29**. | [72 satırlık panel](experiments/ascent/Exposure-72.csv) |
| Uzun dönem · 12 ayrı 120/180 günlük senaryo | v4+ **63,12** → düzeltme **63,60**. 11/12 senaryoda kayıp düştü. | [Eşleştirilmiş sonuçlar](experiments/horizon/holdout.csv) |

Planlayıcı puanı her senaryoda `100 × max(0, 1 − aday kaybı / başlangıç kaybı)`. Önce bir ondalığa yuvarlanır, sonra senaryoların ortalaması alınır. Farklı panellerin mutlak puanlarını birbirine karşı sıralamak yanıltıcıdır. [Deney tasarımı, karşılaştırmalar ve sınırlar](experiments/README.md)

Bu özel geliştirme arşivinde resmî jüri puanı veya teslim beyanı yok. Yeni bir puanlanan koşu için temiz çalışma alanı gerekir. Önceki çıktı, ölçüm, deney kodu ve oturum geçmişini yeni ajanlara vermeyin.
