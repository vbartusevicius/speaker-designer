# What DIY speaker builders need, and what we should offer

Research date: 31 December 2026. Sources are forum threads, tool vendor pages and CNC shop instructions.

**How far to trust this.** No survey exists, so the ranking is a judgement based on how many independent sources raise a problem and whether it ruins a build. diyAudio, Reddit and Parts Express Tech Talk blocked reading, so the biggest communities are under-represented. Items marked (S) were seen only as search summaries.

## The short answer

The biggest pain is **trust**: builders do not know whether the design on the screen will sound right before they pay for wood and crossover parts. More simulation detail does not solve that. Honest labels, easy use of real measurements, and a safe buying order do.

Our strength is that one model drives the sound, the wood, the circuit board and the shopping list. No tool we looked at covers all four. The gap is between "simulated" and "I dare to order this".

## Biggest pains

| # | Pain | Evidence | What we had before | Gap then |
|---|---|---|---|---|
| 1 | Getting measurements that can be trusted (timing, near/far-field merging) | Strong, 2009-2025 [1][2] | FRD/ZMA upload, automatic low-end merge | No checks on the file, no guide |
| 2 | Crossover design: "by far the most difficult thing to do well" [3] | Strong | Auto-tune, buyable parts, SPICE check, board | Tuned on one axis only, no part-tolerance view |
| 3 | Not knowing how far to trust a simulation [4] | Strong | A "measured" flag per driver | Result does not say how sure it is |
| 4 | Wasting money on a bad first design [5] | Moderate to strong | Budget search, shopping list | No buying order, no proven designs |
| 5 | Cutting the baffle without the right tools | Moderate | DXF, 1:1 templates, cut list | No sheet layout, nothing for "I only have a saw" |
| 6 | Finishing MDF (seams showing through) | Moderate, mostly older (S) | Nothing | Weak fit for software: a checklist is enough |
| 7 | Tools that are too complex, or Windows only [6] | Moderate | Browser app, three steps | Already an advantage: keep it simple |
| 8 | Real drivers differ from the datasheet [7] | Moderate | Custom drivers | No "does my box still work?" check |
| 9 | Total cost in the EU | Moderate, dated | Prices and stock per driver | Shipping and VAT missing, parts are estimates |

## What paid tools sell

| Tool | Price | What people pay for |
|---|---|---|
| FINEBox PRO [8] | $3,100 | Heat and loss of output at high power |
| FINE X-over [9] | $2,300 | Crossover optimiser with power per part |
| AKABAK 3 [10] | €1,988 | Boundary-element simulation for commercial use |
| Klippel | about €15,550 | Measured large-signal driver data |
| BassBox 6 Pro [11] | $149 | Many box shapes, wizard, driver database |
| Sub Box Calculator [12] | $4.99/month, $39.99 for life | Extra box types, CNC files, port STL |
| CutList Optimizer app [13] | $4.99/month | Sheet layout with saw kerf and grain |
| Single plan on Gumroad [14] | $19.99 | DXF, nested sheet, STEP, 1:1 templates |

**Free elsewhere, so not worth charging for:** off-axis and power response, optimiser, measurement merging, passive radiator, bandpass and DSP export. VituixCAD, the reference tool, does nearly all of it and is free for private use (S).

**Not found in any tool we checked:** live crossover cost, and part-tolerance analysis. Not finding it is not proof that nobody has it.

## Status

Items 1 to 6 below were built on 31 December 2026. Item 7 is open: we looked at four openly published designs and none had both a clear licence and published measurements, so it needs a builder who gives written permission. Item 6 covers one shop, because all priced drivers link to it; a "fewest shops" basket needs prices from a second shop.

## What to build, in order

1. **DSP export.** Active mode is our default, yet the user has to retype every filter. Write biquad files for miniDSP, CamillaDSP and Equalizer APO, and a type-in table for Hypex. The formats are documented [15][16][17]. Watch out: miniDSP flips the sign of a1 and a2, and the sample rate (48 or 96 kHz) must match the device. *Small job, high value, easy to test.*
2. **Confidence and buying order.** Label each result as datasheet, digitised or measured. Draw a band from part tolerance (capacitors 5 %, coils 3 %, resistors 5 %) and driver spread. Split the shopping list: drivers first, then wood, then measure, then crossover parts. *Small to medium. Answers pains 3, 4 and 8.*
3. **Measurement assistant.** Check the uploaded file: missing phase, wrong level, too few points, delay that does not match the other drivers. Show steps for REW, then re-tune and show what changed. *Medium. Answers pain 1.*
4. **Off-axis response.** Our tuner looks at one axis. Add horizontal and vertical curves and an estimated in-room curve, and let the tuner use them. This is the largest acoustic gap against VituixCAD. *Medium to large. Read the CTA-2034 standard first. Show a preference score last, if ever, and only labelled "simulated".*
5. **Saw-user pack.** Sheet layout with kerf, plus a page to send to a CNC shop (material, thickness, quantity, grain, cutter size). Our DXF layers already carry depth, which is what the shops ask for [18]. *Small to medium.*
6. **Landed cost.** Shipping per shop, a VAT note, and fewest-shops basket. *Medium. Shipping tables go stale, so keep them in one data file.*
7. **Proven designs.** Start from a design somebody built and measured. *Little code, but it needs real builds and permission from the designers.*

**Later, only if users ask:** passive radiator, bandpass, simplified power compression, STL for ports.

**Do not build now:** horns and transmission lines (Hornresp is free and trusted), AutoCAD-style editing, a preference score as a headline number.

## If this should earn money

Hobby web tools charge about $5 a month or $40 once; professional tools start near $2,000. Our hobby features compete with free tools, so keep design free. The build pack is the part people already pay for (about $20 per design). Prices are evidence that others sell this, not that our users will buy it.

## Test before building

Ask 5 to 10 builders: what stopped your last project, did you measure, which DSP do you own, who cut your panels? The answers can reorder items 1 to 5. The weakest assumption here is demand for tolerance bands: they are cheap to add, but we found no builder asking for them.

## Sources

1. https://diy.midwestaudio.club/discussion/3006/vituixcad-remedial-help-needed
2. https://www.avnirvana.com/threads/merge-function-without-compensation.4893/latest
3. https://www.stereonet.com/forums/topic/98608-beginner-crossover-design-advice/
4. https://www.audiosciencereview.com/forum/index.php?threads/diy-speakers-only-using-vituixcad2.33993/
5. https://www.sites.google.com/site/undefinition/diy-speaker-faqs/diy-faqs-provendesigns
6. https://diy.midwestaudio.club/discussion/2794/what-software-do-you-use
7. https://www.avnirvana.com/threads/measured-t-s-parameters-for-visaton-w200s%E2%80%918-%E2%80%93-they-are-way-off-the-datasheet-why.15365/
8. https://loudsoft.com/loudspeaker-design-software/finebox/
9. https://loudsoft.com/loudspeaker-design-software/fine-x-over/
10. https://www.randteam.de/Commercial/Order.html
11. https://www.ht-audio.com/pages/BassBoxPro.html
12. https://subboxcalculator.com/pricing
13. https://apps.apple.com/us/app/id6465744401
14. https://notmatteo.gumroad.com/l/gwzns/landing/embed
15. https://www.audiohobby.eu/img/cms/MiniDSP/2x4-HD-Kit/pdf_MiniDSP_2x4-HD-Kit_2.pdf
16. https://github.com/HEnquist/camilladsp
17. https://sourceforge.net/p/equalizerapo/wiki/Configuration%20reference/
18. https://hubworkshop.squarespace.com/file-guide
