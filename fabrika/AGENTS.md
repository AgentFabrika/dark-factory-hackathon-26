# Fabrika · paralel çalışma haritası

[Ajan alanlarını aç](https://fabrika.colak.sh/?agents=1#e=2&t=7530) · [Ana görünüm](https://fabrika.colak.sh/) · [Japon çizimiyle zaman ölçeğini karşılaştır](https://fabrika.colak.sh/?compare=lab-japan-time#e=9&t=8300) · [Eylem modeli](FACTORY-MODEL.md) · [İrem](IREM.md)

## Ata için

İşin tamamı aynı soruya hizmet ediyor. **İzleyici bir işin neden açıldığını, kimin ne yaptığını, kimin beklediğini ve sonucun neyi değiştirdiğini haritadan anlayabiliyor mu?** İlk sınama alanı Stage 1. Başarı örneği, Evaluator'ın önce ölçüm yöntemini tanımladığını, daha sonra belirli bir derlemeyi ölçtüğünü ayırt edebilmek.

1. Bakmak istediğin ana gel. Üst çubukta görünüm adından `Agent workspaces` sekmesine gir. `Copy brief` seçili zamanı ve kamerayı görevle birlikte kopyalar. Yeni sohbete yapıştır, kendi yönünü ekle. `Open` o alanın son yayımlanmış sürümünü açar.
2. Her satır ayrı bir git dalı ve çalışma dizini. `Same as Ata` iki dalın aynı arayüzü ürettiği anlamına gelir. Alanlar kendi başlarına çalışan sohbetler başlatmaz. Aynı dosyayı iki ajana aynı anda verme.
3. Ajan kendi dalına gönderdiğinde sitede son commit'in özeti görünür. `Compare` ve `B` ile aynı olayı iki sürümde incele. Notun bir başkasına görünmesi için aynı özel inceleme bağlantısını kullanın. `Copy brief` bu bağlantıyı içermez.
4. Beğendiğin sonucu ana sohbete **dal adı, commit ve korunmasını istediğin davranış** ile getir. Ana görünüm yalnızca seçilmiş değişiklikleri alır. Bir dalın yayınlanması birleştirme anlamına gelmez.

## Kimin alanı neresi?

Bağlantılar o alanın deneme sahnesini açar. Çalışma makinesinde `~/fabrika-work/<alan>/fabrika` dizinini kullan. Her satırın dalı `fabrika-lab-<alan>`. Aşağıdaki dosyalar `src/` altında.

| Alan | Dosyalar | Çözülmesi gereken soru | Kontrol |
|---|---|---|---|
| [tasks](https://fabrika.colak.sh/lab-tasks/#e=2&t=7530&r=4&c=2.4) | `operations.js`, `parcel.js` | Bu kutu niçin var? İçeriği, koşulu, alıcısı ve beklenen çıktı ne? | 20 dakikalık sınır ile 70 saniyelik kayıt farkı karışmasın. `Jump to reply` yanıtı açsın. |
| [story](https://fabrika.colak.sh/lab-story/#e=0) | `story.js` | Açılışta izleyici hedefi, ilk görevi ve ilk iş bölümünü anlayabiliyor mu? | [Baştan oynat](https://fabrika.colak.sh/lab-story/#play=run). Ardından belirli olaya doğrudan gir. Giriş sahnesi iki durumda da saati ele geçirmesin. |
| [trace](https://fabrika.colak.sh/lab-trace/#e=14&r=0) | `trace.js` | Ajanın gerçekten yazdığı satır, yaptığı değişiklik ve anlatıcının özeti nasıl ayrılıyor? | Defter kaydı ve Git değişikliği kaynağına gitsin. Kayıtta olmayan söz veya araç niyeti üretilmesin. |
| [motion](https://fabrika.colak.sh/lab-motion/#e=9&t=8300) | `motion.js` | Giriş, işlem, yanıt ve bekleme gözle ayırt edilebiliyor mu? | Kamera dönerken paket raydan kopmasın. Tekrar, duraklatma, arama ve azaltılmış hareketi dene. |
| [sound](https://fabrika.colak.sh/lab-sound/#e=98) | `sound.js` oluşturulabilir | Sese ihtiyaç var mı? Ölçümün geçmesi veya hataya dönüşmesi sesle daha kolay fark ediliyor mu? | Deney başlangıçta sessiz. Açıkça etkinleştirilirse bir olay bir kez duyulsun. Arka plan, B görünümü ve sarma sessiz kalsın. |
| [map](https://fabrika.colak.sh/lab-map/#e=9&t=8300&l=short) | `floor.js`, `plan.js`, `camera.js` | Aynı akış hangi yerleşimde daha anlaşılır? | Üstten ve çapraz bak. Bina ile rayı taşı. Birleştirme ölçütü görünürlük ve izlenebilirlik. Sadece rayın kısalması yeterli değil. |

**Ortak çekirdek** `app.js` ile kayıt ve saat, `flow.js` ile iş aralıkları ve yönleri, `desk.js` ve `versions.js` ile eşzamanlı karşılaştırma, `review.js` ile notlar, `workspaces.js` ile görev kartları. Bir deneme ortak bir davranış gerektirirse ihtiyacı ana sohbete somut bir örnekle getir. Görsel incelemeler ayrı dallarda kalır. Ana görünüm `fabrika-run8`, İrem'in görünümü `fabrika-irem`, kaynak arşivi `irem`.

## Deneyi yürüten ajan için

Bu bölüm yukarıdaki altı deney dalında çalışırken geçerlidir. Önce `git status -sb` ve `git branch --show-current` ile dalını kontrol et. Yerelde çalışma dizini yoksa aynı dalı ayrı bir dizine al. Kirli dizini sıfırlama. Kendi satırındaki dosyaları ve gerekiyorsa `style.css` içindeki `/* workspace <alan> */` işaretinin hemen altını kullan. CSS'i ilgili bileşene sınırla.

- Önce mevcut sahneyi aç, kullanıcının hangi davranışı değiştirmek istediğini belirle. Tek ölçülebilir farkı dene. Sistem sesini veya özel bir servisi varsayma.
- [Fabrika modeli](FACTORY-MODEL.md) gözlem ile iş kuralını ayırır. Koşu özelinde 113 kayıt, 44 aralık ve 28 defter değişikliği var. Bir cevap yalnızca kendi sürümüne bağlı. BAND'in tam metni burada yok. Ajan niyeti, alıntı veya araç çıktısı uydurma.
- `build.py` tüm `src/*.js` dosyalarını alfabetik sırada tek sayfaya alıyor. Kullanılabilir ortak veri ve seçimi tekrar üretme. Başlangıç noktaları `log[idx]`, `clock`, `cycle()`, `work`, `seat`, `parcel` ve `onScreen`. Karşılaştırmada birden fazla belge açık olabilir. Olay dinleyicisini iki kez kurma. Ortak yazı tipi, üç renk, klavye ve azaltılmış hareket tercihlerini koru.
- `python3 build.py` çalıştır. Playwright erişilebiliyorsa `node test-replay.cjs` ve `ENGINE=firefox node test-replay.cjs` kullan. sfub üzerinde Node bağımlılıkları için `/tmp/bilanco-qa/node_modules` varsa `NODE_PATH` olarak kullanılabilir. Ayrıca kendi satırının kontrolünü masaüstü ve dar ekranda dene. Eldeki test bir değişiklikle çelişirse neyi neden değiştirdiğini belirt.
- Yayın istendiğinde `git diff --check` ve `git diff --cached --stat` ile yalnızca kendi değişikliklerini denetle. Tek davranış için bir commit tercih et. Başlık `Fabrika: ` ile başlar. Gövdede `- ` ile başlayan en fazla dört kısa madde yaz. Bunlar **herkese açık**. Anahtar, özel inceleme bağlantısı, özel dosya yolu, ham konuşma ve gizli veri koyma.
- Yalnızca çalıştığın deney dalına normal push yap. Örneğin görev dalı için `git push origin HEAD:fabrika-lab-tasks`. Ana dala, diğer çalışma dizinlerine, veri arşivine, sunucuya ve yayın makinesine müdahale etme. Otomatik yayın sfub açıkken yaklaşık 25 saniye aralıkla dalları denetler. [Yayın manifestinde](https://fabrika.colak.sh/revision) `views["lab-tasks"][0].sha` veya kendi alanındaki eşdeğeri `git rev-parse HEAD` ile karşılaştır. Canlı sayfada asıl hareketi dene.

## Ana sohbete dönüş

Sonuçta alan, commit, tek cümlelik etki, canlı A/B bağlantısı, yapılan kontroller ve bilinen sorun yer alsın. Örneğin [paketleri aynı anda karşılaştır](https://fabrika.colak.sh/?compare=lab-tasks#e=2&t=7530&r=4&c=2.4). Sabit geçmiş görünümü için kendi adresine `?rev=<40 haneli sha>` ekle. Son 12 yayın tutulur.

Birleştirme sırasında ana sohbetteki ajan önce dalın ayrıldığı noktayı ve gerçek dosya farkını kontrol eder. Seçilmiş commit'leri güncel ana görünümde birlikte sınar. Her deney kendi dalında kalabilir. Başka denemeleri içeri çekmek veya dalları zorla güncellemek gerekmez. Paylaşılan bağlantıyı yeniden açıp aynı anın, kameranın, not hedefinin ve yanıt bağının korunduğunu doğrula.
