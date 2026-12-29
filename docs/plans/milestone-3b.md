# Milestone 3b: rules and violation alerts (SPEC §10b, §10e)

Status: **approved 2026-12-28** with answer A to Q1–Q9 and four changes, all included below: a missing rule (pp. 31, 41), loaded and unloaded weighings kept apart, the referee's say in R7, and a banner for elimination and cannot-fly rules only. See "Decisions" at the end.

## Context

An elimination found at technical inspection costs the season (D43). Today the app knows one limit, `MTOW_G = 4000` in `inventory/services.py`, and shows it only on the inventory page. This milestone turns the rulebook into versioned data, checks what our own data can check, and shows a broken elimination or cannot-fly rule on every page until the data is right again.

Milestones 4 and 5 are finished, so the checks have data: typed measurements, capability results, units on the aircraft with their masses, and an audit trail of units.

## Scope

- **In:** the 2026 V7 rules as data, five check types, compliance per rule, alerts with banner and status lights, the Rules page, members' confirmations, rulebook versions with a diff, the inspection mark on the calendar, the mass limit read from the rulebook.
- **Out:** score formulas and coefficients (3c), email or push (SPEC §13), the prize-money rules (pp. 75–79), reading a PDF automatically, any new dependency. **None is needed.**

## The rule table

### How it was made

- Every row was read in V7 itself. A script then checked **all 105 quotes word for word against the first page cited**; all are there (one runs over from p. 28 to p. 29).
- Page numbers are the ones printed at the foot of the page. The PDF viewer shows one more.
- I read pp. 0–41, 60–63 and 73–82. The second half of p. 41 to p. 60 and pp. 64–72 are high-school, rotary-wing and Free Mission sections: I checked their headings, not their text. Section 8.2 (pp. 24–26) is Free Mission too, so none of its rules are here.
- **Outcome** is what V7 says for that rule. V7 often says "must" and names no consequence: those rows are `mandatory`. "(proposed)" marks the two rows where I suggest more than the page itself says. "(may)" means V7 lets the officials decide ("elenebilir").
- **R1–R18** refer to "What the rulebook leaves open" below.
- 14 rules get an automatic check. 91 are confirmed by a member.
- Rules that only describe how the organisers score, with nothing we can break, are not rows. They come with the formulas in 3c. **Note for 3c:** p. 41 puts the **highest mass the aircraft reaches during the competition** into the formulas, not the mass of the best flight. Task 1 is scored on the mass without payloads (p. 27).

### The rules

#### Team and application

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `team-one-team` | 11 | "yalnızca bir (1) takımda yer alabilir. Aksinin tespiti halinde kişinin bulunduğu takımlar yarışmadan elenir" | A person may be in only one team across both competitions; otherwise all of that person's teams are out. | `eliminated` | Member |
| `team-no-relation` | 11, 79 | "birinci derece yakınlık ve çıkar ilişkisi/çatışması olarak kabul edilen bir ilişkinin olmaması gerekir. Tespiti durumunda takım yarışmadan elenir" | No close family tie or conflict of interest between students and the advisor. | `eliminated` | Member |
| `team-students` | 12 | "öğrenci olması zorunludur. Aksinin tespiti durumunda takım yarışmadan elenir" | Every member except the advisor is a student on the application date. | `eliminated` | Member |
| `team-true-documents` | 61 | "resmi belgelerde gerçeğe aykırı veya yanıltıcı beyanda bulunduğu tespit edilen takımlar yarışmadan elenir" | No false or misleading statement in team details, licences, permits or official documents. | `eliminated` | Member |
| `team-size` | 11 | "en az beş (5), en fazla on (10) üyeden oluşur" | 5 to 10 people, team leader and advisor included. | `mandatory` | Member |
| `team-leader` | 12 | "bir (1) “Takım Sorumlusu” bulunması zorunludur" | One team leader, who is a university student. | `mandatory` | Member |
| `team-advisor-registered` | 12 | "Varsa Danışman kaydının başvuru esnasında yapılması zorunludur" | An advisor, if any, is registered with the application. | `mandatory` | Member |
| `team-members-fixed` | 14 | "5 Haziran 2026 tarihinden sonra üye değişikliği yapılamaz" | No member changes after the published date. | `mandatory` | Member |
| `team-pilot-one-team` | 12 | "farklı bir takıma pilotluk yapamaz" | Nobody pilots for another team in competition week. | `mandatory` | Member |

#### Report (PSR)

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `report-threshold` | 13 | "Baraj puanının altında kalan takımlar ise yarışmadan elenir" | The report must reach the threshold score. | `eliminated` | Member |
| `report-original` | 15 | "yapay zekâ kullanımı durumunda rapor değerlendirmeye alınmaz ve takım yarışmadan elenir" | Nothing copied from other teams, and no use of AI. No appeal. | `eliminated` | Member. **R1** |
| `report-length` | 15 | "on yedi (17) sayfadan fazla olan raporlar T3KYS sistemi tarafından kabul edilmez" | At most 17 pages with covers and appendices; the system refuses more. | `mandatory` | Member |
| `report-video-turkish` | 14, 18 | "Yurt içinden katılan takımların raporu Türkçe hazırlaması gerekir" | Teams from within Türkiye write the report, and make the video, in Turkish. | `mandatory` | Member. **R2** |

#### Video

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `video-submitted` | 18, 13 | "Video linkini sisteme eklemeyen takımlar yarışmadan elenir" | The link to a public video is entered in the system within the dates. | `eliminated` | Member |
| `video-flight-complete` | 16, 17 | "veya inişte kaza meydana gelmesi halinde kalan bölümler puanlanmaksızın takım başarısız sayılır" | The filmed flight completes the figure-eight, is stable, lands without a crash, and shows take-off, manoeuvre and landing clearly. | `eliminated` | Member. **R3** |
| `video-no-cuts` | 16, 19 | "bölümünde videoda kesme ve kırpma yapılamaz" | No cutting or trimming in the flight part. | `eliminated` | Member |
| `video-three-views` | 17, 19 | "Videosu istenen şekilde olmayan takımların videosu değerlendirilmeye alınmaz" | Three views at once: aircraft, pilot in a wide shot, and a screen recording of the ground station. | `eliminated` | Member |
| `video-by-the-rules` | 19, 18 | "Kurallar doğrultusunda hazırlanmamış videolar başarısız kabul edilir ve takım yarışmadan elenir" | HD, mp4, good light, no music, a student narrates; a video not made by the rules fails. | `eliminated` | Member. **R4** |
| `video-original` | 19 | "yapay zekâ kullanımı durumunda video değerlendirmeye alınmaz ve takım yarışmadan elenir" | Nothing copied and no use of AI in the video. No appeal. | `eliminated` | Member. **R1** |
| `video-length` | 16, 17 | "Videonun belirtilen süreyi aşan kısımları değerlendirilmeye alınmaz" | At most 20 min: flight 5, preparation 15. What is over is not scored. | `score_loss` | Member |
| `video-explains-changes` | 18 | "Bu değişikliklerin neden yapıldığının videoda açıklanması beklenir" | Changes since the report are explained in the video. | `mandatory` | Member. **R4** |
| `video-shows-switch` | 35 | "anahtarının İHA’yla entegrasyonu Hazırlık ve Görev Videosunda anlatılmalıdır" | The video explains how the power switch is built in. | `mandatory` | Member |
| `video-shows-funded-parts` | 18 | "malzemeleri bu bölümde araç üzerinde göstermek ve kullanımını kanıtlamakla yükümlüdür" | Only with TÜBİTAK funding: show the funded parts on the aircraft. | `mandatory` | Member |

