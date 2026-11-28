# Buyer brief (DRAFT): 5 Indian plants that fit the POC2 business case

Written 2026-11-29 by the night Flow 2 session. **Draft, nothing sent, no one contacted.** Every pain line is a
verbatim quote from the public page named next to it, read on 2026-11-29 (fragments, never reworded). Where a
claim comes only from a search-engine summary and not from the page itself, it is marked *second-hand*.

## Why these five: what the business case says a buyer must look like

`quote/factory-quote.md` 71-75: at the base case (2 shifts, legal minimum wage, list price) payback is 247 months;
it beats the 36-month target only with **3 shifts, 7 days, above-minimum pay** (Rs 185 per worked hour) and a 40 %
cheaper robot (29 months, line 45). So the buyer is a plant that:

1. runs round the clock (3 shifts),
2. pays parts movers above the minimum or cannot find enough of them (labour shortage = the real cost is higher
   than the wage),
3. moves many parts inside the plant (auto parts, electronics assembly, a 3PL hub).

Each candidate below was first found in the market data (`data/market/` in the main repo); the pain was then
checked on a public page.

## The five

| # | Plant | Type | Found in `data/market/` | Pain, quoted | Fit to the case |
|---|---|---|---|---|---|
| 1 | **Samvardhana Motherson** | auto parts | `linkedin/tables/companies.csv` 235 (robis-motherson listed among Indian robotics integrators) | "We have already built a pipeline of approximately 940 projects across our business verticals" and the programme "covers industrial robots, collaborative robots and automated guided vehicles (AGVs)" ([Autocar Professional, 05 Nov 2026](https://www.autocarpro.in/news/samvardhana-motherson-steps-up-robotics-ai-adoption-to-improve-efficiency-135773)) | Already buying AGVs: the pain is stated as a plan, not a guess. Strongest fit. |
| 2 | **Uno Minda** | auto parts (lighting, switches, seating) | `linkedin/raw/sakar/posts.json`: Sakar Robotics "Delighted to host the Uno Minda management team" (2026-09-17), a warm route through an Indian robot maker | Management kept margin guidance "despite acknowledging pressure from commodity inflation, labour cost increases and start-up costs associated with newly commissioned facilities." ([Autocar Professional, 18 May 2026](https://www.autocarpro.in/news/uno-minda-plans-rs-1750-crore-capex-as-fy27-expected-to-be-execution-heavy-132647?amp=1)). Sector: ACMA reports "a severe and deepening labour shortage across India's primary industrial belts" ([Autocar Professional, 07 Jul 2026](https://www.autocarpro.in/news/acma-identifies-labour-as-the-industrys-primary-long-term-headwind-133466)) | New plants ramping up = new internal flows to design; labour cost named as a pressure. |
| 3 | **Sona Comstar** (Sona BLW) | auto parts (EV drivetrain, forgings) | `india-companies/packs/skilancer-solar.txt`: post "Sona Comstar Highlights R&D and Physical AI Focus at IIT Delhi" | "About 40 percent of the labour at our plants comprises migrant workers." ([Autocar Professional interview, 09 May 2020](https://www.autocarpro.in/interview/%e2%80%8bsona-comstar-sunjay-kapur-we-need-to-go-back-to-work-and-do-what-we-do-best-%e2%80%93manufacture-components-and-vehicles-56330?amp=1); dated, lockdown era). *Second-hand*: a June 2024 repost says the chairman warned labour supply "may pose a challenge" to scaling up; the page refused fetching. *Second-hand*: Oct 2025 robotics partnership with NEURA Robotics (search summary only) | Migrant-labour dependence + a stated physical-AI interest. Quotes are old: refresh before any use. |
| 4 | **Tata Electronics** (Hosur, Kolar) | electronics (iPhone assembly) | `india-companies/free/pages/difacto/linkedin-jobs.txt` 163: "Automation Technician, Tata Electronics, Kolar" | "In another year, 40,000 people will be employed there, doubling the workforce in that facility," (N Chandrasekaran), and the company is "building dormitories for workers" ([Inc42, 28 Sep 2024](https://inc42.com/buzz/tata-to-double-headcount-to-40k-in-its-hosur-iphone-plant)). *Second-hand*: experts warn shift-based shop-floor jobs "can lead to high attrition" (search summary, page not read) | Huge headcount growth, housing workers on site: the hidden cost per worker is far above the wage. |
| 5 | **Delhivery** | 3PL (sortation, fulfilment) | `companies-ranked-by-valuation.csv` 333 (named customer of EndureAir) | The company "faced cost and capacity pressures in Q1 FY27 due to labour availability challenges" ([Inc42, 08 Aug 2026](https://inc42.com/buzz/delhivery-q1-profit-sinks-65-yoy-to-%E2%82%B932-cr-despite-a-28-uptick-in-revenue/)); company letter: "we continue to develop and deploy customized automation systems (ASRS, AMRs, pallet shuttles)" ([BW Retail World, 08 Aug 2026](https://bwretailworld.com/logistics/delhivery-q1-profit-drops-65-cr-on-cost-pressures)) | Already deploys AMRs and runs 24 x 7 hubs; a direct fit for a VDA 5050-speaking robot. |

**Reserve:** Dixon Technologies (electronics). Its management discussion page says "Skilled talent availability
remains a critical concern" and "contributing to talent shortages and higher attrition", but that text is
sector-level, not about Dixon itself ([India Infoline, Dixon management discussions](https://www.indiainfoline.com/company/dixon-technologies-india-ltd/management-discussions), no page date).

## What is NOT checked (do not claim it)
- **Shift patterns**: no page above states that a named plant runs 3 shifts. Confirm per plant before using the
  3-shift payback row.
- **Pay of parts movers** at these plants: not found. The quote still uses the legal minimum and ASI averages.
- **Any contact person**: none named on purpose. Finding one is a separate job and needs Karthik's yes.
- The quotes from Autocar Professional, Inc42 and BW Retail World are news reports, not company filings.
- Sona Comstar quotes are from 2020 (and a 2024 repost that could not be opened).

## How the pitch would read (one line per buyer, not sent)
- Motherson: "You have 940 automation projects incl. AGVs; I built an AMR that takes VDA 5050 orders, so it slots
  into a mixed fleet."
- Delhivery: "You deploy AMRs against labour shortages; here is a costed one with the payback worked out per shift
  pattern."
- Uno Minda / Tata Electronics / Sona Comstar: "New plants ramping up: a simulated parts-mover with an honest
  payback model, so you can see where an AMR pays and where it does not."

## Open questions (for Karthik)
1. Keep Sona Comstar (old quotes) or swap in Dixon once a Dixon-specific quote is found?
2. Use the Sakar Robotics link to Uno Minda as a warm route, or keep outreach to robot makers only (job track)?
3. Is this brief for the job-offer track (show buyer awareness in interviews) or for a later sales track?

## Sources
- https://www.autocarpro.in/news/samvardhana-motherson-steps-up-robotics-ai-adoption-to-improve-efficiency-135773
- https://www.autocarpro.in/news/uno-minda-plans-rs-1750-crore-capex-as-fy27-expected-to-be-execution-heavy-132647?amp=1
- https://www.autocarpro.in/news/acma-identifies-labour-as-the-industrys-primary-long-term-headwind-133466
- https://www.autocarpro.in/interview/%e2%80%8bsona-comstar-sunjay-kapur-we-need-to-go-back-to-work-and-do-what-we-do-best-%e2%80%93manufacture-components-and-vehicles-56330?amp=1
- https://inc42.com/buzz/tata-to-double-headcount-to-40k-in-its-hosur-iphone-plant
- https://inc42.com/buzz/delhivery-q1-profit-sinks-65-yoy-to-%E2%82%B932-cr-despite-a-28-uptick-in-revenue/
- https://bwretailworld.com/logistics/delhivery-q1-profit-drops-65-cr-on-cost-pressures
- https://www.indiainfoline.com/company/dixon-technologies-india-ltd/management-discussions
