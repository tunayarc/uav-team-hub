---
name: teknofest-iha-sabit-kanat-kurallari
description: TÜBİTAK Uluslararası İHA Yarışması Sabit Kanat (2026 şartnamesi) zorunlu kuralları ve eleme, uçuş başarısızlığı veya puan kaybı doğuran maddeler. Tasarım, PSR, video, teknik kontrol ve görev uçuşu uygunluk kontrolünde kullan.
---

# TÜBİTAK Uluslararası İHA Yarışması, Sabit Kanat: Zorunlu Kurallar ve Cezalar

Bu skill, ODTÜ KKK IEEE TEKNOFEST İHA Takımı için 2026 İHA Yarışmaları Şartnamesi (V7, 06.09.2026) ile PSR ve Video kılavuzlarından derlenmiş **uyulmazsa sonuç doğuran** kuralların referansıdır.

## Ne zaman kullanılır

- Bir tasarım kararının (airframe, avionics, payload, kutu, yazılım) şartnameye uyup uymadığı sorulduğunda.
- PSR, Hazırlık ve Görev Videosu veya teknik kontrol hazırlığı için kontrol listesi istendiğinde.
- Bir hatanın sonucunun ne olacağı (eleme mi, uçuş başarısız mı, puan kesintisi mi) sorulduğunda.
- Puan formülündeki ceza ve katsayıların etkisi tartışıldığında.

## Kullanım kuralları

- Cevaplar Türkçe, mühendislik terimleri İngilizce (failsafe, telemetry, companion computer gibi) verilir.
- Her kural için **sonuç etiketi** ve **kaynak** birlikte söylenir.
- **Tek yetkili kaynak şartnamenin kendisidir** (`docs/rules/2026/2026_IHA_Yarismalari_Sartnamesi_TR_V7.pdf`). Bu skill kuralı bulmaya yarar; şartnameyle çelişirse şartname geçerlidir. Yalnızca [Video K.] veya [PSR K.] ile gösterilen maddeler şartnamede yoktur.
- Kaynak biçimi: [Ş s.X] şartname sayfa numarası; [PSR K.] PSR Hazırlama Kılavuzu; [Video K.] Video Hazırlama Kılavuzu; [THK] THK eğitim kılavuzu.
- **2027 uyarısı:** Bu içerik 2026 şartnamesine dayanır. Yeni şartname çıkınca özellikle ağırlık sınırı, puan formülleri, hedef tanımları, süreler ve takvim yeniden kontrol edilmeli; cevapta bu uyarı gerekiyorsa hatırlatılır.
- Şartnamede açık olmayan veya yoruma açık durumlarda (örneğin learning-based bir sistemin yarışma sırasında kendini güncellemesi "yazılım değişikliği" sayılır mı?) kesin hüküm verilmez; DDK'ya yazılı soru sorulması önerilir. Soru kanalı: şartnamenin İletişim bölümündeki TÜBİTAK İHA e-posta adresi (taranmış kopyada iha@tubitak.gov.tr olarak okunuyor, kullanmadan önce doğrulanmalı) ve yarışmanın Google Groups sayfası. [Ş s.81]
- Bu kategori **Savaşan İHA değildir**. Savaşan İHA (12 kg, VTOL serbest, kilitlenme ve kamikaze) kuralları burada geçerli değildir; karıştırılmamalı.

## Sonuç etiketleri (şiddet sırasıyla)

Bu etiketler bu skill'in sınıflandırmasıdır; şartnamede böyle bir liste yoktur.

| Etiket | Anlamı |
|---|---|
| **ELEME** | Takım yarışmadan elenir; çoğu durumda itiraz hakkı yoktur. |
| **UÇAMAZ** | Araç teknik veya emniyet kontrolünü geçemez, uçuşa izin verilmez (sorun giderilip tekrar kontrole girilebilir). |
| **UÇUŞ HAKKI KAYBI** | O uçuş hakkı yanar (toplam 4 uçuş hakkından biri). |
| **UÇUŞ BAŞARISIZ** | Uçuş yapılmış sayılır ama başarısızdır, o uçuştan puan gelmez. |
| **ŞART** | Açıkça zorunlu tutulan kural; sonucu şartnamede ayrıca yazmıyorsa teknik kontrolde uçuş izni riskine yol açar. |
| **GÖREV ZİNCİRİ** | Görev 1 başarısızsa Görev 2 denenemez; Görev 2 başarısızsa derece ödülü yok. |
| **PUAN KAYBI** | Belirli bir kriterden 0 puan veya katsayı düşüşü. |
| **CEZA** | Toplam puandan doğrudan kesinti. |