#### Aircraft

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `aircraft-compliant` | 61 | "Şartnameye uymayan hava aracıyla yarışmaya katılan" | Competing with an aircraft that breaks the rulebook. This sentence gives the unnamed technical limits their consequence. | `eliminated` | Member. **R5** |
| `mass-limit` | 34, 26, 61 | "İHA’nın toplam kalkış ağırlığı 4 kg’ı geçemez" | Take-off mass with payloads is at most 4 kg, whichever declared payload set is on; exactly 4000 g is allowed. | `eliminated` (proposed) | Auto: `mass_max` 4000 g, 2 payloads present. **R5** |
| `own-design` | 26, 34 | "kopya tasarımlarla yarışmaya katılan takımlar yarışmadan elenir" | The team designs, sizes and builds the aircraft itself; no bought or copied aircraft. | `eliminated` | Member |
| `fixed-wing-only` | 33, 26 | "yalnızca sabit kanat İHA’lar yarışabilir" | Fixed wing only; a VTOL cannot enter this category. | `mandatory` | Member |
| `single-camera` | 39, 61 | "alanı görüntülemek amacıyla ikinci bir kamera kullanılmasına kesinlikle izin verilmez" | One camera, integrated with the companion computer, for image processing; a second camera to view the field is forbidden. | `eliminated` (proposed) | Auto: `unit_count` 1, camera. **R5, R6** |
| `rc-encrypted` | 34, 32 | "radyo kontrol sisteminin uçtan uca şifrelemeye sahip olması zorunludur" | The RC link is end-to-end encrypted; it is also an item of the safety check. | `cannot_fly` | Member |
| `failsafe-time` | 34, 31, 32 | "fazla beş (5) saniye içinde) arıza emniyeti sistemi (fail-safe) moduna geçebilir" | Failsafe starts by itself within 5 s of losing the RC signal; an aircraft that fails the failsafe check does not fly. | `cannot_fly` | Auto: `measurement_max` failsafe_reaction 5 s, and `capability` fs |
| `failsafe-surfaces` | 33 | "fonksiyonunu gerçekleştirebildiğine kanaat getirmesi gerekir. Aksi halde İHA uçuş yapamaz" | In failsafe: throttle cut, full up elevator, full right rudder, full right aileron, flaps fully down. If the aircraft lacks one of these, the inspection referee must be convinced that its failsafe works, or it does not fly. | `cannot_fly` | Member. **R7** |
| `power-switch-time` | 34, 35 | "Anahtarın gücü en fazla iki (2) saniye içinde kesmesi gerekir. Aksi hâlde İHA’nın uçuş yapmasına izin verilmez" | The switch cuts the power within 2 s, shown at inspection. | `cannot_fly` | Auto: `measurement_max` power_cut_time 2 s |
| `power-switch-built-in` | 34 | "harici bir akım kesici kullanılmaksızın sisteme güç veren ve gücün kesilmesini sağlayan entegre bir Power On/Off anahtarı bulunmalıdır" | A built-in on/off switch in easy reach, without an external breaker. | `mandatory` | Member. **R8** |
| `stick-arming` | 32, 33 | "Motorların arm/disarm işlemlerinin kumanda üzerindeki stick hareketleriyle gerçekleştirilmesi gerekir" | Motors are armed and disarmed with the transmitter sticks. | `mandatory` | Member |
| `telemetry-encrypted` | 35 | "uçtan uca şifrelemeye sahip telemetri kullanımı zorunludur" | Telemetry is end-to-end encrypted. | `mandatory` | Member |
| `links-tested-before` | 35 | "ön testleri mutlaka yarışma alanına gelmeden önce yapılmalıdır" | Telemetry and video links are tested before coming to the site. | `mandatory` | Member |
| `no-interference` | 34 | "frekans müdahalesi yapan takım, durum tespit edildiği anda yarışmadan elenir" | No emission, jamming or spoofing that disturbs another aircraft. | `eliminated` | Member |
| `altitude-limit` | 23, 27 | "Yarışmalarda uçuş yüksekliği en fazla 120 metredir" | At most 120 m above ground. No lower limit, but no touching the ground. | `mandatory` | Auto: `measurement_max` max_altitude 120 m |

#### Payloads

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `two-payloads` | 27, 39 | "ikinci görevde iki (2) adet yük taşımak zorundadır" | Two payloads in Task 2. | `mandatory` | Auto: `unit_count` 2, payload |
| `payloads-identical` | 27 | "ağırlık ve diğer özellikler bakımından (renk hariç) birbiriyle aynı olmak zorundadır" | The two are the same in mass and everything else but colour. | `mandatory` | Member |
| `payload-colours` | 39, 9 | "4 x 4 metrelik mavi renkli hedefe dışı kırmızıya boyanmış yük, 2 x 2 metrelik kırmızı renkli hedefe dışı maviye boyanmış yük bırakılır" | Red payload on the blue 4×4 m target, blue payload on the red 2×2 m target. | `mandatory` | Member |
| `payload-unmarked` | 27 | "yüklere işaret, şerit, karekod gibi herhangi bir unsur eklenemez" | No marks, tape or codes on a payload. | `mandatory` | Member |
| `payload-no-electronics` | 27 | "hiçbir elektronik bileşen eklenemez" | No electronics on a payload, active or not. | `mandatory` | Member |
| `payload-parachute-colour` | 27 | "bu tür sistemlerin yük ile aynı renkte olması zorunludur" | A parachute is allowed only in the payload's own colour. | `mandatory` | Member |
| `payload-survives` | 27 | "hedef isabet puanları değerlendirmeye alınmaz" | A payload that breaks is not measured: no accuracy points. | `score_loss` | Member |
| `payload-declared` | 40, 27 | "Teknik kontrolde beyan edilmeyen yüklerle yapılan uçuşlar geçersiz sayılır" | Both payload sets and their masses are declared at inspection; a flight with others is invalid. | `flight_failed` | Member. **R17** |
| `drop-within-20-m` | 28, 39 | "Bu mesafelerin dışına düşen yükler için mesafe ölçümü yapılmaz ve takımlar ilgili görevde bu puanlama kriterinden sıfır (0) puan alır" | A payload resting more than 20 m from the target's centre scores 0 for that target. | `score_loss` | Auto: `measurement_max` drop_error_2x2 and drop_error_4x4, 20 m |

#### Storage box

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `box-cylinder` | 28 | "silindirik olması gerekir. Silindirin kesiti daire olmalı, elips şeklinde olmamalıdır" | The box is a cylinder with a circular section. | `mandatory` | Member |
| `box-closed-one-person` | 28 | "tamamen kapalı şekilde tasarlanmalı ve bir (1) kişi tarafından taşınabilecek boyut ve ağırlıkta olmalıdır" | Fully closed, sturdy, and one person can carry it. | `mandatory` | Member |
| `box-holds-everything` | 28, 29, 63 | "toplam puan üzerinden 0 ila 5 puan arasında cezai puan uygulanır" | Everything but the ground station and transmitter is in the box, payloads included; a part added later costs points. | `penalty` | Member. **R9** |
| `box-nothing-outside` | 29 | "Kutudan dışarı sarkan veya taşan herhangi bir bileşen bulunmamalıdır" | Nothing sticks out of the box; handles are allowed. | `mandatory` | Member |
| `box-arrives-packed` | 26 | "montajsız şekilde ve muhafaza kutusuna yerleştirilmiş halde getirilmesi gerekir" | The aircraft comes to the field unassembled, in the box. | `mandatory` | Member |
| `box-power-off` | 29, 37, 39 | "herhangi bir güç sistemi önceden faal durumda olmamalıdır" | No power system is on inside the box. | `mandatory` | Member |

