# Exposure • aşama 1 • 15 Aralık 2026

Bağımsız araştırma paketi. Yarışma teslimi veya jüri sonucu değildir. Canlı BAND odasına erişmez. Buradaki planlayıcıyı yarışma odasına aktarmayın. Gerçek koşuda ürün kodunu odadaki ajanlar üretir.

## Bulgular

Aşama 1'de 90 gün, 200 kurulum, 60 paket ve 400 duyuru kullandık. Her senaryonun kaybı o senaryoda §14 başlangıç politikasının kaybıyla karşılaştırıldı. Puan, 100 × (başlangıç kaybı − aday kaybı) / başlangıç kaybı, en az sıfır, bir ondalığa yuvarlanmış. Ortalamalar senaryolara eşit ağırlık veriyor. Bu ölçüm gizli çeyrekleri, jüri tavanını veya genel yarışma puanını tahmin etmiyor.

| grup | önceki | basit | seçilen | iyimser üst sınır |
|---|---:|---:|---:|---:|
| 93501–93512 • http | 51,20 | 54,57 | 54,54 | 70,23 |
| 108201–108224 • yerel | 52,08 | 54,78 | 55,15 | 70,60 |
| 36 birlikte | 51,78 | 54,71 | 54,95 | 70,48 |

Yeni aday 36/36 senaryoda önceki sürümden iyi. Toplam kayıp %6,60 düştü. Eşleştirilmiş bootstrap ile ortalama puan farkı +3,17, yaklaşık %95 aralık +2,81 ile +3,53. Bu aralık aynı üreteçten yeni örnekleme belirsizliğini gösterir. Farklı dünya dağılımlarını kapsamaz.

## Hangi karar etkili oldu?

Önceki sürüm her kurulum ve paket için bir güncellemenin kapattığı riskten yeni açtığı riski çıkarıyordu. Yeni sürüm aynı pakete iki ayrı bakım harcamanın maliyetini de hesaba katıyor. Örneğin pazartesi kısmi, salı eksiksiz güncelleme mümkün olacaksa bugün başka bir paketi düzeltmek daha iyi olabilir. Algoritma yarınki sürümü göremez. Bugün açık kalan risk, geçmiş duyuru sıklığı ve sıradaki bakım gününü kullanır. Bekleme uzadıkça kısmi düzeltmenin değeri artar. Yalnızca hafta sonu bakım imkânı olan kurulumlar ve süresi geçmiş işler daha yüksek öncelik alır. Zorunlu doluluk kuralı korunur.

12 geliştirme senaryosu üzerinde beş turda 102 adlandırılmış yapılandırma ölçüldü. Bunlara referanslar ve aynı ayarı yeniden ölçen kontroller dahil. En iyi eğitim sonucu 52,175. Sabit seçim forecast0.6-10. Ortak geliştirme senaryolarında önceki sürüm 48,65, sadece hafta sonu etkisi 49,24, sadece gecikme ağırlığı 49,25, birleşik ayar 49,70, buna sabit kısmi düzeltme indirimi eklenince 51,72. Popüler pakete pozitif prim vermek 44,64, yalnızca sıradaki bakım gününe bakmak 46,55, koşullu olasılık modeli 48,42 getirdi. Gelecek 21 günün bakım maliyetini yaklaşık fiyatlarla değerlendiren en iyi varyant 51,73. Bütün satırlar training.csv içinde.

plan.py sabit seçim, simple.py sabit indirimli daha basit seçenek. advanced.py karar mantığı. İlk 12'de basit seçenek 0,025 puan öndeydi. Ek 24 senaryo iki model sabitlendikten sonra çalıştırıldı. Karmaşık eklerin 36 senaryodaki katkısı sadece 0,24 puan. Esas etki kısmi düzeltme ve bakım önceliğinde.

## Tekrar üretim

Python 3.12+, çevrimdışı deneylerde standart kitaplık yeterli. Bash komutları bu dizinden çalışır.

```sh
python -c 'import run,plan;print(run.play(93501,plan.plan_day,full=True)[-1][-1])'
python results.py
# isteğe bağlı tam tarama
python race.py >train.txt
python round2.py >train2.txt
python opt.py >train3.txt
python more.py >train4.txt
python adaptive.py >train5.txt
python evaluate.py >evaluation.txt
python extra.py >extra.txt
python audit.py >audit.txt
```

İlk komut 38029719 verir. fast.py eğitim için hızlandırılmış tekrar oynatma kullanır. Ayrı world_1 ve audit ile 24 ek senaryoda yeni adayın kayıpları bire bir eşleşti. 12 ana senaryoda başlangıç, önceki, basit ve seçilen adayın gerçek HTTP sonuçları hızlı simülasyonla eşleşti. Gerçek yarışmadaki eşzamanlılık, yeniden başlatma ve bütünlük testlerinin tamamı bu deney kapsamında yoktur.

### Yerel HTTP tekrar oynatma

service/ altındaki kendi sunucumuz kullanılır. Deneyde kaynaklar salt okunur bağlandı. Eşdeğer yerel imaj için Dockerfile dahil. İkinci terminalden veya aşağıdaki gibi ayrı ağsız istemciyle yalnızca geçici sunucuya bağlanın. Her çeyrek durum sıfırlama isteği gönderir.

