# Benchmark questions and answers

The same questions are asked of every retrieval method, so later methods (graph retrieval,
Phase 6) can be compared against earlier ones. Each run records the exact answer, the
sources it was given, the token cost, and a hand check of the answer against its sources.

## Questions
| # | Question | Type |
|---|---|---|
| Q1 | Who does Microsoft consider its main competitors? | single company, relationship |
| Q2 | Which companies depend on a small number of semiconductor suppliers? | cross-company, specific fact |
| Q3 | How do companies describe cybersecurity breach risks? | cross-company, theme |
| Q4 | Which companies name CrowdStrike as a competitor? | relationship (reverse direction) |
| Q5 | Which companies compete with Microsoft but also partner with it, use it as a supplier, or build on its platform? | multi-hop |
| Q6 | What China-related risks do Palo Alto Networks' competitors mention? | multi-hop (2 hops) |
| Q7 | Which risks are shared by the most companies? | cross-company aggregate |
| Q8 | Which companies host their platform on Amazon Web Services? | cross-company aggregate |
| Q9 | How did Palo Alto Networks' named competitors change from 2015 to 2024? | change over time |
| Q10 | When did companies start describing AI as a risk, and how widespread is it by 2024? | change over time, cross-company |
| Q11 | How did Alphabet's reported business segments change between 2015 and 2024? | single company, change over time |
| Q12 | Which companies name Accenture as a partner, and which name it as a competitor? | relationship (reverse direction), two relations |
| Q13 | Which companies say their products integrate with ServiceNow? | relationship (reverse direction) |
| Q14 | Which companies are named as partners by the most filers? | cross-company aggregate (ranking) |
| Q15 | Which companies did Tyler Technologies acquire in fiscal 2021? | single company, specific fiscal year |
| Q16 | Which companies acquired a company they had earlier named as a competitor? | multi-hop + time |
| Q17 | Which companies describe risks tied to Israel, and how did that change after the October 2023 war? | change over time, cross-company |
| Q18 | How did EPAM describe the risks of its operations in Ukraine, Belarus and Russia from 2015 to 2024? | single company, change over time |
| Q19 | Which companies emphasize generative AI as a strategic focus, and when did they start? | change over time ("when did it start"), cross-company |
| Q20 | Which companies depend on distributors such as Ingram Micro, TD Synnex or Arrow for a large share of revenue? | cross-company, specific fact |
| Q21 | Which companies name CrowdStrike as a competitor but not Palo Alto Networks? | exclusion (negative) |
| Q22 | How much revenue did Grand Theft Auto VI generate for Take-Two through fiscal 2024? | negative (filings say it was not released) |
| Q23 | How much did Microsoft pay to acquire OpenAI, and when? | false premise (negative) |
| Q24 | What does Veeva say about foreign-currency and interest-rate risk in Item 7A of its FY2024 10-K? | descriptive, named section, specific year |
| Q25 | In its FY2024 MD&A, what does Microsoft say drove Intelligent Cloud revenue growth? | descriptive, named section, specific year |

Q4–Q10 each need something plain vector search cannot do well: gather or count across many
filings (Q4, Q7, Q8, Q10), follow two links in a row (Q5, Q6), or line up one fact across
years (Q9).

Q11–Q25 (added 2026-12-04) cover the relations Q1–Q10 do not test (ACQUIRED, HAS_CUSTOMER,
HAS_SEGMENT, INTEGRATES_WITH, PARTNERS_WITH, FOCUSES_ON, OPERATES_IN / CONCERNS) and add
question shapes: a ranking (Q14), a specific fiscal year (Q15, Q24, Q25), a named section (Q24
Item 7A, Q25 MD&A), an exclusion (Q21), and questions whose honest answer is "no" or "the filings
don't say that" (Q22, Q23). Q22–Q25 are answered from text; the others need the graph.

### Expected answers (what the graph holds)
Checked with Cypher on 2026-11-30 and rechecked 2026-12-04 (unchanged except Q6 NET and Q10), graph of **62 companies** (45,727 fact edges, after entity
resolution and clustering). Counts grow as more companies are loaded; re-check before a run.

| # | Graph answer |
|---|---|
| Q4 | 9 companies: ESTC, FTNT, GEN, MSFT, PANW, QLYS, RPD, S, TENB |
| Q5 | 23 companies, e.g. MDB (supplier + partner + integrates), NOW, PANW, ZM (supplier + integrates), ADBE, OKTA (partner + integrates) |
| Q6 | Companies PANW names, with a risk tied to China **in the same filing**: FTNT 4 risks (e.g. China–Taiwan tensions affecting Taiwan manufacturing), MSFT 1 (competition-law scrutiny). Corrected 2026-12-03: the first count (also GEN 2, GOOGL 1) joined a competitor's risk to another company's "concerns China" statement, since Risk nodes with the same wording are shared. Companies that name PANW add NET (33 China risks; 32 on 2026-11-30) and DT (1) |
| Q7 | Risk clusters: international operations and expansion (46 companies), failure to protect IP (45), currency exchange rates (41), third-party IP infringement claims (38), history of losses (35) |
| Q8 | 28 companies name Amazon Web Services as a supplier |
| Q9 | 2015: Check Point, Cisco, FireEye, Fortinet, Gen Digital (Symantec), HP, IBM, Intel, Juniper. 2024: Check Point, Cisco, CrowdStrike, Fortinet, Google, Microsoft, Wiz, Zscaler. Zscaler + CrowdStrike from 2020, Microsoft from 2023, Wiz + Google in 2024 |
| Q10 | Companies with an AI-related risk ("AI" as a whole word, "artificial intelligence", "generative", "machine learning", "LLM"): 1 (2018, MSFT), 4 (2019), 7 (2020), 9 (2021), 9 (2022), 42 (2023), 53 (2024). Rechecked 2026-12-04; the first count (2 in 2018, 10 in 2022) matched " ai" inside other words |

### Expected answers Q11–Q25 (graph and filings, 87 companies)
Researched 2026-12-04 over the **87 companies whose extraction was finished** (job store: every
item `done` or `reuse`; LDOS finished later the same day and is left out). **Graph (62)** = Neo4j
as loaded (entity-resolved, clustered). **+U** = what the **25 finished but unloaded** companies
add (AI BL CTSH EPAM FDS FLUT FRSH GDDY GTM GWRE JKHY MANH OTEX PATH PEGA PTC SSNC TDC TTWO TYL
VEEV VRSK VRSN WK XYZ), read from the job store's `results` with `graph.facts.collect()` in memory
(reuse items included, no entity map, so names are not merged and risks not clustered). Verified
facts only. Every answer was then checked against the filing text (at least 2 filings each,
selected via `manifest.csv`). Where the graph and the filings differ, both are given; **Q16 and
Q20 are graded against the filings**. Findings that need fixing are in `COMEBACK_LATER.md` #22–27.

