# Planlayıcı deneyleri

Karşılaştırma birimi tek bir dünya. Bir politikayı değiştirirken aynı dış olayları, bakım kapasitesini ve başlangıç durumunu koruyoruz. Düşük toplam kayıp daha iyi. Kayıp süre boyunca biriktiği için ertelenen güncelleme sonraki kararları da etkiliyor.

## Deney sırası

| Dizin | Değişiklik | Tekrar incelenecek veri |
|---|---|---|
| [lab](lab) | İlk servisle aynı karar kuralı, günlük kayıp ve müdahale sayısı, kullanıcı politikası için küçük arayüz | [Günlük örnekler](lab/ornek.csv) · [İlk 12 karşılaştırma](lab/Exposure-12.csv) |
| [study](study) | Bakım takvimi ve bekleme maliyeti için erken adaylar | [İkinci politika](study/second.py) |
| [frontier](frontier/README.md) | Kısmi düzeltme maliyeti ve bakım penceresi. 12 HTTP ve 24 yerel senaryo | [36 karşılaştırma](frontier/Exposure-36.csv) |
| [ascent](ascent/README.md) | v4 için katsayı araması, v4+ için küçük sınıflandırıcı, C++ hızlandırıcı ve iyimser sınır | [36 eski + 36 yeni karşılaştırma](ascent/Exposure-72.csv) |
| [horizon](horizon/README.md) | Dönem uzunluğu ve yük değişimlerine duyarlılık. 90. günden sonra dönem sonu etkisini kaldırma | [24 geliştirme örneği](horizon/shifts.csv) · [12 ayrı kontrol](horizon/holdout.csv) |
| [bench](bench) | Ayrı konteynerlerde yerel HTTP ölçümleri, hata satırları dahil | [Ölçüm kayıtları](bench/results) · [Dış projelerin sürümleri](frontier/repos.json) |
| [Dev 3.1](bench/dev31/README.md) | Yeni oda, iki servisin HTTP karşılaştırması ve karar düzeyinde 12 yeni dünya | [Kararlar](bench/results/factorial-eee2730.csv) · [Süre](bench/results/transport-d2d8e2b.csv) |

## Deney yapmak

```bash
cd experiments/lab
python3 -B run.py --mine 11 12 13
python3 -B run.py --full --mine 801 802 803 --csv /tmp/exposure-trial.csv
```

[Deney.plan](lab/deney.py) yalnızca gün başındaki gözlemi alır. [Çalıştırıcı](lab/run.py) her senaryoda yeni bir örnek oluşturur. `feedback(reward, done)` gün sonu kaybının negatifini ve bölümün bitişini iletir. Bu arayüzde çevrimiçi öğrenme denenebilir. Arşivdeki v4+ için evrimsel arama ve öğretmen politikasından denetimli öğrenme kullanıldı.

- **Kuralı dene.** Tek bir karar mekanizmasını değiştir. Öğrenme sırasında kullanılan tohumları son karşılaştırmadan ayır. Hatalı veya eksik yanıtı başarı olarak sayma.
- **Maliyeti ölç.** Küçük örnekte iyi sonuç çıktıysa 90 günlük dünyalarda ve yoğun girdide çalıştır. v4+ için ilk yoğun plan 1.214 ms sürdü. 6.000 açık kaydı aşınca daha ucuz karar yoluna geçilmesiyle 180.000 kayıtlı altı HTTP ölçümü 311–418 ms aralığına indi. [Stres sonuçları](ascent/final.json)
- **Yeni dünyada karşılaştır.** Yeni 36 senaryoda v4+ ile v4 arasındaki ortalama fark yalnızca +0,14 puan. 25 galibiyet, 4 gerileme ve 7 beraberlik var. v3 üzerinden toplam iyileşmenin çoğu v4'ün öncelik aramasından geliyor.
- **Dönem değişimini sınayarak genellemeyi kontrol et.** [Uzun dönem testi](horizon/holdout.py) iki sürümün ilk 90 gündeki kararlarını birebir karşılaştırıyor. Sonrasındaki değişiklik 12 senaryonun 11'inde kaybı azalttı. 496009'da kayıp arttı.

## Skorun sınırları

[İyimser çözücü](ascent/bound.cpp) gelecekteki olayları kullanıyor. Her kurulum ve paket için olası sürüm yollarını ayrı çözüp günlük kapasiteyi fiyatlarla hesaba katıyor. Bu gevşetmenin kayıp alt sınırı, yasal bir planlayıcının alabileceği puana üst sınır verir. **70,29** aynı 36 sentetik senaryo için bir sınır. Bu değeri alan çevrimiçi bir politika bulunmadı.

[Ascent kontrolü](ascent/report.py) ham ölçümleri denetleyip `Exposure-72.csv` dosyasını yeniden yazar. [Horizon analizi](ascent/combine.py) geliştirme girdilerini yoğun yük geçişiyle birleştirip `horizon/shifts.csv` dosyasını yeniler. Ara hesap olan `ascent/Exposure-Shifts.csv` tek başına son politika sonucunu temsil etmez. Tekrar üretim için çalışma kopyası kullan.

HTTP karşılaştırmalarında dış projeler aynı yerel senaryolarda ölçüldü. Bunlar resmî sıralama veya katılımcıların kendi açıklamaları değildir. Her dış proje her panelde koşmadı. Hata alan satırları ve eksik sütunları sıfır puan kabul etme. `bench` altındaki ilk çalıştırıcılar orijinal yerel Docker imaj kimliğini ve ayrı proje kopyalarını bekler. Taşınabilir HTTP örneği [horizon/check-http.sh](horizon/check-http.sh) ve [kurulum adımlarında](horizon/README.md).