---

## 1. Takım ve başvuru

- **ELEME:** Bir kişi, kategori fark etmeksizin Uluslararası ve Liseler Arası İHA Yarışmaları genelinde yalnızca bir takımda olabilir; aksi hâlde kişinin bulunduğu bütün takımlar elenir. [Ş s.11]
- **ELEME:** Öğrenciler ile danışman arasında birinci derece yakınlık veya çıkar ilişkisi/çatışması tespit edilirse takım elenir. [Ş s.11]
- **ELEME:** Başvuru tarihinde üyelerin (danışman hariç) öğrenci olması zorunludur. [Ş s.12]
- **Kural:** Takım üyesi yarışma haftasında başka bir takıma pilotluk yapamaz. [Ş s.12]
- **Kural:** Takım 5–10 kişi (sorumlu ve danışman dahil); bir Takım Sorumlusu (üniversite öğrencisi) zorunlu; en fazla bir danışman, kaydı başvuruda yapılmalı. Karma takımda lise öğrencisi sayısı toplamın yarısından az olmalı. [Ş s.11–12]
- **Kural:** Takım adı en fazla 20 karakter. 5 Haziran'dan (2026) sonra üye değişikliği yapılamaz. [Ş s.12, s.14]
- **ELEME:** Takım bilgileri, lisans, izin veya resmi belgelerde gerçeğe aykırı veya yanıltıcı beyan. [Ş s.61]

## 2. Proje Sunum Raporu (PSR)

- **ELEME:** Baraj puanının altında kalan takım elenir. Baraj puanının en fazla 25 puan altındaysa 3 takvim günü içinde yalnızca başvuru sistemi üzerinden itiraz edilebilir; ikinci itiraz yok. [Ş s.15]
- **ELEME (itirazsız):** Başka takımlara ait görev bilgisi, tasarım görseli gibi takıma özgü olmayan unsur (intihal, kopya) veya **yapay zekâ kullanımı** tespit edilirse rapor değerlendirilmez ve takım elenir. [Ş s.15; PSR K.]
- **Yüklenemez:** TEKNOFEST kapakları ve ekler dahil 17 sayfadan uzun rapor sisteme kabul edilmez. Şablon kapakları silinmez; takımın kendi kapağı 1 sayfa sayılır. [Ş s.15; PSR K.]
- **PUAN KAYBI (Rapor düzeni, 5 puan):** Şablon formatı değiştirilmez; Arial 11 punto, 1,15 satır aralığı (tablo ve formüller dahil); A4 dikey (iş akışı ve devre şeması sayfaları yatay olabilir); üst 3 cm, diğer kenarlar 2,5 cm; iki yana yaslı; ardışık sayfa numarası; alt bilgide takım adı ve sayfa numarası; kaynaklar belirtilmeli; şekiller büyütmeden okunabilmeli; PDF olarak yüklenmeli. [PSR K.]
- **PUAN KAYBI (Performans parametreleri, 10 puan):** Hazır programla elde edilen görsellere açıklayıcı metin eklenmezse bu kriterden **puan alınmaz**. [PSR K.]
- **PUAN KAYBI (Elektrik-elektronik, 15 puan):** Bağlantılar okunaklı bir devre şemasıyla gösterilmeli; hazır şema, tablo ve görsel kullanılmamalı, içerik takımın kendi çalışması olmalı. Sigorta ve akım kesici gibi korumalar anlatılmalı. [PSR K.]
- **Kural:** Takım üyelerinin isim ve fotoğrafı rapora konmaz. Yazılım bölümünde belirtilen otonomi seviyesi, yarışmada uçulacak seviyeyle uyumlu olmalı. [PSR K.]

PSR puan dağılımı: Takım organizasyonu 5, Zaman çizelgesi 5, Konfigürasyon ve yenilikçi tasarım 10, Malzeme-gövde-üretim 15, Görev mekanizması 10, Elektrik-elektronik ve güç 15, Yazılım ve kontrol 10, Performans parametreleri 10, Görsel tasarım (üç görünüş + perspektif + ölçülü teknik çizimler, kutu dahil) 10, Maliyet ve bütçe 5, Rapor düzeni 5. Toplam 100. [PSR K.]

## 3. Hazırlık ve Görev Videosu

