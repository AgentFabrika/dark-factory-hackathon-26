# Exposure • aşama 1 • v4+

15 Aralık 2026, bağımsız laboratuvar. Bu paket canlı yarışma odasına bağlanmaz. Yarışma dışındaki araştırma kodunu veya bulgularını odaya aktarmayın. Jüriye sunulacak ürünü odadaki ajanlar üretir.

## Sonuç

| 90 günlük senaryolar | v3 | v4 | v4+ | iyimser puan sınırı |
|---|---:|---:|---:|---:|
| 12 yeni HTTP | 56,17 | 57,83 | 58,03 | 71,55 |
| 24 yeni simülasyon | 54,08 | 55,73 | 55,85 | 69,66 |
| 36 yeni toplam | 54,78 | 56,43 | 56,57 | 70,29 |
| önceki 36 | 54,95 | 56,69 | 56,74 | 70,48 |

v4+ 72 senaryonun tümünde v3'ü geçti. Yeni 36 senaryoda eşleştirilmiş ortalama fark +1,79 puan. 5.000 bootstrap örneğinde yaklaşık %95 aralık +1,57 ile +2,02. Toplam kayıp %4,00 azaldı. Aynı 36 senaryoda v4+ ile v4 farkı +0,14 puan. Puan olarak 25 galibiyet, 4 gerileme ve 7 beraberlik var. Önceki panelde aynı fark +0,06. Yalnızca yeni panel bağımsız test kabul edildi.

Her senaryoda ham puan, 100 × (başlangıç kaybı − aday kaybı) / başlangıç kaybı, sıfır alt sınırı ve bir ondalık yuvarlama ile hesaplandı. Gruplarda aritmetik ortalama kullanıldı. Gerçek gizli senaryolar, puan tavanı ve jüri değerlendirmesi bilinmiyor.

## Karar mantığı

1. v3, eldeki bakım gününe ve kalan açık riskine göre öncelik belirliyor.
2. v4, doğrudan 90 günün sonundaki kayba göre öncelik katsayılarını arıyor. Önce 26, ardından etkileşimlerle 45 değişken kullanılıyor. Sonraki bakım fırsatı, gecikme, yarım kalan güncelleme, paketin yaygınlığı ve son günlerde kalan fırsatlar birlikte değerlendiriliyor.
3. v4+ buna çevrimdışı öğrenilmiş küçük bir karar ağacı topluluğunun oyunu ekliyor. Gelecek verisini yalnızca eğitimde kullanan çözücü, bir güncellemeyi hemen yapmanın faydasını o günkü bakım kapasitesinin tahmini bedeliyle karşılaştırıyor. Sınıflandırıcı bu karşılaştırmayı yalnızca bugünkü verilerle tahmin ediyor. Çalışan servis seed, gelecek olay, öğretmen etiketi veya ağ erişimi kullanmıyor.
4. Birden fazla aralığı olan duyurularda eski sürüm seçeneklerini de inceleyen v3 mantığı kullanılıyor. Tek aralıklı örneklerde en yeni sürüme geçiş değerlendirilir. Bu seçim küresel optimum garantisi vermez.

Öğretmen için 128 eğitim çeyreğinden 3.300.829 karar örneği toplandı. Seçilen küçük sınıflandırıcı ilk 64 çeyrekte beş satırda bir örneklenmiş 329.432 satırla eğitildi. Büyük model 1.100.320 satır kullandı. Geliştirme setinde büyük modelin avantajı görülmedi. Düzenek derin pekiştirmeli öğrenme kullanmıyor.

Katsayı araması 80 eğitim ve ayrı 16 takip senaryosu kullandı. İki tur, tur başına 65 nesil, her nesilde 36 aday × 18 senaryo. Bu 84.240 hızlı senaryo değerlendirmesi içerir. C++ hızlandırıcı sürüm değişimindeki bazı başlangıç tarihlerini yaklaşık hesaplıyor. Son sonuçlar bağımsız Python simülasyonuyla ölçüldü. 14 ayrı geliştirme senaryosunda v3 53,29, 7 günlük kapasite ataması 54,85, tek başına küçük sınıflandırıcı 54,01, v4 55,21, v4+ 55,28 aldı. Geleceği gören tanı politikası bu sette 62,75 aldı. Bu sayı üst sınır değildir.

## Kanıt ve sınırlar