#### Registration, inspection and the site

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `site-registration` | 22 | "Aksi takdirde takım, yarışma alanında yarışamaz" | The team registers on site on the first day, or cannot compete. | `eliminated` | Member. **R17** |
| `leader-on-site` | 22 | "yarışma süresince Takım Sorumlusunun yarışma alanında bulunması zorunludur" | The team leader is on site throughout. | `mandatory` | Member |
| `shgm-registration` | 23 | "SHGM kayıt numarasının ibraz edilmesi zorunludur" | Pilot and aircraft are registered with SHGM; the number is shown at inspection. | `mandatory` | Member. **R2** |
| `pilot-approved` | 24, 23 | "Yaka kartı işaretlenmeyen pilotlar yarışma alanına alınmaz" | The pilot is a student member whose document is approved at inspection. The advisor cannot be the pilot. | `mandatory` | Member |
| `inspection-taken` | 31 | "uçuş öncesi teknik kontrole girmek zorundadır" | Every team goes through technical inspection before flying. | `mandatory` | Member |
| `same-aircraft` | 31, 32 | "tanımladıkları İHA ile yarışmaya katılmak zorundadır" | The aircraft is the one in the report and the video, and matches the report's drawings. | `cannot_fly` | Member. **R4** |
| `inspection-presentation` | 31 | "İHA teknik kontrole pervaneleri sökülmüş olarak ve tüm parçaları, bağlantı mekanizmaları ile birlikte getirilir" | Propellers off, with every part and all equipment it will carry. | `mandatory` | Member |
| `spare-batteries` | 31 | "aynı kapasite, model ve ağırlığa sahip yedek pillerle birlikte gitmelidir" | Spare batteries have the same capacity, model and mass, and are approved at inspection. | `mandatory` | Member |
| `safety-structure` | 32 | "Tüm bileşenlerin emniyetli bir şekilde İHA’ya monte edilmiş olması" | Safety check: structure, electrics, mechanics and propulsion are sound, everything firmly mounted. | `cannot_fly` | Member |
| `safety-connections` | 32 | "emniyet teli, sıvı yapıştırıcı ve/veya somunla yapılmış olması" | Safety check: connections are secured with safety wire, thread-lock or nuts. | `cannot_fly` | Member |
| `safety-propeller` | 32 | "motor ile dönüş yönünün uyumlu olması" | Safety check: the propeller is intact, firmly fixed, and matches the motor's direction. | `cannot_fly` | Member |
| `safety-wiring` | 32 | "Tel ve konektörlerin yeterli kalınlıkta kullanılması" | Safety check: wires and connectors are thick enough. | `cannot_fly` | Member |
| `safety-rc-range` | 32 | "uzaktan kontrollü yapılacak işlemler için yeterli olması" | Safety check: RC range is enough for control and motor on/off. | `cannot_fly` | Member |
| `safety-controls` | 32 | "kontrol mekanizmalarının yeterli ve uçuş emniyetini bozmayacak şekilde olması" | Safety check: control mechanisms are adequate and safe. | `cannot_fly` | Member |
| `propulsion-unchanged` | 27, 31, 40, 41 | "Teknik kontrol sonrasında farklı bir motor, pervane veya ESC kullandığı tespit edilen takımlar yarışmadan elenir" | No different motor, propeller or ESC after inspection; only batteries may be changed. | `eliminated` | Auto: `unchanged_since_inspection` motor, esc, prop. **R10** |
| `same-propulsion-both-tasks` | 41, 31 | "birinci görevde kullandığı motor ve pervaneyi kullanmalıdır" | Task 2 uses the motor and propeller of Task 1. | `mandatory` | Member |
| `weighed-parts-unchanged` | 31, 41 | "Kaza-kırım gibi zorunlu durumlar dışında İHA ağırlığını ve itki sistemini etkileyen bileşenlerde değişikliğe gidilemez" | The aircraft is weighed before both tasks. Parts that affect its mass or propulsion are not changed, except when a crash makes it necessary. | `mandatory` | Member |
| `no-unapproved-change` | 61 | "hakemi onayı olmaksızın donanım ya da yazılım değişikliği gerçekleştiren" | No hardware or software change during the competition without the referee's or the board's approval. | `eliminated` | Member. **R11** |
| `no-power-without-approval` | 35 | "Yarışma alanında uçuş hakemlerinin onayı olmadan İHA’ya güç verilmesi elenme sebebidir" | Never power the aircraft on site without the flight referees' approval. | `eliminated` | Member |
| `no-unauthorised-run` | 61 | "yetkisiz alanlarda motor çalıştıran veya uçuş denemesi yapan" | No motor runs or trial flights in unauthorised areas. | `eliminated` | Member |
| `no-sabotage` | 61 | "doğrudan ya da dolaylı olarak sabote eden" | No direct or indirect sabotage of other teams. | `eliminated` | Member |
| `damage-reinspected` | 35, 31 | "Teknik kontrolü geçemeyen İHA’nın uçuşuna izin verilmez" | After damage or a crash: a full inspection again before flying. | `cannot_fly` | Member |
| `advisor-keeps-out` | 22, 27, 29 | "teknik kontrol çadırına, mülakat çadırına ve uçuş alanına alınmaz" | The advisor stays out of the inspection tent and the flight area and does not help with setup. | `mandatory` | Member |
| `field-four-people` | 27 | "en fazla dört (4) takım üyesinin girişine izin verilir" | At most 4 members in the flight area. | `mandatory` | Member |
| `helmets` | 35 | "baretlerin giyilmesi zorunludur" | Helmets are worn during flights. | `mandatory` | Member |
| `safety-measures` | 81, 80 | "her türlü yaptırım uygulama hakkına sahiptir" | Seven banned acts, e.g. first flight ever at the event, propellers turning in a tent, flying again after a crash without inspection. The board may apply any sanction. | `mandatory` | Member. **R12** |

#### Setup and time

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `setup-time` | 29, 37, 39 | "Bu süre içinde kurulum yapamayan takımlar uçuş hakkını kaybeder" | Setup takes at most 8 min, from the referee's "başla" to the pilot's "hazırız". | `loses_attempt` | Auto: `measurement_max` setup_time 480 s. **R13** |
| `preparation-time` | 29, 37, 40 | "Uçuşa hazırlık süresi için üst limit sekiz (8) dakikadır" | Flight preparation (GPS, arming) takes at most 8 min. | `mandatory` | Auto: `measurement_max` prep_time 480 s. **R14** |
| `setup-extra-touch` | 30, 37, 40 | "müdahalenin süresi + 10 saniyeden” oluşan süre, toplam kurulum süresine eklenir" | Each extra touch during preparation adds its own time plus 10 s to the setup time. | `score_loss` | Member. **R13** |
| `no-late-preparation` | 30, 37, 40 | "sürecinin ardından takımlar uçuş için ek hazırlıklar yapamaz" | No further preparation once setup and preparation are over. | `mandatory` | Member |
| `setup-crew` | 29, 37, 40 | "en fazla üç (3) takım üyesi görev alabilir" | At most 3 members set up the aircraft; one more prepares the ground station. | `mandatory` | Member |
| `flight-order` | 26 | "Takımlar, uçuş sırasına uymakla yükümlüdür" | The team keeps to the flight order. | `mandatory` | Member. **R15** |