- **ELEME:** PSR barajını geçen takım video linkini takvimdeki tarihlerde sisteme eklemezse elenir. Linkin çalıştığını kontrol etmek takımın sorumluluğu; mazeret kabul edilmez. Video herkese açık bir platformda olmalı. [Ş s.15, s.18; Video K.]
- **ELEME (0 puan):** Uçuş bölümünde araç figure-eight (∞) manevrasını tamamlamazsa, kararsız uçarsa, inişte kırım olursa veya kalkış, manevra ve iniş açıkça görülmezse diğer bölümler puanlanmaz ve takım elenir. [Ş s.16–17] Tur sayısı (**2 tam tur**) yalnızca kılavuzdadır. [Video K.]
- **ELEME:** Uçuş bölümünde (kalkış, uçuş, görev icrası, iniş) kesme ve kırpma yapılamaz; görüntüler doğal ve gerçek olmalı. [Ş s.16; Video K.]
- **Değerlendirilmez:** Uçuş bölümü ekranı üçe bölünmeli: hava aracı uçuş videosu, pilotun eş zamanlı **geniş açı** görüntüsü (yüzü, eli ve parmak hareketleri net) ve ground station'ın harici kamera değil doğrudan **screen recording**'i. Uymayan videolar değerlendirilmez. [Ş s.17; Video K.]
- **ELEME:** Kurallara göre hazırlanmamış video başarısız sayılır ve takım elenir. [Ş s.19]
- **ELEME (itirazsız):** Videoda intihal, kopya veya yapay zekâ kullanımı. [Ş s.19]
- **ELEME:** Videoda gösterilenden farklı bir görev mekanizmasıyla teknik kontrole gelen takım elenir. [Video K.]
- **PUAN KAYBI (süre):** Uçuş bölümü en fazla 5 dk, Hazırlık/Bilgilendirme en fazla 15 dk, toplam en fazla 20 dk. Sınırı aşan kısımlar değerlendirilmez. [Ş s.16; Video K.]
- **PUAN KAYBI (Video düzeni, 5 puan):** MP4, HD, yüksek ışıklı ortam; müzik ve görsel efekt yok; Türkçe; anlaşılır ses. Bilgilendirme bölümünde takım adı sağ üstte, alt başlık sol altta olmalı. Bir başlığın içeriği başka başlık altında anlatılırsa puanlanmaz. Videonun başında takım bilgi tablosu (takım adı, başvuru ID, takım yapısı, araç türü, üniversite, il, takım sorumlusu) yer almalı. [Video K.]
- **Kural:** Uçuş sırasında anlık anlatımı pilot veya sorumlu bir öğrenci yapar; danışman yapamaz. [Ş s.16; Video K.]
- **Kural (değişiklik sınırı):** PSR'deki tasarım videoya kadar değiştirilebilir, ama ana boyutlar, yapısal veya avionics özellikler **%15'ten fazla** değişemez (örneğin 100 cm kanat en fazla 115 cm olabilir). Propulsion system'de radikal değişiklik yapılamaz. Değişiklikler PSR çizimleriyle karşılaştırılıp gerekçesiyle anlatılmalı. [Video K. s.9; şartnamede %15 sınırı yok, s.18 yalnızca değişikliklerin videoda açıklanmasını ister]
- **Kural:** TÜBİTAK desteği alan takım, destekle alınan malzemeleri videoda araç üzerinde göstermek zorundadır; elenen takımdan destek iadesi istenebilir. [Ş s.18]

Video puanında uçuş bölümü 15 puandır: kararlılık 7, otonomi 8 (otonom kalkış 2, otonom uçuş 4, otonom iniş 2). Tamamen manuel uçuş otonomi puanı alamaz. [Video K.]

## 4. Hava aracı teknik kısıtları

- **ELEME:** Tasarım, boyutlandırma ve üretim takıma ait olmalı; hazır alınmış veya kopya tasarım araç elenir. [Ş s.26, s.34]
- **Kategori dışı:** Yalnızca sabit kanat. **VTOL (DİKY) bu kategoriye giremez**, yalnızca Serbest Görev kategorisine başvurabilir. [Ş s.26, s.33]
- **ELEME (s.61 üzerinden):** Toplam kalkış ağırlığı **yükler dahil 4 kg**'ı geçemez; tam 4000 g serbesttir. s.26 ve s.34 sonucu yazmaz; şartnameye uymayan araçla yarışmaya katılan takım elenir. İki yük takımı beyan edilirse sınır en ağır takım için de geçerlidir. [Ş s.26, s.34, s.61; s.27, s.40]
- **UÇAMAZ:** RC sistemi **end-to-end encrypted** olmalı ve sinyal kaybında en fazla **5 saniyede** otomatik failsafe'e geçmeli; ikisi de emniyet kontrolünün maddesidir. [Ş s.31–32, s.34]
- **ŞART:** Telemetry end-to-end encrypted olmalı; telemetry ve video link testleri yarışma alanına gelmeden yapılmalı. Telemetry'nin yol açtığı her sorumluluk takıma aittir. [Ş s.35]
- **UÇAMAZ:** Harici akım kesici kullanmadan, kolay erişilir yerde, gücü **en fazla 2 saniyede** kesen entegre bir Power On/Off anahtarı olmalı ve teknik kontrolde gösterilmeli. Anahtarın entegrasyonu videoda anlatılmalı. [Ş s.34–35]
- **ŞART:** Motor arm/disarm kumandadaki **stick hareketleriyle** yapılmalı. [Ş s.32–33]
- **ŞART:** Image processing için companion computer'a entegre **tek bir kamera**; alanı görüntülemek için ikinci kamera kesinlikle yasak. Bu sayfa sonucu yazmaz; s.61 üzerinden eleme riski vardır. [Ş s.39, s.61]
- **ELEME:** Başka bir İHA'nın uçuş kontrolünü, haberleşmesini, GNSS alımını veya sensörlerini bozan yayın, jamming, GPS spoofing veya frekans müdahalesi, tespit edildiği anda eleme sebebidir. [Ş s.34]