- `Exposure-72.csv` iki paneli içeriyor. `report.py` ham ölçümleri ve eşleşmeleri doğrular. `final.json` son 12 HTTP koşusunu, 6 yoğun plan isteğini ve yayımlanmış aşama 1 örnek testlerinin sonucunu içerir. `http.json` ilk sürümler, `audit.txt` ise ek 24 simülasyon için ayrı denetim sonuçlarıdır.
- Dış ağa kapalı ayrı servis ve istemci konteynerleri, 2 vCPU ve 3 GiB sınırı. Son v4+ 59.927 ölçülen çağrı, 12/12 dünya denetimi, 69,4 ms en yavaş normal çağrı ve 8/8 yayımlanmış örnek test. Resmî gizli testler, tam aşama iddiası, geçiş, azami eşzamanlılık ve jüri puanı ölçülmedi.
- İlk yoğun denemede v4+ tek başına karar üretiminde 1.214 ms sürdü. Son sürüm 6.000 açık kaydın üzerinde v4'e döner ve özdeş karar girdilerini istek içinde tekrar kullanır. 72 normal senaryoda en fazla 3.158 kayıt görüldü ve bu geçiş hiç gerekmedi. HTTP stres denemesinde 300 kurulum, 600 duyuru, 180.000 açık, bir ve 30 paket için üçer plan 311,0–417,7 ms sürdü. Aynı risk yapısının tekrarlandığı bu ölçüm tüm dağılımlar için gecikme garantisi vermez.
- Sınır için, kapasite kısıtına negatif olmayan günlük fiyatlar verilir. Her kurulum ve paketin en düşük maliyetli sürüm yolunu geleceği bilerek çözüp toplam kapasite bedelini çıkarınca yasal her çözümün kaybına alt sınır elde edilir. Dış değişim anında geçmiş yaşı sıfırlamak, yalnızca kesin gecikmeleri saymak ve zorunlu doluluğu gevşetmek bu sınırı iyimser tutar. 450 fiyat adımının en iyi sınırı alındı. Üst sınır aşama 1'in tek aralıklı sentetik çeyreklerine özeldir. 150 küçük fiyatlandırma örneği tam sayımla denetlendi. Önceki 36 sonucun tam sayı kayıp sınırları yeniden üretildi.

## Tekrar çalıştırma

Python 3.12 ile bu klasörde çalıştırın. Kaydedilmiş sonuçları doğrulamak ve tek çeyreği baştan oynamak için standart kitaplık yeterli.

```sh
python report.py
python -c 'import hybrid,run;print(run.play(340001,hybrid.plan_day,full=True)[-1][-1])'
python stress.py
g++ -O3 -std=c++17 bound.cpp -o bound
python verify_bound.py
python bound.py {340001..340036} >testbounds.txt
python test_panel.py >panel.txt
python audit.py >audit.txt
python check_guard.py >guard.txt
```

`plus/` seçilen servis, `service/` daha hafif v4. HTTP tekrar denemesi sentetik durum yükler. Ayrı, geçici konteynerler kullanın.

```sh
docker build -t exposure-ascent plus
docker build -t exposure-replay -f - . <<'END'
FROM python:3.12-slim
WORKDIR /judge
RUN pip install --no-cache-dir httpx==0.28.1
COPY replay.py dense_http.py world_1.py ./
USER 10001:10001
END
id=$(docker run -d --network none --read-only --cap-drop ALL --security-opt no-new-privileges --cpus 2 --memory 3g --tmpfs /data:uid=10001,gid=10001,size=256m --tmpfs /tmp:size=64m exposure-ascent)
trap 'docker rm -f "$id" >/dev/null' EXIT
sleep 2
docker run --rm --network "container:$id" --read-only --cap-drop ALL exposure-replay python -B replay.py {340001..340012}
docker run --rm --network "container:$id" --read-only --cap-drop ALL exposure-replay python -B dense_http.py
```

## Eğitim ve arama

Kopya bir klasörde çalıştırın. Eğitim komutları model dosyalarını ve arama geçmişini tekrar üretir. Yaklaşık 2 GB boş alan ve 8 GB RAM önerilir. Arama sonuçları derleyici ve sayısal yuvarlamaya duyarlıdır. Ölçülen v4 katsayıları `frozen.py` içinde sabittir.

```sh
python -m pip install numpy==2.3.5 scipy==1.17.0 scikit-learn==1.8.0
g++ -O3 -std=c++17 bound.cpp -o bound
python teacher.py 128
OPENBLAS_NUM_THREADS=1 python sample.py 128
python train.py 64 5 small edge ratio value class
python train.py 128 3 big class value edge
python evo_data.py 96
g++ -O3 -march=native -ffast-math -fopenmp -std=c++17 rollout.cpp -o rollout
python search.py
python search.py expanded
python table.py val*.txt oracle.txt
```

Kaynaklar • [BAND başlangıç deposu](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) içinden stage-1.md ve world_1.py, Apache 2.0 lisansı LICENSE içinde. HTTP içe aktarımı yerel kullanım için isteğe bağlı. Servis tabanı Memory Leak a8227c8, karar mantığı bağımsız laboratuvar deneyi.