#### Flying the tasks

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `figure-eight` | 30, 36, 38 | "yapamayan takımlar birinci görevden sıfır (0) puan alır ve bu görevi başarıyla tamamlamayan takımlar ikinci görevi deneme hakkına sahip olamaz" | Task 1: two figure-eight laps in a row. Without them Task 1 scores 0 and Task 2 may not be tried. | `task_chain` | Auto: `capability` f8 |
| `task1-time` | 29, 37 | "Birinci görev için uçuş süresi azami beş (5) dakika olarak belirlenmiştir" | Task 1 flight time is at most 5 min, line to line. | `flight_failed` | Auto: `measurement_max` task1_time 300 s |
| `task2-time` | 29, 40 | "İkinci görev uçuş süresi ise azami on (10) dakika olarak belirlenmiştir" | Task 2 flight time is at most 10 min, line to line. | `flight_failed` | Auto: `measurement_max` task2_time 600 s |
| `task1-no-payload` | 27, 36 | "Takımlar birinci görevi yüksüz uçar" | Task 1 is flown without payloads. | `mandatory` | Member |
| `pole-inside-once` | 30, 63 | "-10 puan ceza puanı kaybeder" | Passing a pole on the inside costs 10 points. | `penalty` | Member. **R16** |
| `pole-inside-twice` | 30 | "(direği ikinci kez içeriden alan) takımların uçuşu ise başarısız sayılır" | Passing a pole on the inside a second time fails the flight. | `flight_failed` | Member |
| `landing-intact` | 30, 31, 37, 40 | "Başlangıç/bitiş çizgisi geçiş işlemlerinden sonra İHA’da kırım yaşanması durumunda uçuş başarısız sayılır" | No crash after the line and no damage on landing; only a broken propeller is forgiven. | `flight_failed` | Member |
| `stays-under-control` | 31, 23 | "durdurma ve uçuşun iptaline karar verme yetkisine sahiptir" | A flight far off its pattern or unsafe can be stopped and cancelled. No appeal (p. 35). | `flight_failed` | Member. **R17** |
| `detection-after-pole-2` | 40 | "hedef tespitini 2. direği dışarıdan aldıktan sonra yapmak zorundadır" | Target detection happens only after pole 2 is passed on the outside. | `mandatory` | Member |
| `detection-proven` | 39, 23 | "Görüntü işleme yapılmadan hedefe isabet sağlansa dahi takımlar hedef isabet puanı alamaz" | The detection is shown to the referees on the ground station, labelled and live; otherwise no accuracy points. | `score_loss` | Member |
| `other-targets-ignored` | 39, 28 | "konumlandırılmış altıgen ve üçgen hedefleri algılamaması gerekir" | The hexagon and triangle targets are not detected. | `mandatory` | Member |
| `take-off-direction` | 41 | "uçuş hakeminin onayını almak zorunludur" | The referee approves the take-off direction before the flight. | `mandatory` | Member |
| `task2-for-an-award` | 36, 73 | "Görev 2’yi başarıyla tamamlayamayan takımlar Derece Ödülü almaya hak kazanamaz" | No place award without completing Task 2. | `task_chain` | Member |
| `full-autonomy` | 62, 30 | "manuel kalkış ve/veya manuel iniş, otonom uçuş durumunda 0,7" | A manual take-off or landing multiplies the task scores by 0.7 instead of 1. | `score_loss` | Auto: `capability` to and land. **R18** |

#### Conduct

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `fair-play` | 61, 60, 63 | "puanı üzerinden sıfır (0) ila beş (5) puan arasında cezai puan kesintisi uygulanır" | Unsporting conduct costs 0 to 5 points of the total. | `penalty` | Member |
| `conduct-warned` | 61 | "takımlar yarışmadan elenebilir ve/veya yarışma alanından uzaklaştırılabilir" | Going on after a warning can mean elimination or removal from the site. | `eliminated` (may) | Member |
| `officials-respected` | 24 | "kişinin üyesi olduğu takım TÜBİTAK tarafından yarışmadan elenebilir" | No verbal or physical interference with officials, referees or THK pilots. | `eliminated` (may) | Member |
| `no-abuse` | 80, 79 | "tarafından yarışmadan ihraç edilebilir" | No aggressive or rude behaviour, online included, before, during or after; also a ban of at least a year. | `eliminated` (may) | Member |

#### Test flights before the competition

| id | Page | Rulebook (Turkish) | Summary | Outcome | Check |
|---|---|---|---|---|---|
| `test-pilot` | 80 | "Takımların üyeleri arasında İHA pilotu olması zorunludur" | The team has a pilot, registered with SHGM. | `mandatory` | Member. **R2** |
| `test-flight-limits` | 80 | "İnsan ve yapılardan en az 50 metre uzaklıkta uçuş gerçekleştirilmelidir" | Green zones, daylight, 2 km visibility; within 500 m and in sight, below 120 m, 50 m from people and buildings. | `mandatory` | Member |

### Differences between V7 and our own sources

"Skill" is `.claude/skills/teknofest-iha-sabit-kanat-kurallari`, "summary" the team's PDF of 30 November, "R01…" our requirements. V7 wins in every row.

| # | Subject | Our source says | V7 says |
|---|---|---|---|
| 1 | Camera | SPEC §10b: more than one camera is elimination | p. 39: one camera for image processing, and no second one "to view the area". No consequence on that page. The skill (ŞART) matches |
| 2 | Mass | SPEC: cannot fly. Skill and R01: cannot fly and eliminated | pp. 26, 34: the limit, with no consequence |
| 3 | Mass | Summary's checklist: "under 4 kg" | p. 34: must not exceed 4 kg, so exactly 4000 g is allowed |
| 4 | Preparation over 8 min | Skill's checklist and R10: loses the attempt | p. 29 says that only of setup. For preparation it gives the limit alone |
| 5 | Box | Skill and R16: 0–5 points for each part | pp. 28–29, 63: one penalty of 0–5, in the same "Ceza Puanı 1" as unsporting conduct |
| 6 | 15 % limit on design changes | Skill and summary cite "Şartname p. 18" | Not in V7. It is in the video guide, p. 9 |
| 7 | Two laps in the video | Skill and summary | V7 p. 16 asks for the figure-eight and names no number. Two is in the video guide, p. 4 |
| 8 | Another mechanism than in the video is elimination | Skill | V7 p. 31 asks only for the same aircraft. The rest is in the video guide, p. 6 |
| 9 | AI ban for the report | The report guide, p. 3, names only plagiarism | p. 15: plagiarism **and** AI |
| 10 | Explosives and harmful substances | Skill lists it as ours | p. 26, inside section 8.2: Free Mission only |
| 11 | Payload colours | Skill cites p. 28 | pp. 9 and 39 |
| 12 | Interfering with officials | Skill: eliminated | p. 24: **may** be eliminated |
| 13 | Registration on the first day | Skill: eliminated | p. 22: "cannot compete" |
| 14 | Encrypted RC, 5 s failsafe | Skill says ŞART in the text and UÇAMAZ in its checklist | p. 34 gives the requirement; pp. 31–32 stop an aircraft that fails the check. So cannot fly |
| 15 | SHGM registration, Turkish report | Skill and summary: always | pp. 14, 18, 23: for teams from within Türkiye. p. 75 counts KKTC teams as from abroad, for the support money |
| 16 | Motor, propeller, ESC | SPEC: "changed" after inspection | p. 27: "**different**" (farklı) |
| 17 | Manual flight | Skill gives 0.7 and does not say that nothing covers a fully manual flight | p. 62: 1 and 0.7 only. p. 30 gives 0.5 to the high-school category |
| 18 | Circuit breaker | Both guides ask to show a "devre kesici" | p. 34: a built-in switch, **without** an external breaker |
| 19 | Outcome names | D42: "the rulebook's Turkish term" | V7 has no such list. UÇAMAZ, GÖREV ZİNCİRİ and the others are the skill's labels |
| 20 | Securing connections | Summary: wire or adhesive | p. 32 also allows a nut (somun) |

V7 also contradicts itself twice, without harm to a rule: the commitment letter's dates (p. 8 against p. 21), and the pole distance as fixed (p. 22) or planned (p. 26). On p. 30 a pole passed inside costs 10 points, while the table on p. 61 says "0–10" (R16).