### Failsafe (radyo arıza emniyet sistemi)

- **UÇAMAZ:** Tanımı ve teknik özellikleri açıkça belirtilmiş bir failsafe modu zorunludur; kontrolü geçemeyen araç uçamaz, başka gerekçe kabul edilmez. [Ş s.31–32]
- Test yerde, radyo vericisi kapatılarak yapılır. Sabit kanatta failsafe devreye girince şu konfigürasyon seçilmeli: **gaz kesik, tam yukarı irtifa (elevator), tam sağ dümen, tam sağ eleron, flaplar tam aşağı.** [Ş s.33]
- Bu yüzeylerden biri yoksa, hakemin aracın istenen failsafe fonksiyonunu yapabildiğine ikna olması gerekir; olmazsa araç uçamaz. [Ş s.33]

## 5. Teknik kontrol ve uçuş emniyeti

- **YARIŞAMAZ:** Yarışmanın ilk günü alanda kayıt yaptırmayan takım yarışamaz. Takım Sorumlusu kayıt dahil tüm süreç boyunca alanda bulunmalı. [Ş s.22]
- **Kural:** Danışman teknik kontrol çadırına, mülakat çadırına ve uçuş alanına alınmaz; pilot olamaz; kurulum ve hazırlıkta yardım edemez. [Ş s.22–23, s.29]
- **ŞART:** Araç, PSR ve videoda tanımlanan araçla aynı olmalı. Uçuşta taşınacak bütün ekipmanla, **pervaneler sökülü**, bütün parça ve bağlantı mekanizmalarıyla gelinir. Yedek piller aynı kapasite, model ve ağırlıkta olmalı. Onaylanan pillerin alanda değişimi ve şarjı serbest. [Ş s.31]
- **UÇAMAZ (emniyet kontrolü):** Kontrol edilenler: PSR teknik çizimleriyle uyum; yapısal, elektriksel, mekanik ve itki güvenilirliği; bileşenlerin emniyetli montajı; bağlantıların emniyet teli, sıvı yapıştırıcı ve/veya somunla kopmaya karşı sabitlenmesi; pervane bütünlüğü ve dönüş yönü uyumu; yeterli kalınlıkta kablo ve konnektör; yeterli RC menzili; RC şifrelemesi; sinyal kaybında otomatik failsafe; kontrol mekanizmalarının yeterliliği. [Ş s.32]
- **ŞART (Türkiye'den katılan takımlar için yazılmış; KKTC takımı için DDK'ya sorulmalı):** SHGM üzerinden sportif/amatör pilot ve İHA kaydı yapılmalı; kayıt numarası ön kayıt sistemine girilmeli ve teknik kontrolde ibraz edilmeli. [Ş s.23]
- **Alana alınmaz:** Pilot öğrenci bir takım üyesi olmalı; teknik kontrolde belgesi uygun bulunup yaka kartı işaretlenmeyen pilot uçuş alanına giremez. [Ş s.23–24]
- **ELEME:** Uçuş hakemlerinin onayı olmadan araca güç vermek. [Ş s.35]
- **ELEME:** Yarışma sürecinde DDK ve/veya uçuş hakemi onayı olmadan **donanım veya yazılım değişikliği**. [Ş s.61]
- **ELEME:** Teknik kontrolden sonra farklı **motor, pervane veya ESC** kullanıldığı tespit edilirse; yalnızca batarya değiştirilebilir. "Farklı" sözcüğü aynı model yedeği açıkça kapsamaz: hakeme sorulmalı. [Ş s.27]
- **ŞART:** Araç her iki görevden önce tartılır; kaza ve kırım dışında ağırlığı ve itki sistemini etkileyen bileşen değiştirilemez. [Ş s.31, s.41]
- **ELEME:** Yetkisiz alanlarda motor çalıştırmak veya uçuş denemesi yapmak; başka takımların uçuşunu veya sistemlerini doğrudan ya da dolaylı sabote etmek. [Ş s.61]
- **UÇAMAZ:** Kırım veya hasar sonrası detaylı teknik kontrol zorunlu; geçemeyen araç uçamaz. Güvenlik gerekçesiyle izin verilmeyen veya iptal edilen uçuşa itiraz edilemez. [Ş s.31, s.35]
- **Kural:** Uçuş sırasında TÜBİTAK baretleri giyilmeli. Uçuş alanına takım başına en fazla 4 üye girebilir. [Ş s.27, s.35]