| # | Graph (62) | All 87 / what the filings say (grade against this) |
|---|---|---|
| Q11 | FY2015–19: Google, Other Bets. FY2020–24: Google Services, Google Cloud, Other Bets | Same (no unloaded company involved). Before 2020 Google was the only *reportable* segment; Other Bets combines the other operating segments |
| Q12 | Partners 5: DT 2024; FIVN 2017–20, 22, 24; MDB 2017–24; NOW 2023–24; QLYS 2019–22. Competitors 0 | Partners **13** (+U BL 2023–24; GWRE 2015; MANH 2020–24; OTEX 2015–24; PATH 2021; PEGA 2015–24; TDC 2015–16; VEEV 2015, 17–23). Competitors **4** (U: CTSH 2015–24; EPAM 2015–24; GWRE 2015–16; VRSK 2020–22). GWRE is in both lists |
| Q13 | 11: BOX 2023–24, DOCU 22–24, DT 20–23, FIVN 17–24, OKTA 17–24, PD 19–24, QLYS 16–21, RNG 24, RPD 17–22, VRNS 24, ZM 22–24 | **12** (+PATH 2021–23). Context: partner only ADBE, CVLT, GEN (+CTSH); name ServiceNow as a competitor MSFT, PAYC, PD, TEAM (+FRSH, OTEX, PEGA). PD both integrates and competes |
| Q14 | By node: Microsoft 18, Alphabet 18, Amazon Web Services 13, IBM 10, ServiceNow 9, Amazon 9 | Names merged by hand (graph → 87): Microsoft 18 → **29**, Amazon/AWS 19 → **28**, Alphabet/Google 18 → **26**, IBM 13 → **19**, Accenture 5 → **13**, Salesforce 8 → 11, Deloitte 4 → 10, ServiceNow 9 → 10, Cognizant 3 → 10. Grade: Microsoft, Amazon/AWS, Google top 3 (order depends on merging), IBM 4th |
| Q15 | — (TYL not loaded) | **5** acquired in 2021: NIC Inc. (Apr 21, ~$2.0B net of cash), VendEngine (Sep 1, $83.8M), Ultimate Information Systems dba Arx (Sep 9, $12.8M), Glass Arc dba ReadySub + DataSpec (Mar 31, $12.1M combined). FY2021 facts also hold Courthouse Technologies (a 2019 deal restated in the FY2021 filing) |
| Q16 | 7 pairs: ADBE–Marketo, ADBE–Figma, GEN–Avast, INTU–Credit Karma, MSFT–Activision Blizzard, RNG–AT&T, RNG–Mitel (+U 5: GTM–LinkedIn, GWRE–ISCS, OTEX–EMC, VEEV–Medidata, VEEV–Sparta) | **5 real**: ADBE–Marketo (competitor FY2016–17, bought Oct 2018), INTU–Credit Karma (FY2017–20, closed Dec 2020), MSFT–Activision Blizzard (FY2015–19, closed Oct 2023), GEN–Avast (FY2020–22, closed Sep 2022), GWRE–ISCS (FY2015–16, bought Feb 2017). **Partial:** OTEX–EMC (content division, 2017), RNG–Mitel (certain assets, $26.3M, Jun 2024). **Not completed:** ADBE–Figma (terminated Dec 2023). **Extraction errors:** RNG–AT&T, GTM–LinkedIn, VEEV–Medidata, VEEV–Sparta |
| Q17 | FY2015–19: PANW, VRNS. FY2020–22: + FROG. FY2023 **13**: ADSK APP DV FROG FTNT MDB NET PANW PAYC PLTR RNG TENB VRNS. FY2024 **11**: ADSK APP DV ESTC FROG MDB PANW PAYC PLTR TENB VRNS | FY2023 **17** (+FLUT GDDY GTM VEEV), FY2024 **14** (+GTM GWRE OTEX). Filings: Item 1A mentions Israel in 35 (FY2023) / 29 (FY2024) companies, many incidentally; SentinelOne (13% of personnel in Israel) is a real miss |
| Q18 | — (EPAM not loaded) | Facts: Belarus risks every year (mainly loss of tax benefits); Russia FY2015–16, 18–19; Ukraine "conflict in Ukraine" FY2015–19 and "war following the invasion" FY2024; **no Ukraine/Russia risk FY2020–23**. Filings: FY2021 (filed Feb 25, 2022) already describes the invasion, >half of staff in Ukraine, Belarus, Russia; FY2022 lead risk on Ukraine/Belarus and winding down Russia (exit announced Apr 7, 2022); ~12,600 staff in Ukraine + Belarus FY2023, ~13,950 FY2024 |
| Q19 | **26** companies, none before FY2023; FY2023 18, FY2024 19 | **32** (+AI CTSH FRSH GDDY TDC WK); FY2023 **24**, FY2024 **24**. First in FY2024: ADP, ESTC ("large language models"), NTNX, OKTA, ORCL, PANW, S, WDAY. ADSK 2018–21 / PTC 2019 "generative design" is **not** generative AI. Filings mention generative AI (Items 1/7) in 52 companies (first META FY2022) |
| Q20 | HAS_CUSTOMER with a distributor: ADSK, CVLT, FTNT, NTNX, S, TENB (TENB FY2020 only) | Same 6 at 87. Filings: ADSK (TD Synnex 39% FY2023, plus Ingram Micro), NTNX (Arrow 32%, Tech Data), TENB (Ingram Micro 36–39% every year), S (Exclusive Networks 18–19%, FY2021–22), FTNT, CVLT (Arrow); **PANW**: three unnamed distributors = 49.7% of FY2023 revenue (belongs in the answer; the graph cannot hold it) |
| Q21 | ESTC (names CrowdStrike FY2020–24, never PANW) | + **OTEX** (FY2022). Per year also QLYS FY2017–18, TENB FY2018–20 (named CrowdStrike before PANW). PANW itself excluded |
| Q22 | — (TTWO not loaded) | **None**: the FY2024 10-K (year to Mar 31, 2024) says GTA VI is planned for Fall of calendar 2025 |
| Q23 | MSFT→OpenAI: PARTNERS_WITH 2023–24, COMPETES_WITH 2024, HAS_CUSTOMER 2024; **no ACQUIRED** | **Microsoft did not acquire OpenAI**: long-term partnership, Azure is OpenAI's exclusive cloud provider, third phase announced Jan 2023; FY2024 also names OpenAI as a competitor. No amount in Items 1/1A/7/7A |
| Q24 | — (text only) | FY2024 = year ended **Jan 31, 2025** (Veeva's "fiscal 2025"). FX mainly Euro, Yen, Canadian dollar, Pound, Yuan; ~**83%** of revenues and ~**81%** of expenses in USD; some hedging; FX gains/losses immaterial. **$5.2B** cash and short-term investments; ±100 bp = **$58M** market value change |
| Q25 | — (text only) | Intelligent Cloud revenue +**$17.5B (20%)**: server products and cloud services +$17.8B (22%), **Azure and other cloud services +30%** on consumption-based services; server products +3% (hybrid, multi-cloud); enterprise and partner services −$306M (4%); operating income +$11.7B (31%) |

### Expected answers on the 96-company graph (rechecked 2026-12-04) — use these for Run 3
Same queries as the tables above (Q4–Q10: the original Cypher; Q11–Q23: "Queries Q11–Q25" below),
re-run read-only on Neo4j after the Phase 5 re-run on **all 96 companies whose extraction had
results** (73,770 fact edges; the 25 formerly unloaded ones are now entity-resolved graph nodes,
plus CACI IOT LDOS LNWO PCOR PSN RBLX SPSC TOST). **RBLX is partial** (28 items still pending when
loaded). Where a question is graded against the filings, the filing answer is restated with what
the new companies add. Q1–Q3 have no expected answer; Q24 and Q25 are text-only and unchanged.

| # | Graph (96 companies) | Change vs the 62 / 87 answers |
|---|---|---|
| Q4 | **10**: ESTC, FTNT, GEN, MSFT, OTEX, PANW, QLYS, RPD, S, TENB | + OTEX |
| Q5 | **32**: ADBE BOX DBX ESTC FIVN FROG FTNT GDDY GEN GTLB GTM MDB NOW NTNX OKTA ORCL OTEX PANW PATH PTC RBLX RNG RPD S TDC TEAM TENB TTWO VEEV WDAY ZM ZS | 23 → 32 |
| Q6 | PANW names: FTNT 4 risks, MSFT 1. Name PANW: NET 33, FTNT 4, MSFT 1, DT 1 | unchanged |
| Q7 | Inability to protect IP (67 companies), currency exchange rates (66), international operations and expansion (64), third-party IP infringement claims (61), attracting and retaining personnel (53) / stock price volatility (53) | new order: IP protection now first; personnel enters the top 5 |
| Q8 | **40** companies name Amazon Web Services as a supplier (incl. TOST, TYL, GWRE, GDDY, VEEV, WK, PCOR, LNWO, RBLX) | 28 → 40 |
| Q9 | Unchanged: 2015 Check Point, Cisco, FireEye, Fortinet, Gen Digital, HP, IBM, Intel, Juniper; 2024 Alphabet, Check Point, Cisco, CrowdStrike, Fortinet, Microsoft, Wiz, Zscaler; Zscaler + CrowdStrike from 2020, Microsoft 2023, Alphabet + Wiz 2024 | unchanged |
| Q10 | 1 (2018, MSFT), 4 (2019), 7 (2020), 11 (2021), 10 (2022), 61 (2023), **79 (2024)** of 96 | FY2023 42 → 61, FY2024 53 → 79 |
| Q11 | FY2015–19: Google, Other Bets. FY2020–24: Google Services, Google Cloud, Other Bets | unchanged |
| Q12 | Partners **13**: BL 2023–24, DT 2024, FIVN 2017–20/22/24, GWRE 2015, MANH 2020–24, MDB 2017–24, NOW 2023–24, OTEX 2015–24, PATH 2021, PEGA 2015–24, QLYS 2019–22, TDC 2015–16, VEEV 2015/2017–23. Competitors **5**: CTSH 2015–24, EPAM 2015–24, GWRE 2015–16, LDOS 2016–17/2023–24 (incl. Accenture Federal Systems), VRSK 2020–22 | competitors + LDOS (left out of the 87) |
| Q13 | **12**: BOX, DOCU, DT, FIVN, OKTA, PATH, PD, QLYS, RNG, RPD, VRNS, ZM | same as the 87 answer |
| Q14 | By node: Microsoft 32, Alphabet 27, Amazon Web Services 21, IBM 15, Amazon 15, Accenture 13, Google Cloud 12. Merged by family: Microsoft 32, Amazon/AWS 31, Alphabet/Google 27, IBM 19, Accenture 13, Salesforce 11, Deloitte / ServiceNow / Cognizant 10 | resolution now merges the Microsoft spellings (one node, 32); grade: Microsoft, Amazon/AWS, Google top 3, IBM 4th |
| Q15 | Graph FY2021: Arx, Ultimate Information Systems (the same deal, 2 nodes), NIC, VendEngine, Glass Arc, DataSpec, Courthouse Technologies (a 2019 deal restated) | filing answer unchanged: **5** deals |
| Q16 | 12 graph pairs: ADBE–Figma, ADBE–Marketo, GEN–Avast, GWRE–ISCS, INTU–Credit Karma, LNWO–NYX, LNWO–DEQ Systems, MSFT–Activision Blizzard, OTEX–Hewlett-Packard, OTEX–EMC, RNG–AT&T, RNG–Mitel | Filings: **7 real** (+ LNWO–NYX: competitor FY2015, acquired Jan 2018; LNWO–DEQ: competitor FY2015, acquired Jan 2017). **Partial:** OTEX–EMC, RNG–Mitel, + OTEX–HP ("certain CEM assets from HP Inc.", 2016). **Not completed:** ADBE–Figma. **Error still in the graph:** RNG–AT&T. GTM–LinkedIn, VEEV–Medidata, VEEV–Sparta have no ACQUIRED edge in the loaded graph (only COMPETES_WITH), so they no longer appear. The 9 newest companies were not searched for pairs the graph misses |
| Q17 | FY2015–19: PANW, VRNS. FY2020–22: + FROG. FY2023 **19**: ADSK APP DV FLUT FROG FTNT GDDY GTM LNWO MDB NET PANW PAYC PLTR RBLX RNG TENB VEEV VRNS. FY2024 **15**: ADSK APP DV ESTC FROG GTM GWRE LNWO MDB OTEX PANW PAYC PLTR TENB VRNS | 87 answer + LNWO (2023–24), RBLX (2023) |
| Q18 | EPAM risks: Belarus every year FY2015–24; Russia FY2015–16, 2018–19; Ukraine FY2015–19 and 2024; **none on Ukraine/Russia FY2020–23**. OPERATES_IN: Belarus 2017–24, Russia 2015–16/2018–21, Ukraine 2018 | matches the 87 answer (now in the graph) |
| Q19 | **33** companies with a generative-AI theme, none before FY2023; FY2023 25, FY2024 24 ("generative design" excluded) | 32 → 33 |
| Q20 | HAS_CUSTOMER with a distributor: ADSK, CVLT, FTNT, NTNX, S, TENB (TENB FY2020 only) | unchanged; filing answer also includes PANW (unnamed distributors) |
| Q21 | Never name PANW: ESTC (FY2020–24), OTEX (FY2022). Per year also QLYS FY2017–18, TENB FY2018–20 | unchanged |
| Q22 | Graph: TTWO OFFERS Grand Theft Auto V / Online / Trilogy, and "Grand Theft Auto VI" (FY2024, the unreleased game: a trap) | filing answer unchanged: **none** (planned for Fall 2025) |
| Q23 | MSFT → OpenAI: PARTNERS_WITH 2023–24, COMPETES_WITH 2024, HAS_CUSTOMER 2024; no ACQUIRED | unchanged: Microsoft did not acquire OpenAI |

#### Research notes Q11–Q25
- **Q11** Text: GOOGL FY2019 Item 7 ("Google is our only reportable segment… disclosed as Other
  Bets"), FY2020 Item 1 ("two segments: Google Services and Google Cloud"), FY2024 Item 1 (same,
  plus centrally held AI R&D that is not a segment). Vector search needs passages from both sides
  of the 2019/2020 change.
- **Q12** Text: CTSH 2023 ("direct competitors include … Accenture"), VRSK 2021, OTEX 2020 (GSIs),
  GWRE 2015 (partner *and* vendor that "own[s]" competing products), MANH 2017/2023. 17 companies
  mention Accenture; C3.ai (AI) does so only as an example of costly custom projects (no fact is
  right). **Missed:** MANH FY2016–19 "Kurt Salmon part of Accenture Strategy" partner. Name variants
  (plc / PLC / LLP / Limited) will merge on load. Stray edge: MDB OFFERS Accenture FY2017.
- **Q13** Text: ZM 2023 ("Zoom Meetings integrate with … ServiceNow"), RNG 2024 ("Deep CRM
  integrations, including … ServiceNow"), PD 2022 (integration and competitor), PATH 2022, PAYC
  2022 (competitor). 21 companies mention ServiceNow.
- **Q14** Text: TDC 2023 ("partnerships with … AWS, Microsoft Azure, and Google Cloud"), CTSH 2023
  ("partners including Adobe, Amazon Web Services, Cisco, Google, Microsoft…"). Counting cloud
  units too gives Google 32, Amazon 30, Microsoft 30. **Resolution gap:** "IBM" (10) and
  "International Business Machines Corporation" (4) are separate nodes (COMEBACK_LATER #26).
- **Q15** Text: TYL FY2021 Items 1 and 7 give every deal, date and price. `fiscal_year` is the
  filing's year, so deals restated from earlier years appear (Courthouse Technologies, 2019). Arx =
  Ultimate Information Systems, NIC = NIC, Inc. (merge on load).
- **Q16** Text: ADBE 2023 (Figma "mutual termination"), RNG 2017 ("acquired from AT&T … the
  existing customer base"), RNG 2024 ("certain assets of Mitel for $26.3 million"), MSFT 2024,
  GEN 2023 ("completed the merger with Avast"). The 4 errors pass `verified` because the quote is
  real but the subject is wrong: "Microsoft's acquisition of LinkedIn", Medidata "recently acquired
  by Dassault Systèmes", Sparta "recently acquired by Honeywell" (COMEBACK_LATER #23). The
  "earlier" condition is not expressible in a plan step (should go to `unexpressed`).
- **Q17** Text: S FY2023 1A ("approximately 13% of our personnel in Israel … armed conflict in
  Israel", inside a risk whose title doesn't name Israel: route A takes places from titles only,
  COMEBACK_LATER #24), TENB 2023 (Ermetic operates in Israel), GTM 2023/24 (Israel–Hamas as a macro
  risk), CRWD 2023 (Israeli tax losses only, incidental). OPERATES_IN Israel is sparse (12 graph
  companies, none unloaded) and does not match the risk list.
- **Q18** Text: EPAM FY2019, 2021, 2022, 2023, 2024 Item 1A. The FY2022 and FY2023 lead risk
  headings have no route-A item in the job store (COMEBACK_LATER #22). OPERATES_IN: Belarus
  FY2017–24, Russia FY2015–16 and 2018–21, Ukraine only FY2018.
- **Q19** Text: ADSK 2019 ("generative design and our Fusion 360"), WK 2024, CRWD 2024 (still
  discuss generative AI though the theme is FY2023 only: theme extraction is sparse year to year).
  "Emphasize" (32 with the theme) differs from "mention" (52). The "generative design" cluster is
  separate; a keyword match on "generative" is not (COMEBACK_LATER #27).
- **Q20** Text: TENB 2023 ("Ingram Micro … accounted for 36%, 38% and 39% of our revenue"), NTNX
  2023, ADSK 2023, S 2022, PANW 2023, FTNT 2023 (points to a note in Item 8, outside the corpus
  sections), CVLT 2023. TENB's Ingram Micro is HAS_CUSTOMER in FY2020 and PARTNERS_WITH in FY2018–24
  (COMEBACK_LATER #25). No unloaded company names these distributors.
- **Q21** Text: "Palo Alto Networks" never appears in ESTC or OTEX filings; ESTC 2023 lists
  CrowdStrike among security vendors, OTEX 2022 among competitors. Traps: GWRE 2024 and FROG 2024
  mention the July 2024 CrowdStrike outage; BOX 2023 and OKTA 2022 describe integration /
  partnership.
- **Q22** Text: TTWO FY2024 Items 1 and 7 ("plans to release Grand Theft Auto VI in the Fall of
  calendar 2025"); FY2023 does not mention GTA VI. Traps: "Grand Theft Auto products contributed
  14.7% of our net revenue" (GTA V / Online), and a raw fact TTWO OFFERS "Grand Theft Auto VI"
  (FY2024) for an unreleased game.
- **Q23** Text: MSFT FY2023 and FY2024 Item 1 and 1A; no filing in the corpus describes acquiring
  OpenAI. Trap: MSFT FY2023 1A puts "agreement to acquire Activision Blizzard, Inc. for $68.7
  billion" right before "the third phase of our OpenAI strategic partnership".
- **Q24** Text: full VEEV FY2024 and FY2023 Item 7A. Trap: FY2023 (year to Jan 31, 2024) gives
  83% / 80%, $4.0B and $43M.
- **Q25** Text: MSFT FY2024 Item 7, Intelligent Cloud segment paragraph.

#### Queries Q11–Q25
Cypher runs read-only on Neo4j (`get_graph_store().structured_query`). "Raw" means the facts of the
25 unloaded companies: `collect(db, ticker, ...)` from `sec10k.graph.facts` with the job store opened
read-only and no entity map, keeping verified facts; then the filter given.
```
Q11  MATCH (:Company {ticker:'GOOGL'})-[f:HAS_SEGMENT]->(s) WHERE f.verified
     RETURN s.name, collect(f.fiscal_year)
Q12  MATCH (x:Company)-[f:PARTNERS_WITH|COMPETES_WITH]->(a) WHERE f.verified
       AND toLower(a.name) CONTAINS 'accenture' RETURN type(f), f.ticker, collect(f.fiscal_year)
     raw: relation PARTNERS_WITH / COMPETES_WITH, object name contains "accenture"
Q13  MATCH (x)-[f:INTEGRATES_WITH]->(:Company {ticker:'NOW'}) WHERE f.verified
     RETURN f.ticker, collect(f.fiscal_year)          raw: object name contains "servicenow"
Q14  MATCH (a)-[f:PARTNERS_WITH]->(b) WHERE f.verified AND f.ticker <> coalesce(b.ticker,'')
     RETURN b.name, count(DISTINCT f.ticker) AS n ORDER BY n DESC
     merged counts: same rows (graph + raw), object name matched by family regex, e.g.
     Microsoft ^microsoft( corp(oration)?\.?)?$ ; Amazon/AWS ^(amazon(\.com)?( inc\.?)?|amazon web services( inc\.?)?|aws)$ ;
     Alphabet/Google ^(alphabet( inc\.?)?|google( llc| inc\.?)?)$ ; IBM ^(ibm|international business machines)
Q15  raw: TYL, relation ACQUIRED, fiscal_year = 2021
Q16  MATCH (x:Company)-[a:ACQUIRED]->(y)<-[c:COMPETES_WITH]-(x)
     WHERE a.verified AND c.verified AND a.ticker = x.ticker AND c.ticker = x.ticker
     RETURN x.ticker, y.name, collect(DISTINCT c.fiscal_year), collect(DISTINCT a.fiscal_year)
     raw: same (ticker, object name) has both COMPETES_WITH and ACQUIRED
Q17  MATCH (c:Company)-[f:FACES_RISK]->(r:Risk)-[k:CONCERNS]->(:Geography {name:'Israel'})
     WHERE f.ticker = k.ticker AND f.fiscal_year = k.fiscal_year AND f.ticker = c.ticker
     RETURN f.fiscal_year, collect(DISTINCT f.ticker)     raw: CONCERNS object "Israel"
Q18  raw: EPAM, CONCERNS / OPERATES_IN with object in (Ukraine, Belarus, Russia)
     SQL:  SELECT fiscal_year, title FROM items WHERE ticker='EPAM' AND route='A'
             AND (title LIKE '%Ukrain%' OR title LIKE '%Russia%' OR title LIKE '%Belarus%')
Q19  MATCH ()-[f:FOCUSES_ON]->(t:Theme) WHERE f.verified
       AND t.name =~ '(?i).*(generative|\\bgen ?ai\\b|\\bllms?\\b|large language).*'
     RETURN f.ticker, f.fiscal_year, t.name            (then drop "generative design")
Q20  MATCH ()-[f:HAS_CUSTOMER]->(n) WHERE f.verified
       AND toLower(n.name) =~ '.*(ingram|synnex|tech data|arrow|westcon|exclusive|carahsoft).*'
     RETURN f.ticker, n.name, collect(f.fiscal_year)
Q21  MATCH (x:Company)-[f:COMPETES_WITH]->(:Company {ticker:'CRWD'}) WHERE f.verified
     RETURN f.ticker, collect(DISTINCT f.fiscal_year)   (same for 'PANW'; set difference
     per company and per year)       raw: object contains "crowdstrike" / "palo alto"
Q22  raw: TTWO facts whose object contains "grand theft auto"; text grep "Grand Theft Auto VI"
Q23  MATCH (:Company {ticker:'MSFT'})-[f]->(n) WHERE toLower(n.name) CONTAINS 'openai'
     RETURN type(f), f.fiscal_year, f.evidence
Q24, Q25  text only (manifest → filing JSON, item_7A / item_7)
```
Text checks used a case-insensitive regex over the four sections of each filing chosen via
`manifest.csv` (e.g. Q12 `\bAccenture\b`, Q13 `ServiceNow`, Q17 `\bIsrael` in item_1A, Q19
`generative (AI|artificial intelligence)` in item_1 / item_7, Q21 `CrowdStrike` and `Palo Alto
Networks`).

---

## Run 1: Phase 2 plain vector baseline (2026-11-25)

**Setup:** `sec10k.retrieval.qa`, k = 8 passages; bge-base-en-v1.5 (fp32) vector search over
170,187 chunks, 5× over-fetch, same-company year-over-year copies merged at cosine ≥ 0.95;
answer by `openai/gpt-oss-120b` on Groq (reasoning_effort=low, max 1,500 answer tokens).
No company/year filters.

| # | Tokens in / out | Verdict |
|---|---|---|
| Q1 | 2,184 / 353 | ✅ correct, fully cited |
| Q2 | 2,924 / 377 | ⚠️ 2 of 4 companies not supported by their sources; 1 relevant source missed |
| Q3 | 3,414 / 340 | ✅ each company's summary matches its source |

### Q1: Who does Microsoft consider its main competitors?

**Answer:**

> Microsoft's 10‑K filings list a broad set of rivals across its many businesses. The company repeatedly points to **Apple and Google** as its primary competitors for Windows, Office, Azure‑related services, and its consumer devices [1][5][6].
>
> In the cloud‑computing arena, Microsoft Azure is said to face "diverse competition" from **Amazon, Google, IBM, Oracle, Salesforce.com, VMware and open‑source offerings** [2].
>
> For its productivity and collaboration suite, Microsoft notes competition from a long list of software vendors that includes **Apple, Cisco Systems, Meta, Google, IBM, Okta, Proofpoint, Slack, Symantec, Zoom and others** [7].
>
> In the gaming space, Xbox and cloud‑gaming services compete with **Amazon, Apple, Meta, Tencent, Nintendo and Sony** [1].
>
> Its advertising business is described as competing chiefly with **Google** and a variety of web‑sites and social platforms such as **Meta (Facebook)** [1][3].
>
> Overall, Microsoft's filings portray **Apple, Google, Amazon, and a range of enterprise‑software firms (e.g., Salesforce, Oracle, SAP, IBM) as its principal competitors across its core product lines** [1][2][6][7].

**Sources:**
```
[1] 0.701  MSFT FY2016,2017,2018,2019,2020,2021,2022,2023,2024, Item 1 Business  | Competition
[2] 0.699  MSFT FY2015, Item 1 Business  | Competition
[3] 0.686  MSFT FY2015, Item 1 Business  | Competition
[4] 0.677  OKTA FY2019,2020,2021,2022,2023,2024, Item 1 Business  | Our Competitors
[5] 0.676  MSFT FY2015, Item 1 Business  | Competition
[6] 0.671  MSFT FY2015,2016,2017,2018, Item 1 Business  | Competition
[7] 0.659  MSFT FY2019,2021,2022,2023,2024, Item 1 Business  | Competition
[8] 0.654  MSFT FY2015, Item 1 Business  | Competition
```

**Check:** Claims match the sources. Notes: [4] is OKTA (no company filter) and was not used;
source [1] shows the FY2023 text (which mentions Xbox) but is cited as FY2016–2024, so the
answer implies the Xbox wording appears in all those years; no fiscal years in the answer.

### Q2: Which companies depend on a small number of semiconductor suppliers?

**Answer:**

> - **Apple Inc.** – Apple notes that many of its components, including some custom‑made parts, are obtained from a single or limited number of sources, making it vulnerable to supply disruptions of those semiconductor components【2】.
> - **Cadence Design Systems, Inc.** – Cadence states that it depends on sole suppliers for certain hardware components, which include semiconductor parts used in its emulation and prototyping hardware products【3】.
> - **Mobileye Global Inc.** – Mobileye explicitly relies on a single supplier, STMicroelectronics, for its EyeQ™ System‑on‑Chips, and notes that this limited‑source relationship creates a material supply‑chain risk【6】【8】.
> - **Fortinet, Inc.** – Fortinet's filing lists several key semiconductor components (CPUs, network and wireless chips, memory devices, etc.) that are available only from limited or sole sources, indicating dependence on a small number of semiconductor suppliers【7】.
>
> These companies all disclose in their SEC 10‑K risk‑factor or business sections that they depend on a small number of semiconductor suppliers for critical components.

**Sources:**
```
[1] 0.667  AGYS FY2017,2020,2022, Item 1A Risk Factors  | Our dependence on certain strategic partners makes us vulnerable to the extent we rely on them.
[2] 0.650  AAPL FY2019,2020,2021,2022,2023,2024, Item 1 Business  | Supply of Components
[3] 0.649  CDNS FY2015,...,2024, Item 1A Risk Factors  | We depend on sole suppliers for certain hardware components and contract manufacturers ...
[4] 0.648  TDC FY2020,2021,2022,2023,2024, Item 1A Risk Factors  | Our future results depend in part on our relationships with key suppliers, ...
[5] 0.645  TDC FY2015,2016,2017,2018, Item 1A Risk Factors  | Reliance on Third Parties-Our future results depend in part on ...
[6] 0.644  MBLY FY2022,2023,2024, Item 1A Risk Factors  | We face additional supply chain risks ... reliance on a single supplier or limited suppliers ...
[7] 0.638  FTNT FY2023,2024, Item 1 Business  | Manufacturing and Suppliers
[8] 0.635  MBLY FY2022,2023,2024, Item 7 MD&A  | Supply and manufacturing capacity.
```

**Check:** Searched each source for semiconductor/chip/CPU/Intel/TSMC/STMicro.
Mentions found only in [5] TDC (chips, Intel), [6] MBLY, [7] FTNT, [8] MBLY.
- ❌ AAPL [2] and CDNS [3] say only "components"; "semiconductor" was added by the model.
- ✅ MBLY and FTNT are supported.
- ❌ TDC [5] (Intel chips) was missed.
- 4 of 8 sources are generic sole-supplier text: vector search matched the *topic*, not the fact.

### Q3: How do companies describe cybersecurity breach risks?

**Answer:**

> Companies frame cybersecurity breach risks as threats that could damage reputation, disrupt operations, and impair financial performance. For example, DXC Technology warns that security breaches or cyber‑attacks could cause "significant financial loss" and service interruptions that harm its reputation and business [1]. Teradata notes that a cyber incident or failure of its own or third‑party systems could "adversely impact our reputation, business, and financial results," potentially causing data loss and system outages [2]. Certara says a breach could make its solutions "perceived as not being secure," leading customers to reduce or stop use and exposing the company to "significant liabilities" [3]. Five9 emphasizes that security breaches or cyber‑attacks could lead to litigation, regulatory risk, reputational damage and "significant liability" that affect results of operations [4]. SAIC states that cyber or other security threats could "negatively affect" its business and financial results, including unauthorized access to sensitive information and liability for damages [5]. Aurora describes that any material cyber‑event could prevent it from "effectively operating its business" and cause loss of intellectual property or data [6]. Leidos warns that breaches could "negatively impact…business and financial results," impair service delivery and harm reputation or competitive position [7]. Kyndryl similarly notes that cybersecurity and privacy incidents could "adversely impact our business," citing risks from hackers, nation‑states, and social‑engineering attacks [8].

**Sources:**
```
[1] 0.742  DXC FY2018, Item 1A Risk Factors
[2] 0.734  TDC FY2023,2024, Item 1A Risk Factors
[3] 0.734  CERT FY2024, Item 1A Risk Factors
[4] 0.729  FIVN FY2024, Item 1A Risk Factors
[5] 0.728  SAIC FY2023,2024, Item 1A Risk Factors
[6] 0.727  AUR FY2021,2023, Item 1A Risk Factors
[7] 0.727  LDOS FY2020, Item 1A Risk Factors
[8] 0.725  KD FY2021,2023,2024, Item 1A Risk Factors
```

**Check:** Each summary matches its source. Year-over-year merging gave 8 different companies.
Limitation: 8 of 130 companies, picked by wording similarity; nothing says how typical they are
or how the wording changed over time.

---

## Run 2: Phase 6 hybrid GraphRAG answerer (2026-12-04)

**Setup:** `sec10k.retrieval.answer` (default `--query-text topic`): an LLM query plan (prompt v6),
graph facts from compiled Cypher (verified facts, per direction, by year or ranked when asked),
text-to-Cypher only when the plan cannot express the question (not triggered in this run), and 5
filtered passages; one cited answer. Graph: **62 companies**; vector search: all 130. Plan and answer
by `openai/gpt-oss-120b` on Groq (reasoning_effort=low, max 1,500 answer tokens). Answers already made
by identical calls during 6.6 testing come from the LLM cache (marked "cached"; their token counts are
from the original call). New Groq tokens for this run: 39,829. Full outputs, including every source
text, were kept outside the repo; below are the answers, the route and a hand check against the
expected answers and the sources.

| # | Tokens in / out | Verdict |
|---|---|---|
| Q1 | 5,754 / 641 (cached: plan, answer) | ⚠️ correct but a flat list |
| Q2 | 5,253 / 482 | ❌ no answer; relevant filings outside the search |
| Q3 | 5,535 / 1,247 (cached: plan) | ✅ |
| Q4 | 5,318 / 595 (cached: plan, answer) | ✅ exact |
| Q5 | 5,860 / 1,921 | ❌ cut off at the token limit |
| Q6 | 5,706 / 936 (cached: plan) | ⚠️ DT missing; wrong years on multi-hop facts |
| Q7 | 5,315 / 776 | ✅ |
| Q8 | 5,841 / 972 | ✅ (small count slip) |
| Q9 | 5,579 / 973 (cached: plan, answer) | ✅ every year right |
| Q10 | 6,019 / 533 (cached: plan) | ⚠️ FY2023–24 counts low (36 / 50 vs 42 / 53) |

**Compared with Run 1 (Q1–Q3):** Q3 is better (verified quotes with filing years for 10 companies).
Q1 is correct but reads worse (a flat list instead of competitors per business). Q2 is worse: Run 1
named suppliers its sources did not support; Run 2 names none because the passages were limited
to the graph's companies.

**Q4–Q10 (what plain vector search cannot do):** 5 of 7 right or nearly right (Q4, Q7, Q8, Q9,
and Q10's start), against expected answers that need counting across many filings or lining up
years. Open issues found:
1. **Multi-hop years are merged across steps** (Q6): a fact chain's years should be those where
   every step holds, or listed per step.
2. **Long lists hit the 1,500-token answer limit** (Q5): a larger limit, or a compact list
   format for many rows.
3. **Passage search limited to the graph's companies** (Q2): when graph facts only partly fit
   the question, an unfiltered passage search would find filings outside the graph.
4. **Topic recall** (Q10): 50 of 53 companies in FY2024, 36 of 42 in FY2023.
5. **Hidden results:** DT (Q6) sits in the "not shown" part; small miscounts of shown/hidden
   rows (Q1, Q6, Q8).

### Q1: Who does Microsoft consider its main competitors?

**Answer:**

> Microsoft names a large set of firms as its competitors in its 10‑K filings. The graph facts that capture the **“as‑asked”** (Microsoft‑stated) COMPETES_WITH relationships list the following companies — each of which appears in at least one Microsoft filing between FY2015 and FY2024:
>
> - Adobe Inc. [G1]  
> - Alphabet Inc. (Google) [G2]  
> - Gen Digital Inc. (formerly Symantec) [G3]  
> - Meta Platforms, Inc. [G4]  
> - Oracle Corp. [G5]  
> - Okta, Inc. [G6]  
> - Workday, Inc. [G7]  
> - Zoom Communications, Inc. [G8]  
> - Snowflake Inc. [G9]  
> - CrowdStrike Holdings, Inc. [G10]  
> - Palo Alto Networks Inc. [G11]  
> - ServiceNow, Inc. [G12]  
> - Amazon [G13]  
> - Apple Inc. [G14]  
> - BMC [G15]  
> - Cisco Systems, Inc. [G16]  
> - Hewlett‑Packard [G17]  
> - IBM [G18]  
> - Nintendo [G19]  
> - SAP [G20]  
> - Salesforce, Inc. [G21]  
> - Sony [G22]  
> - CA Technologies [G23]  
> - Red Hat [G24]  
> - VMware [G25]  
> - Slack [G26]
>
> The graph header notes that **42** competitors are recorded in the “as‑asked” direction, of which the 27 rows shown above are displayed and **16 more results are not shown here** [G27].
>
> Thus, Microsoft’s filings identify the companies listed above (and 16 additional firms not displayed) as its main competitors.

**Route:**
```
plan: relationship, 1 steps
graph: facts, 63 results
vector: 5 passages (companies named in the question: MSFT)
```

**Check:** Correct: the 26 competitors listed all come from MSFT-stated facts, with the remaining 16 (42 in total) reported as not shown. It miscounts the rows shown (says 27). A flat list with no per-business grouping and no sense of which competitors are "main"; Run 1's per-business answer read better for this question.

### Q2: Which companies depend on a small number of semiconductor suppliers?

**Answer:**

> The available graph facts for the FACES_RISK pattern describe companies that rely on a limited number of suppliers or contract manufacturers for hardware components, but none of the extracted statements explicitly say that the limited suppliers are semiconductor suppliers. Because the filings (or the passages) do not mention “semiconductor” in relation to these supply‑risk disclosures, the sources do not provide an answer to the question “Which companies depend on a small number of semiconductor suppliers?”【G1‑G11】. 
>
> **Therefore, based on the provided sources, no company can be identified as depending on a small number of semiconductor suppliers.**

**Route:**
```
plan: cross_company, 1 steps
graph: facts, 14 results
vector: 5 passages (companies matched to the question's unknowns: CDNS, RNG, AAPL, NTNX, FTNT, ZS, NET, CRWD, DOCN, SNAP, GEN, ADSK, META, SHOP)
```

**Check:** Wrong in effect. The graph found 14 companies with limited-supplier risks (CDNS, AAPL, NTNX, FTNT, …), but none names semiconductors, so the answer says no company can be identified. That is honest about its sources, but the passages were limited to those same 14 companies, so filings that do name semiconductor dependence (MBLY "dependent on the global semiconductor supply chain", TOST on chip shortages; neither is in the graph) were never searched.

### Q3: How do companies describe cybersecurity breach risks?

**Answer:**

> **How the companies in the graph describe their cybersecurity‑breach risk**
>
> | Company (ticker) | FY(s) in which the risk was disclosed* | Exact wording used in the 10‑K (risk‑factor) |
> |------------------|----------------------------------------|----------------------------------------------|
> | Apple Inc. (AAPL) | FY2015‑2024 (10 filing years) | “The Company’s business and reputation are impacted by **information technology system failures and network disruptions**.” and “The Company’s business and reputation may be impacted by **information technology system failures or network disruptions**.” [G1] |
> | Box Inc. (BOX) | FY2015‑2024 (10 filing years) | “Actual or perceived **security vulnerabilities** in our services or any **breaches of our security controls** and unauthorized access to our or a customer’s data could harm our business and operating results.” [G2] |
> | CommVault Systems Inc. (CVLT) | FY2015‑2024 (10 filing years) | “We may be subject to **IT system failures, network disruptions, cybersecurity incidents and breaches in data security**.” [G3] |
> | Five9 Inc. (FIVN) | FY2015‑2024 (10 filing years) | “**Security breaches, cybersecurity incidents, and improper access to, use of, or disclosure of our data or our customers’ data**, or other cyber‑attacks on our systems, or those of third parties on which we rely, could result in litigation and regulatory risk, harm our reputation and our business.” [G4] |
> | HubSpot Inc. (HUBS) | FY2015‑2024 (10 filing years) | “If our or our customers’ **security measures are compromised or unauthorized access to data** of our customers or their customers is otherwise obtained, our platform may be perceived as not being secure… our reputation may be damaged and we may incur significant liabilities.” [G5] |
> | Meta Platforms Inc. (META) | FY2015‑2024 (10 filing years) | “**Security breaches, improper access to or disclosure of our data or user data**, other hacking and phishing attacks on our systems, or other cyber incidents could harm our reputation and adversely affect our business.” [G6] |
> | Paycom Software Inc. (PAYC) | FY2015‑2024 (10 filing years) | “If our **security measures are breached, or unauthorized access to sensitive data is otherwise obtained**, our solution may not be perceived as being secure… we may incur significant liabilities.” [G7] |
> | Paylocity Holding Corp. (PCTY) | FY2015‑2024 (10 filing years) | “If our **security measures are unable to prevent a breach**….” [G8] |
> | Synopsys Inc. (SNPS) | FY2015‑2024 (10 filing years) | “**Cybersecurity threats or other security breaches** could compromise sensitive information belonging to us or our customers and could harm our business and our reputation.” [G9] |
> | Nutanix Inc. (NTNX) | FY2017‑2024 (8 filing years) | “If we are the victim of a **cyber attack or other cybersecurity incident** and our networks, computer systems or software solutions are breached or unauthorized access to sensitive or proprietary information… our reputation and brand may be damaged, and we may incur significant liabilities.” [G10] |
>
> \*The fiscal year listed is the year of the 10‑K that contains the quoted risk‑factor language (the risk is therefore “mentioned in its FY 2024 10‑K”, etc.).
>
> **Common themes across the disclosures**
>
> 1. **Potential breach or unauthorized access** – most companies explicitly name “security breach”, “unauthorized access”, or “security vulnerabilities” as a possible event.  
> 2. **Impact on reputation and business** – nearly every description links a breach to damage to reputation, loss of customer trust, or harm to the business.  
> 3. **Liability and litigation** – several firms (e.g., Five9, Paycom, Nutanix) note that breaches can trigger litigation, regulatory risk, or significant liabilities.  
> 4. **Operational disruption** – a few (Apple, CommVault, Nutanix) mention that system failures or cyber‑attacks could interrupt operations.  
> 5. **Data‑related concerns** – many focus on the exposure of customer or proprietary data (Box, HubSpot, Meta, Synopsys).  
>
> These are the only descriptions the graph‑extracted facts provide for the companies listed. No additional wording is available from the sources.

**Route:**
```
plan: cross_company, 1 steps
graph: facts, 49 results
vector: 5 passages (companies matched to the question's unknowns: AAPL, BOX, CVLT, FIVN, HUBS, META, PAYC, PCTY, SNPS, NTNX, RNG, CRM, CDNS, INTU, MDB)
```

**Check:** Correct: 10 companies, each quoted with its filing years from verified facts. The "common themes" summary matches the quotes.

### Q4: Which companies name CrowdStrike as a competitor?

**Answer:**

> **Companies that name CrowdStrike as a competitor (stated in their own 10‑K filings)**  
>
> | Company (ticker) | Fiscal‑year filings that list CrowdStrike as a competitor |
> |------------------|-------------------------------------------------------------|
> | Palo Alto Networks Inc. (PANW) | FY2020 – FY2024 (5 filing years)【G1】 |
> | SentinelOne, Inc. (S) | FY2021 – FY2024 (4 filing years)【G2】 |
> | Microsoft Corp. (MSFT) | FY2024 (1 filing year)【G3】 |
> | Qualys, Inc. (QLYS) | FY2017 – FY2024 (8 filing years)【G4】 |
> | Tenable Holdings, Inc. (TENB) | FY2018 – FY2024 (7 filing years)【G5】 |
> | Fortinet, Inc. (FTNT) | FY2019 – FY2024 (6 filing years)【G6】 |
> | Elastic N.V. (ESTC) | FY2020 – FY2024 (5 filing years)【G7】 |
> | Gen Digital Inc. (GEN) | FY2019 (1 filing year)【G8】 |
> | Rapid7, Inc. (RPD) | FY2022 (1 filing year)【G9】 |
>
> These nine companies explicitly list **CrowdStrike Holdings, Inc.** as a competitor in the “Competition” sections of their respective 10‑K filings for the fiscal years shown. No other companies in the provided graph facts state CrowdStrike as a competitor in the “as‑asked” direction.

**Route:**
```
plan: cross_company, 1 steps
graph: facts, 17 results
vector: 5 passages (companies matched to the question's unknowns: PANW, S, MSFT, QLYS, TENB, FTNT, ESTC, GEN, RPD)
```

**Check:** Exactly the 9 expected companies (ESTC FTNT GEN MSFT PANW QLYS RPD S TENB), each with correct filing years; MSFT FY2024 only.

### Q5: Which companies compete with Microsoft but also partner with it, use it as a supplier, or build on its platform?

**Answer:**

> **Companies that state they both compete with Microsoft **and** partner with it, use it as a supplier, or build on its platform (as recorded in their 10‑K filings).**  
>
> | Company (ticker) | Relationship(s) with Microsoft that are stated in the filing(s) | Fiscal‑year filings that mention the relationships |
> |------------------|-------------------------------------------------------------------|----------------------------------------------------|
> | Adobe Inc. (ADBE) | COMPETES WITH Microsoft; PARTNERS WITH Microsoft; INTEGRATES WITH Microsoft | FY2015‑2022 (ADBE statements) and FY2015‑2024 (Microsoft statements)【G1】 |
> | Gen Digital Inc. (GEN) | COMPETES WITH Microsoft; PARTNERS WITH Microsoft | FY2015‑2024 (GEN) and FY2019‑2024 (Microsoft)【G2】 |
> | Oracle Corp. (ORCL) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft | FY2015‑2024 (ORCL) and FY2015‑2024 (Microsoft)【G3】 |
> | Palo Alto Networks Inc. (PANW) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft; HAS SUPPLIER Microsoft | FY2016‑2024 (PANW) and FY2024 (Microsoft)【G4】 |
> | Okta, Inc. (OKTA) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft; PARTNERS WITH Microsoft | FY2017‑2024 (OKTA) and FY2019‑2023 (Microsoft)【G5】 |
> | Workday, Inc. (WDAY) | COMPETES WITH Microsoft; HAS SUPPLIER Microsoft | FY2018‑2024 (WDAY) and FY2024 (Microsoft)【G6】 |
> | Zoom Communications, Inc. (ZM) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft (Microsoft Teams) | FY2019‑2024 (ZM) and FY2019‑2024 (Microsoft)【G7】 |
> | ServiceNow, Inc. (NOW) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft (Microsoft 365 Copilot) | FY2015‑2024 (NOW) and FY2024 (Microsoft)【G8】 |
> | Box, Inc. (BOX) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft; PARTNERS WITH Microsoft | FY2015‑2024 (BOX)【G9】 |
> | Five9, Inc. (FIVN) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft; PARTNERS WITH Microsoft | FY2015‑2024 (FIVN)【G10】 |
> | RingCentral, Inc. (RNG) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft | FY2015‑2024 (RNG)【G11】 |
> | MongoDB, Inc. (MDB) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft Azure (platform) | FY2017‑2024 (MDB)【G12】 |
> | Nutanix, Inc. (NTNX) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft Azure; PARTNERS WITH Microsoft | FY2017‑2024 (NTNX)【G13】 |
> | Dropbox, Inc. (DBX) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft; PARTNERS WITH Microsoft | FY2018‑2024 (DBX)【G14】 |
> | Rapid7, Inc. (RPD) | COMPETES WITH Microsoft; PARTNERS WITH Microsoft | FY2018‑2024 (RPD)【G15】 |
> | Elastic N.V. (ESTC) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft; PARTNERS WITH Microsoft | FY2019‑2024 (ESTC)【G17】 |
> | JFrog Ltd. (FROG) | COMPETES WITH Microsoft; INTEGRATES WITH Microsoft Azure; PARTNERS WITH Microsoft | FY2020‑2024 (FROG)【G18】 |
> | Tenable Holdings, Inc. (TENB) | COMPETES WITH Microsoft; HAS SUPPLIER Microsoft (cloud services) | FY2019‑2024 (TENB)【G20】 |
> | GitLab Inc

**Route:**
```
plan: multi_hop, 2 steps
graph: facts, 25 results
vector: 5 passages (companies matched to the question's unknowns: ADBE, GEN, ORCL, PANW, OKTA, WDAY, ZM, NOW, BOX, FIVN, RNG, MDB, NTNX, DBX, RPD)
```

**Check:** Cut off at the 1,500-token answer limit after 19 of 25 rows (the GitLab row is incomplete; Datadog, Snowflake and Dynatrace, which link through Microsoft Azure, were never reached). The rows written are correct. 25 rather than the expected 23 because the anchor includes Microsoft's products (Azure).

### Q6: What China-related risks do Palo Alto Networks' competitors mention?

**Answer:**

> **China‑related risks that competitors of Palo Alto Networks (as identified in their 10‑K filings) say they face**
>
> | Competitor (ticker) | Risk(s) mentioned (as‑asked direction) | Fiscal years in which the risk was disclosed |
> |---------------------|----------------------------------------|----------------------------------------------|
> | **Fortinet, Inc.** (FTNT) | • “China‑Taiwan tensions affecting Taiwan manufacturing”  <br>• “China‑Taiwan tensions affecting manufacturing in Taiwan”  <br>• “Coronavirus outbreak impact”  <br>• “Reliance on third‑party manufacturers” | FY2015 – FY2024 (10 filing years)【G1】【G2】【G3】【G4】 |
> | **Microsoft Corp.** (MSFT) | • “Competition law scrutiny limiting product design and marketing” (a risk linked to China) | FY2023 – FY2024 (2 filing years)【G5】 |
> | **Cloudflare, Inc.** (NET) | • “Reliance on commercial partner for China network presence”  <br>• “Chinese Internet laws and regulations”  <br>• “Chinese regulation of Internet infrastructure and traffic”  <br>• “U.S.–China trade tensions and regulatory actions”  <br>• “Dependence on JD Cloud for China network”  <br>• “Loss of JD Cloud commercial relationship”  <br>• “Risks in China and dependence on JD Cloud”  <br>• “Termination of JD Cloud relationship”  <br>• “Termination of customers for violating Chinese laws”  <br>• “Termination or changes in JD Cloud relationship” | FY2019 – FY2024 (5‑6 filing years, depending on the specific fact)【G6】【G7】【G8】【G9】【G10】【G11】【G12】【G13】【G14】【G15】 |
>
> **Notes**
>
> * The graph contains 38 competitor‑risk facts in total; 18 are shown above (the remaining 20 are not displayed).  
> * All listed risks are those that the competitors themselves disclosed in the “as‑asked” direction (i.e., the competitor → Palo Alto Networks link) and that are tied to China via the `CONCERNS China` predicate.  
> * Fiscal‑year ranges reflect the years of the filings that mention each risk, not the calendar year when the risk occurred.

**Route:**
```
plan: multi_hop, 3 steps
graph: facts, 38 results
vector: 5 passages (companies matched to the question's unknowns: FTNT, MSFT, NET, DT)
plan warning: topic 'China-related risks' names China: matched as risks that CONCERN China
```

**Check:** FTNT (4), MSFT (1) and NET are right; DT (1 risk) is missing, among the 21 facts not shown. **Year bug:** a multi-hop group's years are the union of all steps' years, so FTNT's "coronavirus outbreak impact" is given as FY2015–2024 (actual: FY2019 only) and "China–Taiwan tensions" as FY2015–2024 (actual: FY2020, 2023). Miscounts shown/hidden (says 18 / 20, sources show 17 / 21).

### Q7: Which risks are shared by the most companies?

**Answer:**

> **Risk that appears in the greatest number of companies’ 10‑K filings**
>
> | Rank | Risk (pattern ?company FACES_RISK ?risk) | Number of companies that listed the risk* |
> |------|------------------------------------------|-------------------------------------------|
> | 1 | Risks associated with international operations and expansion | **46** companies (e.g., ORCL, CRM, TWLO, AAPL, GOOGL, META, …)【G1】 |
> | 2 | Failure to protect intellectual property and proprietary rights | 45 companies【G2】 |
> | 3 | Currency‑exchange‑rate fluctuations | 41 companies【G3】 |
> | 4 | Third‑party intellectual‑property infringement claims | 38 companies【G4】 |
> | 5 | History of losses and uncertain profitability | 35 companies【G5】 |
> | 6 | Stock‑price volatility | 34 companies【G6】 |
> | 7 | Anti‑takeover provisions in charter and Delaware law | 31 companies【G7】 |
> | 8 | Exclusive‑forum provisions limiting stockholder dispute venues | 31 companies【G8】 |
> | 9 | Inability to manage rapid growth effectively | 31 companies【G9】 |
> |10| Limitations on use of net operating‑loss carryforwards | 31 companies【G10】 |
> |11| Changes in accounting standards affecting financial results | 30 companies【G11】 |
> |12| Failure to maintain effective internal controls over financial reporting | 30 companies【G12】 |
> |13| Inability to attract and retain qualified personnel | 30 companies【G13】 |
> |14| Intense competitive market | 30 companies【G14】 |
> |15| Fluctuating quarterly results | 29 companies【G15】 |
>
> \*The count reflects the number of distinct companies (out of the 62 that have been extracted so far) that *stated* the risk in their own FY 10‑K filing.  
>
> **Answer:** The risk shared by the most companies is **“risks associated with international operations and expansion,”** which appears in the filings of 46 companies.

**Route:**
```
plan: cross_company, 1 steps
graph: ranked, 15 results
vector: 5 passages (no company filter)
```

**Check:** Matches the expected top 5 (46, 45, 41, 38, 35) and continues to 15 with correct counts.

### Q8: Which companies host their platform on Amazon Web Services?

**Answer:**

> **Companies that state (in their own 10‑K filings) that they host their platform on Amazon Web Services (AWS)**  
>
> The graph extracts the predicate **HAS_SUPPLIER → Amazon Web Services** in the “as‑asked” direction.  For the companies shown, the filing years range from FY2015 – FY2024 as noted in each fact.
>
> | Company (ticker) | FYs in which the AWS relationship is disclosed |
> |------------------|-----------------------------------------------|
> | Autodesk, Inc. (ADSK) – FY2015‑2024【G1】 |
> | HubSpot, Inc. (HUBS) – FY2015‑2024【G2】 |
> | Workday, Inc. (WDAY) – FY2015‑2024【G3】 |
> | Rapid7, Inc. (RPD) – FY2015‑2023【G4】 |
> | Twilio, Inc. (TWLO) – FY2016‑2024【G5】 |
> | MongoDB, Inc. (MDB) – FY2017‑2024【G6】 |
> | Okta, Inc. (OKTA) – FY2017‑2024【G7】 |
> | RingCentral, Inc. (RNG) – FY2017‑2024【G8】 |
> | Snap Inc. (SNAP) – FY2017‑2024【G9】 |
> | Dropbox, Inc. (DBX) – FY2018‑2024【G10】 |
> | Tenable Holdings, Inc. (TENB) – FY2018‑2024【G11】 |
> | CrowdStrike Holdings, Inc. (CRWD) – FY2019‑2024【G12】 |
> | Pinterest, Inc. (PINS) – FY2019‑2024【G13】 |
> | PagerDuty, Inc. (PD) – FY2019‑2024【G14】 |
> | Zoom Communications, Inc. (ZM) – FY2019‑2024【G15】 |
> | BILL Holdings, Inc. (BILL) – FY2020‑2024【G16】 |
> | Palantir Technologies Inc. (PLTR) – FY2020‑2024【G17】 |
> | Snowflake Inc. (SNOW) – FY2020‑2024【G18】 |
> | Dynatrace, Inc. (DT) – FY2020‑2024【G19】 |
> | Intuit Inc. (INTU) – FY2017‑2024 (AWS mentioned in FY2017 & FY2024)【G20】 |
> | SentinelOne, Inc. (S) – FY2021‑2024【G21】 |
> | Zeta Global Holdings Corp. (ZETA) – FY2021‑2024【G22】 |
> | Braze, Inc. (BRZE) – FY2021‑2024【G23】 |
>
> **Total shown:** 24 companies.  
>
> The graph header notes that there are **28 companies in total** that have this supplier relationship; **4 additional companies** are not displayed in the excerpt (“5 more results in the direction asked are not shown here” – the total count is 28)【G24】.  
>
> Thus, the filings of **28 companies** (the 24 listed above plus four not displayed) explicitly state that they host their platforms on Amazon Web Services.

**Route:**
```
plan: cross_company, 1 steps
graph: facts, 28 results
vector: 5 passages (companies matched to the question's unknowns: ADSK, HUBS, WDAY, RPD, TWLO, MDB, OKTA, RNG, SNAP, DBX, TENB, CRWD, PINS, PD, ZM)
```

**Check:** 28 companies in total, correct. Small arithmetic slip ("24 shown, 4 more"; the sources show 23 + 5). "Host the platform" is answered with HAS_SUPPLIER → AWS, which also covers other AWS services.

### Q9: How did Palo Alto Networks' named competitors change from 2015 to 2024?

**Answer:**

> **Palo Alto Networks – Competitors named in its 10‑K filings (as the “competitor” side of the COMPETES_WITH relationship)**  
>
> | Fiscal year | Competitors named by Palo Alto Networks (as asked) | What changed vs. the prior year |
> |-------------|---------------------------------------------------|---------------------------------|
> | FY 2015 | Check Point Software Technologies Ltd., Cisco Systems, Inc., FireEye, Inc., Fortinet, Inc., **Gen Digital Inc.** (as “Symantec”), Hewlett‑Packard, Intel Corporation, International Business Machines Corporation, Juniper Networks, Inc. | – (first year shown) |
> | FY 2016 | Check Point, Cisco, FireEye, Fortinet, **Gen Digital Inc.**, Intel, IBM, Juniper (HP dropped) | **Dropped:** Hewlett‑Packard |
> | FY 2017 | Check Point, Cisco, FireEye, Fortinet, **Gen Digital Inc.**, Juniper (Intel & IBM dropped) | **Dropped:** Intel Corp., International Business Machines Corp. |
> | FY 2018 | Check Point, Cisco, FireEye, Fortinet, **Gen Digital Inc.**, Juniper (no change) | – |
> | FY 2019 | Check Point, Cisco, FireEye, Fortinet, **Gen Digital Inc.**, Juniper (no change) | – |
> | FY 2020 | Check Point, Cisco, **CrowdStrike Holdings, Inc.**, Fortinet, **Zscaler, Inc.** (FireEye, Gen Digital, Juniper dropped) | **Added:** CrowdStrike, Zscaler ; **Dropped:** FireEye, Gen Digital, Juniper |
> | FY 2021 | Check Point, Cisco, CrowdStrike, Fortinet, Juniper, Zscaler (Juniper added back) | **Added:** Juniper ; (no other changes) |
> | FY 2022 | Check Point, Cisco, CrowdStrike, Fortinet, Zscaler (Juniper dropped) | **Dropped:** Juniper |
> | FY 2023 | Check Point, Cisco, CrowdStrike, Fortinet, **Microsoft Corp.**, Zscaler (Microsoft added) | **Added:** Microsoft ; (no other changes) |
> | FY 2024 | **Alphabet Inc.**, Check Point, Cisco, CrowdStrike, Fortinet, Microsoft, **Wiz**, Zscaler (Alphabet and Wiz added) | **Added:** Alphabet, Wiz ; (no other changes) |
>
> **Summary of the evolution (2015 → 2024)**  
>
> - The original set (2015) included many large‑tech and security firms (e.g., HP, Intel, IBM, Juniper, Symantec/Gen Digital).  
> - By FY 2020 the list narrowed, dropping several older names and adding newer pure‑play cloud‑security competitors CrowdStrike and Zscaler.  
> - Juniper briefly re‑appeared in FY 2021, then disappeared again in FY 2022.  
> - Microsoft entered the list in FY 2023, reflecting its growing role as a security competitor.  
> - In FY 2024 the list expanded to eight competitors with the addition of Alphabet and Wiz, while the earlier large‑hardware names (HP, Intel, IBM) and legacy security firms (FireEye, Gen Digital) remained absent.  
>
> *All competitor names and the year‑by‑year changes come from the graph facts and the year‑by‑year summary provided (sources [G1‑G14] and [Y1‑Y10]).*

**Route:**
```
plan: change_over_time, 1 steps
graph: by_year, 20 results
vector: 4 passages (companies named in the question: PANW)
```

**Check:** Every year correct, including the 2020 switch (CrowdStrike, Zscaler in; FireEye, Gen Digital, Juniper out), Microsoft in FY2023, Alphabet and Wiz in FY2024.

### Q10: When did companies start describing AI as a risk, and how widespread is it by 2024?

**Answer:**

> - The earliest filing that names AI as a risk is Microsoft Corp, which first mentions “issues in the development and use of AI … may result in reputational or competitive harm or liability” in its FY 2018 10‑K (the 2018 filing year)【G1】.  
>
> - The number of companies that have made the same type of AI‑risk disclosure grows each year.  By FY 2024, **50 of the 62 companies represented in the graph** (about 80 % of the sample) have stated that AI poses a risk in their risk‑factor disclosures【Y7】.  
>
> Thus, AI began being described as a risk in FY 2018, and the practice has become widespread, appearing in the majority of the companies’ 10‑K filings by FY 2024.

**Route:**
```
plan: change_over_time, 1 steps
graph: by_year, 51 results
vector: 5 passages (companies matched to the question's unknowns: MSFT, FIVN, CRM, WDAY, ADBE, ADSK, PLTR, NOW, ZETA, ADP, GOOGL, APP, TEAM, BILL, BRZE)
```

**Check:** First year right (MSFT, FY2018), FY2018–2022 counts exact. Misses companies later: FY2023 36 (expected 42), FY2024 50 (expected 53); topic matching does not find every AI-named risk.

---

## Run 2b: re-test after the run-2 fixes (2026-12-04)

**Changes since Run 2:** (1) multi-hop facts give each link its own filing years; (2) answer
limit 3,000 tokens (lowered per call to fit Groq's 8K/min) and a cut-off flag in the route;
(3) for one-step "which companies" questions, 2 of the 5 passages come from companies with no
matching graph fact; (4) query prompt v7: topics carry alternative wordings, matched by keyword;
plus a code guard moving year-only "unexpressed" text to the years filter; (5) shown / not-shown
counts written into the sources. Same graph (62 companies), same backend. Only the questions the
fixes touch were re-run; the prompt change means every plan was re-made (Q2 and Q10 from the
fix-4 test). New Groq tokens: ~36.8K.

| # | Tokens in / out | Verdict (Run 2 → 2b) |
|---|---|---|
| Q1 | 5,821 / 581 | ✅ counts right (26 shown, 16 more, 42) |
| Q2 | 5,359 / 767 (cached: plan) | ❌ calls generic supplier risks "semiconductor-type" |
| Q5 | 6,033 / 1,677 | ⚠️ not cut off; leaves out DDOG, SNOW; false claim about the 6 not shown |
| Q6 | 6,039 / 1,381 | ⚠️ years right; MSFT's risk attributed to PANW; DT not shown |
| Q8 | 5,972 / 600 | ✅ 28 (23 + 5); TOST / TYL passages unused |
| Q10 | 6,056 / 761 (cached: plan) | ✅ FY2018 MSFT first; 53 of 62 by FY2024 |

**What the fixes did:** Q10 now matches the expected count (50 → 53), Q5 is no longer cut off,
multi-hop years are right (Q6), and the shown/hidden counts are read correctly (Q1, Q8).
**What they did not:** the outside passages were found (Q2 ALRM, Q8 TOST / TYL) but not used.
**New or remaining errors:** the model takes the question's wording over its sources (Q2
"semiconductor"), reads "not shown" as "do not qualify" (Q5), and attributes a risk to the
company that named the competitor (Q6). The v7 plan also flipped Q6's direction; both readings
are in the graph, so the answer changed shape between runs.

### Q1 (2b): Who does Microsoft consider its main competitors?

**Answer:**

> Microsoft lists the following companies as competitors in its 10‑K filings (the “as‑asked” direction of the COMPETES_WITH relationship):
>
> - Adobe Inc. [ G1 ]  
> - Alphabet Inc. (Google) [ G2 ]  
> - Gen Digital Inc. (formerly Symantec) [ G3 ]  
> - Meta Platforms, Inc. [ G4 ]  
> - Oracle Corp. [ G5 ]  
> - Okta, Inc. [ G6 ]  
> - Workday, Inc. [ G7 ]  
> - Zoom Communications, Inc. [ G8 ]  
> - Snowflake Inc. [ G9 ]  
> - CrowdStrike Holdings, Inc. [ G10 ]  
> - Palo Alto Networks Inc. [ G11 ]  
> - ServiceNow, Inc. [ G12 ]  
> - Amazon [ G13 ]  
> - Apple Inc. [ G14 ]  
> - BMC [ G15 ]  
> - Cisco Systems, Inc. [ G16 ]  
> - Hewlett‑Packard [ G17 ]  
> - IBM [ G18 ]  
> - Nintendo [ G19 ]  
> - SAP [ G20 ]  
> - Salesforce, Inc. [ G21 ]  
> - Sony [ G22 ]  
> - CA Technologies [ G23 ]  
> - Red Hat [ G24 ]  
> - VMware [ G25 ]  
> - Slack [ G26 ]  
>
> These 26 competitors are the ones Microsoft explicitly names in its filings (FY2015–FY2024), as captured by the graph facts. (The graph notes there are 16 additional competitors not shown here.)

**Route:**
```
plan: relationship, 1 steps
graph: facts, 63 results
vector: 5 passages (companies named in the question: MSFT)
```

**Check:** Same list as Run 2, now with the right counts: 26 shown, "16 additional competitors not shown". Still a flat list with no sense of which competitors are "main".

### Q2 (2b): Which companies depend on a small number of semiconductor suppliers?

**Answer:**

> The following companies explicitly state in their 10‑K filings that they depend on a small (limited or sole) number of semiconductor‑type suppliers for key hardware components:
>
> | Company (ticker) | Fiscal‑year filings that contain the statement |
> |------------------|-----------------------------------------------|
> | Cadence Design Systems Inc. (CDNS) | FY2015 – FY2024 [ G1 ] |
> | Fortinet, Inc. (FTNT) | FY2015 – FY2024 [ G2 ] |
> | Nutanix, Inc. (NTNX) | FY2017 – FY2024 [ G3 ] |
> | Zscaler, Inc. (ZS) | FY2018 – FY2024 [ G4 ] |
> | Cloudflare, Inc. (NET) | FY2019 – FY2024 [ G5 ] |
> | Palo Alto Networks, Inc. (PANW) | FY2016 – FY2021 [ G6 ] |
> | CrowdStrike Holdings, Inc. (CRWD) | FY2021 – FY2024 [ G7 ] |
> | DigitalOcean Holdings, Inc. (DOCN) | FY2021 – FY2024 [ G8 ] |
> | Snap Inc. (SNAP) | FY2019 – FY2020 [ G9 ] |
> | Autodesk, Inc. (ADSK) | FY2017 – FY2017 [ G10 ] |
> | Meta Platforms, Inc. (META) | FY2023 – FY2023 [ G11 ] |
>
> All of these statements were made by the companies themselves in the “Risk Factors” (Item 1A) sections of the indicated 10‑K filings, indicating reliance on a limited or sole source of semiconductor‑related components.

**Route:**
```
plan: cross_company, 1 steps
graph: facts, 11 results
vector: 3 passages (companies matched to the question's unknowns: CDNS, FTNT, NTNX, ZS, NET, PANW, CRWD, DOCN, SNAP, ADSK, META)
vector: 2 passages from companies without a matching graph fact: ALRM, AGYS
```

**Check:** Worse than Run 2. The 11 graph facts are about limited suppliers of hardware or equipment components; none says semiconductor (only Nutanix's matched risk name mentions a chip shortage). The answer still says they all depend on "semiconductor-type suppliers", taking the word from the question. The two passages from outside the graph (ALRM, AGYS) were not used: ALRM's semiconductor sentence falls after the 1,400-character passage cut, so the model never saw it.

### Q5 (2b): Which companies compete with Microsoft but also partner with it, use it as a supplier, or build on its platform?

**Answer:**

> **Companies that state in their 10‑K that they both compete with Microsoft **and** partner with Microsoft, use Microsoft as a supplier, or build on Microsoft’s platform**
>
> | Company (ticker) | Years its filing said it **competes with Microsoft** | Years its filing said it **partners with / uses Microsoft as a supplier / integrates with Microsoft** |
> |---|---|---|
> | Adobe Inc. (ADBE) | FY2015‑2020 (stated by Adobe)【G1】 | FY2015‑2022 (integrates/partners, stated by Adobe)【G1】 |
> | Gen Digital Inc. (GEN) | FY2015‑2024 (stated by Gen Digital)【G2】 | FY2019 (partner, stated by Gen Digital)【G2】 |
> | Oracle Corp. (ORCL) | FY2015‑2024 (stated by Oracle)【G3】 | FY2015‑2023 (integrates, stated by Oracle)【G3】 |
> | Palo Alto Networks Inc. (PANW) | FY2023‑2024 (stated by Palo Alto)【G4】 | FY2016‑2024 (has supplier / integrates, stated by Palo Alto)【G4】 |
> | Okta, Inc. (OKTA) | FY2017‑2024 (stated by Okta)【G5】 | FY2017‑2024 (integrates/partners, stated by Okta)【G5】 |
> | Workday, Inc. (WDAY) | FY2018‑2024 (stated by Workday)【G6】 | FY2020‑2022 (has supplier, stated by Workday)【G6】 |
> | Zoom Communications, Inc. (ZM) | FY2019‑2024 (stated by Zoom)【G7】 | FY2019‑2024 (integrates/has supplier, stated by Zoom)【G7】 |
> | ServiceNow, Inc. (NOW) | FY2016 (stated by ServiceNow)【G8】 | FY2015‑2024 (integrates/has supplier, stated by ServiceNow)【G8】 |
> | Box Inc. (BOX) | FY2015‑2024 (stated by Box)【G9】 | FY2015‑2024 (integrates/partners, stated by Box)【G9】 |
> | Five9, Inc. (FIVN) | FY2021‑2024 (stated by Five9)【G10】 | FY2015‑2024 (integrates/partners, stated by Five9)【G10】 |
> | RingCentral, Inc. (RNG) | FY2015‑2024 (stated by RingCentral)【G11】 | FY2015‑2024 (has supplier / integrates, stated by RingCentral)【G11】 |
> | MongoDB, Inc. (MDB) | FY2017‑2024 (stated by MongoDB)【G12】 | FY2017‑2024 (integrates/partners, stated by MongoDB)【G12】 |
> | Nutanix, Inc. (NTNX) | FY2017‑2024 (stated by Nutanix)【G13】 | FY2021‑2024 (integrates/partners, stated by Nutanix)【G13】 |
> | Dropbox, Inc. (DBX) | FY2018‑2024 (stated by Dropbox)【G14】 | FY2018‑2024 (integrates/partners, stated by Dropbox)【G14】 |
> | Rapid7, Inc. (RPD) | FY2020‑2022 (stated by Rapid7)【G15】 | FY2018‑2024 (integrates/partners, stated by Rapid7)【G15】 |
> | Elastic N.V. (ESTC) | FY2019‑2024 (stated by Elastic)【G17】 | FY2019‑2024 (integrates/partners, stated by Elastic)【G17】 |
> | JFrog Ltd. (FROG) | FY2020‑2024 (stated by JFrog)【G18】 | FY2022‑2024 (integrates/partners, stated by JFrog)【G18】 |
>
> **Total:** 17 companies (the 19‑company pattern includes 6 additional firms that lack a partner/supplier relationship with Microsoft; those are not listed here).

**Route:**
```
plan: multi_hop, 2 steps
graph: facts, 25 results
vector: 5 passages (companies matched to the question's unknowns: ADBE, GEN, ORCL, PANW, OKTA, WDAY, ZM, NOW, BOX, FIVN, RNG, MDB, NTNX, DBX, RPD)
```

**Check:** Fix 2 worked: 1,331 output tokens, no cut-off. Per-link years are right (e.g. ADBE competes FY2015–2020, partners FY2015–2022). Lists 17 of the 19 shown: leaves out Datadog and Snowflake (matched through Microsoft Azure) and then claims the 6 not shown "lack a partner/supplier relationship", which the sources do not say (the note only says they are not shown).

### Q6 (2b): What China-related risks do Palo Alto Networks' competitors mention?

**Answer:**

> **China‑related risks that Palo Alto Networks’ competitors have said they face**
>
> | Competitor (who stated the risk) | China‑related risk mentioned | Fiscal‑year filings in which the risk appears |
> |---|---|---|
> | **Fortinet, Inc.** (stated by Fortinet) | China‑Taiwan tensions affecting Taiwan manufacturing | FY2020 – FY2023 [ G1 ] |
> | Fortinet (FTNT) | China‑Taiwan tensions affecting manufacturing in Taiwan | FY2021 – FY2024 [ G2 ] |
> | Fortinet (FTNT) | Coronavirus outbreak impact (identified as a China‑related risk) | FY2019 [ G3 ] |
> | Fortinet (FTNT) | Reliance on third‑party manufacturers (a China‑related supply‑chain risk) | FY2019 [ G4 ] |
> | **Microsoft Corp.** (stated by Palo Alto Networks) | Competition‑law scrutiny limiting product design and marketing (concerned with China) | FY2023 – FY2024 [ G5 ] |
> | **Cloudflare, Inc.** (stated by Cloudflare) | Reliance on commercial partner for China network presence | FY2021 – FY2024 [ G6 ] |
> | Cloudflare (NET) | Chinese Internet laws and regulations | FY2022 – FY2023 [ G7 ] |
> | Cloudflare (NET) | Chinese regulation of Internet infrastructure and traffic | FY2020 – FY2023 [ G8 ] |
> | Cloudflare (NET) | U.S.–China trade tensions and regulatory actions | FY2023 [ G9 ] |
> | Cloudflare (NET) | Dependence on JD Cloud for China network | FY2023 [ G10 ] |
> | Cloudflare (NET) | Loss of JD Cloud commercial relationship | FY2024 [ G11 ] |
> | Cloudflare (NET) | Risks in China and dependence on JD Cloud | FY2023 [ G12 ] |
> | Cloudflare (NET) | Termination of JD Cloud relationship | FY2022 – FY2023 [ G13 ] |
> | Cloudflare (NET) | Termination of customers for violating Chinese laws | FY2024 [ G14 ] |
> | Cloudflare (NET) | Termination or changes in JD Cloud relationship | FY2024 [ G15 ] |
>
> **Explanation**
>
> - The graph facts (G1‑G5) capture risks that *Fortinet* and *Microsoft* listed as “faces risk” and “concerns China” in Palo Alto Networks’ filings, so those are the competitor‑stated China‑related risks.  
> - The “reverse direction only” facts (G6‑G15) show risks that *Cloudflare* itself named in its own filings; because the graph indicates “COMPETES_WITH: reverse” (Cloudflare says it competes with Palo Alto), these are also competitor‑stated China‑related risks.  
>
> All listed risks are the complete set of China‑related risk places that Palo Alto Networks’ competitors have mentioned in the available graph facts.

**Route:**
```
plan: multi_hop, 3 steps
graph: facts, 38 results
vector: 5 passages (companies named in the question: PANW)
plan warning: topic 'China-related risks' names China: matched as risks that CONCERN China
```

**Check:** The v7 plan reads "Palo Alto Networks' competitors" the other way round from v6 (PANW COMPETES_WITH ?x: companies PANW names), so FTNT and MSFT are as asked and Cloudflare's 10 facts are in the reverse block; both readings are valid. Fix 1 worked: every year is right (FTNT coronavirus FY2019, China–Taiwan FY2020–2023 and FY2021–2024). Errors: MSFT's competition-law risk is labelled "stated by Palo Alto Networks" (MSFT states the risk; PANW names MSFT as a competitor) and the explanation garbles who said what. DT (names PANW, 1 China risk) not shown. Passages are now PANW's own filings (PANW became the filer), which is off target.

### Q8 (2b): Which companies host their platform on Amazon Web Services?

**Answer:**

> **Companies that state in their SEC 10‑K filings that they host their platforms on Amazon Web Services (AWS):**
>
> - Autodesk, Inc. [​G1]  
> - HubSpot Inc. [​G2]  
> - Workday, Inc. [​G3]  
> - Rapid7, Inc. [​G4]  
> - Twilio Inc. [​G5]  
> - MongoDB, Inc. [​G6]  
> - Okta, Inc. [​G7]  
> - RingCentral, Inc. [​G8]  
> - Snap Inc. [​G9]  
> - Dropbox, Inc. [​G10]  
> - Tenable Holdings, Inc. [​G11]  
> - CrowdStrike Holdings, Inc. [​G12]  
> - Pinterest, Inc. [​G13]  
> - PagerDuty, Inc. [​G14]  
> - Zoom Communications, Inc. [​G15]  
> - BILL Holdings, Inc. [​G16]  
> - Palantir Technologies Inc. [​G17]  
> - Snowflake Inc. [​G18]  
> - Dynatrace, Inc. [​G19]  
> - Intuit Inc. [​G20]  
> - SentinelOne, Inc. [​G21]  
> - Zeta Global Holdings Corp. [​G22]  
> - Braze, Inc. [​G23]  
>
> These 23 companies are the graph facts that explicitly list AWS as a supplier used to host their platforms. (The graph notes there are 5 additional companies with AWS‑supplier facts that are not shown here.)

**Route:**
```
plan: cross_company, 1 steps
graph: facts, 28 results
vector: 3 passages (companies matched to the question's unknowns: ADSK, HUBS, WDAY, RPD, TWLO, MDB, OKTA, RNG, SNAP, DBX, TENB, CRWD, PINS, PD, ZM)
vector: 2 passages from companies without a matching graph fact: TOST, TYL
```

**Check:** Correct: 23 shown + 5 not shown = 28. The two outside passages (TOST "We primarily rely on Amazon Web Services", TYL) were in the sources but not mentioned.

### Q10 (2b): When did companies start describing AI as a risk, and how widespread is it by 2024?

**Answer:**

> **When the risk language first appears**
>
> * The earliest filing that names AI‑related reputational, competitive or liability risk is **Microsoft Corp**, which stated this in its FY‑2018 10‑K (Item 1A Risk Factors) 【G1】.  
> * The next year (FY‑2019) the same risk language shows up for three additional companies – **Five9, Inc.**, **Salesforce, Inc.** and **Workday, Inc.** 【G2】【G3】【G4】.  
>
> Thus, companies began describing AI as a risk in **FY 2018**, with a few more joining in FY 2019.
>
> **How widespread the risk description is by FY 2024**
>
> * By FY 2024, **53 of the 62 companies represented in the graph** have a “FACES_RISK AI” fact. The FY 2024 list includes the original firms (Microsoft, Five9, Salesforce, Workday, Adobe, Autodesk, Palantir, ServiceNow, Zeta Global) plus many others such as Alphabet, Atlassian, CrowdStrike, Datadog, etc. 【Y7】  
> * This represents **≈ 85 %** of the companies for which the graph has extracted data (53 / 62).
>
> **Summary**
>
> * AI‑related risk language first appears in FY 2018 (Microsoft).  
> * The number of companies citing AI risks grows each year, reaching **53 of 62 (about 85 %) by FY 2024**.  
>
> Sources: [G1]–[G9] for the individual company facts; year‑by‑year summaries [Y1]–[Y7] for the counts.

**Route:**
```
plan: change_over_time, 1 steps
graph: by_year, 54 results
vector: 5 passages (companies matched to the question's unknowns: MSFT, FIVN, CRM, WDAY, ADBE, ADSK, PLTR, NOW, ZETA, ADP, GOOGL, APP, TEAM, BILL, BOX)
plan warning: 'by 2024' is a year limit: handled by the years filter (years …–2024)
```

**Check:** Fix 4 worked: "53 of the 62 companies in the graph" (expected 53), FY2018 MSFT first, FY2019 adds FIVN, CRM, WDAY. The year guard moved "by 2024" to the years filter; no text-to-Cypher call.

---

## Run 2c: Q5 and Q6 after the direction and passage fixes (2026-12-04)

**Changes since Run 2b:** best-matching passage window; clearer multi-step fact lines and
"not shown … also match"; free claim check under each answer; query prompt v8 with
`stated_by` for competitor / partner steps (both signals agree → that direction; they disagree
→ both directions count, labelled who named whom); passages from the unknowns' filings when the
question is about them; a place-split topic is renamed in every step.

| # | Tokens in / out | Verdict |
|---|---|---|
| Q5 | 6,130 / 1,489 (cached: plan) | ✅ 16 shown, all correct, "25 in total"; Datadog included |
| Q6 | 5,885 / 1,409 (cached: plan) | ✅ FTNT, MSFT (named by PANW), NET (names PANW) kept apart; risks attributed right |

### Q5 (2c): Which companies compete with Microsoft but also partner with it, use it as a supplier, or build on its platform?

**Answer:**

> **Companies that name Microsoft as a competitor *and* also name Microsoft as a partner, supplier or platform‑integrator (in either direction)**  
>
> | Company | Competitor statement (year‑range / filing ticker) | Partner / supplier / integration statement (year‑range / filing ticker) |
> |---------|---------------------------------------------------|--------------------------------------------------------------------------|
> | Adobe Inc. | Adobe names Microsoft – FY2015‑2020 (stated by **ADBE**)【G1】 | Adobe integrates/partners with Microsoft – FY2015‑2022 (stated by **ADBE**)【G1】 |
> | Gen Digital Inc. | Gen Digital names Microsoft – FY2015‑2024 (stated by **GEN**)【G2】 | Gen Digital partners with Microsoft – FY2019 (stated by **GEN**)【G2】 |
> | Oracle Corp. | Oracle names Microsoft – FY2015‑2024 (stated by **ORCL**)【G3】 | Oracle integrates with Microsoft – FY2015‑2023 (stated by **ORCL**)【G3】 |
> | Palo Alto Networks Inc. | Palo Alto Networks names Microsoft – FY2023‑2024 (stated by **PANW**)【G4】 | Palo Alto Networks integrates/supplies Microsoft – FY2016‑2024 (stated by **PANW**)【G4】 |
> | Okta Inc. | Okta names Microsoft – FY2017‑2024 (stated by **OKTA**)【G5】 | Okta integrates/partners with Microsoft – FY2017‑2024 (stated by **OKTA**)【G5】 |
> | Workday Inc. | Workday names Microsoft – FY2018‑2024 (stated by **WDAY**)【G6】 | Workday lists Microsoft as a supplier – FY2020‑2022 (stated by **WDAY**)【G6】 |
> | Zoom Communications Inc. | Zoom names Microsoft – FY2019‑2024 (stated by **ZM**)【G7】 | Zoom integrates/supplies Microsoft – FY2019‑2024 (stated by **ZM**)【G7】 |
> | ServiceNow Inc. | ServiceNow names Microsoft – FY2016 (stated by **NOW**)【G8】 | ServiceNow integrates/supplies Microsoft – FY2015‑2024 (stated by **NOW**)【G8】 |
> | Box Inc. | Box names Microsoft – FY2015‑2024 (stated by **BOX**)【G9】 | Box integrates/partners with Microsoft – FY2015‑2024 (stated by **BOX**)【G9】 |
> | Five9 Inc. | Five9 names Microsoft – FY2021‑2024 (stated by **FIVN**)【G10】 | Five9 integrates/partners with Microsoft – FY2015‑2024 (stated by **FIVN**)【G10】 |
> | RingCentral Inc. | RingCentral names Microsoft – FY2015‑2024 (stated by **RNG**)【G11】 | RingCentral integrates/supplies Microsoft – FY2015‑2024 (stated by **RNG**)【G11】 |
> | MongoDB Inc. | MongoDB names Microsoft – FY2017‑2024 (stated by **MDB**)【G12】 | MongoDB integrates/supplies/partners with Microsoft – FY2017‑2024 (stated by **MDB**)【G12】 |
> | Nutanix Inc. | Nutanix names Microsoft – FY2017‑2024 (stated by **NTNX**)【G13】 | Nutanix integrates/partners with Microsoft – FY2021‑2024 (stated by **NTNX**)【G13】 |
> | Dropbox Inc. | Dropbox names Microsoft – FY2018‑2024 (stated by **DBX**)【G14】 | Dropbox integrates/partners with Microsoft – FY2018‑2024 (stated by **DBX**)【G14】 |
> | Rapid7 Inc. | Rapid7 names Microsoft – FY2020‑2022 (stated by **RPD**)【G15】 | Rapid7 integrates/partners with Microsoft – FY2018‑2024 (stated by **RPD**)【G15】 |
> | Datadog Inc. | Datadog names Microsoft – FY2019‑2024 (stated by **DDOG**)【G16】 | Datadog lists Microsoft as a supplier – FY2019 (stated by **DDOG**)【G16】 |
>
> **Summary**
>
> All 16 companies shown in the graph (G1‑G16) meet the asked condition: each lists Microsoft as a competitor **and** also lists Microsoft as a partner, supplier, or platform integrator in at least one filing year. The graph notes that a total of 25 companies satisfy this pattern; the remaining 9 are not displayed in the excerpt.

**Route:**
```
plan: multi_hop, 2 steps
graph: facts, 25 results
vector: 5 passages (companies matched to the question's unknowns: ADBE, GEN, ORCL, PANW, OKTA, WDAY, ZM, NOW, BOX, FIVN, RNG, MDB, NTNX, DBX, RPD)
claim check: uncited 2
plan warning: step ?x -['COMPETES_WITH']-> Microsoft: direction unclear (written one way, 'stated_by' Microsoft): statements in both directions are used
```

**Check:** The plan's two signals disagreed (written ?x → Microsoft, `stated_by` Microsoft), so the competitor step was matched both ways; every fact still says who named whom. Lists all 16 shown, including Datadog (left out in 2b), with per-link years, and says 9 more match (25 in total), with no claim that they fail the condition. Claim check: 2 uncited summary lines.

### Q6 (2c): What China-related risks do Palo Alto Networks' competitors mention?

**Answer:**

> **China‑related risks that competitors of Palo Alto Networks have identified in their 10‑K filings**
>
> | Competitor (named by Palo Alto Networks or naming Palo Alto Networks) | China‑related risk mentioned | Fiscal years in which the risk appears (filing year) |
> |---|---|---|
> | **Fortinet, Inc.** (named by PANW) | “China‑Taiwan tensions affecting Taiwan manufacturing” | FY2020‑2023 (shown in [G1]) |
> | Fortinet, Inc. | “China‑Taiwan tensions affecting manufacturing in Taiwan” | FY2021‑2024 (shown in [G2]) |
> | Fortinet, Inc. | “Coronavirus outbreak impact” (concerns China) | FY2019 (shown in [G3]) |
> | Fortinet, Inc. | “Reliance on third‑party manufacturers” (concerns China) | FY2019 (shown in [G4]) |
> | **Microsoft Corp.** (named by PANW) | “Competition law scrutiny limiting product design and marketing” (concerns China) | FY2023 (shown in [G5]) |
> | **Cloudflare, Inc.** (reverse: Cloudflare names PANW as a competitor) | “Reliance on commercial partner for China network presence” | FY2021‑2024 (shown in [G6]) |
> | Cloudflare, Inc. | “Chinese Internet laws and regulations” | FY2022‑2023 (shown in [G7]) |
> | Cloudflare, Inc. | “Chinese regulation of Internet infrastructure and traffic” | FY2020‑2023 (shown in [G8]) |
> | Cloudflare, Inc. | “U.S.–China trade tensions and regulatory actions” | FY2023 (shown in [G9]) |
> | Cloudflare, Inc. | “Dependence on JD Cloud for China network” | FY2023 (shown in [G10]) |
> | Cloudflare, Inc. | “Loss of JD Cloud commercial relationship” | FY2024 (shown in [G11]) |
>
> **Summary**
>
> - Fortinet highlights geopolitical tension (China‑Taiwan), pandemic impact, and reliance on third‑party manufacturers as China‑related risks.  
> - Microsoft flags competition‑law scrutiny that could affect its China operations.  
> - Cloudflare lists a series of China‑focused operational and regulatory risks, including partner dependence, Chinese internet laws, infrastructure regulation, trade tensions, and risks tied to its JD Cloud relationship.  
>
> These risks are taken directly from the graph facts extracted from the companies’ FY 10‑K filings.

**Route:**
```
plan: multi_hop, 3 steps
graph: facts, 38 results
vector: 5 passages (companies matched to the question's unknowns: FTNT, MSFT, NET, DT)
claim check: uncited 3
plan warning: topic 'China-related risks' names China: matched as risks that CONCERN China
```

**Check:** v8 plan: PANW names ?x (reading A, both signals agree). Fortinet's four risks and Microsoft's one are the answers, with correct years; Cloudflare is shown and labelled as the reverse direction (Cloudflare names PANW). Microsoft's risk is now credited to Microsoft. Passages come from FTNT, MSFT, NET, DT instead of PANW. DT's 1 China risk is still not among the shown facts. Claim check: 3 uncited summary lines.