In step 1 I would correct the skill, SPEC §10b, D42 and the texts of R01, R10 and R16, and leave the summary PDF as it is.

### What the rulebook leaves open

These are for the organisers or for you. Until they are answered, the app does what the last column says, and the rule shows the open question beside its text.

| # | Question | Recommended until answered |
|---|---|---|
| R1 | What counts as "use of AI" in the report and the video (pp. 15, 19)? Translation and spell-checking too? | Read it as a total ban. Nothing in this app writes report text |
| R2 | Are we, a KKTC team, "from within Türkiye" for SHGM registration and Turkish (pp. 14, 18, 23, 80)? | Assume yes: the stricter reading |
| R3 | Must the video show both tasks? p. 16 asks for the figure-eight and also for the mission "as at the competition"; the guide lets Task 2 be shown on the ground | Film both |
| R4 | Do the 15 % limit, the same mechanism and the two laps bind us, when only the video guide says so? | Not in the V7 rule set. Listed on the Rules page as "Guide only", without status or alert |
| R5 | What happens to an aircraft over 4 kg or with two cameras? The pages name no consequence; p. 61 eliminates a team that competes with an aircraft that breaks the rulebook | `eliminated`, citing both pages (Q2) |
| R6 | Does "a second camera to view the area" include an FPV camera or an optical-flow sensor (p. 39)? | Every unit in category Camera counts. A flow sensor is filed as Sensor and does not. Ask before buying one |
| R7 | p. 33 names an elevator, a rudder, ailerons and flaps, and answers half of it: if one is missing, the inspection referee must be convinced that the failsafe works, or the aircraft does not fly. Open: what the referee accepts from a V-tail or elevons | Confirm by hand, with the mixing and the ground test written in the note, and be ready to show it at inspection |
| R8 | Is a fuse or the plug itself an "external breaker" (p. 34)? | Confirm by hand; one built-in switch and nothing else to pull |
| R9 | Is the box penalty 0–5 in total or for each part? | In total, as p. 63 says |
| R10 | Is an **identical** spare motor "different" (p. 27)? pp. 31 and 41 allow a change after a crash | A different part raises the alert. An identical spare shows "not checked": ask the referee |
| R11 | Is changing a parameter a "software change" that needs approval (p. 61)? | Yes: ask first |
| R12 | The seven safety measures (p. 81) allow "any sanction" | `mandatory`, with the sentence quoted |
| R13 | Do the +10 s for each extra touch count against the 8 min, or only in the score (p. 30)? | Score only. Log the plain setup time |
| R14 | What happens after 8 min of preparation (p. 29)? | `mandatory`, "no consequence stated" |
| R15 | What does missing the flight order cost (p. 26)? | `mandatory`, "no consequence stated" |
| R16 | Is a pole passed inside −10, or 0 to −10? | −10, as the text on p. 30 says |
| R17 | "Cannot compete" (p. 22), "invalid" (p. 40) and "cancelled" (pp. 23, 31) are not in our eight categories | `eliminated`, `flight_failed` and `flight_failed` |
| R18 | Which coefficient does a fully manual flight get? | None stated; for 3c. The check only says that take-off and landing are not both autonomous |

## Data model

A new app, `rules`. All its tables are new and empty, so their migrations cannot touch existing data.

**`RulebookVersion`**
- `year`, `revision` ("V7"), `status` (`draft`, `active`, `archived`), `source_name`, `source_sha256`, `published_on` (optional), `activated_at`, `activated_by`, soft delete for drafts only.
- Why year **and** revision: the 2026 rulebook reached V7, so one season can bring several versions.
- Constraints: unique (`year`, revision ignoring case); at most one `active` (partial unique); status in the list; a sensible year range; `activated_at` empty exactly while it is a draft; only a draft can be deleted; the hash is 64 hex characters.