## 6. Kurulum ve hazırlık süreleri (iki görevde de aynı)

- **ŞART:** Araç uçuş alanına montajsız ve kutuya yerleştirilmiş gelir; boyut ve ağırlık kontrolünden sonra yeniden kutuya konur. Kutuda yer varsa pervaneler takılı olabilir. [Ş s.26]
- **UÇUŞ HAKKI KAYBI:** Kurulum en fazla **8 dakika**. Hakemin "başla" demesiyle başlar, pilotun "hazırız" demesiyle biter; montaj, yüklerin takılması ve güç bağlantıları dahil. [Ş s.29]
- **Kural:** Kutudaki araçta hiçbir güç sistemi önceden açık olmamalı. [Ş s.29]
- **Süre sınırı:** Uçuşa hazırlık (GPS fix, arm vb.) en fazla **8 dakika**; aşılırsa ne olacağı yazmaz. [Ş s.29]
- **Kural:** Kurulumda en fazla 3 üye çalışır; ek olarak bir üye ground station'ı hazırlayabilir. [Ş s.29]
- **PUAN KAYBI:** Hazırlık sırasında güç verme ve kesme dışındaki **her ek müdahalenin süresi + 10 saniye**, kurulum süresine eklenir. Kurulum ve hazırlıktan sonra ek hazırlık yapılamaz. [Ş s.29–30]

## 7. Yarışma alanı ve uçuş genel kuralları

- Uçuş alanı 200 m × 300 m; uçuşa yasak veya tampon bölge yok; iki direk arası 150 m planlanıyor; hedef tarama alanı 30 m × 100 m. [Ş s.22, s.26]
- **Sınır:** Yere temas etmemek kaydıyla alt irtifa sınırı yok; üst sınır **120 m AGL**. [Ş s.23, s.27]
- İki görev için toplam **en fazla 4 uçuş hakkı**; her görevde en yüksek puanlı uçuş sayılır; uçuş sırasına uymak zorunlu. [Ş s.26]
- Rüzgâr 25 km/h'yi aşarsa hakemler yarışmayı durdurabilir. [Ş s.23]
- **UÇUŞ İPTALİ:** Hakem güvenlik tehlikesi görürse uçuşu durdurur ve araç failsafe ile güvenli inmeye zorlanır. Uçuş paterninden aşırı sapan, kontrolsüz seyreden uçuş iptal edilebilir. [Ş s.23, s.31]
- **UÇUŞ BAŞARISIZ:** Başlangıç/bitiş çizgisi geçildikten sonra inişte kırım. İniş sonrası hardware bütünlüğü korunmalı; yalnızca **pervane kırılmasına** izin verilir. [Ş s.31, s.37]
- **ŞART:** Image processing'de hedefin **labeled** görüntüsünü ground station'da hakemlere anlık kanıtlamak tamamen takımın sorumluluğundadır. [Ş s.23]

## 8. Görev 1: figure-eight (yüksüz)

- Rota: kalkış çizgisinden kalk, doğrudan direk 2'ye git, direk 2'yi dışarıdan alarak iki direk arasında art arda **2 tur ∞**, ardından direk 2'nin arkasından dönüp başlangıç/bitiş çizgisinden geç. [Ş s.38]
- **GÖREV ZİNCİRİ:** Otonomi ve hız gibi diğer şartlar sağlansa bile manevrayı yapamayan takım Görev 1'den **0 puan** alır ve **Görev 2'yi deneyemez**. [Ş s.30, s.36]
- **UÇUŞ BAŞARISIZ:** Görev 1 uçuş süresi en fazla **5 dakika**. Süre çizgiden hareketle başlar, görev sonrası çizgiyi geçince durur. [Ş s.29, s.37]
- **CEZA:** Direği içeriden alma (dışından dönmeme) **−10 puan**; **ikinci kez** içeriden alma **uçuş başarısız**. [Ş s.30]
- Puan yüksüz ağırlık üzerinden hesaplanır. İniş, direk 1 ile direk 2 arasında uygun bir yere yapılabilir. [Ş s.36–37]

