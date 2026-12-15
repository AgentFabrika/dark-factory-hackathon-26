# Exposure Lab · Memory Leak

**basla.html** dosyasını çift tıklayıp 90 günlük üç kayıtlı deneyi gez. Grafik çevrimdışı çalışır. Python yalnızca yeni deneyler için gerekli.

## İlk deneme

Python 3.10 veya daha yeni bir sürümle bu klasörde terminal aç. Windows’ta `python3` yerine `py` kullanabilirsin. Ek paket, hesap, API anahtarı, Docker veya GPU gerekmez.

```sh
python3 run.py
python3 run.py --mine 11 12 13
python3 run.py --full --mine 801 802 803 --csv sonuc.csv
```

İlk komut üç küçük dünyayı 20’şer gün oynatır. İkincisi kendi stratejini de çalıştırır. Sonuncusu 200 sistemli 90 günlük üç dünya üretir ve günlük sonuçları yeni bir CSV’ye yazar. Her tekrar için farklı bir dosya adı kullan. Aynı sayı (seed), aynı dış olayları üretir. Planlar değiştikçe sistemlerin durumu değişir.

## Karar

Her gün bakım takvimi uygun sistemlere sınırlı sayıda güncelleme seç. Günün planı uygulandıktan sonra açık kalan her riskin ağırlığı birikir. Sistem önemi × açık şiddeti temel ağırlığı verir. Aktif istismar varsa 10’la, süre geçmişse ayrıca 5’le çarpılır. Toplam kaybı küçültmek istiyoruz.

- **referans** en ağır tek açığı önceliklendirir ve onu kapatan en düşük uygun sürümü seçer.
- **bizim** aynı güncellemenin kapattığı tüm açıkların ağırlığını toplar ve yeni açtıklarını düşer. Bugünkü net kazanca göre sıralar.
- **deney** ilk açılışta bizim kuralla aynıdır. Sadece `deney.py` içindeki `Deney.plan` metodunu değiştir. Örneğin yarın tekrar bakım şansı olan bir sistemle altı gün bekleyecek sistemi nasıl sıralardın?

`snapshot` o gün bilinenleri taşır. Her karar bir liste döndürür. Her öğenin biçimi `{"deployment_id": "...", "package": "...", "version": "..."}`. Geçerli tek bir güncelleme daha yapılabiliyorsa boş yer bırakamazsın. Ayrıntılar için [şartnamenin](stage-1.md) 1, 10, 11 ve 14. bölümlerine bak. Geçersiz plan simülasyonu durdurur.

## Öğrenme deneyi

Varsayılan kurallar sabit. Eğitim döngüsü yok. Bir gün bir adım, plan eylem, gün sonu kaybının negatifi ödül. İskonto olmadan ödüller toplamı tam olarak eksi toplam kayıptır. `feedback(reward, done)` her gün çağrılır. Bu geri bildirim çevrimdışı deney içindir.

Komut satırındaki her senaryo yeni bir Deney nesnesi oluşturur. Öğrenilen parametreleri bölümler arasında korumak istersen kendi eğitim dosyanda bir nesneyi tekrar kullanabilirsin. Bölüme özgü hafızayı son gün temizle.

```python
from deney import Deney
from run import play

ajan = Deney()
for seed in range(101, 111):
    rows = play(seed, ajan.plan, feedback=ajan.feedback)
    print(seed, rows[-1][-1])
```

Değerlendirmede öğrenmeyi ve rastgele keşfi kapat. Eğitimde ve kural seçerken hiç kullanmadığın senaryolarda aynı koşullarda iki sabit yöntemi de çalıştır. Geliştirmede görülen 701–703 sonuçları [ornek.csv](ornek.csv) dosyasında. Bunlar bağımsız test sayılmaz. Grafiği yeniden üretmek için aynı üç seed ile `python3 run.py --full 701 702 703 --csv tekrar.csv` çalıştır. HTML içindeki veriler sabittir.

## Yarışma düzeneği

BAND, ajanların konuştuğu ortam. MLFlow işi dağıtır, MLCore servisi birleştirir, MLTune karar kuralını ölçer, MLProof aynı sürümü bağımsız kontrol eder. [mandates](mandates/) klasöründe dört rolün talimatları bulunur. Deney paketi bu ajanları çalıştırmaz ve canlı odaya bağlanmaz. Çalışan yarışma turuna öneri, kod veya sonuç gönderme.

Resmî harness servisi dışarıdan sınar. Bu paket yalnızca 1. aşamanın sentetik dünyasını ve plan karşılaştırmasını yerel olarak çalıştırır. `world_1.audit` raporlanan durumu kontrol eder. Tam HTTP, kalıcılık, eşzamanlılık ve resmî puanlama kontrolleri bu paketin dışındadır.

## Kaynaklar

- [BAND / Starfield Buildathon](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) içinden stage-1.md ve world_1.py. Apache 2.0 metni LICENSE dosyasında. Yerel kopyada yalnızca httpx içe aktarımı isteğe bağlı yapıldı.
- Memory Leak planlayıcı sürümü `3ef4fe1ef7dbf4fbf737f62cc5480d3f0ae06ce8` içinden planning.py ve versions.py. offline_service.py, MLTune deney adaptörünün yerel planlayıcıya uyarlanmış kopyası.
