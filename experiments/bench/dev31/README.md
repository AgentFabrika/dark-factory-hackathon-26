# Exposure geliştirme koşusu · 15 Aralık 2026

İlk entegre sürüm `d2d8e2b0e6a8af34f676fcb805060ef102adf95f` ve [aşama 1 kaynakları](stage-1). Git ağaç kimliği `f97a61f4264dc813330661431e492f220c1b612d`. Başlangıç paketi `4c87496`. Bu ölçümler odaya aktarılmadı. Buradaki dosyalar yalnızca araştırma ve tekrarlama için. Yarışma odasına önceki ürün, veri, karar veya deney kodu taşınmamalı.

## Aynı 12 dünyada HTTP

Her dünya 90 gün. Dünya başına puan `round(100 × max(0, 1 − kayıp / başlangıç_kaybı), 1)`. Ortalamayı bu puanlar üzerinden aldık. Başlangıç kayıpları [72 satırlık panelin](../../ascent/Exposure-72.csv) `fresh_http` grubundan. Bu 12 dünya artık geliştirme verisi. Aşama 1 tek başına yarışma puanını vermez.

| Sürüm | Puan | Toplam kayıp | İstek | En yavaş istek |
|---|---:|---:|---:|---:|
| [İlk ajan](../results/exposure-a8227c8-340001.jsonl) | 51,15 | 412.415.464 | 60.755 | 35,5 ms |
| [Dev 3.1](../results/exposure-d2d8e2b-340001.jsonl) | 41,01 | 497.934.865 | 58.439 | 56,6 ms |

İki servis de 12/12 durum denetimini geçti. Her ikisinde aynı istemciyle istek başına yeni bağlantı kullanıldı. Dev 3.1 bütün dünyalarda geriledi. En büyük fark 340009'da −13,7 puan. En küçük fark 340003'te −6,6 puan.

## Kararları ayırma

[İlk bileşen](stage-1/exposure/planner.py) `eee2730` ile geldi. Sürüm seçimi 90 günü hesaplarken sıralama bir sonraki bakım fırsatına kadar beklemenin maliyetini kullanıyor. Eşit riskte ilk uygun sürüm kalıyor. [Çevrimdışı ölçümde](../results/factorial-eee2730.csv) özgün politikanın ve eski ajanın kayıpları 12 dünyada da HTTP ölçümüyle birebir eşleşti.

| Sıralama süresi | Sürüm seçim süresi | Eşitlikte | Puan |
|---|---:|---|---:|
| Sonraki bakım fırsatına kadar | 90 gün | Eski | 41,01 |
| Sonraki bakım fırsatına kadar | 1 gün | Eski | 41,00 |
| 90 gün | 90 gün | Eski | 44,90 |
| 1 gün | 1 gün | Eski | 47,98 |
| Sonraki bakım fırsatına kadar | 90 gün | Yeni | 44,76 |
| 1 gün | 1 gün | Yeni | 51,15 |

[12 yeni dünyada](../results/holdout-d2d8e2b.csv) seçimleri sabitledik. Dev 3.1 ortalaması 38,48. Tek günlük sıralama ve eşitlikte yeni sürüm 49,11. Kazanç 12/12, en düşük +8,4 ve en yüksek +14,6. Eski ajanla kayıp 12/12 aynı. Bu deneyde yalnızca karar bileşeni sınandı. Ağ, depolama ve süre sınırları için HTTP ölçümü gerekiyor. Bu değişiklikleri odaya vermedik.

## Süreyi ayırma

Kalıcı bağlantıda [50 sağlık isteğinin](../results/health-d2d8e2b.jsonl) medyanı yaklaşık 41 ms. Tek değişiklikle [kopyada](../results/health-nodelay.jsonl) 0,42–0,45 ms. Model ve planlayıcı aynı kaldı. [Üç eşleştirilmiş dünyada](../results/transport-d2d8e2b.csv) sıralı toplam süre 594,313 saniyeden 30,770 saniyeye düştü. 14.576 isteğin sayısı, her dünyanın kaybı ve durum denetimi değişmedi. 19,3 kat oranı bu makinedeki kalıcı bağlantı deneyiyle sınırlı.

## Tekrar çalıştırma

Depo kökünden Python 3.12 ile başla. İlk komut kayıtları okur. İkinci ve üçüncü komutlar çevrimdışı dünya simülasyonunu çalıştırır. Geçici kopyadaki eşitlik kuralı işlem bitince silinir.

```bash
cd experiments/bench
python3 -B compare_exposure.py results/exposure-d2d8e2b-340001.jsonl
python3 -B dev31/diagnose.py {340001..340012}
python3 -B dev31/diagnose.py --holdout {761291..761302}
```

Aşağıdaki HTTP deneyi Docker, Bash ve GNU timeout gerektirir. Ölçülen imajın yerel kimliği [çalıştırıcıda](http-trial). Başka bir makinede uyumlu bir imaj etiketi kullanılabilir. Her dünya için ayrı sunucu açılır. Uygulama ve istemci dış ağa kapalı, salt okunur ve yalnızca yerel bağlantıyı paylaşır.

```bash
# experiments/bench içinden
tmp=$(mktemp -d)
cp -R judge "$tmp/judge"
python3 -m pip install --target "$tmp/judge" httpx==0.28.1
export JUDGE_DIR="$tmp/judge" PYTHON_IMAGE=python:3.12-slim
bash dev31/http-trial --probe
for s in {340001..340012}; do bash dev31/http-trial "$s"; done > "$tmp/trials.jsonl"
python3 -B compare_exposure.py "$tmp/trials.jsonl"

cp -R dev31/stage-1 "$tmp/fast"
sed -i '/^class Handler(BaseHTTPRequestHandler):/a\    disable_nagle_algorithm = True' "$tmp/fast/exposure/server.py"
APP_DIR="$tmp/fast" bash dev31/http-trial --probe
for s in 340001 340003 340009; do
  time CLOSE=0 bash dev31/http-trial "$s"
  time CLOSE=0 APP_DIR="$tmp/fast" bash dev31/http-trial "$s"
done
```

Eksik veya yinelenmiş dünya karşılaştırmayı durdurur. Hatalı dünya, eksik denetim veya geç yanıt sıfır puan alır ve karşılaştırıcı hata kodu döner. Geçici dizini sonuçları aldıktan sonra temizle.
