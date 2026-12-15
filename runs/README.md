# Koşu kayıtları · 15 Aralık 2026

Saatler Melbourne yerel saati (UTC+11). `REVISION` kaynak depodaki son arşivlenmiş sürümü, `trees.json` her izole rapora karşılık gelen özgün Git klasör kimliklerini tutar. Buradaki arşiv commit'lerinin kimlikleri ayrıdır.

## Exposure · ilk ürün koşusu

[`a8227c8`](exposure/stage-1) saat 15.52'de entegre edildi. [İzole raporda](exposure/report-1.json) aşama 1'in sekiz testi de geçti. MLProof 16.04.22'de aynı sürümü [bağımsız olarak kabul etti](exposure/checks/mlproof-stage1/run-a8227c8/REPORT.md). Koordinatörün model çağrısı 16.08.35'te döngü hatasıyla kesildi. Kapanış ve sonraki aşamaya geçiş kaydı yok.

| Denetim | Kapsam | Sonuç |
|---|---|---|
| [MLTune](exposure/checks/mltune/http_trial_a8227c8/REPORT.md) | 701–703, HTTP | Başlangıç kaybı 171.246.294, aday 97.292.958. Toplam azalma %43,19. |
| [MLProof](exposure/checks/mlproof-stage1/run-a8227c8/world_9001_9003.json) | 9001–9003, bağımsız [referans](exposure/checks/mlproof-stage1/world_ref_9001_9003.json) | Başlangıç kaybı 217.190.553, aday 102.776.509. Toplam azalma %52,68. |
| [Yük deneyi](exposure/checks/mlproof-stage1/run-a8227c8/world_largest_9004.json) | 180 gün, 10.613 istek | Dünya denetimi geçti. En yavaş çağrı 58,2 ms. |

Bu yüzdeler üçer senaryodaki toplam kayıplardan hesaplandı. Laboratuvarda kullanılan senaryo başına ortalama puanla doğrudan karşılaştırılamaz. İlk servis testlerinde güç kaybı dayanıklılığı ve çok sayıda eşzamanlı ağır plan isteği tam doğrulanmadı.

## Sayaç provaları

İlk iki küçük koşuda [başlangıç örneği](toy-01/baseline.json) 2/8, [toy-01](toy-01/report-1.json) 8/8, [toy-02](toy-02/report-1.json) 8/8 sonuç verdi. İkinci provada ayrıca [128 bağımsız kontrol](toy-02/independent.json) geçti.

Üçüncü provada R3Core, R3Tune, R3Proof ve R3Flow sırasıyla entegrasyon, ölçüm, bağımsız karar ve kapanıştan sorumluydu. Zamanlar gerçek oda kayıtlarından özetlendi. Ham konuşma geçmişi arşivde yok.

| Aşama | Sürüm | BUILD | MEASURE | ACCEPT | CLOSE | Kümülatif test |
|---|---|---|---|---|---|---|
| 1 · ortak sayaç | [861742c](toy-03/stage-1) | 19.06.36 | 19.12.38 | 19.17.42 | 19.19.42 | [8/8](toy-03/report-1.json) |
| 2 · tarayıcı | [8a5a3a9](toy-03/stage-2) | 19.37.52 | 19.41.43 | 19.49.00 | 19.49.03 | [12/12](toy-03/report-2.json) |
| 3 · eşzamanlılık | [ec819b2](toy-03/stage-3) | 19.59.47 | 20.01.16 | 20.03.29 | 20.03.36 | [14/14](toy-03/report-3.json) |
| 4 · miktarla artırma | [423f717](toy-03/stage-4) | 20.06.11 | 20.08.13 | 20.10.12 | 20.10.24 | [24/24](toy-03/report-4.json) |

Son provada [entegre sürüm ölçümü](toy-03/checks/tune/stage4-measure/integrated/e2e_results.json), [bağımsız kabul](toy-03/checks/proof/stage4-423f717a83749b21c49ddb3bf67718aaae22682f/SUMMARY.md) ve kapanış aynı `423f717` sürümüne ait. Son aşamada 20 eşzamanlı istemciyle farklı artış miktarları da denendi.

Üst aşama yoklaması bir sonraki seviyenin uygulanıp uygulanmadığını kontrol eder. Geçerli seviyenin toplamına eklenmez. Aşama kapanışı için ayrı bir koordinatör kararı aranır.

### Hangi deneme hangi kararı değiştirdi?

1. [Ortak sayaç](toy-03/checks/tune/decision.json) için tek kilitle korunan sayaç ve ayrı aktör karşılaştırıldı. Aktör hiçbir eşleştirilmiş denemede p99 gecikmesini iyileştirmedi. Basit sayaç korundu.
2. [Sayfa yüklenirken gelen tıklama](toy-03/checks/tune/stage2-measure/PROTOCOL.md) artık ilk okumanın bitmesini beklemiyor. Sonradan gelen eski değer yeni sayacı ezemiyor. Gecikme eklenen Chromium deneyinde 8/8 senaryoda daha hızlıydı. [Medyan iyileşme 478 ms](toy-03/checks/tune/stage2-measure/decision.json). Bu değer yapay gecikme koşuluna özgü.
3. [Eşzamanlı istekler](toy-03/checks/tune/stage3-measure/backlog/decision.json) için sunucunun bekleme kuyruğu 5'ten 128'e çıkarıldı. `reserved_integrated_results.json` ara sürüm `5f29d70` ve 256 kapasiteli kuyruğa aittir. Son 128 ayarını [ec819b2 ölçümü](toy-03/checks/tune/stage3-measure/integrated/e2e_results.json) doğrular.
4. [Değişken miktarda artırma](toy-03/checks/tune/stage4-measure/decision.json) için okuma ve yazma sırasında kilidi bırakan aday eşzamanlı güncellemeleri kaybetti. Seçilen uygulama tek kilit içinde toplar ve sonucu döndürür.

### Prova ile güncel fabrika arasındaki fark

Prova [v3 tabanlı komutla](toy-03/factory) başladı. İlk aşamadan sonra alıcı etiketlerinin iletim biçimi düzeltildi. İkinci aşamada bağımsız kabulden kapanışa 2,65 saniye geçti. [v3.1](../factory/FACTORY.md) bu düzeltmeye ek olarak izleme penceresini 600'den 900 saniyeye çıkarır, kimlik ve oda bağını kontrol eder ve değişmeyen bileşenler için Git blob kimliğini kullanır. Bu provayı tüm v3.1 değişikliklerinin uçtan uca testi saymıyoruz.

## Kayıtları okuma

`checks/` içindeki betiklerde geçen `/home/lab/...` yolları konuktaki orijinal çalışma düzenine aittir. Ham günlükler, SQLite verileri, kopya çalışma ağaçları, oturum dosyaları ve ekran kayıtları hariç tutuldu. [Kaynak doğrulayıcı](../verify.py) arşiv içi tutarlılığı denetler. Kanıtların bağımsız imzasını veya oda mesajlarının özgünlüğünü doğrulayamaz.
