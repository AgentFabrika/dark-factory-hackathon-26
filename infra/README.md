# Çalışma ortamı

Bu dizin kullanılan altyapının taşınabilir parçalarını içerir. Çevrimdışı planlayıcı, kanıt kontrolü ve fabrika birim testleri için [kök dizindeki komutlar](../README.md) yeterli.

## İzole makine

- Ubuntu 24.04 konuğu, QEMU/KVM, 4 vCPU, 8 GiB RAM, 48 GiB büyüyen disk. Docker konuğun içinde çalıştı. Kullanıcının ana dizini ve ana makinenin Docker soketi bağlanmadı.
- [start](vm/start) mevcut bir sanal makineyi kullanıcı düzeyinde systemd ile başlatır. Varsayılan ağ kısıtlıdır. `setup-network` dış erişim açar. KVM, bir kullanıcı systemd yöneticisi ve yerel olarak hazırlanmış bir konuk gerekir.
- [guest](vm/guest) SSH ile yalnızca `127.0.0.1:22764` adresine bağlanır. Port, anahtar ve kayıtlı ana makine parmak izi bu kuruluma özeldir.
- Betikler yanlarındaki `vm/` altında doğrulanmış `lab.qcow2`, `seed.img`, `verified` ve kendi SSH malzemeni bekler. Disk, doğrulama işareti, özel anahtarlar, kayıtlı oturumlar ve ağ tünelleri bu arşive dahil edilmedi. İmaj doğrulama işini başlatıcı yapmaz.

## Tekrarlanabilir girişler

| Bileşen | Kullanılan sürüm |
|---|---|
| BAND Desktop ve CLI | 0.6.3 |
| OpenCode | 1.19.6, ACP |
| Model | `opencode-go/deepseek-v4.1-flash` |
| Python | 3.12 |
| Organizatör | [starfield-buildathon-2026 · 4c87496](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) |

Tam harness için temiz bir konukta organizatörün deposunu sabitle ve o revizyondaki [kılavuzu](https://github.com/band-ai/starfield-buildathon-2026/blob/4c874963df9ac43f06327dd9367e254a2c697dd1/docs/participant-guide.md) izle.

```bash
git clone https://github.com/band-ai/starfield-buildathon-2026.git
git -C starfield-buildathon-2026 checkout --detach 4c874963df9ac43f06327dd9367e254a2c697dd1
```

Yeni bir prova için [v3.5 prosedürü](../factory/FACTORY.md) rol, oda, erişim ve ilk görev adımlarını tanımlar. Ajanlara yalnız seçilen görev şablonu, dört rol dosyası, `prepare.py` ve `advance.py` verilir. [Başlatıcı](vm/launch) konukta her rol için ayrı durum dizini ve oturuma özel soru kısıtını ayarlar. [Yerel ACP deneyi](vm/probe.py) ve oda denetimi operatörde kalır. Ajan başına ayrı oturum gerekir. Örnek raporlar, geçmiş ürünler ve araştırma sonuçları ayrı tutulur.

[Üçüncü provanın başlatıcısı](../runs/toy-03/launch) Linux Landlock ile dosya erişimini sınırlar. Komut adı role göre `r3flow`, `r3core`, `r3tune` veya `r3proof` idi. [seat.py](../runs/toy-03/seat.py) gerçek ajanlar oluşturur, otomatik araç onayını açar ve konuktaki model erişimini kullanır. [restrict.py](../runs/toy-03/restrict.py) BAND yetkilerini değiştirir. Bu iki dosya tarihsel kurulum kaydıdır. Test komutları bunları çağırmaz. Eski oturum adlarını mevcut bir makinede yeniden kullanma.

## Model çağrısı kesildiğinde

[OMP yaması](omp/retry.patch) OpenAI chat yoluna `PI_GATEWAY_RETRY_THINKING_LOOPS=1` ile açılan sınırlı tekrar ekler. İlk deneme dahil üst sınır üç. Belirli model döngüsü hatalarında ve yalnızca iç üretimden sonra görünür yanıt vermeden normal biten akışlarda yeniden dener. Kullanıcıya metin veya araç olayı iletildikten sonra aynı isteği tekrarlamaz. Bu sınırlı telafi, görev için doğrulanmış bir teslim kaydı üretmez. Odadaki `CLOSE` kararını üretme yetkisi koordinatörde kalır.

Yama [BASE](omp/BASE) içindeki OMP revizyonu için hazırlandı. O revizyonun temiz dosyalarında `git apply --check` ile sınandı. Diğer OMP geliştirmeleri ve sağlayıcı ayarları dahil edilmedi. Fabrika testleri yama olmadan çalışır.

## Kaynak sınırları

Organizatörden gelen şartname, örnek yardımcılar ve dünya simülatörü için [Apache 2.0](../runs/LICENSE) metni korundu. Çevrimdışı deneylerde `httpx` yüklemesi isteğe bağlı hale getirildi. OMP parçası kendi [MIT lisansıyla](omp/LICENSE) birlikte duruyor. Karşılaştırılan harici katılımcıların kaynak depoları arşive kopyalanmadı.