```sh
docker build -t exposure-lab-v3 service
docker build -t exposure-judge-v3 -f - . <<'END'
FROM python:3.12-slim
WORKDIR /judge
RUN pip install --no-cache-dir httpx==0.28.1
COPY replay.py world_1.py ./
USER 10001:10001
END
id=$(docker run -d --network none --read-only --cap-drop ALL --security-opt no-new-privileges --cpus 2 --memory 3g --tmpfs /data:uid=10001,gid=10001,size=256m --tmpfs /tmp:size=64m exposure-lab-v3)
trap 'docker rm -f "$id" >/dev/null' EXIT
sleep 2
docker run --rm --network "container:$id" --read-only --cap-drop ALL --security-opt no-new-privileges exposure-judge-v3 python -B replay.py {93501..93512}
```

## Üst sınırın anlamı

bound.py ve bound.cpp yalnızca ölçüm içindir. Gerçek planlayıcı bunlara erişmez. Geleceğin tamamını bilen çözücüye günlük kontenjanı aşma hakkı tanınıyor. Her kullanım için negatif olmayan bir gün fiyatı ödeniyor. Her kurulum ve paket, dışarıdan sürüm değişimine kadar tek başına dinamik programlamayla çözülüyor. Aynı sürümde kalmak ücretsiz. Bakım gününde o gün yayımlanmış daha yüksek bir sürüme geçişin bedeli o günün fiyatı. Her iki seçime de gün sonu kaybı ekleniyor.

Her yasal plan için kullanılan kontenjanın bedeli, toplam mevcut kontenjan bedelinden küçük veya eşit. Dolayısıyla bulunan en düşük fiyatlı maliyetten tüm kontenjan bedelini çıkarmak, gerçek optimum kayıp için bir alt sınır verir. 450 fiyat iterasyonunun en büyük alt sınırı tutulur. Fiyatların yakınsaması gerekmez. Daha küçük kayıp daha iyi olduğu için bu, puanda bir üst sınırdır.

Tek aralıklı duyurular ve yalnızca ileri giden sürümler için başlangıç ve son sürüm etkileniyorsa ara sürümler de etkilenir. Sadece bu durumda kesin gecikme cezası eklenir. Diğer gecikmeler ve zorunlu kontenjan doldurma kuralı gevşetilir. 150 küçük örnekte C++ maliyet sınırı tüm seçenekleri sayan çözücüye karşı doğrulandı. 70,48 yalnızca bu 36 senaryonun ortalaması için iyimser sınır. Ulaşılabilir bir hedef garantisi yok.

```sh
g++ -O3 -std=c++17 bound.cpp -o bound
python verify_bound.py
python bound.py {93501..93512} >bounds.txt
python bound.py {108201..108224} >bounds-extra.txt
python results.py
```

## Kaynaklar

- BAND / Starfield [başlangıç deposu](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) içinden stage-1.md ve world_1.py. Apache 2.0 metni LICENSE içinde. httpx içe aktarımı çevrimdışı deney için isteğe bağlı yapıldı.
- Memory Leak aşama 1 servisinin a8227c8 kopyası üzerinde deney planlayıcıları. offline_service.py yerel deney adaptörü.
- Üçüncü tarafların sürümleri repos.json, ham ölçümler http.json içinde. Rakiplerin ürün kodu pakete eklenmedi. Aynı Python imajında çalıştırıldı. Depolama konumları izole edildi. Zaman aşımları makine yüküne bağlı olabilir. Başarısız çeyreklerden sıralama çıkarılmadı.

## Rakiplerin karşılaştırması

İlk taramada 10 ek herkese açık aşama 1 servisini 81201–81203 üzerinde denedik. Nightshift 48,57, DarkForge 48,47, denyrich 41,50, four 38,37, SFDF ve AuditLine 0,00 aldı. bos, lile, muse ve noesis ilk senaryoda WorldError verdi. İkinci denemede muse ve lile için zaman aşımı, bos için HTTP hatası görüldü. Noesis hatasının kaynağı ayrıştırılamadı. Bunlar yalnızca bu çalışma ortamındaki sonuçlar. Hata verenlere puan atamadık.

En güçlü iki yeni aday ve daha önceki Duola ile 12 farklı senaryoda 90 günlük HTTP karşılaştırması yaptık. DarkForge 49,93, Nightshift 49,47, Duola 48,47. Seçilen aday 54,54 ile her birini 12/12 geçti. Her servis aynı 2 vCPU, 3 GiB, dış ağ kapalı koşulunda, bağımsız durumla çalıştı. Bazı koşular aynı makinede paralel yürütüldü. En yavaş ölçülen normal HTTP isteği seçilen adayda 39,2 ms. Azami yük veya eşzamanlı istek ölçümü yok. Sıralama yalnızca bu deney için geçerli.

Yayımlanan ayrı ölçümler, takım beyanı olarak okunmalı.

- [DarkForge](https://github.com/miltung/darkforge-exposure/blob/d5ad529911b42d0703e19ce75c8d5932f95d7f2a/FACTORY.md) aşama 2, 450 gün toplam kayıp azalması %79,46.
- [Duola](https://github.com/duolaAmengweb3/duolafactory-exposure-2026/blob/d4fd69bc6a18f2ace89f0c7c15c867705b204f1c/FACTORY.md) aşama 4, dört profilde 57,8 / 77,6 / 70,9 / 57,5.
- [Four-Seat](https://github.com/alphonshhhomenicmtu/starfield-dark-factory-exposure-2026/blob/d7fd4ffeebd661b9423516c6fc7e9b7515bb9970/README.md) aşama 1'de %30–33,5, aşama 3'te %77,7–83,4.

Bu aşamalar arası sonuçlar bu pakette yeniden üretilmedi. Canlı yarışma ve jüri verilerine erişim yok. Bu laboratuvar yalnızca aşama 1 malzemesini kullanır.