## 9. Görev 2: hedef tespiti ve payload drop

### Yükler

- **ŞART:** **İki yük** taşımak zorunlu. Yükler renk dışında ağırlık ve diğer özellikler bakımından **aynı** olmalı. [Ş s.27]
- **Renk:** 4 m × 4 m **mavi** hedefe dışı **kırmızı** boyalı yük; 2 m × 2 m **kırmızı** hedefe dışı **mavi** boyalı yük. [Ş s.9, s.39]
- **Yasak:** Yüke işaret, şerit, karekod veya aktif ya da pasif **hiçbir elektronik bileşen** eklenemez. Paraşüt gibi doğrudan kontrol sağlamayan sistemler eklenebilir ama **yükle aynı renkte** olmalı. [Ş s.27]
- **PUAN KAYBI:** Yere düşünce **parçalanan** yük için mesafe ölçülmez ve isabetli düşse bile hedef isabet puanı verilmez. [Ş s.27]
- **UÇUŞ GEÇERSİZ:** İki farklı yük denemesi yapılabilir (örneğin 800 g ve 1200 g). Ağırlıklar ve kullanılacak bütün bileşenler teknik kontrolde bildirilmeli; **bildirilmeyen yükle** yapılan uçuş geçersizdir. [Ş s.27, s.40]

### Uçuş

- **ŞART:** Hedef tespiti **direk 2 dışarıdan alındıktan sonra** yapılmalı. [Ş s.40]
- **PUAN KAYBI:** Hedefin image processing ile tespit edildiği ground station üzerinden hakemlere kanıtlanmalı. **Image processing yapılmadan** isabet sağlansa bile hedef isabet puanı verilmez. Uçuş logu istenmez. [Ş s.39]
- **ŞART:** Sabit kanat aracı, aynı alandaki döner kanat hedeflerini (**altıgen, üçgen**) algılamamalı. [Ş s.28, s.39]
- **UÇUŞ BAŞARISIZ:** Görev 2 uçuş süresi en fazla **10 dakika**. [Ş s.29, s.40]
- **ŞART:** Görev 1'deki motor ve pervane kullanılmalı. Araç her iki görevden önce tartılır; yarışma boyunca ulaşılan **en yüksek ağırlık** hesaba girer. Kalkış yönü için uçuş hakeminin onayı alınmalı. [Ş s.41]
- Hedefler her Görev 2 uçuşu öncesinde 30 m × 100 m tarama alanına rastgele konur, dönüş alanlarına yakın konmaz. Image processing alt irtifa sınırı olmadan havadan veya yerden yapılabilir. [Ş s.28, s.39]

### Mesafe ölçümü

- Mesafe, yükün düştüğü değil **en son durduğu** yer ile hedef merkezi arasında ölçülür. [Ş s.28]
- **PUAN KAYBI:** Sabit kanatta en fazla **20 m**'ye kadar ölçülür; daha uzağa düşen yük o isabet kriterinden **0 puan** alır. [Ş s.28]
- **GÖREV ZİNCİRİ:** Görev 2'yi başaramayan takım derece ödülü alamaz. [Ş s.36, s.73]

## 10. Muhafaza kutusu (storage box)

- **ŞART:** Kutu **silindirik** olmalı ve kesiti **daire** olmalı, elips olamaz. Boyut ve üretim yöntemi serbest. [Ş s.28]
- **ŞART:** Kutu tamamen kapalı, sağlam, taşımada hasar almayacak ve şekil değiştirmeyecek nitelikte olmalı; tek kişinin taşıyabileceği boyut ve ağırlıkta olmalı. [Ş s.28]
- **ŞART:** Ground station ve kumanda hariç, **yükler dahil** bütün araç bileşenleri kutuda olmalı. Kutudan dışarı taşan veya sarkan parça olmamalı. [Ş s.28–29]
- **CEZA:** Kutuda olmayan malzemenin sonradan araca eklendiği görülürse toplam puandan **0–5 ceza**; parça başına değil, centilmenlik dışı davranışla aynı "Ceza 1" içinde. [Ş s.28–29, s.63]
- Hacim en dış ölçülerden hesaplanır; kulp ve tutma sapı hacme katılmaz. Montaj aletlerinin (pense, tornavida, bant) kutuda olması gerekmez. [Ş s.29]

