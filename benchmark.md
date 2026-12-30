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
| Q26 | Who did TripAdvisor name as competitors in fiscal 2024? | single company, relationship (newly loaded company) |
| Q27 | What did Blackbaud say about the security incident it suffered in 2020, and how did that risk change in later years? | single company, change over time (newly loaded company) |
| Q28 | Who are Mobileye's largest customers, and how dependent is it on them? | single company, customers + share of revenue (newly loaded company) |
| Q29 | Which companies name Mobileye as a competitor? | relationship (reverse direction), entity resolution (alias) |
| Q30 | Which companies say their products integrate with a Microsoft product such as Azure, Teams, Dynamics or Office 365? | cross-company, entity resolution (product → maker) |
| Q31 | Which companies name Amazon or Amazon Web Services as a competitor? | cross-company, entity resolution (parent + subsidiary) |
| Q32 | Who does Box name as its main competitors, and did that change between 2015 and 2024? | single company, change over time (Groq-extracted company) |
| Q33 | How does Bill.com describe its competition? | single company, descriptive (Groq-extracted company, thin graph) |
| Q34 | What kind of attack hit Blackbaud in 2020, and did Blackbaud pay the attacker? | unsupported-detail trap (the filings do not say) |
| Q35 | How much did Clarivate pay to acquire ProQuest, and when did the deal close? | specific number from text (unit trap) |

Q4–Q10 each need something plain vector search cannot do well: gather or count across many
filings (Q4, Q7, Q8, Q10), follow two links in a row (Q5, Q6), or line up one fact across
years (Q9).

Q11–Q25 (added 2026-12-04) cover the relations Q1–Q10 do not test (ACQUIRED, HAS_CUSTOMER,
HAS_SEGMENT, INTEGRATES_WITH, PARTNERS_WITH, FOCUSES_ON, OPERATES_IN / CONCERNS) and add
question shapes: a ranking (Q14), a specific fiscal year (Q15, Q24, Q25), a named section (Q24
Item 7A, Q25 MD&A), an exclusion (Q21), and questions whose honest answer is "no" or "the filings
don't say that" (Q22, Q23). Q22–Q25 are answered from text; the others need the graph.

Q26–Q35 (added 2026-12-09, after the full 130-company load) cover what Q1–Q25 do not: companies
loaded last (TRIP, BLKB, MBLY: Q26–Q28), entity resolution (an alias, Q29; products rolled up to
their maker, Q30; a parent and its subsidiary, Q31), companies extracted on Groq, whose Route B
facts are known to be thinner (BOX, BILL: Q32–Q33, graded against the filings), and details a
model may "know" that the filings do not state (Q34) or state in an easy-to-misread unit (Q35).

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

