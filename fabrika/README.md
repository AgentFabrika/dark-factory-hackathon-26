# Fabrika · Run 08

[Canlı oynatıcı](https://fabrika.colak.sh/) · [İrem'in dalı ve yayın adımları](IREM.md) · [Önceki görünüm](https://fabrika.colak.sh/?rev=5b0f9e7fb3b1dd5aba408db67516cdddf289212c)

Bu sürüm, factory5’in Exposure koşusunu Git geçmişi ve aşama defterlerinden oynatır. BAND konuşma arşivi bu kaynakta bulunmuyor. Kaynak commit’i `05848bb`. 113 kayıt içinde 52 ajan commit’i var. 28 defter değişikliği bu commit’lerin alt kümesi.

## Paralel çalışma

[Çalışma alanları](https://fabrika.colak.sh/?agents=1#e=2&t=7530) · [Ajanlara görev dağılımı ve birleştirme](AGENTS.md) · [Fabrika modeli](FACTORY-MODEL.md) · [Ata ile Japan × Time yan yana](https://fabrika.colak.sh/?compare=lab-japan-time#e=9&t=8300)

## Deneme

`python3 build.py` ile tek dosyalık `out/index.html` üret. Gerekli yazı tipleri repoda. İnternet gerekmiyor. Paylaşılan notlar ve sürüm karşılaştırması için yayındaki adresi kullan.

- Soldaki araçlardan `P` kaydırma, `O` yörünge, `C` çeyrek tur, `T` tepeden bakış, `F` odak, `V` takip ve `R` başlangıç açısı. Sürükle veya WASD kullan. Shift ve sürükleme veya sağ tuş iki modu geçici olarak değiştirir. Q ve E döndürür. Tekerlek varsayılan modda eğimi ayarlar. Alt ve tekerlek imlece doğru yakınlaştırır. İki parmakla sıkıştırma ve ± düğmeleri de kullanılabilir.
- `L` ile yerleşimi aç. `Short routes` ile `Open centre` beş sabit noktada 120 atamayı sınar. Ölçüt birinci aşamadaki paket sayısıyla ağırlıklandırılmış çizgi uzunluğu. `Edit layout` ile binayı veya turuncu köşeyi sürükle. `My layout` bu tarayıcıda saklanır. Linki alan başka bir cihaz özel koordinatları almaz.
- Bina kendi son çıktısını ve mesaj geçmişini açar. Kutuda giriş, hedef ve varsa yanıt görünür. Jump to reply kayıt zamanını ve bütün istasyonları birlikte değiştirir. Story kısa olayları okunur tutar, uzun beklemeleri sıkıştırır. 1× kayıt saatini izler.
- Annotate, Place pin ile anı sabitler. Not adresi erişim anahtarı içerir. Sadece birlikte inceleyeceğiniz kişilerle paylaşın. İnceleme bağlantısını commit açıklamasına eklemeyin.
- Üst çubuktaki sürüm adından tek tıkla geç. `Compare` tam görünümleri aynı anda gösterir. `B` tuşunu veya `Hold B` düğmesini basılı tutunca ikinci görünüm gelir, bırakınca geri dönersin. `Use B` o görünümü devralır. Güncel oynatıcı aynı belgeyi korur. Eski açık bir sekmenin yeni oynatıcıyı bir kez yüklemesi gerekir.
- `Live reload` güncel dalı kendiliğinden değiştirir. Bir not yazarken, harita düzenlerken, karşılaştırırken ya da sabitlenmiş bir sürümdeyken otomatik geçiş yapmaz. Son 12 yayının başlığı ve değişiklikleri sürüm menüsünde. `Sources` verinin kaynağını, `Agent workspaces` ise bağımsız deneyleri gösterir.

## Bir paketin kanıt zinciri

| Aşama 1 · UTC | Kayıt | Ne doğrulanabiliyor |
|---|---|---|
| [02.17.48](https://fabrika.colak.sh/#e=9&c=9.3) | Builder · `3978722c` | Aynı sürüm iki ayrı denetime gidiyor. |
| [02.21.27](https://fabrika.colak.sh/#e=12) | Verifier · ACCEPT | Teknik şartname onaylandı. |
| [02.30.30](https://fabrika.colak.sh/#e=13) | Evaluator · PASS | İki onay tamamlandı. Optimizasyon teslimi açık kaldı. |
| [02.30.51](https://fabrika.colak.sh/#e=14) | Conductor · `eb93cd4d` | Defter beklenen teslimi açıkça kaydetti. |
| [02.59.03](https://fabrika.colak.sh/#e=16) | Optimizer · `818d8efe` | Son onaydan 28 dk 33 sn sonra `policy.py` teslim edildi. |
| [03.00.47](https://fabrika.colak.sh/#e=18) | Builder · `cf1e5c01` | Dosya aynı. Git nesnesi `017f8c9886`. Yeni sürüm kendi iki onayını bekliyor. |
| [03.16.31](https://fabrika.colak.sh/#e=21) | Evaluator · PASS | Ekibin ölçtüğü ortalama kayıp azalması default %52,4453 ve largest %61,5387. |
| [03.18.29](https://fabrika.colak.sh/#e=23) | Conductor · CLOSE | İki onay aynı sürüme bağlı. |

Bu süreler kayıtlar arasındaki farkı gösterir. Bekleme, hesaplama ve aktarım sürelerini ayrı ayrı ölçmek için ek kanıt gerekir. Raylar rol sözleşmelerinden seçilen ilişkileri, hareket de kayıtlar arasındaki ilerlemeyi gösterir. İkinci aşamada [eski sürümün geç yanıtı](https://fabrika.colak.sh/#e=42) yeni sürüme sayılmaz. Dördüncü aşamada [aynı sürümün tekrar duyurulması](https://fabrika.colak.sh/#e=104) denetim saatini sıfırlamaz.

## Gelecek fabrika çıktıları

Yeni bir koşu tasarlarken her iş için kullanıcının şu sorulara tek adımda cevap bulabilmesini hedefliyoruz.

- Amaç ne, istenen çıktı ve kabul ölçütü ne?
- Girdi hangi kayıttan ve hangi sürümden geldi? Kim işliyor, kim yanıt bekliyor?
- Ajan ne yazdı, hangi aracı hangi amaçla çağırdı, cevap neydi? Yalnızca kaydedilmiş beyan ve araç olaylarını göster. Niyet kaydı yoksa boşluğu koru.
- Süre bir tahmin mi, son tarih mi, kaydedilmiş iki zaman arasındaki fark mı? İşlem ve kuyruk ölçümlerini ayrı göster.
- Çıktı hangi dosyayı değiştirdi? Sonuç hangi paketi ve sürümü doğruluyor? Hangi kayıttan o ana dönebiliyoruz?

BAND geldiğinde özgün mesaj baytlarını ve varsa yanıt bağını kaynakta koru. Kayıt sırası ve aynı zamana düşen olaylar ayrı ayrı yeniden üretilebilmeli. Ham konuşmayı özel tut. Yayına açılacak alanlar için mevcut `build.py` seçimini genişlet. Özetleri özgün ajan metninden ayır. Bugünkü beş bina bu koşunun kadrosunu temsil ediyor. Farklı sayıda ajanı olan gerçek bir ikinci koşu geldiğinde yerleşimi o kayıtla sınayacağız.

## Sürümler

`fabrika-run8` Ata'nın ana görünümünü, `fabrika-irem` İrem'in görünümünü besliyor. `irem` kaynak arşividir. Görsel çalışmalar `fabrika-lab-` önekli dallarda. Her görünümün CSS değişiklikleri kendi dalındadır. Araştırma sonuçlarını ve kaynak arşivini görünüm dallarında güncelleme.

`sfub` üzerindeki kullanıcı zamanlayıcısı `fabrika-publisher.timer` dalların son halini tarar. Yayıncı kurulu derleyiciyi ve sabitlenmiş arşivi kullanır. Arayüz derleme ve sözdizimi denetiminden geçince `services-1` üzerinde görünümün işaretçisi değişir. Bu denetim tarayıcı testi yerine geçmez. Tasarım dalına yazabilenler aynı alan adında çalışan arayüz kodunu değiştirebilir. Yalnızca güvendiğiniz katkıcılara yazma erişimi verin.

Node ortamında Playwright varsa `node test-replay.cjs` ile çevrimdışı oyuncuyu, `ENGINE=firefox node test-replay.cjs https://fabrika.colak.sh/` ile yayımlanmış sürümü sınayabilirsin.