## 11. Puanlama ve cezalar

Genel tablo (Sabit Kanat): Video 10 + Görev 1 30 + Görev 2 70 = **110**. Ceza 1 (0–5): centilmenlik dışı davranış ve kutuda olmayan malzeme. Ceza 2 (0–10): direği içeriden alma. [Ş s.61]

Görev formülleri [Ş s.62]:

$$
P_{G1} = c\left[6\frac{Vol_{min}}{Vol_{tk}} + 6\frac{t_{min,haz}}{t_{tk,haz}} + 6\frac{W_{0,min}}{W_{0,tk}} + 12\frac{t_{min,uçuş}}{t_{tk,uçuş}}\right] - Ceza
$$

$$
P_{G2} = c\left[4\frac{Vol_{min}}{Vol_{tk}} + 4\frac{t_{min,haz}}{t_{tk,haz}} + 4\frac{W_{0,min}}{W_{0,tk}} + 20\frac{W_{yük,tk}}{W_{yük,max}} + 10\frac{d_{4x4,min}}{d_{4x4,tk}} + 20\frac{d_{2x2,min}}{d_{2x2,tk}} + 8\frac{t_{min,uçuş}}{t_{tk,uçuş}}\right] - Ceza
$$

- **Otonomi katsayısı c:** otonom kalkış, uçuş ve iniş için **1**; manuel kalkış ve/veya manuel iniş, otonom uçuş için **0,7**. Tamamen manuel uçuş için bu kategoride katsayı yazmaz (0,5 yalnızca Liseler Arası, s.30). Görev puanının tamamını çarptığı için manuel kalkış veya iniş en fazla yaklaşık **30 puan** kaybettirir; tek başına en büyük kayıp kalemidir. [Ş s.30, s.62]
- min değerler o kriterde tüm takımların en iyisidir; puanlar rakiplere bağlıdır. En iyiden k kat kötü olan takım o terimin ağırlığının 1/k'sını alır.
- **CEZA (0–5):** Centilmenlik dışı davranış; ısrarı hâlinde DDK kararıyla eleme veya alandan uzaklaştırma. Hakemleri etkilemeye veya yanlış yönlendirmeye yönelik söz ve eylemler yasaktır. [Ş s.60–61]
- **ELENEBİLİR:** Yetkililere, hakemlere, görevlilere veya THK pilotlarına sözlü ya da fiili müdahale. Agresif veya kaba davranış (çevrimiçi dahil) ihraçla ve en az 1 yıl men cezasıyla sonuçlanabilir. [Ş s.24, s.80]

## 12. Ödül koşulları

- Derece: 1. 250.000 TL, 2. 200.000 TL, 3. 175.000 TL (danışmana ayrıca 20/15/12 bin TL); birinciye TUSAŞ Özel Ödülü 100.000 TL. [Ş s.73–74]
- Performans ödülü (55 puan ve üzeri, puan × 750 TL) yalnızca **TÜBİTAK desteği almadan** katılan ve derece alamayan finalistlere verilir. [Ş s.73]
- Ödül için bireysel vadesiz TL hesabına ait, T.C. kimlik numarasıyla uyumlu IBAN gerekir; ön ödemeli kart (Tosla, Paycell, İninal) IBAN'ları kabul edilmez. [Ş s.74]

## 13. Test uçuşları (yarışma öncesi) ve yaptırım doğuran davranışlar

- **ŞART:** Takımda SHGM kaydı yapılmış bir İHA pilotu olmalı. [Ş s.80]
- Yalnızca serbest (yeşil) bölgelerde, gün doğumu ile gün batımı arasında, en az 2 km görüşte uçulur; araç pilotun görüşünde ve yatayda en fazla 500 m uzakta, en fazla 120 m AGL, insan ve yapılardan en az 50 m uzakta olmalı. Mülki idarenin uçuş yasağı her testten önce kontrol edilmeli; üçüncü kişilere verilen zarardan İHA sahibi sorumludur. [Ş s.80]
- **DDK YAPTIRIMI** (her türlü yaptırım mümkün) [Ş s.81]:
  - Aracı ilk kez yarışmada denemek.
  - Önemli değişiklik sonrası test etmeden alana gelmek.
  - Çadır gibi kapalı alanda pervaneli motor çalıştırmak.
  - Başka takım görev uçuşundayken yakında deneme uçuşu yaparak sinyal karışması riski yaratmak.
  - Pervaneleri dönerken yere düşmüş araca zorunlu olmadıkça elle müdahale etmek.
  - Sınır dışına çıkan ve hakemin iniş emri verdiği araca zamanında müdahale etmemek.
  - Kırım sonrası teknik kontrole girmeden ikinci uçuşa çıkmak.

