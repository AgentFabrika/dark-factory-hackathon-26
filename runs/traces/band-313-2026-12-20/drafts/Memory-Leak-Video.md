# Memory Leak · Why reject a build that passed 32 checks?

**Kurgu hedefi 3 dakika 40 saniye.** Bu bir çekim taslağı. İngilizce metindeki konuşmacılar öneri, sözler doğrudan alıntı değil. İkiniz de kamerada ve kendi sesinizle. Önce BAND'daki kararı gösterin. Uzun bir mimari tanıtımıyla başlamayın.

## 0:00–0:19 · Ata

İlk karede Ata. Ardından gerçek BAND odasındaki 4f057bde teslimi ile aynı revizyonun izole 32/32 sonucunu sırayla göster. Ekranda aynı kısa SHA kalsın. Gerçek REJECT kaydının üzerinde iki saniye bekle.

> Our software passed all thirty-two public checks. One of our agents rejected it anyway. We’re Ata and İrem from Memory Leak. We wanted to find out what it takes for a team of agents to catch a mistake and keep working without us.

## 0:19–0:44 · İrem

İrem kamerada. Sonra Exposure-Demo.mp4 dosyasının ilk sekiz saniyesini kullan. Gün, açık risk sayısı ve filtreye yaklaş.

> Imagine you manage a fleet of computers. Every morning you have more security problems than maintenance slots. If you patch one package today, something else has to wait. Some changes can share a slot. Others introduce new risks. Our service chooses a plan each day. The simulator adds up the risk left on the fleet over ninety days.

## 0:44–1:08 · Ata

Önceki provayı sadece kısa bir zaman çizgisiyle anlat. Görüntüyü “Earlier rehearsal” diye etiketle. Sonra 3.13'ün gerçek başlangıcına geç. Önceki odayı teslim odası olarak gösterme.

> In rehearsal, our coordinator stopped after a second repair request. A change arrived eleven minutes and forty-five seconds later. Nobody checked it. So we changed one rule before starting fresh. Once a repair starts, the team has to bring the replacement back for a new verdict. We gave the new team one assignment and stepped away.

## 1:08–1:43 · İrem

BAND Desktop veya konsolda oda başlığı, dört rol ve gerçek devir görünsün. NXFlow'un görevi ile karşılıklı @yanıtı ve NXCore'un tam revizyonunu okunacak kadar büyüt. Her karesini temsili bir çizime çevirmeden gerçek ekranı tut.

> Here’s the room. Flow gives out one stage at a time. Core builds the service, while Tune develops the planner and Proof writes its own checks from the brief. Watch Core hand over the exact revision. Tune measures that build. Proof can reject it. For Flow to close the stage, the measurement, the approval and the isolated tests all have to refer to that same revision.

## 1:43–2:21 · Ata

Gerçek kararda 68245ead → Git'te 640daac → BAND'da 4212f576 sırasını izle. Değişen tarih kontrolü ve ona eklenen regresyon testini göster. Son karede aynı son revizyonda BUILD, MEASURE, ACCEPT ve CLOSE. İkinci ret için elinde doğrulanmış 32/32 raporu yok.

> Stage four took five builds. On three of the four rejections, we could match the rejected revision to a perfect public test report. Look at how the service restores saved state. The next change checks the order of records and the dates in request history. The agents added regression tests too. Then they measured the replacement and reviewed it again. This fifth build is the one Flow closed. All four stages took about six and a half hours together.

## 2:21–2:44 · İrem

Exposure-Demo.mp4 içindeki yenileme, erişim reddi ve geri dönüşü göster. Gün 9'dan 10'a geçerken dur. Sonra tek bir sade altyazı kullan. “Stage 4 · 20 development pairs · 50.46% lower cumulative exposure vs our reference”.

> Here’s what they built. An operator can filter the fleet and refresh it as the day changes. Watch the fleet disappear when access fails. In twenty paired development trials, the final planner cut cumulative exposure by about half compared with our own implementation of the starting policy.

## 2:44–3:12 · Ata

Dört klasörün izole kontrol toplamlarını göster. Ardından “One new quarter · 88/90 days · incomplete” yazısını getir. Özel girdileri ve ham değerlendirme kayıtlarını kullanma.

> All four folders passed the public checks again from a clean clone. We then tried one new quarter with interrupted upgrades. The service completed eighty-eight days. The reference stopped after fifty-six. Neither reached the final audit. We counted the candidate quarter as zero. A diagnostic replay showed a plan request exceeding one second. We don’t know the judges’ score.

## 3:12–3:40 · İrem ve Ata

İrem kaynak kullanımını anlatırken ekranın altında “OpenCode Go · DeepSeek V4.1 Flash · 509.7M tokens incl. 97.6% cache reads” yazsın. Son cümle kamerada. Kapanışta gerçek Git geçmişi ve onaylı son SHA görünsün.

> **İrem** — All four agents used the same model. They can share blind spots. OpenCode counted about five hundred and ten million tokens, almost all cache reads. We used a subscription, so we can’t isolate a dollar cost for this run.

> **Ata** — We changed the rules between rehearsals. Inside this run, the agents changed the code. You can follow a rejected build all the way to its replacement in the room and in Git.

## Çekim listesi

- Ata, gerçek odada ödev, iki yönlü devir, ret ve son kapanışı ekran kaydına al. Eşleşen test özetlerini ve Git farkını aynı ölçekte kaydet. Odaya hiçbir şey yazma.
- İrem için önerim, iki kamera kaydını ses üstünden birleştirmek ve yalnızca tarih, SHA ve ölçüm etiketleri kullanmak. Sentetik oda görüntüsü, yapay konuşmacı veya temsili terminal kullanmayın.
- Bildirimleri kapatın. Kişisel yan menüyü, özel kimlikleri ve erişim bilgilerini kadraj dışında tutun. Ürün klibi sessizdir ve örnek verilerle çekildi. Şifre alanı maskelendi. BAND ekranı ayrıca kaydedilmeli.
- İngilizce altyazıyı, sayıların okunabilirliğini, özel verilerin görünmediğini ve toplam sürenin beş dakikayı aşmadığını tam dışa aktarımda kontrol edin. Jürinin bağlantıyı hesap izni istemeden açabildiğini sınayın.

[Etkinlik](https://luma.com/4fw5le2e) · [Katılımcı kılavuzu](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md)
