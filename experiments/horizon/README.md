# Exposure · uzun koşu deneyi

15 Aralık 2026 · aşama 1 · bağımsız laboratuvar

Sıfırdan başlayan gün sayacı 89'a geldiğinde v4+ altı özelliğin dönem sonu katsayısını 1'e çıkarıyordu. Daha uzun dönemlerde de katsayı 1'de kalıyordu. service/linear.py içinde tek davranış değişikliği yaptık. 91. gün gözlendiğinde, 90 günlük eğitim süresine ait bu ek etkiyi sıfırlıyoruz. Gerçek bitiş günü veya gelecek olaylar planlayıcıya verilmiyor. İlk 90 gün aynı kalıyor. Bu basit kural, her dönem uzunluğu için en iyi karar garantisi vermiyor.

## Ön inceleme

shifts.csv dosyasında her satırda aynı koşullarda dört politika ve referans kaybı var. Her grup altı farklı tohum kullanır. Değerler 100 × max(0, 1 − kayıp / referans kaybı) formülünün bir ondalığa yuvarlanmış sonuçlarının ortalamasıdır. Gruplar arası yük farkı nedeniyle karşılaştırmayı satır içinde yapın.

| Gün · kurulum · duyuru | v3 | v4 | v4+ | düzeltme |
|---|---:|---:|---:|---:|
| 45 · 200 · 200 | 39,27 | 39,52 | 39,70 | 39,70 |
| 90 · 100 · 200 | 37,92 | 38,05 | 38,30 | 38,30 |
| 90 · 300 · 600 | 48,67 | 50,70 | 50,83 | 50,83 |
| 180 · 200 · 400 | 62,55 | 62,55 | 62,43 | 63,55 |

Yoğun koşulda uygulama, 6.000 açık kayıttan sonra daha ucuz v4 kararına döner. guard_days bu mekanizmanın devreye girdiği günleri, peak en yüksek açık kayıt sayısını gösterir. Tabloda bu geçişi içeren ölçüm kullanıldı. Uzun koşu düzeltmesi bu panel görüldükten sonra tasarlandı. Bu yüzden aşağıdaki ayrı kontrol esas alınmalı.

## Yeni tohumlarda kontrol

holdout.csv için daha önce denenmemiş 496001–496012 aralığı kullanıldı. Her iki süre için 200 kurulum ve 400 duyuru var. Yalnızca v4+ ile değişikliğin etkisi karşılaştırıldı. Her simülasyon sonunda world_1.audit çalıştırıldı ve her ikilinin ilk 90 günlük eylem listelerinin eşitliği doğrulandı.

| Süre | v4+ | düzeltme | daha düşük kayıp | toplam kayıpta azalma |
|---|---:|---:|---:|---:|
| 120 gün | 63,00 | 63,15 | 5/6 | %0,42 |
| 180 gün | 63,23 | 64,05 | 6/6 | %2,29 |
| birlikte | 63,12 | 63,60 | 11/12 | %1,22 |

496009'da kayıp 28.596.279'dan 28.675.463'e yükseldi. 496007'de puan yuvarlanınca aynı kalırken kayıp düştü. Her süre için örnek sayısı düşük. Jürinin gizli dönemleri ve tam puan eşiği bilinmiyor.

http.jsonl içindeki üç denemede yeni sürüm ayrı bir Docker konteynerinde çalıştı. 496002, 496001 ve eski 340001 senaryolarının kayıpları çevrimdışı ölçümle eşleşti. 18.745 istekte gözlenen en uzun süre 45,31 ms. Bu servis kontrolleri yalnızca bu üç örneği kapsar. Resmî yarışma koşusu veya jüri değerlendirmesi yapılmadı.

## Tekrar üretme

Python 3.11 veya üzeriyle bu dizinde çalıştırın. İki karşılaştırma beş işçi kullanır. holdout.py eski davranışı yalnızca değişen satırı geri alarak bellekte yeniden oluşturur. Çıktı satırlarının sırası değişebilir.

```sh
python3 -B shifts.py > new-shifts.csv
python3 -B holdout.py > new-holdout.csv
```

HTTP denemesi için Docker, python:3.12-slim ve üst dizinde yalnız bu denemeye ayrılmış judge/ içinde httpx gerekir. Boş bir üst dizin kullanın. İstemci, geçici sunucunun verilerini sıfırlar. check-http.sh sadece başlattığı sunucuyu kullanır ve iki konteyneri dış ağdan ayırır.

```sh
python3 -m pip install --target ../judge httpx==0.28.1
bash check-http.sh
```

## Kaynak ve kullanım sınırı

[BAND başlangıç deposu](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) içindeki world_1.py, Apache 2.0 ile sağlandı. Dosyada çevrimdışı çalışmak için httpx isteğe bağlı hale getirildi. Lisans LICENSE içindedir. Servis tabanı Memory Leak a8227c8. Planlama araştırması ve karşılaştırmalar ayrı geliştirme çalışmasıdır. Bu paketi, deney sonuçlarını ve önceki oturum belleğini puanlanacak odaya taşımayın.