## 14. THK pilot eğitimi

- PSR'de başarılı olan takım pilotları için THK İnönü'de R/C manuel uçuş eğitimi verilir (2026'da Uluslararası etapları Temmuz–Ağustos). [THK]
- **HAK KAYBI:** Gerekli belgeler sisteme yüklenmez ve imzalı asılları eğitim başlangıcında elden teslim edilmezse pilot eğitim hakkını kaybeder. Belgeler: mavi kalemle doldurulmuş ve takım sorumlusu ile pilot tarafından imzalanmış Eğitim Taahhütnamesi, güncel vesikalık fotoğraf, T.C. kimlik kartı fotokopisi, öğrenci belgesi. Pilot 18 yaşından küçükse Liseler Arası belgeleri gerekir. [THK]

---

## Hızlı kontrol listesi (teknik kontrol ve görev günü)

| Madde | Sonuç | Kaynak |
|---|---|---|
| En ağır yük takımıyla kalkış ağırlığı ≤ 4 kg | ELEME (s.61) | Ş s.26, s.34, s.61 |
| Tasarım ve üretim takıma ait, hazır veya kopya değil | ELEME | Ş s.26, s.34 |
| Sabit kanat, VTOL değil | Kategori dışı | Ş s.26, s.33 |
| E2E encrypted RC, ≤5 s'de failsafe | UÇAMAZ | Ş s.34 |
| E2E encrypted telemetry, önceden test edilmiş | ŞART | Ş s.35 |
| Entegre Power On/Off, ≤2 s'de keser | UÇAMAZ | Ş s.34–35 |
| Failsafe: gaz kesik, tam yukarı irtifa, tam sağ dümen, tam sağ eleron, flap tam aşağı | UÇAMAZ | Ş s.33 |
| Stick ile arm/disarm | ŞART | Ş s.32–33 |
| Tek kamera, companion computer'a entegre | ŞART; ELEME riski (s.61) | Ş s.39, s.61 |
| PSR ve videodaki araçla aynı araç | UÇAMAZ | Ş s.31–32 |
| Videodakiyle aynı görev mekanizması | ELEME (yalnızca kılavuzda) | Video K. |
| Pervaneler sökülü, bütün ekipman ve aynı model yedek piller | ŞART | Ş s.31 |
| Bağlantılar emniyet teli, sıvı yapıştırıcı veya somunla sabit | UÇAMAZ | Ş s.32 |
| SHGM pilot ve İHA kaydı, numara hazır | ŞART | Ş s.23 |
| Hakem onayı olmadan güç verme yok | ELEME | Ş s.35 |
| Onaysız hardware veya software değişikliği yok | ELEME | Ş s.61 |
| Teknik kontrol sonrası farklı motor, pervane veya ESC yok | ELEME | Ş s.27 |
| Tartımdan sonra ağırlığı veya itkiyi etkileyen parça değişmedi (kırım hariç) | ŞART | Ş s.31, s.41 |
| Silindirik, dairesel kesitli, kapalı kutu; yükler dahil her şey içinde | CEZA 0–5 | Ş s.28–29 |
| Kurulum ≤ 8 dk | UÇUŞ HAKKI KAYBI | Ş s.29 |
| Hazırlık ≤ 8 dk, kutuda güç kapalı | ŞART | Ş s.29 |
| Görev 1 ≤ 5 dk, Görev 2 ≤ 10 dk | UÇUŞ BAŞARISIZ | Ş s.29 |
| Direkler hep dışarıdan alınıyor | −10 / UÇUŞ BAŞARISIZ | Ş s.30 |
| İki özdeş, doğru renkte, işaretsiz, elektroniksiz, kırılmayan yük | PUAN KAYBI / GEÇERSİZ | Ş s.27 |
| Yük ağırlıkları teknik kontrolde bildirildi | UÇUŞ GEÇERSİZ | Ş s.40 |
| Hedef tespiti direk 2'den sonra; labeled görüntü ground station'da | PUAN KAYBI | Ş s.39–40 |
| Altıgen ve üçgen hedefler algılanmıyor | ŞART | Ş s.28 |
| Otonom kalkış ve otonom iniş (c = 1) | ≈30 puan | Ş s.62 |
| İnişte yalnızca pervane kırılabilir | UÇUŞ BAŞARISIZ | Ş s.31 |
| Baretler takılı, alanda en fazla 4 üye, danışman alanda değil | ŞART | Ş s.27, s.35 |
