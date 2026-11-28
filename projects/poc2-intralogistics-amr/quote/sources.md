# Factory quote: sourced Indian figures (one per line)

Read 2026-11-29 by night Flow 2 (round 3, job 10). `quote/factory_inputs.yaml` cites these lines as `quote/sources.md:<line>`; the quote tool checks the cited line holds the number, so keep each figure on its own line. **Official** = the government body or the maker itself. **Second-hand** = a copy hosted by someone else, a marketplace listing, or a search-result snippet.

## Used by the quote

capex_per_amr_inr 2500000 | Virya AMR 10 (1 t towing AMR, made in Bengaluru), seller's own listing: "Material Handling Robot AMR 10 at ₹ 2500000 | Bengaluru" and "Brand Virya Country of Origin Made in India" | https://m.indiamart.com/proddetail/material-handling-robot-amr-10-2855814814362.html | SECOND-HAND: a marketplace list price ("Get Latest Price"), not a quote; taxes, installation and fleet software not stated
operator_wage_inr_per_hour 105 | = 840 rupees per day / 8 hours. Central-sphere minimum wage, scheduled employment 5 "Loading/unloading covers ... godowns, warehouses and similar employments", unskilled, Area A: basic 523 + VDA 317 = 840 per day, "with effect from 1 October 2026" | https://www.staffnews.in/wp-content/uploads/2026/10/Minimum-Wages-VDA-order-October-2026.pdf | SECOND-HAND host (staffnews.in copy of the consolidated central VDA table, original order not opened). A LEGAL FLOOR: real factory pay is higher, and private factories follow their state's minimum wage, not the central sphere
overhead_factor 1.29 | = 1 + 0.12 EPF + 0.005 EDLI + 0.0325 ESI + 0.05 leave + 0.0833 bonus, rounded (parts on lines 14-18)
shift_hours_per_day 8 | Occupational Safety, Health and Working Conditions Code 2020, section 25(1): "No worker shall be required or allowed to work, in any establishment or class of establishment for more than— (a) eight hours in a day" | https://prsindia.org/files/bills_acts/bills_parliament/2020/Occupational%20Safety,%20Health%20And%20Working%20Conditions%20Code,%202020.pdf | SECOND-HAND host (PRS India copy of the bill as passed; enacted as Act 37 of 2020, in force from 21 November 2025 per the labour ministry notification reported by PRS and Taxmann, not opened)

## Parts of the overhead factor (line 9)

- EPF employer 0.12 and EDLI 0.005: EPFO FAQ, "The employer also pays 12% of pay out of which 8.33% of pay is diverted to Pension Fund and the rest 3.67% is diverted to EPF." and "An employer also pays 0.5% of Pay in EDLI Scheme." | epfindia.gov.in FAQ | SECOND-HAND: quoted from a search-result snippet; the FAQ page returned 404 when opened
- ESI employer 0.0325: "the employee's contribution rate (w.e.f. 01.07.2019) is 0.75% of the wages and that of employer's is 3.25% of the wages paid/payable" | https://esic.gov.in/contribution | OFFICIAL, opened 2026-11-29
- Paid leave 0.05: OSH Code 2020 section 32: a worker "shall be entitled for one-day leave for every twenty days of his work" (1/20 = 0.05) | PRS copy above | SECOND-HAND host
- Bonus 0.0833: the statutory minimum bonus of 8.33 % of wages (Payment of Bonus Act 1965, now the Code on Wages 2019) | SECOND-HAND: from memory of the Act, not opened tonight; check before using the quote
- EPF is charged on basic + DA only, and ESI applies only up to 21,000 rupees a month (ESIC rule, not opened), so 1.29 is an upper estimate for a minimum-wage worker

## Read but not used (no matching input, or not a sourced number)

- Working days: OSH Code section 26(1): "No worker shall be allowed to work in an establishment for more than six days in any one week" gives at most 52 x 6 = 312 days; holidays are not counted, so `working_days_per_year` 300 stays assumed
- AMR battery: the same Virya listing gives "Battery Voltage 24V Battery Capacity (Li-ion) 300 Ah" (7,200 Wh) and "Charge Time 5 hr". Not used: POC2's battery inputs describe a small TurtleBot-size robot (600 Wh) moving bins, and mixing a 1 t tug's battery with it would be wrong
- Other Indian AMR listings seen in a search snippet (not opened): 15 to 30 lakh rupees per unit
- Electricity tariff: the quote has no electricity input (running cost = service share of capex only), so none was looked up
- Charger price: no seller or maker price found tonight; `charger_capex_inr` stays assumed