**`Rule`**
- `version` (PROTECT), `code` (the table's id: the identity across versions, never changed), `section`, `order`, `page` (that of the quote), `other_pages` (text such as "26, 61"), `quote_tr`, `summary_en`, `outcome`, `outcome_inferred` (the page itself names no such consequence), `discretionary` ("may"), `open_question`, many-to-many `requirements` and `capabilities`, soft delete.
- Constraints: unique (`version`, `code`), deleted rows included; outcome and section in the list; `discretionary` only with `eliminated`; quote and summary not blank; the formats of `code` and `other_pages`; the usual strict soft-delete check.

**`RuleCheck`** (a rule can have several: `failsafe-time` has two, `propulsion-unchanged` three)
- `rule` (PROTECT), `type`, and typed columns: `limit` (Decimal 12,3), `unit`, `category`, `units`, `measurement_type` (PROTECT), `capability` (PROTECT); soft delete.
- No JSON parameters. One named check constraint per type says which columns are filled and which are empty, with `IS NOT NULL` written out: in SQL a missing limit would otherwise pass `limit > 0`.
- `mass_max` fills `limit`, `unit`, `category` (payload), `units` (2) and `measurement_type` (`takeoff_mass`).
- Partial unique constraints per type, among live rows: no two checks of one rule on the same measurement type, capability or category.

**`Confirmation`**
- `rule` (PROTECT), `note` (required), `confirmed_by`, `confirmed_at`, `withdrawn_at`, `withdrawn_by`, `withdraw_reason`.
- One that is not withdrawn per rule (partial unique). The withdrawal fields are all set or all empty.
- It counts only if it was made **after** the version was last activated, and only on a rule without an automatic check.

**`CheckState`** (one per check): what the check last found: `status`, `reason` code, `value`, `applies_from`, `evidence`, `checked_at`, `error_at`.
- This is derived data, like `search_text`: it can be rebuilt at any time and is not audited. It exists so that a page view never computes a check.
- `evidence` holds types and ids only, for example `[["unit", 12]]`. The page builds the links; no URL or HTML is stored.
- For mass, `value` is the worse of the two figures. For a capability it is empty.

**`Alert`** (history, never deleted)
- `check` (PROTECT), `raised_at`, `raised_value`, `raised_limit`, `cleared_at`, `cleared_value`, `clear_reason` (`compliant`, `rule_changed`, `version`, `corrected`).
- The limit is stored, so the history stays right if the limit is corrected later.
- One open alert per check (partial unique where `cleared_at` is empty). `clear_reason` is set exactly when `cleared_at` is.

**`RuleGuard`**: one row (primary key 1, enforced) that exists only to be locked (see "When checks run").

**Changes to what exists, all additive:**
- `Deadline.is_inspection` (false by default). Check: only a team date, and a single day. Partial unique: at most one live date. The field joins the calendar service's `FIELDS`, so every change is audited.
- Six measurement types: `prep_time` (s), `task1_time` (s), `task2_time` (s), `power_cut_time` (s), `max_altitude` (m) and `takeoff_mass_unloaded` (g), "Take-off mass, unloaded (Task 1)".
- The existing `takeoff_mass` keeps its code and gets the label "Take-off mass, loaded (heaviest payload set)". The migration renames it only when no entry uses it; otherwise it leaves the label, lists the entries and we ask you. On 2026-12-28 the local database had none, deleted entries included.
- Inventory category `payload`. The mass limit includes the payloads, and today nothing tells the app which parts they are.
- The log refuses a date in the future ("Enter the date it happened"). Today it accepts one, and such an entry would stay "the latest" for months.

**Migration safety on PostgreSQL**
- A column with a constant default does not rewrite the table (PostgreSQL 11 and later).
- The new category replaces a check constraint, which scans `inventory_parttype` under a lock. With tens of rows this takes milliseconds. Going back fails if a part already uses `payload`; the migration says so.
- The measurement types come in a data migration of the `rules` app. It adds only missing codes. If the team already has a type with the same name, it skips that one and says so, and `import_rules` then names the missing type. Going back removes only types that no entry and no check uses.
- Every constraint is broken once in the tests, on both databases.

**Audit events**
- `rulebook.create` (it names all rules of a new import, with the file's hash, so a first import is one event and not 105), `rulebook.update`, `rulebook.activate` (reason), `rulebook.archive`, `rulebook.delete` (a draft, with a reason); `rule.create`, `rule.update` (reason on an active version), `rule.delete` (reason); `rule.confirm`, `rule.withdraw` (reason); `alert.raise`, `alert.clear`; `check.error`.
- `rule.update` holds the old and new checks with all their parameters.
- Alerts are raised and cleared by the system, but the payload names the **event that caused it** and who made that change, with value and limit. The Activity page reads: "Alert raised after a change by Tunay: take-off mass 4120 g, limit 4000 g".
- Audit rows can never be corrected. So reasons are cleaned and capped like the inventory's, the note stays in the confirmation's own row and the event only points to it, and the form says: "Everyone on the team can read this. Do not write private details."

## Check types

Five types in code (`rules/checks.py`). Each returns `compliant`, `at_risk` or `not_checked` with a reason that the page prints. **Missing data is never compliant.**

| Type | Reads | At risk | Not checked | Compliant |
|---|---|---|---|---|
| `mass_max` | Weighed units on the aircraft, and the latest **loaded** weighing (`takeoff_mass`) | Either figure is over the limit, **even while parts are unweighed** | Under the limit, but a part is unweighed, fewer than 2 payloads are on the aircraft, a heavier payload lies on the ground or in the spares, nothing is on the aircraft, or no loaded weighing is logged | Both figures are at or under the limit and nothing is missing |
| `unit_count` | Units on the aircraft in one category | More than N | Fewer than N, none included | Exactly N |
| `measurement_max` | The latest log entry with that measurement type; if it has several values, the worst | Over the limit | None logged, or the type's unit differs from the check's | At or under the limit |
| `capability` | The latest result for that capability | Failed or partial | No result, or the capability left the model | Success |
| `unchanged_since_inspection` | Audit events of units and parts after the inspection date, for one category | A part type is fitted that was not fitted at inspection, or a fitted part's revision was changed | No date, an inspection still to come, a change on the day itself while no time is entered, an identical spare fitted, a different part fitted and taken off again, or the name, make or category of a fitted part edited | No change since |

- **Loaded or unloaded, and which payload set.** The member says it by choosing the type; the app does not guess.
  - "Take-off mass, loaded (heaviest payload set)" is the only weighing the limit reads. "Take-off mass, unloaded (Task 1)" never counts for it.
  - Two payload sets may be declared (pp. 27, 40), so the limit applies to the heavier one. A weighing with the lighter set is written in the entry's text or as an "other value", not as this type.
  - In the inventory the heavier set is the one marked On aircraft. If a payload that is on the ground or in the spares weighs more, or is not weighed, the mass is "not checked".
- "Latest" is by the entry's date, then by which was written last, as in D59. Deleted entries and future dates do not count. The page shows the date and author of the entry used.
- A rule with several checks takes the worst: any `at_risk`, then any `not_checked`, then `compliant`.
- A rule with an automatic check **cannot** be confirmed by hand. Otherwise a note could turn "not checked" into compliant.
- A measurement type that a check of the active version uses cannot be retired or given another unit. That would stop new values and leave an old good one standing.
- "Make" covers both the maker and bought or own design. Writing down a maker that was unknown is not a change. An inspected part that is off the aircraft is "not checked" until it is back.
- The inspection check starts from what is fitted now and undoes the later events. "The day" is the team's local day. With a time on the marked date, changes recorded from that time on count as after the inspection, and earlier ones do not (D74).
- Limit of `unit_count`: a camera filed under "Other" is not counted. The rule's page says what it counts.
- While an alert is open, a unit that was counted and is then filed under another category keeps it open until the unit leaves the aircraft or an admin closes it as "Record corrected". The same holds for a heavier payload filed elsewhere. The audit trail says which parts these are.
- The mass limit is always in g, like the masses of the parts.

**If a check fails with a program error**, the member's save still goes through:
- Each check runs in its own savepoint, because on PostgreSQL a database error would otherwise break the whole save. A lost connection or a deadlock is passed on as usual.
- The last known status stays, an open alert stays open, and one `check.error` event is written.
- The status light then says "1 check could not run" on every page; for an elimination or cannot-fly rule the banner says it too. It never looks like "all well".

## When checks run

**On write, never on read.** Each service that changes relevant data calls `rules.services.recheck(source, cause)` as the last step of its own transaction. No signals: a call is visible in the code and in a test.

| Source | Called by | Checks |
|---|---|---|
| `inventory` | Part and unit create, update, move, delete; the seed import | Mass, unit count, inspection |
| `log` | Entry create, update, delete; the seed import | Mass, measurement, capability |
| `calendar` | Date create, update, delete, when the inspection mark is involved | Inspection |
| `model` | The model import (it can retire a capability) | Capability |
| `rules` | Activating a version, correcting a rule | All |

**When an alert opens and closes**
1. A check becomes `at_risk` and has no open alert: one is raised, with one event.
2. The value changes, 4120 g to 4150 g: `CheckState` changes, no new alert and no new event.
3. The check becomes `compliant`: the alert is cleared, with one event.
4. The check becomes `not_checked`: **the alert stays open.** Its line turns from red to "Not confirmed fixed: take-off mass was 4120 g, now 3500 g with 2 parts not weighed". So nobody can make an alert go away by deleting the entry, emptying a mass or moving the inspection date. To close, an inspection alert must also be compliant for the date and time it was raised with.
5. **An admin closes it as "Record corrected"** (D73): a required reason, and only when the data meets the rule and just its history (`changed_back`, `date_moved`, `refiled`) keeps the alert open. The service is `close_as_corrected`; the form comes with the rule page (step 7) and says: "Only if the aircraft itself never broke this rule."

**Once only, under concurrent edits**
1. `recheck` first locks the `RuleGuard` row. Only then does it read the data.
2. On PostgreSQL (READ COMMITTED) a second writer waits there. When it continues, it sees what the first one committed. So of two edits that are only together over 4 kg, the second always sees both.
3. **Lock order:** inventory, log and calendar take the guard **last**, after their own rows. Everything that writes rules takes it **first** and needs no other lock. The measurement-type edits lock with `no_key=True`, so that a new check pointing to the type cannot deadlock with them.
4. The partial unique constraint is the backstop. Hitting it is an error, not something to swallow.
5. An import runs many services in one transaction. It uses `rules.services.batched()`, which checks once at the end, and not at all if the import fails.
6. SQLite ignores row locks, but it allows only one writer, and by then the transaction has already written.

**Time.** Only the inspection check depends on the day. Its stored result does not: it says "no change since 12 August", and the page and the counts treat it as not checked until the inspection was passed: the time on the calendar, or the end of the day without one.

`python manage.py check_rules` runs every check again and prints what changed. It is for use after a restore, and Milestone 7 runs it every night as a safety net.

**Cost**
- **Each page: 2 queries.** One reads the open alerts with their rule and state, the other the active version with its counts over about 100 rules. A test fixes the number. Pages that show the mass limit need one more.
- **Each write:** the guard, the checks of that source and the states that changed: about 6 to 10 short queries. The guard is held until the save ends, so `recheck` comes after any photo work. A lock timeout belongs to the server's database settings (Milestone 7).

## Pages

### Banner (every signed-in page)

- **Only `eliminated` and `cannot_fly` checks raise it** (your decision, D70). Today these are mass, camera, failsafe, power switch and the change of motor, propeller or ESC. Every other failed check shows in the status light and on the Rules page, audited and not dismissible all the same. A slow practice setup in January must not keep a banner up for weeks.

- Directly under the phase bar, across the full width, before the page's content. It is part of the server's HTML, so CLS stays 0. It does not stick: only the 48 px top bar does (DESIGN.md).
- One line per rule, however many of its checks fail, eliminated before cannot fly. Each line has an icon, the outcome in English and Turkish, the value, the limit and the page:

  > **ELIMINATED (ELEME)** Take-off mass 4120 g, limit 4000 g. 2026 V7, pp. 34 and 61

- The whole line is one link to the rule, which lists the parts or the log entry behind it.
- Desktop shows up to three lines, then "2 more broken rules". A phone shows the worst one, then "4 more". There is no close button.
- An alert that is open but no longer proven reads "Not confirmed fixed", in the second colour. When V7's own page names no such consequence, the line adds "inferred from p. 61".
- Shown to approved users only, never on the sign-in, waiting or error pages. If reading the alerts fails, the page still loads and says "Rule status unavailable".
- **Colours.** Red for a broken rule, the existing violet ("Partial") for "Not confirmed fixed". On the Rules page and in the status light, red also marks loses attempt, flight failed and task chain; violet marks mandatory, score loss and penalty. SPEC's amber is dropped: as text on light it lies ΔE 0.05 from the OA and PA layer colours, where DESIGN.md allows no less than 0.080.

### Status lights (top bar)

- One control that links to `/rules/`, with two counts: broken rules **of every outcome**, and elimination or cannot-fly rules not checked yet. Icon and number, never colour alone.
- Desktop: "Rules 2026 V7", then for example "1 broken" and "31 to check". Phone: one 44 px button with the icon and the worst count. The version stands in the banner and beside "Rules" in the More sheet.
- With no active version it says "No rulebook", never a green light.

### Rules page `/rules/`

- Heading "Rules", then the version line: "2026 V7, active since 3 Jan 2027". While the calendar points to a 2027 competition it adds: "The 2027 rulebook is not loaded. These are the 2026 rules."
- A summary (broken, not checked, compliant), then the rules, with the elimination risks first. Filters by status, outcome and section, and a Turkish-aware search, as plain GET parameters like the inventory's.
- Desktop: a table with rule, outcome, status, how it is checked, and page. Phone: the same rows as cards, one column, nothing scrolls sideways at 320 px.
- Status is an icon with a word: Compliant (teal), At risk (red), Not checked (grey; violet for an elimination risk).

### Rule page `/rules/<version>/<code>/`

- The Turkish quote (`lang="tr"`), the English summary, the page, the outcome and the open question if there is one.
- For a check: the value, the limit, the reason, the data behind it as links, and when it was last checked. For a manual rule: who confirmed it, how long ago and with which note; a form to confirm, or to withdraw with a reason.
- Linked requirements and capabilities, and the history of alerts and confirmations, each alert with the change that raised or cleared it.

### What a screen reader hears

- The banner is a region named "Broken rules, 2", with a hidden heading and a list. It is reachable by landmark, and the skip link jumps past it.
- It is **not** `role="alert"`: it is on every page, and reading it out on every page would make the app unusable.
- The moment that matters is the save that broke the rule. The existing message (`role="status"`) then says: "Unit added. This breaks a rule: take-off mass 4120 g, limit 4000 g." When it clears: "Rule no longer broken: take-off mass."
- The line's link reads: "Eliminated, ELEME. Take-off mass 4120 grams, limit 4000 grams. 2026 V7, pages 34 and 61". Turkish words are marked `lang="tr"`.
- The status light reads: "Rules, 2026 V7: 1 broken, 31 to check".

### Mass bar

The inventory's bar, the component list and the architecture measure read the limit from the active version. Without one they show the mass and "No rulebook is active", with no margin.

## The 2027 rulebook

1. **Add a version** (admin): "New version from 2026 V7" copies the rules and their checks into a draft with its own year, revision and PDF name. Or `python manage.py import_rules data/rules/2027-v1.json --actor <admin>`, which makes a draft or updates one by rule code, never an active version. It has `--dry-run` and lists what it adds, changes and drops. The 2026 rules arrive the same way. There is no file upload in the browser.
2. **Edit the draft:** add, change or remove rules. The draft affects nothing else: no alerts, no counts. Only admins see drafts. A draft can be discarded with a reason.
3. **Diff** `/rules/versions/<a>/<b>/`: rules added, removed and changed, matched by `code`, with old and new text side by side for each field, the limits included. A rule where only the page moved is listed apart. Everyone can read it for active and archived versions; with a draft, only admins.
4. **Activate** (admin, with a reason). The page first shows the diff's totals, the open alerts that will close, and everything that gets weaker: elimination rules removed or lowered, checks removed, limits raised. If there is any, the admin must tick that they have read the list. It also says: "0 of 91 confirmations carry over."
   - A version without rules cannot be activated, nor one with a check that reads a retired measurement type or one with another unit. If the draft changed since the page was opened, the page must be read again.
   - One transaction, under the guard: the old version is archived first, its alerts are closed with the reason `version`, the new one becomes active, and every check runs. What is still broken is raised again at once.
   - The active version can only be replaced, never just switched off.
5. **Confirmations never carry over.** Each belongs to a rule of one version. The new rule starts as "not checked" and shows: "Confirmed under 2026 V7 by A. Yılmaz on 12 May. The text has changed since" (or "is the same"). A member confirms each one again. There is no "confirm all".
6. **Archived versions** stay readable and cannot be edited. One can be activated again, in case the wrong one was chosen; its old confirmations do not count then either, because they are older than the activation.
7. **Mistakes in the active version:** an admin can correct a rule with a reason. Changing the quote, page, outcome or checks withdraws that rule's confirmation in the same transaction and runs the checks. A new English summary does not. Deleting a rule or removing its check is refused in an active version: that needs a new version. The rule page shows "Corrected on 3 March by A. Yılmaz", with old and new values.

The version is named on the Rules page, in every banner line, in the status light and on the mass bar.

## Roles

| | Viewer | Member | Admin |
|---|---|---|---|
| Read rules, alerts, versions, diff | yes | yes | yes |
| Confirm, withdraw | no | yes | yes |
| Add, edit, activate versions; edit rules and checks | no | no | yes |
| Set the inspection date (calendar) | no | no | yes |
| Close an alert as "Record corrected" (reason) | no | no | yes |
| Dismiss an alert | nobody | nobody | nobody |

- Checked on the server in the view and again in the service. The role is read again after the lock, as in the inventory.
- Every rule is looked up through its version in the URL. For a non-admin a draft gives 404. A confirmation is accepted only for a live, manual rule of the active version.
- Forms accept named fields only: the confirm form takes the note, the withdraw form the reason. Status, version, code and dates are never form fields. A double click gives a message, not an error page.
- The new tables are read-only in the Django admin.
- Changes are POST with CSRF. Quotes and notes are plain text, escaped by the template; no Markdown.
- The import accepts known fields only, at most 1 MB, numbers as text, and known measurement types and capabilities. It computes the file's hash itself, and imports everything or nothing.

## Tests

- **Rule data:** every quote is found on its page. V7's text goes into `docs/rules/2026/` once, made with `pdftotext`, so the test needs no PDF library. Codes are unique; every check is complete.
- **Checks:** a table of cases per type, always with exactly the limit, just over it, missing data and deleted data. For mass: over with unweighed parts fails; under with unweighed parts is not checked; 4000 g passes; an unloaded weighing under the limit does not make it compliant; a heavier payload in the spares does not either.
- **Alerts:** raised once, not again on a second failing save, cleared once; the events counted with `new_events`.
- **Alerts cannot be silenced:** deleting the entry, emptying a mass, changing a category, a future date, moving the inspection date, retiring a type, a program error: in each case the alert stays open.
- **Concurrency (PostgreSQL):** two transactions that are only together over the limit give exactly one alert; an activation or a rule correction against an inventory save; no deadlock between an import and a save; a database error inside a check does not break the save. These are skipped on SQLite, so I run them on PostgreSQL 17, as in Milestones 4 and 5.
- **Every write path calls `recheck`:** a test goes through all services and both imports that change relevant data, so a forgotten call fails.
- **Roles:** every view and service with viewer, member, admin and signed out.
- **Pages:** the query count, the banner on every page for the two outcomes that raise it and for no other, the accessible names, and snapshots at 390 and 1440 px in light and dark with no alert, one and five.
- **Versions:** import twice, copy, diff, activate, activate back; confirmations stay behind.

## Steps (one commit each)

1. Record the decisions; correct SPEC §10b, D42, the skill and the texts of R01, R10 and R16.
2. The `rules` tables, constraints and audit actions; the measurement types and the payload category. (These two were in step 4. The rule data of step 3 refers to them, so they come first, and the database is migrated once.)
3. `data/rules/2026-v7.json`, V7's text, `import_rules` and the quote test.
4. The inspection mark on the calendar, and no future dates in the log.
5. The five check types, `recheck`, alerts and `check_rules`, with the PostgreSQL tests.
6. Call `recheck` from inventory, log and calendar; the mass limit from the rulebook.
7. The Rules page, the rule page (with the "Record corrected" form, D73) and confirmations.
8. The banner, the status lights and the save messages; DESIGN.md.
9. Versions: copy, edit, diff, activate.
10. The full design QA loop, README and the review outcomes.
    Done 2026-12-29: `docs/design/qa/2026-12-29-milestone-3b.md`, D78. The review outcomes are below, under "Review findings".

After each step: ruff, pytest, `manage.py check` and the affected snapshots. The full design QA loop runs once, in step 10.

## Later

- **Late entries (D74), accepted as a known limit by Tunay on 2026-12-29.** A part change made before the inspection but recorded after it raises an alert that cannot be closed honestly. Look at it again **before the 2027 inspection**: either record when a change was really made (a migration), or let an admin close such an alert with a reason (a service change). Until then: record part changes as they are made, and before the inspection time is entered.

## Questions for you

All answered with A on 2026-12-28.

- **Q1. Who asks the organisers about R1–R18?** A: you send R1, R2, R5, R6 and R10 first; I prepare the text in Turkish. B: we keep the strict readings and ask nobody.
- **Q2. Outcome for mass and for a second camera (R5).** A: `eliminated`, citing p. 61, for both. B: `cannot_fly` for mass, as SPEC says, and `eliminated` for the camera. C: `mandatory` for both, as their own pages say.
- **Q3. When is the mass "compliant"?** A: only when all parts are weighed, both payloads are on, **and** a loaded weighing at or under 4000 g is logged, because a parts list can simply lack a part. B: the parts list alone is enough.
- **Q4. The second alert colour.** A: the existing violet. B: a new amber used only as a filled band, never as text: possible, but a new token close to two layer colours.
- **Q5. Rules about conduct** (no sabotage, helmets, asking before powering up) cannot be confirmed in advance as facts. A: confirming them means "the team has been briefed", and the button says so. B: list them without a status.
- **Q6. A partial capability result.** A: counts as at risk. B: counts as not checked.
- **Q7. The changes to what exists:** the calendar mark, six measurement types, the `payload` category, and no future dates in the log. You then set the category of any existing payload part by hand. A: yes to all four. B: tell me which one not.
- **Q8. Correcting the active version.** A: allowed with a reason; the rule's confirmation is withdrawn, and removing a rule or a check is refused. B: never; each correction is a new version, and all 91 confirmations start again.
- **Q9. An alert whose evidence disappears** (the failing entry is deleted, a mass is emptied). A: it stays open as "Not confirmed fixed" until good data proves the rule is met. It can stay for weeks, for example until the loaded aircraft is weighed. B: it closes and the rule becomes "not checked", which lets a deletion hide a real violation.

## Review findings (schema-reviewer, security-reviewer) and what changed

Both agents reviewed the first draft on 2026-12-28. The sections above already include the accepted findings.

**Changed because of both**
1. An alert no longer closes when a check becomes "not checked". The draft closed it, so deleting an entry would have removed the banner (Q9).
2. Alert events name the change that caused them and its author. The draft relied on "the event just before".
3. Checks run in savepoints; an error keeps the last status and is shown on every page. The draft said "not checked", and on PostgreSQL the save would have failed.
4. The seed and model imports run the checks too.
5. The inspection mark joins the audited calendar fields.
6. Personal wording: the note stays out of the append-only audit; confirmations show their age.

**Changed because of the schema review**
1. Lock order written down: rule changes take the guard first, all others last. The draft could deadlock when a rule was corrected during an inventory save.
2. The inspection check also reads edits of the part itself. Changing "Rev B" to "Rev C" on a fitted propeller writes no unit event.
3. Reactivating a version no longer revives its old confirmations.
4. `RuleCheck` can be soft-deleted, has a unique constraint per type, and its constraints spell out `NOT NULL`.
5. `Alert` stores the limit; its clear reasons are `compliant`, `rule_changed` and `version`.
6. `outcome_inferred` marks an outcome that comes from p. 61, so the banner does not claim more than V7 says.
7. Archive first, then activate; unique clashes become messages, on the calendar too.
8. A draft can be discarded. The import updates a draft by code.
9. The measurement types moved to a migration of the `rules` app, safe against a name that exists and safe to reverse.
10. The banner and counts are grouped by rule. States are written only when they change.
11. An inspection date is a single day.

**Changed because of the security review**
1. No future dates in the log, and checks ignore them.
2. Activation lists what gets weaker and which alerts close, refuses an empty version, and notices a draft that changed meanwhile.
3. In the active version, deleting a rule or removing a check is refused.
4. A measurement type in use by a check cannot be retired or change its unit.
5. The banner is for approved users only, and a failure to read it does not break the page.
6. Drafts are visible to admins only.
7. The import needs a named admin, has a dry run and a size limit.

**Not taken, and why**
- *A constraint tying `CheckState` to its open alert:* an open alert may now go with "not checked", so the pair is no longer one-to-one. One function writes both, a test checks they agree, and `check_rules` repairs them.
- *Corrections to limits only through a new version:* it is your choice (Q8). With A the correction is audited, shown on the rule and cannot remove the check.
- *A tick for each weakened rule at activation:* one tick under the full list is enough for a team of eight.
- *Confirmations or measurements that expire:* the page shows their age. A fixed number of days would be a guess.
- *Never creating the guard row on the fly:* `get_or_create` is safe on a fixed primary key, and a missing row would block every save.
- *A unique `order` per version:* two rules with the same order do no harm.

## Decisions (Tunay, 2026-12-28)

- **Q1–Q9:** answer A for all.
- **Change 1.** New rule `weighed-parts-unchanged` (pp. 31, 41), `mandatory`, confirmed by a member. For 3c: the highest mass reached during the competition is the one used (p. 41).
- **Change 2.** Loaded and unloaded take-off mass are two measurement types. `takeoff_mass` stays the loaded one. The limit applies to the heaviest payload set.
- **Change 3.** The referee's say on a missing failsafe surface (p. 33) is in `failsafe-surfaces` and R7.
- **Change 4.** Only `eliminated` and `cannot_fly` raise the banner on every page; the rest shows in the status light and on the Rules page. Recorded as D70, which refines D43.
