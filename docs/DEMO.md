# The 10-minute demo

**What the team gains:** one place for what we did, what we know and what is left.

- **Nobody repeats work or loses it.** Every test, decision and part is written down once, with its author and date.
- **We see trouble early.** Too heavy, a rule broken, a deadline near: every page says so, months before the inspection.
- **We work on what gives points.** The Score page shows which improvement is worth the most.
- **The report and the paper write themselves faster.** The evidence is already there, dated and searchable.

## Show it

| Min | Show | Say |
|---|---|---|
| 2 | **Architecture:** the V-model, then one element on Physical and its trace | "This part exists because of this need. Nothing is there without a reason." |
| 1 | Tick one step under the diagram | "This is how we see how far we are." |
| 3 | **A teammate's phone:** New entry, Test, a title, tap one capability, add a photo, Save. Then your screen: **Test analysis** | "Half a minute in the field, and the result is already counted." |
| 2 | **Inventory:** put a part On aircraft and give it 4,500 g. The red banner appears | "Over 4 kg we are eliminated. We learn it today, not at the inspection." |
| 1 | **Score**, then **Activity** | "What gains the most, and who did what." |
| 1 | Ask: **do we use it?** | "If yes: who enters what, from which day?" |

Everything happens in a copy, so try anything. Nothing typed in the demo is kept. Your database, uploads and `.env` are only read.

## Start and stop

1. *For phones:* Windows Settings > Network & internet > Mobile hotspot > On (up to 8 devices; the laptop must have an internet connection to share).
2. In PowerShell, in the project folder: `.\tools\demo.ps1` (this laptop only: add `-LaptopOnly`).
3. For phones it asks to open the firewall for the hotspot only, then Windows asks for administrator rights. If you say no, the demo runs on this laptop.
4. Sign in with the first printed account. Give the other three to teammates, with the address, typed with `http://`.
5. Stop with Ctrl+C. Then `.\tools\demo.ps1 -Clean` removes whatever is left, also after a crash, and says so.

The connection is not encrypted: **nobody types a real password.** Real accounts cannot sign in to the copy.

## The day before, with a real phone

- [ ] Hotspot on, script started, both questions answered with Yes.
- [ ] The phone joins the hotspot and opens the printed address. If not: is mobile data off, was `http://` typed?
- [ ] Sign in as `one@demo.test`. Log a test with a photo from the camera. It shows in Test analysis on the laptop.
- [ ] A second phone signs in at the same time.
- [ ] Ctrl+C: the page no longer opens on the phone. `-Clean` says that nothing is left.
- [ ] Phones cannot connect in the room? Use `-LaptopOnly` and log the test on the laptop in a narrow window.