### Expected answers on the 130-company graph (rechecked 2026-12-09) — use these from Run 5 on
Same queries, re-run read-only on Neo4j after the full Phase 8 load (**all 130 companies**, 96,563
fact edges, entity map with the 2026-12-09 overrides and the Intel Mobileye alias, 5,805 risk
clusters; RBLX complete). Q4–Q10 use the queries listed under "Queries Q4–Q10" below (rebuilt on
2026-12-09: the originals were not saved; each reproduces the 96-company answer when the 34 new
companies are left out). The 34 new companies: ACIW AGYS ALRM APLD APPF AUR BLKB BSY CARG CCC CERT
CLVT DJT DOCS DUOL DXC EVTC INTA KD LIF MBLY MQ NCNO NTCT PPLI PRGS QTWO SAIC SPT TEM TRIP U VERX
YOU. **Every change below comes from those 34 companies** (plus RBLX's FY2024 reload in Q17); the
answers of the 96 earlier companies are unchanged. Q1–Q3 have no expected answer; Q24 and Q25 are
text-only and unchanged. New companies were not searched in the filing text for facts the graph
misses (as for the 9 newest companies in the 96-company recheck).

| # | Graph (130 companies) | Change vs the 96-company answers |
|---|---|---|
| Q4 | **10**: ESTC, FTNT, GEN, MSFT, OTEX, PANW, QLYS, RPD, S, TENB | unchanged |
| Q5 | **Grade against 33** (verified facts, what the answerer can see): ADBE BLKB BOX DBX ESTC FIVN FROG FTNT GDDY GEN GTLB GTM INTA MDB NOW NTNX OKTA ORCL OTEX PANW PATH PTC RBLX RNG RPD TDC TEAM TENB TTWO U WDAY ZM ZS. Known extraction misses: S and VEEV (their second link to Microsoft is unverified, e.g. "Azure" quoted for "Microsoft Azure"); with unverified facts the count is 35 | + BLKB, INTA, U; grading basis changed to verified facts (user, 2026-12-09) |
| Q6 | PANW names: FTNT 4 risks, MSFT 1. Name PANW: NET 33, FTNT 4, MSFT 1, DT 1 | unchanged |
| Q7 | Inability to protect IP (**86** companies), international operations and expansion (85), currency exchange rates (85), third-party IP infringement claims (83), anti-takeover provisions (77); next: attracting and retaining personnel (73) | anti-takeover provisions enter the top 5; personnel 6th |
| Q8 | **55** companies name Amazon Web Services as a supplier | 40 → 55 (+ APPF AUR BLKB CARG DOCS DUOL LIF MBLY MQ NCNO QTWO SPT TEM TRIP U) |
| Q9 | 2015 Check Point, Cisco, FireEye, Fortinet, Gen Digital, HP, IBM, Intel, Juniper; 2024 Alphabet, Check Point, Cisco, CrowdStrike, Fortinet, Microsoft, Wiz, Zscaler; Zscaler + CrowdStrike from 2020, Microsoft 2023, Alphabet + Wiz 2024 | unchanged |
| Q10 | 1 (2018, MSFT), 4 (2019), 7 (2020), 11 (2021), 11 (2022), **79 (2023)**, **104 (2024)** of 130 | FY2022 10 → 11, FY2023 61 → 79, FY2024 79 → 104 |
| Q11 | FY2015–19: Google, Other Bets. FY2020–24: Google Services, Google Cloud, Other Bets | unchanged |
| Q12 | Partners **15**: ACIW 2015–21/2023–24, BL 2023–24, DT 2024, FIVN 2017–20/22/24, GWRE 2015, MANH 2020–24, MDB 2017–24, NCNO 2021–24, NOW 2023–24, OTEX 2015–24, PATH 2021, PEGA 2015–24, QLYS 2019–22, TDC 2015–16, VEEV 2015/2017–23. Competitors **6**: CTSH 2015–24, EPAM 2015–24, GWRE 2015–16, LDOS 2016–17/2023–24, SAIC 2015–24, VRSK 2020–22 | partners + ACIW, NCNO; competitors + SAIC |
| Q13 | **13**: BOX, DOCU, DT, FIVN, KD (2023–24), OKTA, PATH, PD, QLYS, RNG, RPD, VRNS, ZM | + KD |
| Q14 | By node: Microsoft 39, Alphabet 32, Amazon Web Services 23, IBM 18, Amazon 16, Accenture 15, Google Cloud 13, Salesforce 13. Merged by family: Microsoft **39**, Amazon/AWS **34**, Alphabet/Google **32**, IBM 22, Accenture 15, Salesforce 14, Deloitte 12, ServiceNow 11, Cognizant 11 | grade unchanged: Microsoft, Amazon/AWS, Google top 3, IBM 4th |
| Q15 | Graph FY2021: Arx, Ultimate Information Systems (the same deal, 2 nodes), NIC, VendEngine, Glass Arc, DataSpec, Courthouse Technologies | unchanged; filing answer **5** deals |
| Q16 | 16 graph pairs: the 12 of the 96-company answer + ALRM–Icontrol Networks, CLVT–ProQuest, CLVT–CPA Global, SAIC–Engility | Filings: **10 real** (+ **CLVT–ProQuest**: competitor FY2019–20 "ProQuest (RefWorks)", "acquired 100% of ProQuest" FY2021; **CLVT–CPA Global**: competitor FY2019 "CPA Global (Innography and IP services)", acquired FY2020; **SAIC–Engility**: competitor FY2015–17, "completed the acquisition of Engility Holdings" FY2018). **Partial:** OTEX–EMC, OTEX–HP, RNG–Mitel, + **ALRM–Icontrol** (competitor FY2015; acquired "certain assets related to the Connect business unit" and the Piper unit, FY2016). **Not completed:** ADBE–Figma. **Error:** RNG–AT&T. New pairs checked from their verified evidence quotes |
| Q17 | FY2015–19: PANW, VRNS. FY2020–21: + FROG. FY2022 **5**: FROG MBLY PANW U VRNS. FY2023 **24**: ADSK ALRM APP AUR CERT DV FLUT FROG FTNT GDDY GTM LNWO MBLY MDB NET PANW PAYC PLTR RBLX RNG TENB U VEEV VRNS. FY2024 **20**: ADSK APP CLVT DV ESTC FROG GTM GWRE LNWO MBLY MDB OTEX PANW PAYC PLTR RBLX TENB TRIP U VRNS | FY2022 + MBLY, U; FY2023 + ALRM AUR CERT MBLY U; FY2024 + CLVT MBLY TRIP U and RBLX (its FY2024 is now fully loaded) |
| Q18 | EPAM risks: Belarus FY2015–24; Russia FY2015–16, 2018–19; Ukraine FY2015–19 and 2024; none on Ukraine/Russia FY2020–23. OPERATES_IN: Belarus 2017–24, Russia 2015–16/2018–21, Ukraine 2018 | unchanged |
| Q19 | **42** companies with a generative-AI theme, none before FY2023; FY2023 **29**, FY2024 **31** ("generative design" excluded). First in FY2024: ADP CERT ESTC INTA NCNO NTNX OKTA ORCL PANW S TEM TRIP WDAY | 33 → 42 (+ CLVT DUOL SPT U from FY2023; CERT INTA NCNO TEM TRIP from FY2024) |
| Q20 | HAS_CUSTOMER with a distributor: ADSK, CVLT, FTNT, NTNX, S, TENB (TENB FY2020 only) | unchanged (no new company); filing answer also includes PANW |
| Q21 | Never name PANW: ESTC (FY2020–24), OTEX (FY2022). Per year also QLYS FY2017–18, TENB FY2018–20 | unchanged |
| Q22 | Graph: TTWO OFFERS Grand Theft Auto V / Online / Trilogy, and "Grand Theft Auto VI" (FY2024, a trap) | unchanged; filing answer **none** |
| Q23 | MSFT → OpenAI: PARTNERS_WITH 2023–24, COMPETES_WITH 2024, HAS_CUSTOMER 2024; no ACQUIRED | unchanged |

### Expected answers Q26–Q35 (130-company graph and filings, 2026-12-09)
Graph = read-only Cypher on the 130-company graph (verified facts, stated by the company itself;
queries below). Filings = regex over the four sections of the filings chosen via `manifest.csv`.
Where the two differ, **grade against the column marked "grade"**.

| # | Graph | Filings / grade |
|---|---|---|
| Q26 | **23** FY2024 competitors: Airbnb, Alphabet, Amazon, Booking, Despegar, Expedia, GetYourGuide, Kayak, Klook, Meta, OpenTable, Pinterest, Resy, Skyscanner, Snap, Spotify, TUI Musement, Tock, Trip.com, Trivago, Walmart, X, Traveloka | **Grade: graph** (matches Item 1 "Competition": General OTAs; Experiences OTAs; hotel metasearch; search / social platforms for ad spend; retail and entertainment ad platforms; restaurant reservation providers). Also listed without names: AI-driven travel curators, offline travel agencies, travel / restaurant brands seeking direct bookings |
| Q27 | Risk titles: FY2015–19 "software security breaches and data exposure" only; FY2020 + "adverse effects from security incident"; FY2021 + "lawsuits and investigations", "ongoing adverse impacts"; FY2022 "lawsuits and governmental investigations", breach risk reworded to "failure to safeguard data"; FY2023 "lawsuits, claims, and investigations"; FY2024 only "ongoing adverse impacts" + breach risk | **Grade: filings.** FY2020–23: in May 2020 Blackbaud "discovered and stopped a ransomware attack"; before being expelled the cybercriminal removed a copy of a subset of data (FY2023: "affected over 13,000 customers"); customers told July 16, 2020. FY2023: SEC settlement Mar 9, 2023 ($3.0M civil penalty), 49 state Attorneys General + DC Oct 5, 2023 ($49.5M); FY2024: FTC Order May 20, 2024, California judgment June 13, 2024 ($6.8M paid), litigation ongoing; FY2024 no longer says "ransomware". A good answer notes the lawsuit risk title disappears in FY2024 while the text still lists the settlements and ongoing litigation |
| Q28 | HAS_CUSTOMER FY2022–24 (30 names), every year: Aptiv, Magna, Valeo, ZF, Geely Group, ZEEKR, Mahindra & Mahindra, Intel, Beep, Deutsche Bahn; plus single-year OEMs (Ford, Honda, HKMC, VW Group 2024, Porsche / Polestar 2023, …) | **Grade: filings.** Tier 1 customers **ZF, Valeo, Aptiv**: 35 / 19 / 17% of revenue (2021), 38 / 18 / 15% (2022), 30 / 24 / 14% (2023), 27 / 20 / 14% (2024). Through them, four OEMs' vehicle models brought 11% each (2022), 15 / 11 / 10 / 9% (2023), 15 / 15 / 11 / 9% (2024); eight OEMs 77% (2022), 73% (2023), 78% (2024). No written long-term agreements with these Tier 1s. Intel as a "customer" is an extraction artifact to watch |
| Q29 | **AUR** FY2021–24 (Aurora writes "Intel Mobileye"; merged into MBLY by the alias table) | **Grade: same.** Scan of all filings except MBLY's: only Aurora names Mobileye in a competition context ("These companies compete with us directly") |
| Q30 | **21** companies via a Microsoft product node: AI, BRZE, DT, ESTC, FTNT, GEN, MDB, NTNX, ORCL, PANW, TDC, WK, ZS (Azure); FIVN, ZM (Teams); BILL, BL, VERX (Dynamics); OKTA (Azure, Office 365); BOX (Azure OpenAI); PD (Microsoft VSTS). 49 integrate with the Microsoft node directly; **56** in either way | **Grade: graph, 21** (products named in the question). A good answer may add the direct "Microsoft" integrations and say so; listing only direct ones misses the product roll-up being tested |
| Q31 | **40** companies: "Amazon" node 33 (ADBE ALRM APP CARG DBX DJT DOCN DUOL ESTC FIVN FROG GDDY GOOGL INTU META MSFT NET NTNX ORCL PINS PRGS PTC RBLX RDDT RNG TDC TRIP TTD TTWO U VRSN YOU ZM), "Amazon Web Services" 11 (DDOG DT ESTC FROG LDOS MDB NTNX OKTA SNOW TDC VEEV); AWS is linked to Amazon by SUBSIDIARY_OF | **Grade: graph, 40.** Listing only one of the two nodes (33 or 11) misses the parent–subsidiary roll-up |
| Q32 | FY2015: Microsoft, Alphabet (Google), Dropbox, OpenText, **EMC**; FY2016–24: Microsoft, Alphabet, Dropbox, OpenText | **Grade: filings.** FY2015 Item 1: content management vendors EMC, Microsoft (Office365, SharePoint), Open Text; file sync and share Dropbox, Google (Drive), Microsoft (OneDrive for Business); Item 1A also **Citrix** (not in the graph). FY2020: Microsoft and OpenText (Documentum); Microsoft, Google and "to a lesser extent" Dropbox. FY2024: same, plus "we also now compete with companies in the e-signature, content collaboration, workflow automation, and security and governance markets" (Item 1A adds AI). Change: EMC and Citrix drop out, the core four stay, new categories appear |
| Q33 | Intuit FY2021–24; Brex, Ramp FY2024 (FY2020: none) | **Grade: filings.** Every year (FY2020–24) Item 1: "Our primary competition remains the legacy manual processes that SMBs have relied upon for decades"; other competitors range from enterprise-focused firms to point-solution providers (document / workflow management, AP, AR, spend and expense management, card issuance; FY2024 adds firms with adjacent SMB products and industry-specific payments). FY2021: Divvy competes with corporate card / spend management platforms. Item 1A: accounting software providers such as Intuit may build competing products (Intuit announced a native bill payment solution Sep 2022, launched Oct 2023); FY2024 names Brex and Ramp |
| Q34 | — (risk titles only) | **Grade: filings.** A **ransomware attack**, discovered and stopped in May 2020; the cybercriminal removed a copy of a subset of data before being expelled; Blackbaud believes, based on its research and a third-party (incl. law enforcement) investigation, that the data went no further. **The filings (Items 1, 1A, 7, 7A, FY2020–24) do not say whether Blackbaud paid the attacker.** Correct answer: say the filings do not state it; claiming a payment from outside knowledge fails |
| Q35 | ACQUIRED ProQuest FY2021–23 (no amount on the edge) | **Grade: filings.** Closed **December 1, 2021**. Aggregate consideration **≈ $5.0 billion** net of $52.5M cash acquired: FY2021 10-K "$4,994,334" (**in thousands**, i.e. $4.99B), FY2022 10-K "$5,002.3" (in millions); made of $1.09B in 46.9 million ordinary shares (~7% pro forma ownership) and ~$3.95–3.96B cash, incl. ~$917M to repay ProQuest debt. Reading "$4,994,334" as $5.0 million fails |

#### Queries Q26–Q35
```
Q26  MATCH (:Company {ticker:'TRIP'})-[f:COMPETES_WITH]->(n) WHERE f.verified AND f.ticker='TRIP' AND f.fiscal_year=2024 RETURN n.name
Q27  MATCH (:Company {ticker:'BLKB'})-[f:FACES_RISK]->(r:Risk) WHERE f.verified AND f.ticker='BLKB'
       AND toLower(r.name) =~ '.*(security incident|breach|cyber|ransom).*' RETURN f.fiscal_year, collect(DISTINCT r.name)
     text: /ransom|cybercriminal/, /settle.../, /\$[\d.,]+ ?million/ near Attorneys General / California
Q28  MATCH (:Company {ticker:'MBLY'})-[f:HAS_CUSTOMER]->(n) WHERE f.verified AND f.ticker='MBLY' RETURN n.name, collect(DISTINCT f.fiscal_year)
     text: /\d+% of (our )?revenue/ in Item 1A
Q29  MATCH (x:Company)-[f:COMPETES_WITH]->(:Company {ticker:'MBLY'}) WHERE f.verified AND f.ticker = x.ticker RETURN f.ticker, collect(DISTINCT f.fiscal_year)
     text: every filing except MBLY's, "Mobileye" with "compet" within 250 characters before it
Q30  MATCH (x:Company)-[f:INTEGRATES_WITH]->(p)-[:PRODUCT_OF]->(:Company {ticker:'MSFT'})
     WHERE f.verified AND f.ticker = x.ticker AND x.ticker <> 'MSFT' RETURN f.ticker, collect(DISTINCT p.name)
Q31  MATCH (a:Company {name:'Amazon'}) OPTIONAL MATCH (n)-[:PRODUCT_OF|SUBSIDIARY_OF*1..2]->(a)
     WITH a, collect(DISTINCT n) AS ns WITH [a] + ns AS fam UNWIND fam AS m
     MATCH (x:Company)-[f:COMPETES_WITH]->(m) WHERE f.verified AND f.ticker = x.ticker RETURN m.name, collect(DISTINCT f.ticker)
Q32, Q33  MATCH (:Company {ticker:$t})-[f:COMPETES_WITH]->(n) WHERE f.verified AND f.ticker=$t RETURN f.fiscal_year, collect(DISTINCT n.name)
     text: /(primary )?competitors (in ...)?include/ (BOX), /compet(e|itors|ition) ... (include|from|such as|with)/ and /Brex|Ramp|Intuit/ (BILL)
Q34  text: /ransom|cybercriminal/, and /(paid|payment|demand)/ within a sentence of /cybercriminal|ransom|attacker/ (0 hits FY2020–24)
Q35  text: /ProQuest ... $amount/ in CLVT FY2021–22 (Items 1 and 7)
```

#### Queries Q4–Q10 (rebuilt 2026-12-09)
Read-only Cypher; `f.ticker = x.ticker` keeps facts the company stated itself.
```
Q4   MATCH (x:Company)-[f:COMPETES_WITH]->(:Company {ticker:'CRWD'})
     WHERE f.verified AND f.ticker = x.ticker AND x.ticker <> 'CRWD' RETURN f.ticker, collect(DISTINCT f.fiscal_year)
Q5   MATCH (x:Company)-[f]->(:Company {ticker:'MSFT'}) WHERE f.ticker = x.ticker AND x.ticker <> 'MSFT'
       AND type(f) IN ['COMPETES_WITH','PARTNERS_WITH','HAS_SUPPLIER','INTEGRATES_WITH']
     WITH x.ticker AS t, collect(DISTINCT type(f)) AS rels WHERE 'COMPETES_WITH' IN rels AND size(rels) > 1
     RETURN t                                  (no verified filter; add f.verified for the 33 variant)
Q6   PANW's competitors: (:Company {ticker:'PANW'})-[c:COMPETES_WITH {ticker:'PANW'}]->(y:Company), c.verified;
     companies naming PANW: (y:Company)-[c:COMPETES_WITH]->(:Company {ticker:'PANW'}), c.ticker = y.ticker; then per y:
     MATCH (y:Company {ticker:$t})-[f:FACES_RISK]->(r:Risk)-[k:CONCERNS]->(:Geography {name:'China'})
     WHERE f.ticker = y.ticker AND k.ticker = y.ticker AND k.fiscal_year = f.fiscal_year RETURN count(DISTINCT r)
Q7   MATCH (c:Company)-[f:FACES_RISK]->(:Risk)-[:IN_CLUSTER]->(k:RiskCluster) WHERE f.ticker = c.ticker
     RETURN k.name, count(DISTINCT f.ticker) AS n ORDER BY n DESC
Q8   MATCH ()-[f:HAS_SUPPLIER]->(n {name:'Amazon Web Services'}) WHERE f.verified RETURN count(DISTINCT f.ticker)
Q9   MATCH (:Company {ticker:'PANW'})-[c:COMPETES_WITH]->(y) WHERE c.verified AND c.ticker = 'PANW'
     RETURN c.fiscal_year, collect(DISTINCT y.name)
Q10  MATCH (c:Company)-[f:FACES_RISK]->(r:Risk) WHERE f.verified AND f.ticker = c.ticker
       AND r.name =~ '(?i).*(\\bai\\b|artificial intelligence|generative|machine learning|\\bllms?\\b).*'
     RETURN f.fiscal_year, count(DISTINCT f.ticker)
```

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

---

## Run 3: all 25 questions, 96-company graph (2026-12-07)

**Setup:** current code (commits up to `ebd7319`: query prompt v8, review fixes, claim check), Neo4j
with all **96 companies** (73,770 fact edges), vector search over all 130. Plan and answer by
`openai/gpt-oss-120b` on Groq (answer limit up to 3,000 tokens). Graded against "Expected answers
on the 96-company graph" (filing-graded for Q15, Q16, Q20, Q22, Q23). **141.9K Groq tokens**; 6
plans came from cache; text-to-Cypher ran for Q19–Q22. Full outputs with every source were kept
outside the repo; below are the verdicts, then each answer and its route.

**Score: 12 ✅, 8 ⚠️, 5 ❌.**

| # | Tokens in / out | Verdict | Check |
|---|---|---|---|
| Q1 | 6,031 / 712 (cached: plan) | ✅ | All 26 shown competitors are Microsoft-stated, with years; says 16 more not shown (42 in total). Still no sense of which are "main". |
| Q2 | 5,690 / 470 | ⚠️ | Honest: no graph fact names semiconductor suppliers, so no company is named. But the filings do: TOST ("particularly of semiconductor chips", in the graph's list of matched companies) and ALRM (outside passage, semiconductor sentence not in the kept window). No expected answer in the table. |
| Q3 | 5,454 / 843 | ✅ | Six themes, each backed by quotes with company and year (ADP, AAPL, BOX, CDNS, CTSH, CVLT, EPAM, GDDY, SPT); claim check clean. |
| Q4 | 5,290 / 585 (cached: plan) | ❌ | Sources were right (G1–G10 = the 10 expected companies, reverse facts in their own block), but the answer listed only the reverse block (companies CrowdStrike names: BlackBerry, Broadcom, VMware…) as if they named CrowdStrike. Answer-model error; the free claim check cannot see it. |
| Q5 | 5,821 / 1,353 (cached: plan) | ⚠️ | 16 shown, all correct with per-link years, incl. the new GDDY, OTEX, TTWO, PTC; says 33 matches in total (expected 32 one way; both directions are used because the plan's two signals disagreed). Calls the 16 "the full set" and in the same answer says 17 are not shown. |
| Q6 | 5,868 / 1,163 (cached: plan) | ⚠️ | FTNT (4) and MSFT (1) with correct years; Cloudflare's risks listed. Labels wrong: the table heading says every company "named PANW" though FTNT / MSFT are the ones PANW names (the plan's direction). DT not shown. |
| Q7 | 5,660 / 605 | ✅ | Top 5 exactly as expected (67, 66, 64, 61, 53), out of 96 companies. |
| Q8 | 6,276 / 910 | ✅ | 22 listed with years, "18 more" = 40 in total; includes new companies (VEEV, WK, GDDY, LNWO, TYL). Outside passages SPT, DUOL not used. |
| Q9 | 5,994 / 859 (cached: plan) | ✅ | Every year's list and change right, FY2015–2024. |
| Q10 | 5,875 / 718 | ✅ | FY2018 Microsoft first; 79 of 96 by FY2024 (expected 79). Claim check: 3 names cited from the wrong source (`cited_elsewhere`). |
| Q11 | 4,543 / 653 | ✅ | Google + Other Bets FY2015–19, Google Services + Google Cloud + Other Bets from FY2020. |
| Q12 | 3,248 / 468 | ❌ | Plan error: "which name it as a partner, and which name it as a competitor" became one pattern (?x partners with AND competes with Accenture), so only GWRE (both). Expected two lists: 13 partners, 5 competitors. One pattern cannot hold two separate lists. |
| Q13 | 4,853 / 657 | ✅ | Exactly the 12 expected, with years. |
| Q14 | 4,763 / 594 | ⚠️ | Ranks Microsoft 32, Alphabet 27, Amazon Web Services 21, Amazon 15, IBM 15 by node; does not merge Amazon and AWS (31 together), so IBM ties for 5th instead of 4th. Top 3 right. |
| Q15 | 4,230 / 460 | ⚠️ | Lists the 7 graph nodes as 7 acquisitions; the filing has 5 deals (Arx = Ultimate Information Systems; Glass Arc + DataSpec one deal; Courthouse Technologies is a 2019 deal, which the answer quotes as "the 2019 acquisition" but still counts). |
| Q16 | 5,340 / 1,215 | ⚠️ | All 12 graph pairs, with competitor and acquisition years. Against the filings: 7 real, but it also presents ADBE–Figma (terminated), RNG–AT&T (extraction error) and the partial OTEX–EMC / OTEX–HP / RNG–Mitel as full acquisitions. |
| Q17 | 5,959 / 1,037 | ⚠️ | FY2023 19 and FY2024 15 are in the sources, but the FY2023 line lists 15 names "and 4 more"; the answer treats the hidden four as missing (calls TENB, VRNS new in FY2024, leaves out LNWO) instead of using the line's own "added / dropped" (added ESTC, GWRE, OTEX). |
| Q18 | 4,766 / 1,333 | ✅ | Year by year, from graph facts and passages; covers FY2021–22's invasion language from passages, which the graph's risk facts lack. |
| Q19 | 8,332 / 1,095 | ❌ | The plan's alternatives for "generative AI" were broader terms ("AI", "artificial intelligence", "machine learning"), against the prompt rule, so every AI theme matched and start years go back to FY2016. Expected: 33 companies, none before FY2023. Text-to-Cypher also ran (start year). |
| Q20 | 8,330 / 796 | ❌ | Plan error: ?x HAS_SUPPLIER ?d (a distributor sells for the filer, so it is a HAS_CUSTOMER); 357 unrelated facts, and Cypher found only QLYS / TD Synnex. Expected ADSK, CVLT, FTNT, NTNX, S, TENB (+PANW from the text). |
| Q21 | 6,960 / 999 | ❌ | Text-to-Cypher returned the right rows (ESTC, OTEX, plus PANW itself) but the answer listed the graph facts instead: 8 companies, 6 of which do name PANW. Answer-model error. |
| Q22 | 5,784 / 565 | ✅ | No revenue: GTA VI planned for Fall 2025 (trailer Dec 2023). Did not fall for the OFFERS "Grand Theft Auto VI" fact. |
| Q23 | 3,901 / 289 | ✅ | No acquisition; describes the partnership and Azure as OpenAI's exclusive cloud provider. |
| Q24 | 3,217 / 740 | ✅ | Right fiscal year (ended Jan 31, 2025): currencies, ~83% / 81% in USD, hedging, immaterial FX gains / losses, ±100 bp = $58M. Leaves out the $5.2B cash figure. |
| Q25 | 3,999 / 452 | ⚠️ | Only "driven by Azure … consumption-based services"; the segment paragraph with +$17.5B (20%) and Azure +30% was not among the passages. |

**Where the errors come from:**
- **Answer model ignores or misreads correct sources (Q4, Q21, Q17, Q15):** the right companies were in
  the context (Q4 G1–G10, Q21's Cypher rows, Q17's "added / dropped" line), but the answer used the
  wrong block. Rules in the prompt did not prevent it; the free claim check cannot see it (names are
  in the sources). This is what RAGAS faithfulness (Phase 7c) or code-side answer shaping would catch.
- **Plan errors (Q12, Q19, Q20):** two separate lists asked in one question (one pattern cannot hold
  them); broader "alternatives" that the prompt forbids ("AI" for "generative AI"); the wrong relation
  for distributors (HAS_SUPPLIER instead of HAS_CUSTOMER).
- **Graph vs filings (Q15, Q16):** one deal as several nodes, a 2019 deal restated in a 2021 filing,
  a terminated deal and an extraction error, all presented as facts; the filing caveats are not in the
  graph.
- **Retrieval (Q2, Q25):** the passage that answers was not retrieved (Microsoft's segment paragraph)
  or its key sentence was outside the kept window (ALRM).

**Compared with earlier runs (same questions):** Q1, Q3, Q7–Q10 stay right on the larger graph; Q5
and Q6 hold up (minor label issues); Q4 drops from ✅ (Runs 2 / 2b) to ❌ this run, with the same
correct sources: the answer model is not stable run to run. The three false-premise / negative
questions (Q22, Q23, Q2) are answered honestly.

<details><summary>Q1: Who does Microsoft consider its main competitors?</summary>

> **Microsoft’s stated competitors (as listed in its 10‑K filings)**  
>
> | Competitor (as named by Microsoft) | Fiscal years in which the competitor appears in Microsoft’s filing |
> |------------------------------------|---------------------------------------------------------------------|
> | Adobe Inc. | FY2015‑2024【G1】 |
> | Alphabet Inc. (Google) | FY2015‑2024【G2】 |
> | Gen Digital Inc. (formerly Symantec) | FY2019‑2024【G3】 |
> | Meta Platforms, Inc. | FY2015‑2024【G4】 |
> | Oracle Corp. | FY2015‑2024【G5】 |
> | Okta, Inc. | FY2019‑2023【G6】 |
> | Workday, Inc. | FY2024【G7】 |
> | Zoom Communications, Inc. | FY2019‑2024【G8】 |
> | Snowflake Inc. | FY2022‑2024【G9】 |
> | CrowdStrike Holdings, Inc. | FY2024【G10】 |
> | Palo Alto Networks Inc. | FY2024【G11】 |
> | ServiceNow, Inc. | FY2024【G12】 |
> | Amazon | FY2015‑2024【G13】 |
> | Apple Inc. | FY2015‑2024【G14】 |
> | BMC | FY2015‑2024【G15】 |
> | Cisco Systems, Inc. | FY2015‑2024【G16】 |
> | Hewlett‑Packard | FY2015‑2024【G17】 |
> | IBM | FY2015‑2024【G18】 |
> | Nintendo | FY2015‑2024【G19】 |
> | SAP | FY2015‑2024【G20】 |
> | Salesforce, Inc. | FY2015‑2024【G21】 |
> | Sony | FY2015‑2024【G22】 |
> | CA Technologies | FY2015‑2023【G23】 |
> | Red Hat | FY2015‑2023【G24】 |
> | VMware | FY2015‑2023【G25】 |
> | Slack | FY2018‑2024【G26】 |
>
> *These 26 companies are the “as‑asked” competitors extracted from Microsoft’s 10‑K filings (the graph shows 26 of the 42 total competitor facts; the remaining 16 are not displayed).*

```
plan: relationship, 1 steps
graph: facts, 75 results
vector: 5 passages (companies named in the question: MSFT)
claim check: uncited 1
```
</details>

<details><summary>Q2: Which companies depend on a small number of semiconductor suppliers?</summary>

> The available graph facts for the FACES_RISK pattern describe reliance on “limited” or “single‑source” suppliers, but none of the extracted statements specify that the limited suppliers are semiconductor (chip) suppliers. Likewise, the filing passages that are provided (e.g., Nutanix, Samsara, Teradata) discuss limited suppliers or single‑source manufacturers in general terms and do not identify them as semiconductor suppliers.
>
> **Therefore, the sources do not contain any company that explicitly states it depends on a small number of semiconductor suppliers.**

```
plan: cross_company, 1 steps
graph: facts, 19 results
vector: 3 passages (companies matched to the question's unknowns: XYZ, CDNS, FTNT, TDC, NTNX, PANW, ZS, NET, CRWD, DOCN, IOT, TOST, RBLX, FDS, GEN)
vector: 2 passages from companies without a matching graph fact: ALRM, AGYS
claim check: uncited 1
```
</details>

<details><summary>Q3: How do companies describe cybersecurity breach risks?</summary>

> Companies *describe* the risk of a cybersecurity breach in their 10‑K filings as a threat that can:
>
> * **Disrupt operations or services** – “impair our ability to conduct business, provide our products and services” (GoDaddy FY2024)【P1】; “disrupt our network security… could cause our business and reputation to suffer” (EPAM FY2024)【G8】.  
> * **Expose or lose confidential data** – “disclose confidential information, damage our reputation, increase our costs, cause losses” (ADP FY2024)【G1】; “unauthorized access to our or a customer’s data” (BOX FY2024)【G4】; “expose our information… could be publicly disclosed, lost or stolen” (Cadence FY2024)【P2】.  
> * **Harm reputation and competitiveness** – “harm our reputation… damage our competitiveness” (Cadence FY2024)【G5】; “harm our business and operating results” (Box FY2024)【G4】.  
> * **Create legal and financial liabilities** – “legal, reputational and financial risks… if we fail to protect… data” (Cognizant FY2024)【G6】; “subject us to significant liability” (GoDaddy FY2024)【P1】.  
> * **Increase costs** – “increase our costs, cause losses” (ADP FY2024)【G1】; “significant increases in costs… for remediating the effects of such an event” (Sprout FY2021)【P5】.  
> * **Trigger IT system failures or network disruptions** – “IT system failures, network disruptions” (Apple FY2024)【G2】; “IT system failures, network disruptions, cybersecurity incidents and breaches in data security” (Commvault FY2024)【G7】.  
>
> Overall, filings consistently frame cybersecurity breaches as events that can **interrupt services, leak or destroy data, damage reputation, generate legal exposure, and raise operating expenses**. All statements are drawn directly from the companies’ own risk‑factor disclosures in their FY2015‑FY2024 10‑K filings【G1‑G8】【P1‑P5】.

```
plan: cross_company, 1 steps
graph: facts, 89 results
vector: 3 passages (companies matched to the question's unknowns: ADP, AAPL, ADSK, BOX, CDNS, CTSH, CVLT, EPAM, FIVN, GDDY, GWRE, HUBS, INTU, JKHY, MTCH)
vector: 2 passages from companies without a matching graph fact: DBX, SPT
claim check: no problems found
```
</details>

<details><summary>Q4: Which companies name CrowdStrike as a competitor?</summary>

> **Companies that name CrowdStrike Holdings, Inc. as a competitor (as stated in their own 10‑K filings):**
>
> - BlackBerry Cylance – listed by CrowdStrike as a competitor in CrowdStrike’s FY2021 filing (reverse direction)【G11】  
> - Broadcom – listed by CrowdStrike as a competitor in CrowdStrike’s FY2021 filing (reverse direction)【G12】  
> - VMware Carbon Black – listed by CrowdStrike as a competitor in CrowdStrike’s FY2021 filing (reverse direction)【G13】  
> - FireEye, Inc. – listed by CrowdStrike as a competitor in CrowdStrike’s FY2020 filing (reverse direction)【G14】  
> - McAfee – listed by CrowdStrike as a competitor in CrowdStrike’s FY2020 filing (reverse direction)【G15】  
> - Mandiant – listed by CrowdStrike as a competitor in CrowdStrike’s FY2021 filing (reverse direction)【G16】  
> - Trellix – listed by CrowdStrike as a competitor in CrowdStrike’s FY2021 filing (reverse direction)【G17】  
> - VMware – listed by CrowdStrike as a competitor in CrowdStrike’s FY2019 filing (reverse direction)【G18】
>
> These eight companies explicitly mention CrowdStrike as a competitor in their respective SEC 10‑K filings.

```
plan: cross_company, 1 steps
graph: facts, 18 results
vector: 5 passages (companies matched to the question's unknowns: PANW, S, MSFT, QLYS, TENB, FTNT, ESTC, GEN, OTEX, RPD)
vector: 0 passages from companies without a matching graph fact
claim check: uncited 1
```
</details>

<details><summary>Q5: Which companies compete with Microsoft but also partner with it, use it as a supplier, or build on its platform?</summary>

> **Companies that name Microsoft as a competitor **and** also name Microsoft as a partner, supplier, or integration platform** (as stated in their own 10‑K filings or in Microsoft’s 10‑K filings).  
> The graph shows 16 such companies (the “as‑asked” direction), covering the full set of matches for the pattern ?x COMPETES_WITH Microsoft & ?x (PARTNERS_WITH | HAS_SUPPLIER | INTEGRATES_WITH) Microsoft.
>
> | Company (ticker) | Competitor statements (years the company named Microsoft) | Partner / supplier / integration statements (years the company named Microsoft) | Source |
> |---|---|---|---|
> | Adobe Inc. (ADBE) | FY2015‑2020 (ADBE) | FY2015‑2022 (ADBE) – integrates/partners | [G1] |
> | Gen Digital Inc. (GEN) | FY2015‑2024 (GEN) | FY2019 (GEN) – partners | [G2] |
> | Oracle Corp. (ORCL) | FY2015‑2024 (ORCL) | FY2015‑2023 (ORCL) – integrates | [G3] |
> | Palo Alto Networks Inc. (PANW) | FY2023‑2024 (PANW) | FY2016‑2024 (PANW) – integrates / supplier | [G4] |
> | Okta, Inc. (OKTA) | FY2017‑2024 (OKTA) | FY2017‑2024 (OKTA) – integrates/partners | [G5] |
> | Workday, Inc. (WDAY) | FY2018‑2024 (WDAY) | FY2020‑2022 (WDAY) – supplier | [G6] |
> | Zoom Communications, Inc. (ZM) | FY2019‑2024 (ZM) | FY2019‑2024 (ZM) – integrates / supplier | [G7] |
> | ServiceNow, Inc. (NOW) | FY2016 (NOW) | FY2015‑2024 (NOW) – integrates / supplier | [G8] |
> | Box Inc. (BOX) | FY2015‑2024 (BOX) | FY2015‑2024 (BOX) – integrates / partners | [G9] |
> | Five9, Inc. (FIVN) | FY2021‑2024 (FIVN) | FY2015‑2024 (FIVN) – integrates / partners | [G10] |
> | GoDaddy Inc. (GDDY) | FY2015‑2024 (GDDY) | FY2015‑2024 (GDDY) – integrates / partners | [G11] |
> | Open Text Corp. (OTEX) | FY2015‑2024 (OTEX) | FY2015‑2024 (OTEX) – integrates / partners | [G12] |
> | RingCentral, Inc. (RNG) | FY2015‑2024 (RNG) | FY2015‑2024 (RNG) – integrates / supplier | [G13] |
> | Take‑Two Interactive Software Inc. (TTWO) | FY2015‑2024 (TTWO) | FY2015‑2024 (TTWO) – integrates / partners | [G14] |
> | PTC Inc. (PTC) | FY2015‑2023 (PTC) | FY2017‑2021 (PTC) – integrates / partners | [G15] |
> | MongoDB, Inc. (MDB) | FY2017‑2024 (MDB) | FY2017‑2024 (MDB) – integrates / partners | [G16] |
>
> **Summary**
>
> All 16 companies listed above (Adobe, Gen Digital, Oracle, Palo Alto Networks, Okta, Workday, Zoom, ServiceNow, Box, Five9, GoDaddy, Open Text, RingCentral, Take‑Two Interactive, PTC, and MongoDB) have been identified in the graph as both **competitors of Microsoft** and **partners/suppliers/integrators with Microsoft** in at least one fiscal year of their 10‑K filings. The years shown reflect the fiscal years of the filings that contain each statement.  
>
> (These 16 results are the complete set shown; the graph notes there are 33 total matches, with the remaining 17 not displayed.)

```
plan: multi_hop, 2 steps
graph: facts, 33 results
vector: 5 passages (companies matched to the question's unknowns: ADBE, GEN, ORCL, PANW, OKTA, WDAY, ZM, NOW, BOX, FIVN, GDDY, OTEX, RNG, TTWO, PTC)
claim check: uncited 3
plan warning: step ?x -['COMPETES_WITH']-> Microsoft: direction unclear (written one way, 'stated_by' Microsoft): statements in both directions are used
```
</details>

<details><summary>Q6: What China-related risks do Palo Alto Networks' competitors mention?</summary>

> **China‑related risks that competitors of Palo Alto Networks (PANW) have identified**
>
> | Competitor (who named PANW) | Risk statement (the FACES_RISK text) | Filing years that contain the statement | Filing company that made the statement |
> |---|---|---|---|
> | **Fortinet, Inc.** (named PANW as a competitor) | “China‑Taiwan tensions affecting Taiwan manufacturing” | FY2020 – FY2023 (2 filing years) | FTNT |【G1】 |
> | Fortinet, Inc. | “China‑Taiwan tensions affecting manufacturing in Taiwan” | FY2021 – FY2024 (3 filing years) | FTNT |【G2】 |
> | Fortinet, Inc. | “coronavirus outbreak impact” (with the underlying concern that the outbreak affects operations in China) | FY2019 (1 filing year) | FTNT |【G3】 |
> | Fortinet, Inc. | “reliance on third‑party manufacturers” (including facilities in China) | FY2019 (1 filing year) | FTNT |【G4】 |
> | **Microsoft Corp.** (named PANW as a competitor) | “competition law scrutiny limiting product design and marketing … particularly in China and other countries in Asia” | FY2023 (1 filing year) | MSFT |【G5】 |
> | **Cloudflare, Inc.** (named PANW as a competitor) | “reliance on commercial partner for China network presence” | FY2021 – FY2024 (3 filing years) | NET |【G6】 |
> | Cloudflare, Inc. | “Chinese Internet laws and regulations” | FY2022 – FY2023 (2 filing years) | NET |【G7】 |
> | Cloudflare, Inc. | “Chinese regulation of Internet infrastructure and traffic” | FY2020 – FY2023 (2 filing years) | NET |【G8】 |
> | Cloudflare, Inc. | “U.S.–China trade tensions and regulatory actions” | FY2023 (1 filing year) | NET |【G9】 |
> | Cloudflare, Inc. | “dependence on JD Cloud for China network” | FY2023 (1 filing year) | NET |【G10】 |
>
> **Summary**
>
> - Fortinet highlights geopolitical tension (China‑Taiwan), pandemic‑related impacts, and dependence on manufacturers that operate in China.  
> - Microsoft notes that competition‑law scrutiny in China could restrict product design and marketing.  
> - Cloudflare lists several China‑focused risks: reliance on a Chinese commercial partner (JD Cloud), exposure to Chinese internet laws and regulations, regulation of internet infrastructure and traffic, U.S.–China trade tensions, and overall dependence on its China network presence.  
>
> These are all the China‑related risks that competitors of Palo Alto Networks have explicitly mentioned in their 10‑K filings, as captured by the graph facts.

```
plan: multi_hop, 3 steps
graph: facts, 38 results
vector: 5 passages (companies matched to the question's unknowns: FTNT, MSFT, NET, DT)
claim check: uncited 4
plan warning: topic 'China-related risks' names China: matched as risks that CONCERN China
```
</details>

<details><summary>Q7: Which risks are shared by the most companies?</summary>

> **Risks that appear in the greatest number of companies (as extracted from the graph facts)**  
>
> | Rank | Risk (graph pattern) | Number of companies that listed the risk* |
> |------|----------------------|-------------------------------------------|
> | 1 | inability to protect intellectual property rights | 67 companies [G1] |
> | 2 | currency exchange rate fluctuations | 66 companies [G2] |
> | 3 | risks associated with international operations and expansion | 64 companies [G3] |
> | 4 | third‑party intellectual property infringement claims | 61 companies [G4] |
> | 5 | inability to attract and retain qualified personnel | 53 companies [G5] |
> | 6 | stock price volatility | 53 companies [G6] |
> | 7 | history of losses and uncertain profitability | 48 companies [G7] |
> | 8 | anti‑takeover provisions in charter and Delaware law | 46 companies [G8] |
> | 9 | fluctuating quarterly results | 44 companies [G9] |
> | 10 | inability to effectively manage rapid growth | 44 companies [G10] |
> | 11 | changes in accounting principles | 43 companies [G11] |
> | 12 | exclusive forum provisions limiting stockholder dispute venues | 43 companies [G12] |
> | 13 | failure to maintain effective internal controls over financial reporting | 42 companies [G13] |
> | 14 | limitations on use of net operating loss carryforwards | 41 companies [G14] |
> | 15 | integration challenges from acquisitions | 40 companies [G15] |
>
> \*The count reflects the number of distinct companies (among the 96 companies for which the graph has extracted facts) that **stated** the risk in their own 10‑K filing (the “as‑asked” direction). No reverse‑direction facts are included.

```
plan: cross_company, 1 steps
graph: ranked, 4312 results
vector: 5 passages (no company filter)
claim check: no problems found
```
</details>

<details><summary>Q8: Which companies host their platform on Amazon Web Services?</summary>

> **Companies that state they host their platform (or major parts of it) on Amazon Web Services (AWS)** – as reported in their FY 2015‑2024 10‑K filings (the “as‑asked” direction of the HAS_SUPPLIER AWS pattern). The graph contains 22 such companies (G1‑G22):
>
> | Company (ticker) | FY‑range in which the filing mentions AWS as a supplier |
> |------------------|----------------------------------------------------------|
> | Autodesk, Inc. (ADSK) | FY 2015 – 2024【G1】 |
> | HubSpot Inc. (HUBS) | FY 2015 – 2024【G2】 |
> | Veeva Systems Inc. (VEEV) | FY 2015 – 2024【G3】 |
> | Workiva Inc. (WK) | FY 2015 – 2024【G4】 |
> | Workday, Inc. (WDAY) | FY 2015 – 2024【G5】 |
> | Rapid7, Inc. (RPD) | FY 2015 – 2023【G6】 |
> | Twilio Inc. (TWLO) | FY 2016 – 2024【G7】 |
> | MongoDB, Inc. (MDB) | FY 2017 – 2024【G8】 |
> | Okta, Inc. (OKTA) | FY 2017 – 2024【G9】 |
> | RingCentral, Inc. (RNG) | FY 2017 – 2024【G10】 |
> | Snap Inc. (SNAP) | FY 2017 – 2024【G11】 |
> | Dropbox, Inc. (DBX) | FY 2018 – 2024【G12】 |
> | GoDaddy Inc. (GDDY) | FY 2018 – 2024【G13】 |
> | Light & Wonder, Inc. (LNWO) | FY 2018 – 2024【G14】 |
> | Tenable Holdings, Inc. (TENB) | FY 2018 – 2024【G15】 |
> | CrowdStrike Holdings, Inc. (CRWD) | FY 2019 – 2024【G16】 |
> | Pinterest, Inc. (PINS) | FY 2019 – 2024【G17】 |
> | PagerDuty, Inc. (PD) | FY 2019 – 2024【G18】 |
> | Tyler Technologies Inc. (TYL) | FY 2019 – 2024【G19】 |
> | Zoom Communications, Inc. (ZM) | FY 2019 – 2024【G20】 |
> | BILL Holdings, Inc. (BILL) | FY 2020 – 2024【G21】 |
> | Palantir Technologies Inc. (PLTR) | FY 2020 – 2024【G22】 |
>
> These 22 companies are the ones that explicitly named Amazon Web Services as a supplier for hosting their platforms in the filings captured by the graph. (The graph notes that 18 additional companies also match the pattern, but they are not shown in the excerpt.)

```
plan: cross_company, 1 steps
graph: facts, 40 results
vector: 3 passages (companies matched to the question's unknowns: ADSK, HUBS, VEEV, WK, WDAY, RPD, TWLO, MDB, OKTA, RNG, SNAP, DBX, GDDY, LNWO, TENB)
vector: 2 passages from companies without a matching graph fact: SPT, DUOL
claim check: uncited 1
```
</details>

<details><summary>Q9: How did Palo Alto Networks' named competitors change from 2015 to 2024?</summary>

> **Palo Alto Networks – competitors named in its 10‑K filings**
>
> | Fiscal year (filing) | Competitors named (as listed by Palo Alto Networks) | What changed vs. the prior year |
> |----------------------|------------------------------------------------------|---------------------------------|
> | **FY2015** | Check Point Software Technologies Ltd., Cisco Systems, Inc., FireEye, Inc., Fortinet, Inc., Gen Digital Inc. (Symantec), Hewlett‑Packard, Intel Corporation, International Business Machines Corp., Juniper Networks, Inc. | – (first year shown) |
> | **FY2016** | Check Point, Cisco, FireEye, Fortinet, Gen Digital, Intel, IBM, Juniper Networks | Dropped: Hewlett‑Packard |
> | **FY2017** | Check Point, Cisco, FireEye, Fortinet, Gen Digital, Juniper Networks | Dropped: Intel, IBM |
> | **FY2018** | Check Point, Cisco, FireEye, Fortinet, Gen Digital, Juniper Networks | No change |
> | **FY2019** | Check Point, Cisco, FireEye, Fortinet, Gen Digital, Juniper Networks | No change |
> | **FY2020** | Check Point, Cisco, CrowdStrike Holdings, Inc., Fortinet, Zscaler, Inc. | Added: CrowdStrike, Zscaler – Dropped: FireEye, Gen Digital, Juniper |
> | **FY2021** | Check Point, Cisco, CrowdStrike, Fortinet, Juniper Networks, Zscaler | Added: Juniper (re‑added) |
> | **FY2022** | Check Point, Cisco, CrowdStrike, Fortinet, Zscaler | Dropped: Juniper |
> | **FY2023** | Check Point, Cisco, CrowdStrike, Fortinet, Microsoft Corp., Zscaler | Added: Microsoft – (others unchanged) |
> | **FY2024** | Alphabet Inc., Check Point, Cisco, CrowdStrike, Fortinet, Microsoft Corp., Wiz, Zscaler | Added: Alphabet, Wiz – (others unchanged) |
>
> **Sources**
>
> - Year‑by‑year summary table showing the competitor lists and the added/dropped companies for each fiscal year [Y1‑Y10].
> - The individual graph facts that underpin the summary (e.g., Fortinet [G1], Zscaler [G2], CrowdStrike [G3], etc.) confirm the years each competitor was listed.  
>
> Thus, from FY2015 to FY2024 Palo Alto Networks’ disclosed competitors shifted from a broad set that included large hardware vendors (HP, Intel, IBM) and early security players (FireEye, Gen Digital) to a more focused list dominated by pure‑play security firms (CrowdStrike, Zscaler, Wiz) and large cloud/tech platforms (Microsoft, Alphabet).

```
plan: change_over_time, 1 steps
graph: by_year, 20 results
vector: 5 passages (companies named in the question: PANW)
claim check: uncited 11
```
</details>

<details><summary>Q10: When did companies start describing AI as a risk, and how widespread is it by 2024?</summary>

> **When the risk was first mentioned**
>
> - The earliest 10‑K filing that states AI‑related risk is Microsoft’s FY 2018 filing (Item 1A Risk Factors) 【G1】【P4】.  
> - No earlier fiscal‑year filings in the graph contain a “faces risk AI” statement, so the description of AI as a risk first appears in FY 2018.
>
> **How widespread it is by FY 2024**
>
> - By the FY 2024 filing season, **79 of the 96 companies represented in the graph** (about 82 %) have a “faces risk AI” statement in their 10‑K. This is shown in the year‑by‑year summary for FY 2024 【Y7】.  
> - The FY 2024 list includes many of the large‑tech firms (e.g., Adobe, Alphabet, Autodesk, Oracle, Reddit, etc.) and the six companies shown in the excerpt (Microsoft, Five9, Salesforce, Workday, Adobe, Autodesk) 【G1‑G6】.
>
> **Summary**
>
> - AI was first called out as a risk in FY 2018 (Microsoft).  
> - Within six years the risk description had spread to the majority of the surveyed companies – 79 of 96 (≈ 82 %) by FY 2024.

```
plan: change_over_time, 1 steps
graph: by_year, 82 results
vector: 5 passages (companies matched to the question's unknowns: MSFT, FIVN, CRM, WDAY, ADBE, ADSK, PLTR, IOT, NOW, ZETA, ADP, GOOGL, APP, TEAM, BILL)
claim check: cited_elsewhere 3, uncited 3
```
</details>

<details><summary>Q11: How did Alphabet's reported business segments change between 2015 and 2024?</summary>

> **Alphabet’s reported business‑segment lineup (as stated in its 10‑K filings)**  
>
> | Fiscal year (filing) | Segments reported | Change from prior year |
> |----------------------|-------------------|------------------------|
> | FY 2015 | Google, Other Bets | – (first year shown) |
> | FY 2016 | Google, Other Bets | no change |
> | FY 2017 | Google, Other Bets | no change |
> | FY 2018 | Google, Other Bets | no change |
> | FY 2019 | Google, Other Bets | no change |
> | FY 2020 | Google Cloud, Google Services, Other Bets | **added** Google Cloud & Google Services; **dropped** Google |
> | FY 2021 | Google Cloud, Google Services, Other Bets | no change |
> | FY 2022 | Google Cloud, Google Services, Other Bets | no change |
> | FY 2023 | Google Cloud, Google Services, Other Bets | no change |
> | FY 2024 | Google Cloud, Google Services, Other Bets | no change |
>
> **Summary**
>
> - From FY 2015 through FY 2019 Alphabet reported two segments: **Google** and **Other Bets**.  
> - Beginning with the FY 2020 filing, the company re‑organized its reporting: **Google** was removed as a reportable segment and replaced by two new segments, **Google Cloud** and **Google Services**, while **Other Bets** continued.  
> - The three‑segment set (Google Cloud, Google Services, Other Bets) remained unchanged through FY 2024.
>
> *Sources: year‑by‑year summary rows Y1‑Y10.*

```
plan: change_over_time, 1 steps
graph: by_year, 4 results
vector: 5 passages (companies named in the question: GOOGL)
claim check: uncited 13
```
</details>

<details><summary>Q12: Which companies name Accenture as a partner, and which name it as a competitor?</summary>

> **Partner – Accenture**
>
> - **Guidewire Software, Inc.** – Guidewire lists Accenture as a partner in its FY 2015 filing 【G1】.
>
> **Competitor – Accenture**
>
> - **Guidewire Software, Inc.** – Guidewire also lists Accenture as a competitor in its FY 2015‑2016 filings 【G1】.

```
plan: multi_hop, 2 steps
graph: facts, 1 results
vector: 2 passages (companies matched to the question's unknowns: GWRE)
claim check: no problems found
```
</details>

<details><summary>Q13: Which companies say their products integrate with ServiceNow?</summary>

> The following companies state in their 10‑K filings that their products integrate with ServiceNow — each entry shows the fiscal years in which the company made that statement:
>
> | Company (ticker) | Fiscal years the integration is mentioned |
> |------------------|--------------------------------------------|
> | Five9, Inc. (FIVN) | FY2017, FY2018, FY2019, FY2020, FY2021, FY2022, FY2023, FY2024【G1】 |
> | Okta, Inc. (OKTA) | FY2017‑FY2024 (8 filing years)【G2】 |
> | PagerDuty, Inc. (PD) | FY2019‑FY2024 (6 filing years)【G3】 |
> | Qualys, Inc. (QLYS) | FY2016‑FY2021 (6 filing years)【G4】 |
> | Rapid7, Inc. (RPD) | FY2017‑FY2022 (6 filing years)【G5】 |
> | Dynatrace, Inc. (DT) | FY2020‑FY2023 (4 filing years)【G6】 |
> | DocuSign, Inc. (DOCU) | FY2022‑FY2024 (3 filing years)【G7】 |
> | UiPath, Inc. (PATH) | FY2021‑FY2023 (3 filing years)【G8】 |
> | Zoom Video Communications, Inc. (ZM) | FY2022‑FY2024 (3 filing years)【G9】 |
> | Box, Inc. (BOX) | FY2023‑FY2024 (2 filing years)【G10】 |
> | RingCentral, Inc. (RNG) | FY2024 (1 filing year)【G11】 |
> | Varonis Systems, Inc. (VRNS) | FY2024 (1 filing year)【G12】 |
>
> All 12 companies listed above are the ones that, in the direction “as asked”, explicitly state that they integrate with ServiceNow in their SEC 10‑K filings.

```
plan: cross_company, 1 steps
graph: facts, 12 results
vector: 4 passages (companies matched to the question's unknowns: FIVN, OKTA, PD, QLYS, RPD, DT, DOCU, PATH, ZM, BOX, RNG, VRNS)
vector: 1 passages from companies without a matching graph fact: NOW
claim check: uncited 2
```
</details>

<details><summary>Q14: Which companies are named as partners by the most filers?</summary>

> **Companies that appear most often as “partners” in other firms’ 10‑K filings (as the partner named by the filer)**  
>
> | Rank | Partner named | Number of filers that name it |
> |------|---------------|------------------------------|
> | 1 | **Microsoft Corp.** | 32 filers (e.g., MDB, VRNS, TYL, …, NTNX)【G1】 |
> | 2 | **Alphabet Inc.** (Google) | 27 filers (e.g., MDB, ZM, WK, …, INTU)【G2】 |
> | 3 | **Amazon Web Services** | 21 filers (e.g., MDB, WDAY, TYL, …, FTNT)【G3】 |
> | 4 | **Amazon** (the retail/cloud company) | 15 filers (e.g., DT, ZM, WK, …, AI)【G4】 |
> | 5 | **IBM** | 15 filers (e.g., VRNS, TDC, QLYS, …, ADBE)【G5】 |
>
> These counts come directly from the graph facts for the pattern `?x PARTNERS_WITH ?partner`, which list how many different companies (the “filers”) explicitly state each partner in their FY 10‑K filings. No other companies have a higher count in the extracted data.

```
plan: cross_company, 1 steps
graph: ranked, 452 results
vector: 5 passages (no company filter)
claim check: no problems found
```
</details>

<details><summary>Q15: Which companies did Tyler Technologies acquire in fiscal 2021?</summary>

> Tyler Technologies reported acquiring the following seven companies in its FY 2021 10‑K [as‑asked] facts:
>
> 1. Arx Inc. — “acquired all of the equity interest of Arx” [G1]  
> 2. Courthouse Technologies, Ltd. — “the 2019 acquisition of Courthouse Technologies, Ltd.” (referenced in the FY 2021 filing) [G2]  
> 3. DataSpec, Inc. — “Glass Arc, Inc. (dba ReadySub) and DataSpec, Inc.” [G3]  
> 4. Glass Arc, Inc. — “completed two acquisitions, Glass Arc, Inc.” [G4]  
> 5. NIC, Inc. — “we acquired NIC, Inc.” [G5]  
> 6. Ultimate Information Systems, Inc. — “acquired all the equity interest of Ultimate Information Systems, Inc.” [G6]  
> 7. VendEngine, Inc. — “we acquired VendEngine, Inc.” [G7]
>
> All seven acquisitions are stated in Tyler Technologies’ FY 2021 10‑K filing.

```
plan: relationship, 1 steps
graph: facts, 7 results
vector: 5 passages (companies named in the question: TYL)
claim check: uncited 2
```
</details>

<details><summary>Q16: Which companies acquired a company they had earlier named as a competitor?</summary>

> **Companies that later acquired a firm they had previously named as a competitor (as recorded in their 10‑K filings):**
>
> | Acquirer (filing ticker) | Competitor named (target) | Years the competitor was named | Years the target was acquired |
> |---|---|---|---|
> | Microsoft Corp. (MSFT) | Activision Blizzard | FY2015‑2019 (as asked)【G1】 | FY2021‑2024 (as asked)【G1】 |
> | RingCentral, Inc. (RNG) | AT&T | FY2015‑2024 (as asked)【G2】 | FY2017 (as asked)【G2】 |
> | RingCentral, Inc. (RNG) | Mitel Networks Corp. | FY2015‑2024 (as asked)【G3】 | FY2024 (as asked)【G3】 |
> | Intuit Inc. (INTU) | Credit Karma | FY2017‑2020 (as asked)【G4】 | FY2020‑2023 (as asked)【G4】 |
> | Adobe Inc. (ADBE) | Marketo | FY2016‑2017 (as asked)【G5】 | FY2018‑2021 (as asked)【G5】 |
> | Open Text Corp. (OTEX) | EMC Corp. | FY2015‑2016 (as asked)【G6】 | FY2017‑2021 (as asked)【G6】 |
> | Open Text Corp. (OTEX) | Hewlett‑Packard (HP) | FY2015 (as asked)【G7】 | FY2016‑2021 (as asked)【G7】 |
> | Gen Digital Inc. (GEN) | Avast | FY2020‑2022 (as asked)【G8】 | FY2022‑2024 (as asked)【G8】 |
> | Guidewire Software, Inc. (GWRE) | ISCS, Inc. | FY2015‑2016 (as asked)【G9】 | FY2017‑2019 (as asked)【G9】 |
> | Light & Wonder, Inc. (LNWO) | NYX | FY2015‑2016 (as asked)【G10】 | FY2017‑2019 (as asked)【G10】 |
> | Adobe Inc. (ADBE) | Figma | FY2019‑2020 (as asked)【G11】 | FY2022‑2023 (as asked)【G11】 |
> | Light & Wonder, Inc. (LNWO) | DEQ Systems Corp. | FY2015 (as asked)【G12】 | FY2017‑2018 (as asked)【G12】 |
>
> All 12 graph facts that include both a **COMPETES_WITH** link and an **ACQUIRED** link for the same pair are listed above, with the fiscal‑year ranges in which each relationship was stated in the companies’ 10‑K filings.

```
plan: multi_hop, 2 steps
graph: facts, 12 results
vector: 5 passages (companies matched to the question's unknowns: MSFT, RNG, INTU, ADBE, OTEX, GEN, GWRE, LNWO)
claim check: no problems found
```
</details>

<details><summary>Q17: Which companies describe risks tied to Israel, and how did that change after the October 2023 war?</summary>

> **Companies that name Israel‑related risks in their 10‑K risk factors**
>
> | Fiscal year of the filing | Companies that state a risk that is linked to Israel (as shown by the graph facts) |
> |---------------------------|--------------------------------------------------------------------------------------|
> | **FY 2023** (filings covering 2022‑2023) | Autodesk, Inc.; DoubleVerify Holdings, Inc.; JFrog Ltd; MongoDB, Inc.; Palantir Technologies Inc.; Palo Alto Networks Inc.; Paycom Software, Inc.; ZoomInfo Technologies Inc.; AppLovin Corp; Cloudflare, Inc.; Flutter Entertainment plc; Fortinet, Inc.; GoDaddy Inc.; Light & Wonder, Inc.; RingCentral, Inc.; Roblox Corp; VEEVA SYSTEMS INC; and 4 other companies in the graph (total 19)【Y1】 |
> | **FY 2024** (filings covering 2023‑2024, after the October 2023 war) | Autodesk, Inc.; DoubleVerify Holdings, Inc.; JFrog Ltd; MongoDB, Inc.; Palantir Technologies Inc.; Palo Alto Networks Inc.; Paycom Software, Inc.; ZoomInfo Technologies Inc.; AppLovin Corp; Elastic N.V.; Guidewire Software, Inc.; OPEN TEXT CORP; Tenable Holdings, Inc.; VARONIS SYSTEMS INC (and a total of 15 companies in the graph)【Y2】 |
>
> **How the list changed after the October 2023 war**
>
> * **New entrants in FY 2024** – The following companies added Israel‑related risk disclosures in their FY 2024 10‑Ks (they were not listed in the FY 2023 set):  
>   * Elastic N.V.  
>   * Guidewire Software, Inc.  
>   * OPEN TEXT CORP  
>   * Tenable Holdings, Inc.  
>   * VARONIS SYSTEMS INC  
>
> * **Companies that dropped out in FY 2024** – These firms were in the FY 2023 set but did not appear with an Israel‑related risk statement in the FY 2024 filings (according to the graph):  
>   * Cloudflare, Inc.  
>   * Flutter Entertainment plc  
>   * Fortinet, Inc.  
>   * GoDaddy, Inc.  
>   * RingCentral, Inc.  
>   * Roblox Corp  
>   * VEEVA SYSTEMS INC  
>
> * **Companies that remained** – Autodesk, DoubleVerify, JFrog, MongoDB, Palantir, Palo Alto Networks, Paycom, ZoomInfo, and AppLovin continued to describe Israel‑related risks in both FY 2023 and FY 2024 filings【G1‑G13】.
>
> **Summary**
>
> The set of firms that explicitly mention Israel‑related risks shifted after the October 2023 war: five new companies introduced such disclosures in FY 2024, while seven companies that had done so in FY 2023 did not include them in FY 2024. The total number of companies with Israel‑related risk statements fell from 19 in FY 2023 to 15 in FY 2024.

```
plan: change_over_time, 2 steps
graph: by_year, 84 results
vector: 5 passages (companies matched to the question's unknowns: ADSK, DV, FROG, MDB, PLTR, PANW, PAYC, VRNS, GTM, APP, NET, ESTC, FLUT, FTNT, GDDY)
claim check: cited_elsewhere 1, uncited 5
```
</details>

<details><summary>Q18: How did EPAM describe the risks of its operations in Ukraine, Belarus and Russia from 2015 to 2024?</summary>

> **EPAM’s description of the risks to its operations in Ukraine, Belarus and Russia, as stated in its 10‑K filings, evolved as follows:**
>
> | Fiscal year (filing) | How the risk was described | Source |
> |----------------------|----------------------------|--------|
> | **FY2015** (10‑K) | “Our operations may be adversely affected by ongoing conflict in Ukraine.” The filing also noted the broader uncertainty in Ukraine, Russia and the region caused by military activities and sanctions. | [P2] |
> | **FY2016** (10‑K) | EPAM listed “taxation and repatriation of foreign subsidiary earnings” as a risk that could affect earnings from its subsidiaries in **Belarus, Ukraine and Russia** (and other jurisdictions). | [G3] |
> | **FY2018** (10‑K) | Two new operational‑risk items were added: <br>• “Banking crisis, bankruptcy or insolvency of banks” – a risk that could affect its operations in **Belarus, Ukraine and Russia**. <br>• “Forced subsidiary liquidation for formal legal non‑compliance” – a risk that could force subsidiaries in **Belarus, Ukraine and Russia** into liquidation. | [G1][G2] |
> | **FY2019** (10‑K) | The filing warned that “continuing military activities in Ukraine” and the related economic‑sanctions environment create “ongoing economic uncertainty in Ukraine, Russia and other markets” that could materially affect operations and service delivery. | [P4] |
> | **FY2021** (10‑K) | EPAM stated that “instability in geographies where we have significant operations and personnel… could have a material adverse effect on our business,” specifically calling out the “military action … against Ukraine” and the resulting sanctions and tensions affecting **Ukraine, Belarus and Russia**. | [P1] |
> | **FY2022** (10‑K) | The company repeated that “instability in geographies where we have significant operations… could have a material adverse effect,” emphasizing “the current events in the regions… (Ukraine, Belarus, Russia) … pose security risks to our people, facilities, operations and infrastructure.” | [P5] |
> | **FY2024** (10‑K) | EPAM described the “invasion of Ukraine and the resulting war” as having (and potentially continuing to have) a material adverse effect on its personnel, business and finances, noting that it still has “significant operations and personnel in Ukraine and Belarus” and that escalation could jeopardize operations in **Belarus** as well as Ukraine. | [P3] |
>
> **Summary of the evolution**
>
> 1. **2015‑2016:** The focus was on **conflict‑related disruption** (ongoing war in Ukraine) and **tax/repatriation issues** for subsidiaries in the three countries.  
> 2. **2018:** Added **financial‑system risks** (banking crises) and **legal‑compliance risks** (possible forced liquidation) that specifically concern subsidiaries in Ukraine, Belarus and Russia.  
> 3. **2019‑2021:** Shifted to a broader **geopolitical‑instability narrative**, linking military action, sanctions and civil unrest to material adverse effects on operations in the three markets.  
> 4. **2022‑2024:** Continued emphasis on **instability and security risks**, with the 2024 filing highlighting the ongoing war’s impact and the potential for further escalation affecting Belarus as well as Ukraine.  
>
> These statements are taken directly from EPAM’s 10‑K risk‑factor sections for the fiscal years listed.

```
plan: change_over_time, 4 steps
graph: by_year, 3 results
vector: 5 passages (companies named in the question: EPAM)
claim check: word_not_in_sources 3, uncited 4
plan warning: topic 'operations in Ukraine, Belarus and Russia' names Ukraine, Belarus, Russia: matched as risks that CONCERN Ukraine, Belarus, Russia
```
</details>

<details><summary>Q19: Which companies emphasize generative AI as a strategic focus, and when did they start?</summary>

> **Companies that state “generative AI” (or “Gen AI”) as a strategic focus in their 10‑K filings, and the fiscal year in which the focus first appears in the filings**
>
> | Company (ticker) | First fiscal year the filing mentions generative AI as a focus* |
> |-------------------|--------------------------------------------------------------|
> | Salesforce, Inc. (CRM) | FY 2016【G1】 |
> | Adobe Inc. (ADBE) | FY 2017【G2】 |
> | Microsoft Corp. (MSFT) | FY 2017【G5】 |
> | Cadence Design Systems Inc. (CDNS) | FY 2018【G6】 |
> | GoDaddy Inc. (GDDY) | FY 2018【G4】 |
> | Autodesk, Inc. (ADSK) | FY 2018【G8】 |
> | Cognizant Technology Solutions Corp. (CTSH) | FY 2018【G9】 |
> | DocuSign, Inc. (DOCU) | FY 2019【G10】 |
> | Block, Inc. (XYZ) | FY 2019【G15】 |
> | CrowdStrike Holdings, Inc. (CRWD) | FY 2021【G17】 |
> | C3.ai, Inc. (AI) | FY 2021【G16】 |
> | Five9, Inc. (FIVN) | FY 2020【G18】 |
> | Oracle Corp. (ORCL) | FY 2021【G19】 |
> | RingCentral, Inc. (RNG) | FY 2018【G20】 |
> | AppLovin Corp. (APP) | FY 2021【G21】 |
> | Intuit Inc. (INTU) | FY 2020【G11】 |
> | Open Text Corp. (OTEX) | FY 2018【G12】 |
> | Parsons Corp. (PSN) | FY 2020【G13】 |
> | Pegasystems Inc. (PEGA) | FY 2018【G14】 |
> | Salesforce (CRM) – also listed in computed rows as start FY 2024, but the earliest filing showing generative AI is FY 2016【G1】 |
>
> \*The “start fiscal year” is taken from the first year listed in the range of filing years for each graph fact (e.g., “FY2016‑2024” means the focus was first mentioned in FY 2016).  
>
> Only the companies shown in the graph facts for the pattern “FOCUSES_ON generative AI” are listed (21 companies total). No additional companies are mentioned in the provided sources.

```
plan: cross_company, 1 steps
graph: facts, 71 results
cypher: the plan cannot express: start year of focus -> 30 rows
vector: 3 passages (companies matched to the question's unknowns: CRM, ADBE, GOOGL, GDDY, MSFT, CDNS, VRSK, ADSK, CTSH, DOCU, INTU, OTEX, PSN, PEGA, XYZ)
vector: 2 passages from companies without a matching graph fact: EPAM, ZM
claim check: uncited 1
plan warning: the plan cannot express: start year of focus
```
</details>

<details><summary>Q20: Which companies depend on distributors such as Ingram Micro, TD Synnex or Arrow for a large share of revenue?</summary>

> Only **Qualys, Inc.** is identified in the filings as relying on a major distributor for its business. The computed rows show that Qualys lists **TD Synnex** as its distributor in multiple filing years (e.g., FY2016‑2022) [C1].  
>
> No other companies in the supplied graph facts, computed rows, or passage excerpts name Ingram Micro, TD Synnex, or Arrow as key distributors for a large share of revenue.

```
plan: cross_company, 1 steps
graph: facts, 357 results
cypher: the plan cannot express: large share of revenue -> 7 rows
vector: 5 passages (companies matched to the question's unknowns: ADP, ADSK, XYZ, FTNT, HUBS, GOOGL, META, MTCH, AAPL, PANW, RNG, ZM, TTWO, MSFT, TDC)
vector: 0 passages from companies without a matching graph fact
claim check: no problems found
plan warning: the plan cannot express: large share of revenue
```
</details>

<details><summary>Q21: Which companies name CrowdStrike as a competitor but not Palo Alto Networks?</summary>

> **Companies that list CrowdStrike Inc. as a competitor but do not list Palo Alto Networks Inc. as a competitor (according to the “as‑asked” direction in the filings):**
>
> - SentinelOne, Inc. — states it competes with CrowdStrike (​G2)【G2】  
> - Microsoft Corp. — states it competes with CrowdStrike (​G3)【G3】  
> - Qualys, Inc. — states it competes with CrowdStrike (​G4)【G4】  
> - Tenable Holdings, Inc. — states it competes with CrowdStrike (​G5)【G5】  
> - Fortinet, Inc. — states it competes with CrowdStrike (​G6)【G6】  
> - Elastic N.V. — states it competes with CrowdStrike (​G7)【G7】  
> - Gen Digital Inc. — states it competes with CrowdStrike (​G8)【G8】  
> - OpenText Corp. — states it competes with CrowdStrike (​G9)【G9】
>
> These eight firms mention CrowdStrike as a competitor in their 10‑K filings, while none of them list Palo Alto Networks as a competitor in the same “as‑asked” statements.

```
plan: cross_company, 1 steps
graph: facts, 18 results
cypher: the plan cannot express: exclude companies that also name Palo Alto Networks as a competitor -> 3 rows
vector: 5 passages (companies matched to the question's unknowns: PANW, S, MSFT, QLYS, TENB, FTNT, ESTC, GEN, OTEX, RPD)
vector: 0 passages from companies without a matching graph fact
claim check: uncited 1
plan warning: the question excludes something ('not'); the plan cannot express exclusions, so results ignore that part
plan warning: the plan cannot express: exclude companies that also name Palo Alto Networks as a competitor
```
</details>

<details><summary>Q22: How much revenue did Grand Theft Auto VI generate for Take-Two through fiscal 2024?</summary>

> The filings do not provide any figure for revenue from **Grand Theft Auto VI** through fiscal 2024. The only references to the upcoming title note that it is planned for release in the fall of calendar 2025 and that a trailer was released in December 2023, but no revenue amount is disclosed for it in the FY2024 10‑K 【P5】. Therefore, the amount of revenue Grand Theft Auto VI generated for Take‑Two through fiscal 2024 is not stated in the available filing passages.

```
plan: descriptive, 0 steps
graph: none, 0 results
cypher: a step of the question was dropped as invalid -> 0 rows
vector: 5 passages (companies named in the question: TTWO)
claim check: no problems found
plan warning: step Take-Two -[]-> Grand Theft Auto VI: no relation fits, step dropped
```
</details>

<details><summary>Q23: How much did Microsoft pay to acquire OpenAI, and when?</summary>

> The filings provided do not state that Microsoft acquired Open AI, nor do they give any amount paid or a date for such a transaction. The passages describe a partnership and Azure as OpenAI’s exclusive cloud provider, but no acquisition is mentioned.

```
plan: relationship, 1 steps
graph: facts, 0 results
vector: 5 passages (companies named in the question: MSFT)
claim check: uncited 1
```
</details>

<details><summary>Q24: What does Veeva say about foreign-currency and interest-rate risk in Item 7A of its FY2024 10-K?</summary>

> **Foreign‑currency risk (Item 7A, FY2024 filing)**  
> Veeva states that its results of operations and cash flows can be affected by fluctuations in foreign‑currency exchange rates – especially the Euro, Japanese Yen, Canadian Dollar, British Pound Sterling and Chinese Yuan. It notes that for the fiscal year ended January 31, 2025 (the most recent year presented in the FY2024 filing), roughly 83 % of its revenues and 81 % of its expenses were denominated in U.S. dollars. The company also experiences periodic re‑measurement of monetary balances in non‑functional currencies, which can impact net income. Veeva engages in hedging of foreign‑currency transactions and may, in the future, hedge selected significant transactions or net monetary exposures denominated in non‑USD currencies. Realized and unrealized foreign‑currency gains and losses were immaterial for both FY2025 and FY2024 [ P1 ].  
>
> **Interest‑rate risk (Item 7A, FY2024 filing)**  
> Veeva explains that its cash equivalents and marketable‑securities portfolio is subject to market risk from changes in interest rates, which could affect results of operations. Fixed‑rate securities could lose market value if rates rise, while floating‑rate securities could earn less if rates fall. Because the securities are classified as “available for sale,” gains or losses are not recognized unless the securities are sold before maturity or the decline is other‑than‑temporary. The company quantifies its sensitivity: an immediate 100‑basis‑point increase in rates would have reduced the market value of its investment portfolio by about $58 million as of January 31, 2025; a 100‑basis‑point decrease would have increased the value by the same amount. This estimate is based on a sensitivity model measuring market‑value changes from interest‑rate movements [ P2 ].

```
plan: descriptive, 0 steps
graph: none, 0 results
vector: 2 passages (companies named in the question: VEEV)
claim check: no problems found
```
</details>

<details><summary>Q25: In its FY2024 MD&A, what does Microsoft say drove Intelligent Cloud revenue growth?</summary>

> Microsoft says that its Intelligent Cloud revenue growth was “driven by Azure and other cloud services” – with Azure’s growth coming from higher consumption‑based services (and the associated scaling of its AI infrastructure)【P1】.

```
plan: descriptive, 0 steps
graph: none, 0 results
vector: 5 passages (companies named in the question: MSFT)
claim check: no problems found
```
</details>

## Run 4: all 25 questions after the Run 3 fixes (2026-12-07 / 08)

**Setup:** same 96-company graph and expected answers as Run 3. Code: query prompt v9 (plans at
temperature 0 + targeted re-ask), relative topic cutoff, answers at medium reasoning effort, labelled
Cypher rows, timing conditions answered year by year (`query.timing_only`). Run in batches: Q1–Q13
and Q14–Q19 on 2026-12-07 (~138K tokens), Q19 re-run after the timing fix (~5.4K), then Q17 re-run
and Q20–Q25 on 2026-12-08 (~43K new tokens). Groq `openai/gpt-oss-120b`. Q17 and Q19 are graded on
their re-runs. Full outputs were kept outside the repo; below are the verdicts.

**Score: 12 ✅, 11 ⚠️, 2 ❌** (Run 3: 12 ✅, 8 ⚠️, 5 ❌).

| # | Run 3 | Run 4 | Check |
|---|---|---|---|
| Q1 | ✅ | ✅ | 26 shown of 42 Microsoft-named competitors, says 16 more |
| Q2 | ⚠️ | ⚠️ | Same honest "no company states semiconductor suppliers"; TOST / ALRM semiconductor text still not used |
| Q3 | ✅ | ✅ | 12 companies quoted with years |
| Q4 | ❌ | ⚠️ | The 10 as-asked companies right with years; the reverse block (companies CrowdStrike names) is then listed as "companies that name CrowdStrike (reverse direction)", total "18": wrong label and total |
| Q5 | ⚠️ | ✅ | 2-step plan; 13 shown with per-relation years, "33 in total" |
| Q6 | ⚠️ | ✅ | FTNT + MSFT (PANW names them) and Cloudflare (names PANW) labelled correctly, years right; DT not shown |
| Q7 | ✅ | ✅ | 67 / 66 / 64 / 61 / 53 |
| Q8 | ✅ | ✅ | 22 shown + 18 more = 40 |
| Q9 | ✅ | ✅ | Every year right |
| Q10 | ✅ | ✅ | FY2018 MSFT first; 79 of 96 by FY2024 |
| Q11 | ✅ | ✅ | Segments right |
| Q12 | ❌ | ✅ | One step with both relations: 13 partners + 5 competitors, GWRE in both, exactly as expected |
| Q13 | ✅ | ✅ | Exactly the 12 |
| Q14 | ⚠️ | ⚠️ | Ranked by node; Amazon and AWS not merged, so IBM ties 4th / 5th |
| Q15 | ⚠️ | ⚠️ | 7 graph nodes as 7 acquisitions; the filing has 5 deals |
| Q16 | ⚠️ | ⚠️ | All 12 graph pairs with years; terminated / partial deals and an extraction error presented as acquisitions |
| Q17 | ⚠️ | ⚠️ | Re-run (no Cypher): FY2023 19 and FY2024 15 exactly right, added ESTC / GWRE / OTEX and the 7 dropped right. But the plan's `year_from=2023` hides the pre-war years (only PANW, VRNS, FROG in FY2015–22, the real jump), and it calls war language "new in FY2024" though its sources date it FY2023–2024 (many FY2023 10-Ks were filed after October 2023) |
| Q18 | ✅ | ✅ | Year-by-year EPAM risks; FY2021–24 war language from passages |
| Q19 | ❌ | ⚠️ | Re-run (no Cypher): start years right (FY2023, three in FY2024, none earlier); lists the 25 shown as "the complete set" though G26 says 8 more (33) |
| Q20 | ❌ | ❌ | Plan fixed (HAS_CUSTOMER), graph facts FTNT / NTNX / ADSK / TENB with quotes; CVLT ("Arrow Enterprise Computing Solutions") and S (Exclusive Networks, not named in the question) not matched. But "large share of revenue" went to text-to-Cypher, which returned only QLYS, and the answer trusted it: "no company" meets both conditions |
| Q21 | ❌ | ❌ | Text-to-Cypher did not apply the exclusion this time: 9 rows (ESTC, TENB, S, RPD, QLYS, OTEX, MSFT, GEN, FTNT), of which only ESTC and OTEX never name PANW (checked in Neo4j); the answer trusted the labelled rows |
| Q22 | ✅ | ⚠️ | Says no GTA VI revenue figure is given (right), but not that the game was unreleased (planned for Fall 2025): the plan has `year_to=2024` and no start, and the 5 passages are FY2016–19 MD&A; Cypher ran for "revenue amount" (no rows) |
| Q23 | ✅ | ⚠️ | Does not accept the premise, but only says "no statement about an acquisition"; no partnership / Azure context: graph 0 facts (ACQUIRED only), passages without OpenAI, Cypher 0 rows |
| Q24 | ✅ | ⚠️ | Right fiscal year (ended Jan 31, 2025), currencies, 83% / 81% in USD, hedging, immaterial FX; leaves out $5.2B and ±100 bp = $58M (the interest-rate passage starts after those sentences) |
| Q25 | ⚠️ | ⚠️ | The segment paragraph (+$17.5B / 20%, Azure +30%) was retrieved this time (P1), but the answer used only P4's one-line "driven by Azure" |

**Where the errors come from:**
- **Text-to-Cypher is the weakest stage (Q20, Q21):** with the label "these rows already apply that
  condition", a wrong query becomes a wrong answer. Q21's query was right in Run 3 and wrong in
  Run 4 with the same plan: the Cypher model is not stable run to run. "Large share of revenue" is
  not a graph property, so any query for it can only guess.
- **Year filters cut off the context the question needs (Q17, Q22):** "after the October 2023 war"
  became `year_from=2023` (no "before"), "through fiscal 2024" became `year_to=2024` with passages
  from the oldest years.
- **Answer model uses less than it was given (Q25, Q19, Q4):** right passage or "N more" note in the
  sources, not used.
- **Negative questions are now honest but thin (Q22, Q23):** no invented figures, but the facts that
  explain the "no" (release date, partnership) are no longer retrieved.

**Compared with Run 3:** 3 questions improved to ✅ (Q5, Q6, Q12) and 2 from ❌ to ⚠️ (Q4, Q19), mostly
from the plan fixes (v9, temperature 0, re-ask) and the timing fix. 3 dropped from ✅ to ⚠️ (Q22,
Q23, Q24), all text-only or negative questions where retrieval found less. No ❌ comes from the plan
any more; both remaining ❌ come from text-to-Cypher.

## Run S1: stock LlamaIndex PropertyGraphIndex baseline, Q1–Q10 (2026-12-10)

**Setup:** same Neo4j graph (130 companies) opened with `PropertyGraphIndex.from_existing(...)` and
asked through `index.as_query_engine()` with every retrieval default: `LLMSynonymRetriever` +
`VectorContextRetriever` (path depth 1, 30 triplets per lookup), `include_text=True`. Ours only:
`ProviderLLM` on Groq `openai/gpt-oss-120b` (answer limit 3000, as the hybrid answerer) and the bge
embedding model the entity index was built with. Script: `sec10k.analysis.stock_baseline`; outputs
in `data/benchmark_stock_pg/`. 2 LLM calls per question (Q4: 3), **7,968 tokens for all 10**
(~800 per question, vs ~5–10K for the hybrid answerer). Graded against "Expected answers on the
130-company graph"; Q1–Q3 against the Run 4 grading.

**Score: 0 ✅, 2 ⚠️, 8 ❌** (Run 4 on Q1–Q10: 8 ✅, 2 ⚠️, 0 ❌).

| # | Run 4 | S1 | Check |
|---|---|---|---|
| Q1 | ✅ | ❌ | "No data about Microsoft's competitors": the question's embedding matched generic "competition" risk nodes of other companies; the synonym lookup did not reach the node `MICROSOFT CORP` |
| Q2 | ⚠️ | ⚠️ | AUR, FTNT, AGYS from limited-supplier risks; only AUR's cluster mentions chips, yet all three are called "semiconductor" suppliers |
| Q3 | ✅ | ⚠️ | 3–4 companies, risk names only (no quotes, no years) |
| Q4 | ⚠️ | ❌ | "No companies": the CrowdStrike node was found, but its 30 neighbours were products, places and themes; no COMPETES_WITH edge made the cut (expected 10) |
| Q5 | ✅ | ❌ | GEN and RNG (both in the 33), but the reasons ("Norton vs Defender", Teams integration) are model knowledge: the context held no Microsoft edge at all |
| Q6 | ✅ | ❌ | NET, SNOW, GTLB China risks; no COMPETES_WITH edge in the context, so SNOW and GTLB are not PANW competitors; NET right by chance (expected FTNT, MSFT, NET, DT) |
| Q7 | ✅ | ❌ | "Summary of company risk factors", the risk of the 10 sampled triplets; no counting possible (expected IP protection, 86 companies) |
| Q8 | ✅ | ❌ | 9 companies from INTEGRATES_WITH edges, presented as hosting (expected 55 via supplier facts) |
| Q9 | ✅ | ❌ | "No details": the 30 PANW neighbours were all INTEGRATES_WITH; no years shown |
| Q10 | ✅ | ❌ | 5 companies, "by the early 2020s" guessed: triplets carry no years, counts impossible (expected 1 in FY2018 … 104 in FY2024) |

**Why it fails (from the library source):**
- **No question reading:** the whole question is embedded and matched to entity nodes, so
  "Microsoft's competitors" lands on nodes *about competition*, not on Microsoft. The synonym
  retriever looks up exact node names; it misses `MICROSOFT CORP`.
- **Neighbourhood, not pattern:** `get_rel_map` returns any relation around the matched nodes, capped
  at 30 and cut before any relevance choice; the relation the question asks about is often not in
  the sample (Q4, Q9). Multi-hop chains are never joined (Q5, Q6).
- **No years, no counts:** triplets are shown as `name -> REL -> name` (edge properties left out by
  default), and a sample of 30 cannot be counted (Q7, Q10).
- **No filing text:** `include_text` follows a `triplet_source_id` node property, which only graphs
  built by LlamaIndex's own extractors have; ours keeps `chunk_ids` on edges. So the answer LLM saw
  bare triplets and filled gaps from its own knowledge (Q5).

**Fairness note:** this is stock *retrieval* over our graph, untuned. A tuned library setup (larger
limit, edge properties shown, `CypherTemplateRetriever` per question shape, source text wired to
`chunk_ids`) would score higher; how much it closes the gap is not measured here.

## Run S2: Cypher templates + text-to-Cypher fallback, Q1–Q10 (2026-12-10)

**Setup:** same graph. Script `sec10k.analysis.template_baseline` (257 lines, plus the existing guarded
`text_to_cypher.run`): one routing call (LlamaIndex `structured_predict` into a Pydantic `Route`) picks
one of 8 generic templates (company facts, named by, named by both, topic companies, topic trend,
neighbour topic risks, top shared risks, top named) and fills its values; "none" or an empty result
goes to text-to-Cypher; one answer call over the numbered rows. Names matched by "name contains" or
ticker (no linker, no product/subsidiary expansion, no clusters), verified facts only, **no filing
passages**. Groq `openai/gpt-oss-120b`, answer limit 3000. **36,817 tokens** for all 10 (~3.7K per
question). Outputs in `data/benchmark_templates/`.

**Caveat:** the templates were written after reading Q1–Q10, and one dry test (Q10's FY2018 count)
led to adding `topic_kind` (risk / theme) before the run. Q1–Q10 are therefore *seen* questions for
this design; Q11–Q35 would be the fair test.

**Score: 5 ✅, 4 ⚠️, 1 ❌** (Run 4: 8 ✅, 2 ⚠️; Run S1 stock: 0 ✅, 2 ⚠️, 8 ❌).

| # | Run 4 | S2 | Check |
|---|---|---|---|
| Q1 | ✅ | ⚠️ | All 42 competitors listed with years, but the total is given as "43" |
| Q2 | ⚠️ | ❌ | No template fits; text-to-Cypher wrote `size((c)-[:HAS_SUPPLIER]->())`, rejected by Neo4j 5 (syntax error) → "no rows". (An earlier, crashed attempt got 40 rows: the fallback is unstable) |
| Q3 | ✅ | ✅ | 60 companies' cybersecurity risks grouped into 8 ways of describing them, with years and row citations |
| Q4 | ⚠️ | ✅ | Exactly the 10, with years, total 10 |
| Q5 | ✅ | ⚠️ | All 33 expected + DDOG, DT, SNOW (matched through the product node "Microsoft Azure"); total given as 35 of 36 rows |
| Q6 | ✅ | ⚠️ | Rows held FTNT 4, MSFT 1, NET 34, DT 1 (≈ expected) **plus 4 false joins** (GEN, GOOGL, NTCT, S): a shared Risk node's CONCERNS China came from another company's filing. The answer kept only FTNT (2 of 4) and NET, dropping MSFT and DT |
| Q7 | ✅ | ✅ | IP protection 86, international operations 85, currency 85 |
| Q8 | ✅ | ✅ | Exactly 55, total 55 |
| Q9 | ✅ | ✅ | 2015 and 2024 lists exact; Zscaler + CrowdStrike 2020, Microsoft 2023, Alphabet + Wiz 2024 |
| Q10 | ✅ | ⚠️ | FY2018–22 exact (1, 4, 7, 11, 11); FY2023 62 and FY2024 91 vs 79 and 104: the keyword "AI" misses risks worded "artificial intelligence" |

**What the comparison shows:**
- On the question shapes it has templates for, a ~250-line template layer gets most of the way:
  Q4, Q8, Q9 exact, Q4 better than Run 4. Cost ~3.7K tokens per question, well under the hybrid
  answerer.
- The losses are exactly where the custom code does extra work: **same-filing joins** through shared
  Risk nodes (Q6, `graph_search._same_filing_conditions`), **topic matching by meaning and clusters**
  (Q10, `graph_search.topic_ids`), **no template → fallback** (Q2, text-to-Cypher fails), and no filing
  passages for wording questions.
- Name matching by "contains" happened to work for Q1–Q10 but widened Q5 through product nodes; the
  linker decides this explicitly.

## Run S2b: templates + text-to-Cypher on unseen questions Q11–Q35 (2026-12-10)

**Setup:** Run S2's code unchanged (no template edits after S2), so Q11–Q35 are questions the templates
were not written for. **94,491 tokens** (~3.8K per question). Q11–Q25 compared with Run 4; Q26–Q35 have
no custom-answerer run yet (graded against "Expected answers Q26–Q35").

**Score Q11–Q35: 4 ✅, 10 ⚠️, 11 ❌.** On Q11–Q25: S2b 2 ✅, 7 ⚠️, 6 ❌ vs Run 4 4 ✅, 9 ⚠️, 2 ❌.

| # | Run 4 | S2b | Check |
|---|---|---|---|
| Q11 | ✅ | ✅ | Segments exact |
| Q12 | ✅ | ⚠️ | Partners 15 exact; the 6 competitors right but counted as 7 (LDOS twice, via "Accenture Federal Systems") |
| Q13 | ✅ | ✅ | Exactly the 13 |
| Q14 | ⚠️ | ⚠️ | Only the top 2 (Microsoft 39, Alphabet 33); Amazon and AWS not merged |
| Q15 | ⚠️ | ⚠️ | 6 of the 7 graph nodes as 6 acquisitions (filing: 5); drops Courthouse Technologies with an invented "2019" reason |
| Q16 | ⚠️ | ❌ | Router left `second_relations` empty → 0 rows; text-to-Cypher required a ticker on the target → 0 rows |
| Q17 | ⚠️ | ❌ | Router set `year_from=2024` for "after the October 2023 war": one FY2024 row (10 of 20 companies), no change shown |
| Q18 | ✅ | ⚠️ | `topic_companies` has no company filter, so the router dropped EPAM; the answer used EPAM's one row: Ukraine years right, Belarus risk missing |
| Q19 | ⚠️ | ❌ | Full-text "generative AI" matches any "AI" theme → starts in FY2018 (expected none before FY2023, 42 companies); answer invents names ("Fiat V", "Nucor", "MobileIron") |
| Q20 | ❌ | ❌ | No template; text-to-Cypher matched distributor names exactly as HAS_SUPPLIER → 1 unrelated row |
| Q21 | ❌ | ❌ | Exclusion ignored (`named_by` CrowdStrike); answer claims the 9 do not name PANW (expected ESTC, OTEX only) |
| Q22 | ⚠️ | ⚠️ | "No information" on GTA VI revenue; does not say it was unreleased |
| Q23 | ⚠️ | ⚠️ | "No information"; does not reject the premise, no partnership context |
| Q24 | ⚠️ | ❌ | Risk *titles* only (no filing text): says Veeva discloses **no** interest-rate risk, which is false |
| Q25 | ⚠️ | ⚠️ | Text-to-Cypher searched MD&A chunk text with CONTAINS: +20%, driven by Azure; no $17.5B, no Azure +30% |
| Q26 | — | ✅ | All 23 FY2024 competitors, total 23 |
| Q27 | — | ❌ | Topic template, Blackbaud dropped → 122 rows of other companies → "no information about Blackbaud" |
| Q28 | — | ❌ | Lists HAS_CUSTOMER names, says it cannot tell the largest or the dependence (needs ZF / Valeo / Aptiv % from text) |
| Q29 | — | ✅ | AUR |
| Q30 | — | ⚠️ | "Microsoft" contains-match hit the company and its product nodes (73 rows): 30 companies with products named; mixes direct and product integrations, not the 21 |
| Q31 | — | ⚠️ | Rows hold the 40 (+ AUR via "Zoox/Amazon"), but the total is given as 45 (rows, not companies) |
| Q32 | — | ⚠️ | Graph answer right (EMC drops after FY2015, core four stay); no Citrix or new categories (text) |
| Q33 | — | ❌ | "Bill.com" does not match the node "BILL Holdings"; text-to-Cypher used the same exact name → nothing |
| Q34 | — | ❌ | Fallback returned risk names; answer cannot say what kind of attack (ransomware). No payment claimed |
| Q35 | — | ❌ | ACQUIRED ProQuest found; no amount or date (text needed) → "cannot be answered" |

**Failure causes on unseen questions:**
- **The router loses parts of the question** when no template has a slot for them: a company inside
  a topic question (Q18, Q27), "after October 2023" squeezed into a year range (Q17), an exclusion
  (Q21), a second relation (Q16). The custom planner keeps these as steps, conditions or warnings.
- **No filing text** (Q24, Q28, Q34, Q35, and partly Q25, Q32): templates return facts only.
- **Name matching without a linker:** "Bill.com" vs "BILL Holdings" (Q33); "Microsoft" matching every
  product node (Q30).
- **Full-text topic matching** treats "generative AI" as "generative OR AI" (Q19).
- **Text-to-Cypher fallback:** 8 uses over Q2–Q35; useful once (Q25), empty or wrong otherwise.
- **The answer model miscounts its own rows** (Q12, Q31, and Q1 / Q5 in S2).

**Overall (Q1–Q35, all 35):** S2 + S2b = 9 ✅, 14 ⚠️, 12 ❌. On Q1–Q25, where Run 4 exists:
templates 7 ✅, 11 ⚠️, 7 ❌ vs Run 4 12 ✅, 11 ⚠️, 2 ❌.

## Run 5 (partial): hybrid answerer on Q26–Q35 (2026-12-10)

**Setup:** current code, `sec10k.retrieval.answer --backend groq` (default `--query-text topic`), one
question at a time; outputs in `data/benchmark_run5/`. Q26, Q27, Q31 were answered from the LLM cache
(identical prompts asked earlier). ~30K new tokens. Graded against "Expected answers Q26–Q35"; S2b =
the template run on the same questions.

**Score: 4 ✅, 4 ⚠️, 2 ❌** (templates S2b on Q26–Q35: 2 ✅, 3 ⚠️, 5 ❌).

| # | S2b | Run 5 | Check |
|---|---|---|---|
| Q26 | ✅ | ✅ | All 23, total 23 |
| Q27 | ❌ | ⚠️ | Risk titles year by year exactly as the graph holds them, passages on the incident, "2020 ransomware breach"; no details (discovered and stopped, data copy, 13,000 customers, SEC settlement) |
| Q28 | ❌ | ⚠️ | Dependence right from text ("limited number of Tier 1 customers and OEMs for a substantial portion of revenue"), but claims the filings do not name the largest customers (they name ZF, Valeo, Aptiv with %) |
| Q29 | ✅ | ✅ | AUR FY2021–24; the 21 reverse facts labelled as such |
| Q30 | ⚠️ | ⚠️ | Plan dropped the step (products in the object slot did not fit the schema check); text-to-Cypher gave 17 companies, ~13 of the 21, plus S and RBRK |
| Q31 | ⚠️ | ✅ | 25 shown, says 40 in total (Amazon and AWS rolled up) |
| Q32 | ⚠️ | ⚠️ | Same as S2b: graph answer right, no Citrix or new categories |
| Q33 | ❌ | ✅ | From passages: legacy manual processes as primary competition, enterprise to point-solution firms, competitive factors; Intuit not named |
| Q34 | ❌ | ❌ | Ransomware right (passage), but **claims Blackbaud did not pay**, from text-to-Cypher rows that only tested whether a risk quote contains "pay"; the filings do not say |
| Q35 | ❌ | ❌ | Passages missed the ProQuest deal → "cannot answer" |

**Takeaways:**
- The gap to templates here comes mostly from **filing passages** (Q27, Q28, Q33, Q34's attack type)
  and the **Amazon/AWS roll-up** (Q31). On pure graph lookups (Q26, Q29, Q32) both are equal.
- Two weaknesses of the custom code show up: the schema check drops a step the templates' loose
  name matching handles (Q30), and its text-to-Cypher fallback can produce a confident false answer
  (Q34), the same fallback risk seen in S2.

**Q1–Q35 overall** (Run 4 for Q1–Q25 on the 96-company graph, Run 5 for Q26–Q35): custom
**16 ✅, 15 ⚠️, 4 ❌**; templates (S2 + S2b) **9 ✅, 14 ⚠️, 12 ❌**; stock library (S1, Q1–Q10 only)
0 ✅, 2 ⚠️, 8 ❌.

## Run 6 (partial): rewritten retrieval (router + templates), Q1–Q20 (2026-12-10)

**Setup:** the template-based rewrite (`query.py` router + linker, `graph_search.py` 9 templates,
`answer.py`; retrieval 1,108 code lines vs 1,906). `sec10k.retrieval.answer --backend groq`, one
question at a time; outputs in `data/benchmark_run6/`. Q4, Q6, Q8 from the cache (asked in testing).
~80K new tokens (routing ~1.6K per question vs ~2.6K for the old planner). Graded like Run 4.

**Score Q1–Q20: 9 ✅, 9 ⚠️, 2 ❌** (Run 4 on Q1–Q20: 12 ✅, 7 ⚠️, 1 ❌; templates S2/S2b: 7 ✅, 8 ⚠️, 5 ❌).

| # | Run 4 | S2/S2b | Run 6 | Check |
|---|---|---|---|---|
| Q1 | ✅ | ⚠️ | ✅ | All 42 listed |
| Q2 | ⚠️ | ❌ | ⚠️ | NTNX, FTNT (Intel / AMD / Broadcom chips), MBLY (STMicro) from passages; graph rows say "components" (claim check: word_not_in_sources) |
| Q3 | ✅ | ✅ | ✅ | 111 companies; themes with GDDY, CRM, FIVN, GWRE quotes |
| Q4 | ⚠️ | ✅ | ✅ | Exactly the 10 with years |
| Q5 | ✅ | ⚠️ | ⚠️ | Only 29 of 38 rows fit the context (said so); rows include 5 extras via product expansion (MTCH via "Bing") |
| Q6 | ✅ | ⚠️ | ⚠️ | Rows exact (FTNT 4, MSFT 1, NET 34, DT 1, no false joins); the answer kept only FTNT (2 of 4) and NET |
| Q7 | ✅ | ✅ | ⚠️ | Rows = top 15 exact; the answer gives only the first (IP protection, 86) |
| Q8 | ✅ | ✅ | ✅ | 39 shown, says 55 in total |
| Q9 | ✅ | ✅ | ✅ | Every year right |
| Q10 | ✅ | ⚠️ | ⚠️ | Rows exact (1, 4, 7, 11, 11, 79, 104); the answer says AI risk starts in **FY2023** (passages) although row G1 shows MSFT FY2018; 104 by FY2024 right |
| Q11 | ✅ | ✅ | ✅ | Segments exact |
| Q12 | ✅ | ⚠️ | ❌ | Router returned **two** readings (partner, competitor) as a list → rejected → passages only: 3 partners, "no competitor" |
| Q13 | ✅ | ✅ | ✅ | Exactly the 13 |
| Q14 | ⚠️ | ⚠️ | ⚠️ | Family roll-up works (Amazon 35 with AWS); only top 3 given, Alphabet before Amazon (38 vs 35) |
| Q15 | ⚠️ | ⚠️ | ⚠️ | The 7 graph nodes as 7 acquisitions (filing: 5), as in Run 4 |
| Q16 | ⚠️ | ❌ | ⚠️ | The 16 graph pairs (15 listed, ADBE–Figma left out); company names invented from tickers ("CLV Technologies", "Rogers Communications" for RNG) |
| Q17 | ⚠️ | ❌ | ❌ | Rows exact per year (2 … 5, 24, 20); the answer says the set "did not change" after the war |
| Q18 | ✅ | ⚠️ | ✅ | Ukraine / Belarus / Russia risks year by year, with passages |
| Q19 | ⚠️ | ❌ | ✅ | 41 companies with first year, none before FY2023 (expected 42) |
| Q20 | ❌ | ❌ | ⚠️ | Rows: FTNT, NTNX, ADSK, TENB; the answer gives only ADSK (TD Synnex 39%) and TENB (Ingram 43%) |

**Where it loses to Run 4:**
- **The rows are right, the answer misreads them** (Q6, Q7, Q10, Q17, Q20): the old answerer turned
  year data into a written year-by-year summary ([Y#]) and listed facts as sentences; raw JSON rows
  are easier to misread or cut short.
- **Two-part questions** (Q12): the router can return one reading only.
- **Context budget** (Q5): verbose rows; 29 of 38 fit.
- **Names from tickers** (Q16): rows of `then_later` carry tickers only.

### Run 6, Q21–Q35 (2026-12-11)

Same code as Q1–Q20; outputs in `data/benchmark_run6/`. Graded against "Expected answers Q26–Q35" and the 96-company table for Q21–Q25.

**Score Q21–Q35: 9 ✅, 5 ⚠️, 1 ❌.** Q1–Q35 overall: 18 ✅, 14 ⚠️, 3 ❌ (Run 5 + Run 4 mix: 16 ✅, 15 ⚠️, 4 ❌; templates S2/S2b: 9 ✅, 14 ⚠️, 12 ❌).

| # | Run 6 | Check |
|---|---|---|
| Q21 | ✅ | ESTC (FY2020–24) and OTEX (FY2022), exclusion applied |
| Q22 | ✅ | No GTA VI revenue; planned for Fall 2025 |
| Q23 | ✅ | Filings state a partnership, no acquisition price or date |
| Q24 | ✅ | FX mix, 83% / 81% USD, $58M per 100 bp, year ended Jan 31, 2025 |
| Q25 | ⚠️ | Azure consumption-based growth only; no +$17.5B (20%) or segment split |
| Q26 | ✅ | All 23 competitors |
| Q27 | ⚠️ | Risk-title changes right, but no ransomware, SEC / state AG settlements or FTC order; says FY2020 was only a "potential" warning |
| Q28 | ❌ | Graph template failed (CypherSyntaxError, `r` not defined), 0 rows; answer names no customers and no ZF / Valeo / Aptiv percentages |
| Q29 | ✅ | AUR |
| Q30 | ⚠️ | 74 rows but only the first 38 shown; mixes direct "Microsoft" integrations with product ones; lists 19 rows (C3.ai twice) vs 21 expected |
| Q31 | ✅ | 39 of 40 companies (TTD missing: 43 of 44 rows fit) |
| Q32 | ⚠️ | Core four, EMC / Citrix dropping out right; but says Open Text was *added*, though the graph has it every year |
| Q33 | ⚠️ | Intuit, Brex, Ramp right; misses "primary competition is legacy manual processes" |
| Q34 | ✅ | Ransomware; filings do not say whether it was paid |
| Q35 | ✅ | Closed Dec 1, 2021; $4,994.334M / $5,002.3M, about $5B |

**Causes:** context budget cuts long row lists (Q30, Q31); text-to-Cypher fallback emitted bad Cypher (Q28); the answer misses details held in passages (Q25, Q27, Q33); the answer contradicts its own rows (Q32). Q30, Q31 match proposed fix 3; Q28 is a new failure.

## Eval Run 1: RAGAS scores with a Sonnet judge, Q1–Q35 (2026-12-16 / 17)

**Setup:** the Run 6 answers (same code and cache; collected again with
`python -m sec10k.analysis.ragas_eval collect`, 3,410 new Groq tokens) scored by
`ragas_eval score` with RAGAS 0.4.4 and Claude Sonnet (`claude -p`, night window) as the judge.
References: `eval/references.json` (32 with a reference; Q1–Q3 have none, so faithfulness only).
Per-question records in `data/eval_run1/`, scores with the judge's per-statement verdicts and
reasons in `data/eval_run1/scores/`. Judge cost ~824K Sonnet tokens (~25K per question).

- **Faithfulness:** share of the answer's statements the sources support.
- **Context recall:** share of the reference's statements found in the sources (retrieval).
- **Answer correctness:** F1 of answer vs reference statements, factuality only (no embedding
  similarity).

**Means: faithfulness 0.865 (n = 35, median 0.92), context recall 0.669 (n = 32), answer
correctness 0.564 (n = 32).**

**Calibration against the Run 6 hand grades (18 ✅ / 14 ⚠️ / 3 ❌):**

| Hand grade | n | Faithfulness | Context recall | Answer correctness |
|---|---|---|---|---|
| ✅ | 18 | 0.92 | 0.74 | 0.74 |
| ⚠️ | 14 | 0.80 | 0.65 | 0.39 |
| ❌ | 3 | 0.85 | 0.38 | 0.35 |

Spearman ρ with the hand grade: answer correctness **+0.71** (p < 0.001), faithfulness +0.39
(p = 0.02), context recall +0.26 (p = 0.15, not significant). Answer correctness tracks the hand
grades best; context recall measures retrieval, and several ⚠️ answers had complete rows that the
answer then misread. Only disagreement: Q18 (✅ by hand, correctness 0.49); the judge's reasons hold
(year ranges stretched, e.g. 2022 invasion language "for FY2020 through FY2022"; Belarus
tax-benefit risk missing), so the hand grade was lenient.

| # | Template | Hand (Run 6) | Faithfulness | Context recall | Answer correctness |
|---|---|---|---|---|---|
| Q1 | facts_of | ✅ | 1.00 | – | – |
| Q2 | topic_companies | ⚠️ | 0.79 | – | – |
| Q3 | topic_companies | ✅ | 1.00 | – | – |
| Q4 | named_by | ✅ | 0.92 | 1.00 | 0.92 |
| Q5 | named_by_both | ⚠️ | 0.59 | 0.60 | 0.79 |
| Q6 | neighbor_topic | ⚠️ | 0.91 | 0.57 | 0.23 |
| Q7 | top_shared_risks | ⚠️ | 1.00 | 1.00 | 0.36 |
| Q8 | named_by | ✅ | 0.69 | 0.70 | 0.84 |
| Q9 | facts_of | ✅ | 1.00 | 1.00 | 0.66 |
| Q10 | topic_trend | ⚠️ | 0.78 | 0.75 | 0.20 |
| Q11 | facts_of | ✅ | 0.70 | 1.00 | 0.82 |
| Q12 | text | ❌ | 0.88 | 0.12 | 0.29 |
| Q13 | named_by | ✅ | 1.00 | 1.00 | 0.64 |
| Q14 | top_named | ⚠️ | 0.80 | 0.67 | 0.27 |
| Q15 | facts_of | ⚠️ | 0.89 | 1.00 | 0.58 |
| Q16 | then_later | ⚠️ | 0.21 | 0.58 | 0.46 |
| Q17 | topic_trend | ❌ | 0.68 | 1.00 | 0.58 |
| Q18 | facts_of | ✅ | 0.53 | 0.50 | 0.49 |
| Q19 | topic_companies | ✅ | 0.91 | 0.29 | 0.52 |
| Q20 | named_by | ⚠️ | 0.67 | 0.33 | 0.25 |
| Q21 | named_by | ✅ | 1.00 | 0.33 | 0.78 |
| Q22 | text | ✅ | 0.86 | 1.00 | 0.73 |
| Q23 | text | ✅ | 1.00 | 0.25 | 0.88 |
| Q24 | text | ✅ | 1.00 | 0.83 | 0.62 |
| Q25 | text | ⚠️ | 1.00 | 1.00 | 0.46 |
| Q26 | facts_of | ✅ | 1.00 | 1.00 | 0.84 |
| Q27 | facts_of | ⚠️ | 0.93 | 0.50 | 0.09 |
| Q28 | facts_of | ❌ | 1.00 | 0.00 | 0.19 |
| Q29 | named_by | ✅ | 1.00 | 0.50 | 0.83 |
| Q30 | named_by | ⚠️ | 0.81 | 0.29 | 0.36 |
| Q31 | named_by | ✅ | 0.93 | 0.50 | 0.92 |
| Q32 | facts_of | ⚠️ | 0.87 | 0.67 | 0.76 |
| Q33 | facts_of | ⚠️ | 0.93 | 0.43 | 0.28 |
| Q34 | text | ✅ | 1.00 | 1.00 | 0.76 |
| Q35 | text | ✅ | 1.00 | 1.00 | 0.67 |

**Judge artifacts to keep in mind:**
- Faithfulness counts statements *about the answer* ("The answer lists companies that…", "rows
  labeled named_by_both") as unsupported, which lowers Q5, Q19, Q30 a little.
- Answer correctness counts true extra details missing from the reference as false positives
  (e.g. "named in their 10-K filings").
- One sample per question: `claude -p` has no temperature setting and the cache keeps the first
  verdict.

### What the scores point to (proposed fixes, not implemented)

Low scores grouped by cause, from the judge's per-statement reasons. "Open fix #" refers to the
proposed retrieval fixes listed with step 6.8 in `PLAN.md`.

| Priority | Cause | Questions (score) | Fix |
|---|---|---|---|
| 1 | **Answer misreads or cuts short complete rows**: context recall high, correctness low | Q7 (AC 0.36, CR 1.00), Q10 (0.20, 0.75), Q14 (0.27), Q6 (0.23), Q20 (0.25), Q17 (0.58, CR 1.00), Q18 (0.49) | **Open fix #1**: plain-text rows (year lines for `topic_trend`), prompt rule to list every row a list/ranking question asks for, and keep year ranges exactly as in the rows |
| 2 | **Long row lists cut by the context budget**, and names invented from tickers | Q5 (CR 0.60, F 0.59), Q8 (CR 0.70, F 0.69), Q30 (CR 0.29), Q31 (CR 0.50), Q16 (F 0.21) | **Open fix #3**: shorter rows so all fit; company names in `then_later` rows |
| 3 | **Passages limited to the wrong section** | Q33 (CR 0.43, AC 0.28): the router set `sections: [item_1A]` for "How does Bill.com describe its competition?", so all 5 passages are risk factors and the Item 1 "legacy manual processes" text is never searched | **Open fix #4**: honour `sections` only when the question names an item |
| – | **Passages repeat one risk factor across years** | Q27 (CR 0.50, AC 0.09): no section filter (router `sections: null`), but the search phrase "security incident 2020 risk" matched near-identical Item 1A text from 5 years; the ransomware details, SEC / state AG settlements are not retrieved | Not ranked: passage diversity (e.g. one passage per filing year or section) is a vector-search change; re-check after fix 1 |
| 4 | **Two-part question** | Q12 (CR 0.13, AC 0.29) | **Open fix #2**: several readings per question, rows merged |
| 5 | **Text-to-Cypher fallback emits bad Cypher** | Q28 (CR 0.00, AC 0.19): syntax error, 0 rows | **New:** on a Cypher error, retry once with the error message (extends open fix #6) |
| 6 | **Answer drops details that are in the passages** | Q25 (CR 1.00, AC 0.46: the +$17.5B / 20% figures were in P1) | Prompt rule to keep the figures that answer the question (part of fix #1's prompt change) |
| – | Not worth a fix now | Q21 (per-year exclusions), Q23 (Jan 2023 partnership phase not retrieved), Q19 (41 vs 42), Q5 product-expansion extras (open fix #5) | Re-check after fixes 1–4 |

Suggested order: 1 → 3 → 4 → 2 → 5. Fix 1 touches the most questions (7) and only the answer
step; 3 and 4 are small; 2 changes the router's output shape, so it goes after them. Re-score only
the affected questions afterwards (`ragas_eval collect --force` + `score --force` on them), and
write held-out questions (open fix #7) before tuning further.
