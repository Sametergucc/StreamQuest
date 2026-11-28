# Real GTA V race fixtures

These unaltered screenshots were sourced for Phase 5 OCR acceptance review. The user confirmed commercial rights for GTA V content. Each source is attributed below. Do not describe generated OCR smoke images as gameplay fixtures.

| Fixture | Source | Purpose and observed result |
| --- | --- | --- |
| `gta5-race-result-cfx-forum.jpeg` | [Cfx.re results-screen discussion](https://forum.cfx.re/t/final-mission-race-results-scaleform/4763554) · [image](https://forum-cfx-re.akamaized.net/original/4X/0/2/5/0257221f3ac053c715c1b13d7c5dea4d049a572b.jpeg) | Real Stunt Race result table. `oakesfresh` in row 1; adapter returned `SUCCESS` at 80.10 OCR points. |
| `gta5-race-result-gtforums.jpg` | [GTAForums Hotring discussion](https://gtaforums.com/topic/930859-%F0%9F%93%B0-triple-rewards-on-hotring-circuit-issi-classic-and-rc-bandito-races/page/4/) · [image](https://i.imgur.com/OIxEd5F.jpg) | Real Hotring result table. `bigraj70501` is row 1 and `bimbi2388` is row 2; adapter returned `FAILURE` for the row-2 player at 69.18 OCR points. An absent player routes to manual review. |
| `gta5-midrace-no-results-gtaboom.jpg` | [GTA BOOM street-race guide](https://www.gtaboom.com/los-santos-tuners-reputation-guide-ef47) · [image](https://media.gtaboom.com/variants/1920/media/images/bc/16/Street-Race-Pic-Reputation-Level.jpg) | Real in-race frame showing `POSITION 4/5`, lap and time, without a result table. Adapter routes it to manual review. |
| `gta5-race-result-ibtimes.png` | [IBTimes race guide](https://www.ibtimes.sg/gta-5-online-money-making-guide-how-earn-gta500k-per-hour-become-quick-millionaire-8038) · [image](https://data.ibtimes.sg/en/full/7012/gta-5-online.png) | Lower-resolution real result table. Tesseract scored 31.55 on the full frame; the result header/player were not confidently extracted, so it remains manual review. |

Observed OCR uses Tesseract `5.5.3.20260724` with English data. These measurements are fixture observations, not a statistically calibrated confidence threshold. The 55-point threshold remains provisional. The result-table path scans the first five ranked rows; players outside those rows remain eligible for manual review.

Phase 5 closeout: all five real screenshot upload/worker/PostgreSQL cases and duplicate rejection passed in the 49-test API suite. A separate threshold review evaluates each case at original, 75% and 50% resolution; derived inputs are not counted as additional independent gameplay. Fifteen OCR observations produce 45 threshold evaluations with no incorrect automatic outcomes in this sample. See `docs/PHASE5_ACCEPTANCE.md` and `docs/PHASE5_THRESHOLD_RESULTS.json` for the decision to retain 55 provisionally and its limitations.
