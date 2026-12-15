# Exposure geliştirme koşusu · 15 Aralık 2026

İlk entegre sürüm `d2d8e2b0e6a8af34f676fcb805060ef102adf95f` ve [aşama 1 kaynakları](stage-1). Git ağaç kimliği `f97a61f4264dc813330661431e492f220c1b612d`. Başlangıç paketi `4c87496`. Bu ölçümler odaya aktarılmadı. Buradaki dosyalar yalnızca araştırma ve tekrarlama için. Yarışma odasına önceki ürün, veri, karar veya deney kodu taşınmamalı.

## Birinci aşama kapandı

Tek insan görevi 20.40.50'de verildi. İlk sürüm yük kontrolünde bir saniye sınırını aştı. Düzeltmeden sonra [BAND kayıtlarının özeti](../results/closure-bdebe6f.json) aynı `bdebe6f` sürümü için ilk geçerli BUILD 22.03.34, MEASURE 22.17.55, ACCEPT 22.26.24 ve CLOSE 22.26.32 zamanlarını gösteriyor. Saatler Melbourne yerel saati. İkinci görevin üç parçası 22.26.34–37 arasında iletildi. Dört aşamalı geliştirme koşusunun ilk geçişi 1 saat 45 dakika 42 saniye sürdü.

- [İzole rapor özeti](../results/isolated-bdebe6f.json) ilk aşama için 8/8 geçiş gösteriyor. Raporun tamamı odanın çalışma alanında saklandı.
- [Bağımsız kontroller](../results/probes-bdebe6f.json) 690 davranış, 25 stres, 23 kalıcılık, 24 veri hacmi, 72 önbellek geçersizleştirme ve 88 eşzamanlılık kontrolü içeriyor. Altı grupta toplam 922/922. Sayılar son test sürümüne ait. Grup başlıklarını saymadık.
- `verify.py` kaynak ağacını yeniden kurar, rapor alanlarını, zaman sırasını ve ölçümleri karşılaştırır. Özetlerde özgün raporların SHA-256 değerleri var. Özel oda geçmişi arşivlenmediği için gönderici kimliklerini ve mesajları denetlemek yetkili oda erişimi gerektirir.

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

## İnceleme sonrası düzeltme · bdebe6f

İlk izole pakette 8/8 test geçti. İncelemeci tam veri hacminde 50 eşzamanlı özet okumasının 21'inde bir saniye sınırının aşıldığını bildirdi. Geliştirici [değişikliği](bdebe6f.patch) aynı odada yaptı. Önceki kod her özette tüm açık kayıtlar için birer sözlük kuruyor ve sayfa başına listeyi yeniden sıralıyordu. Yeni sürüm özet ve sıralama sonucunu kullanıyor, durum değişince ikisini de geçersiz kılıyor. Ajanın eklediği testle birlikte 29 ürün testi geçti.

Dışarıda aynı donanım sınırları ile iki sürümü karşılaştırdık. [Yük deneyi](burst.py) 20 ekip, 300 kurulum, 100 paket, 3.000 sürüm, 600 bildirim ve 54.000 açık kayıt oluşturur. Üç tur 50 özet okuması ve üç tur 25 özet + 25 liste okuması çalıştırır. Son turda 179. güne geçen bir yazmadan hemen sonra 50 karma okuma yapar. Tüm özetlerin risk ve gecikme bilgisi, liste tutarlılığı ve sıfırlama sonrası başlangıç hali denetlenir.

| Grup | [Önce](../results/burst-d2d8e2b.jsonl) · ≥1 sn | [Sonra](../results/burst-bdebe6f.jsonl) · ≥1 sn | En yavaş önce → sonra |
|---|---:|---:|---:|
| Özet | 74/150 | 0/150 | 1.965,8 → 13,1 ms |
| Karma | 22/150 | 0/150 | 1.120,5 → 19,6 ms |
| Yazmadan sonra | 7/50 | 0/50 | 1.144,1 → 33,6 ms |

[12 HTTP dünyasını](../results/exposure-bdebe6f-340001.jsonl) yeniden çalıştırdık. Her birinde kayıp ve istek sayısı aynı kaldı. Ortalama 41,01. Bu yük deneyi yüksek hacimli okuma davranışını ölçer. Farklı veri dağılımları ve yazma ağırlıklı iş yükleri ayrıca sınanmalı.

Aşağıdaki adımlar ikinci ağacı ilkinden geçici bir dizinde üretir. Yama bağlam satırı içermez. Uygulamadan önce ve sonra Git ağaç kimliğini kontrol et. Sonuç kodu `bdebe6f939d089fe8199e8f655bd9b698479bff3`.

```bash
# experiments/bench içinden
(
  set -eu
  work=$(mktemp -d)
  cp -R dev31/stage-1 "$work/"
  git -C "$work" init -q
  git -C "$work" add stage-1
  test "$(git -C "$work" write-tree --prefix=stage-1/)" = f97a61f4264dc813330661431e492f220c1b612d
  git -C "$work" apply --index --unidiff-zero "$PWD/dev31/bdebe6f.patch"
  test "$(git -C "$work" write-tree --prefix=stage-1/)" = 80a6e23cd0bdbe304e9d30498ffdd9eaac986d0e
  export PYTHON_IMAGE=python:3.12-slim
  bash dev31/http-trial --burst
  APP_DIR="$work/stage-1" bash dev31/http-trial --burst
)
```
