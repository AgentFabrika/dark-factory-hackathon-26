# Exposure · 3.3 geliştirme odası · aşama 2

16 Aralık 2026. Bu deney ilk teslimden önceki `ea10a55` sürümünü dışarıda sınar. [Kaynak kopyası](service) sunucunun çalışması için gereken yedi Python dosyasıyla sınırlı. [Sonuçlar](results.json) bu dosyaların Git nesne kimliklerini, tam revizyonları ve ham ölçümleri içerir. Özgün odaya hiçbir çözüm veya bulgu gönderilmedi. Bu ölçümler aşama kabulü ya da yarışma puanı göstermez.

## İzole raporların ayrı kaydı

[İki geliştirme odasının rapor özeti](isolated.json) tam revizyon, aşama ve test sayaçlarını içerir. 3.3 ekibinin ikinci aşama teslimi `ac6db54` önceki 8 ve yeni 12 kontrolü geçti. 3.4 ekibinin ilk aşama teslimi `a06fe2a` 8 kontrolü geçti. Kayıt anında her iki odada da ilgili sürüm için yalnız BUILD vardı. Sonraki kararlar bu anlık özete dahil olmayabilir.

## Neyi ayırdık?

- **Karar kalitesi.** [Yerel çalıştırıcı](judge/panel.py) başlangıç politikasını açık şartnamedeki sıra, bakım günleri ve ortak kapasite kurallarıyla hesaplar. Referans, simülatörün bildirilmiş durumunu kullanır. Aday gerçek HTTP hizmetidir. Yayımlanan `World.play()` ve `audit()` ile denetlenir. Her senaryo için başlangıca göre kayıp azalması yüzde olarak hesaplanır, sıfırın altı kesilir ve bir ondalığa yuvarlanır. Sonuç bu değerlerin ortalamasıdır.
- **Süre.** Zaman, sıfırlamadan sonra ilk günün başından son denetimin bitişine kadardır. Başlangıç politikasını hesaplama süresi bu sayıya girmez. Sunucu ve istemci ayrı konteynerlerde, aynı makinede ve dış bağlantısız çalıştı. Her biri en fazla 2 CPU ve 2 GiB bellek kullandı. Bu ortam resmî jüri makinesinden farklı olabilir.
- **Sunum.** [Tarayıcı deneyi](judge/browser.cjs) sentetik bir dünya kullanır. Gerçek oturum bilgisi gerektirmez. Son kontrol yalnız tarayıcıda geçici bir stil uygular. Ürün ve kaynak kopyası değişmez.

## Sonuçlar

İlk dünyada (`735201`) 6.167 çağrı, 19.024.797 kayıp ve 69,6 puan iki sürümde de aynıydı. Özgün sunucu 265,72 saniyede tamamladı. Yalnızca Python sunucu işleyicisinde `disable_nagle_algorithm = True` uygulayan laboratuvar kopyası 16,51 saniyede, iki tekrarda 16,84 ve 16,16 saniyede tamamladı. İlk karşılaştırmada 16,1 kat hızlanma var. İstek başına ortalama fark yaklaşık 40 ms. Bu bulgu diğer sürümlerin tümüne genellenemez.

Özgün altılı deneme 450 saniyelik dış süre bütçesini aştı. İkinci dünyada bağlantı kesilirken 77 gün tamamlanmıştı. İlk dünya dışında eşleştirme yapmadık. Yarım denemeyi sakladık ve puanlamadık. Deneme süresinin aşılması tek bir hizmet isteğinin zaman aşımına uğradığını göstermez.

Ağ ayarı değiştirilmiş kopya `735201–735206` aralığında 6 × 90 günü ve 36.173 çağrıyı tamamladı. Altı denetim geçti. Ortalama 60,68 puan, dünya başına ortalama 15,67 saniye. Bu panelde farklı ekosistem ve kapasite kuralları var. Aşama 1 ile doğrudan kıyaslamayın.

## Tarayıcı

Chromium'da `735207` dünyasının ilk 12 günü oynatıldı. Geçersiz giriş, başarılı giriş, yenileme ve yeniden hatalı giriş kontrol edildi. Beş özet değeri ve beş görünümde 50'şer kayıt API ile eşleşti. Dış istek ve JavaScript hatası görülmedi. İlk sürümde satırların sütun başlıkları yoktu. Kısa verilerde sayfa taşmadı.

| Ekran genişliği | 64 karakterlik geçerli ad ve kimliklerle yatay taşma | Tarayıcıda geçici satır düzeni |
|---|---|---|
| 1.366 px | 0 px | 0 px |
| 768 px | 482 px | 0 px |
| 390 px | 860 px | 0 px |
| 360 px | 890 px | 0 px |

Aynı ölçümler incelemeye gönderilen `ac6db54` sürümünde de tekrarlandı. Bu iki revizyon arasında yalnızca giriş alanının türü değişti. Laboratuvar deneyi uzun dizilerin satıra bölünmesine izin verip dar ekranda ilk iki alanı ayrı satırlara taşıdı. Durum alanı dört genişlikte de görünür oldu. Bu deney okunabilirliğin tüm yönlerini veya ürünün nihai tasarımını doğrulamaz.

## Tekrar çalıştırma

Docker, Linux, Python 3.12 ve paketlere özel salt okunur bağımlılık dizinleri gerekir. `world_1.py` ve `world_2.py` kaynakları organizatörün `4c87496` sürümünden gelir. [Lisans](../../LICENSE). Hizmetle aynı ağ alanındaki istemciler yalnız yerel test verisi kullanır. Konuk makinedeki çalışan odalara bağlanmayın.

```sh
export HTTPX_DIR="$(mktemp -d)"
chmod 755 "$HTTPX_DIR"
python3 -m pip install --target "$HTTPX_DIR" 'httpx==0.28.1'
export PY_IMAGE=python:3.12-slim
./replay original 735201
./replay nodelay 735201 735202 735203 735204 735205 735206
# Chromium 1223 ve Node içeren Playwright imajı, aynı sürümde playwright-core dizini.
export CHROME_IMAGE=mcr.microsoft.com/playwright:v1.60.0-noble
pw_tmp="$(mktemp -d)"
npm install --prefix "$pw_tmp" --no-save --package-lock=false playwright-core@1.60.0
export PW_CORE="$pw_tmp/node_modules/playwright-core"
./replay browser 735207
```

İmaj etiketleri değişebilir. Ölçümde kullanılan yerel Python imaj kimliği `dd29372629ee`, Playwright imaj kimliği `83192064c751`. Özgün panelin tamamını ölçmek için yeterli toplam bütçe ayırın. Örneğin `TIMEOUT=2400 ./replay original 735201 735202 735203 735204 735205 735206`. Varsayılan bütçe 450 saniye.
