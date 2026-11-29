# Step 7 break-it labs: the factory quote

**Written 2026-11-29 by night Flow 2 (Q15). Plain Python, no simulator, no Docker.** Unlike the other sheets,
every "what you will see" below was **run on the PC** on scratch copies of the inputs (2026-11-29); the real
`quote/factory_inputs.yaml` and `quote/factory-quote.md` were not touched, and `python3 tools/factory_quote.py --check`
still answered `up to date` afterwards.

Words. **Capex** = the one-time price of the robots and chargers. **Payback** = months of net saving needed to
earn the capex back. **p10** = the fleet simulator project that finds how many robots meet the target. **p06x** = the
charger planner. **Source** = where an input number comes from: a `<file>:<line>` the tool checks, or `assumed: ...`.

## Set up (every lab)

Run from `projects/poc2-intralogistics-amr/`. There is no ROS here; the two isolation values are still set so every
lab command in `learn/labs/` has the same shape.

```bash
export ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo
LAB=$(mktemp -d)          # a fresh scratch folder; nothing in it is ever deleted by these labs
# lab_inputs SECTION KEY VALUE [assumed]: copy the inputs with one value changed (and its source marked assumed)
lab_inputs() {
  ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION python3 - "$LAB/in.yaml" "$@" <<'EOF'
import sys, yaml
out, section, key, value = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
d = yaml.safe_load(open("quote/factory_inputs.yaml", encoding="utf-8"))
d[section][key]["value"] = value
if len(sys.argv) > 5 and sys.argv[5] == "assumed":
    d[section][key]["source"] = "assumed: break-it lab"
yaml.safe_dump(d, open(out, "w", encoding="utf-8"), sort_keys=False)
print("changed", section, key, "to", value)
EOF
}
lab_quote() {
  ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION python3 tools/factory_quote.py --inputs "$LAB/in.yaml" --out "$LAB/quote.md" \
    && sed -n '/^| Robots needed/,/Payback/p' "$LAB/quote.md"
}
```

The real answer, to compare with (`quote/factory-quote.md`): **2 robots, 1 charger, ₹51,50,000 capex,
net saving ₹2,50,160 a year, payback 247.0 months.**

---

## Lab 7.1 The factory gets busier (3x and 10x the part moves)

**Break:** `lab_inputs site orders_per_hour 120 && lab_quote`, then `lab_inputs site orders_per_hour 400 && lab_quote`.

(`orders_per_hour` is already `assumed`, so no source change is needed.)

**What you will see (run 2026-11-29):**

| Part moves per hour | Robots | Chargers | Labour saving / year | Payback |
|---|---|---|---|---|
| 40 (real inputs) | 2 | 1 (scheduled charging, 0.00 % lost) | ₹6,50,160 | 247.0 months |
| 120 | 3 | 1 (threshold charging, 0.14 % lost) | ₹19,50,480 | 68.0 months |
| 400 | **10** | 2 (opportunity charging, 1.02 % lost) | ₹65,01,600 | 67.4 months |

Two lessons. First, the robot count grows slower than the work (3x the moves needs 1.5x the robots), because two
robots at 40 moves an hour are mostly idle: that idle time is what makes the base payback so long. Second, 400 moves
needs exactly 10 robots, which is `fleet_search.max_robots` (`factory_inputs.yaml` 113-116): one more step up and the
tool stops: at 450 moves an hour (run 2026-11-29) it prints
`error: no fleet of up to 10 robots meets the target; raise fleet_search.max_robots`. It refuses instead of quoting
a fleet that cannot do the job.

**Restore:** nothing; the real inputs were never changed.

**Lines that explain it:** `tools/factory_quote.py` 311-315:

```python
    rows = search(graph, site, decisions)
    meeting = [row for row in rows if row.meets_target]
    if not meeting:
        raise InputError(f"no fleet of up to {decisions.sim.max_robots} robots meets the target; raise fleet_search.max_robots")
    chosen = min(meeting, key=lambda row: row.robots)
```

and 250-252: busier robots leave less slack for charging, so p06x moves from scheduled to threshold to opportunity
charging and finally asks for a second charger.

---

## Lab 7.2 Change a sourced number but not its source (robot speed)

**Break:** `lab_inputs robot speed_m_per_s 0.25 && lab_quote`.

**What you will see (run 2026-11-29):** no page. The tool stops with

```
error: robot.speed_m_per_s: ros2_ws/src/amr_bringup/config/nav2_params.yaml:170 does not contain the value 0.25
```

Now mark the new value as an assumption: `lab_inputs robot speed_m_per_s 0.25 assumed && lab_quote`. The page is
written, its banner says **34 of 39 inputs are assumed** (was 33), and the answer is unchanged: 2 robots, 1 charger,
247.0 months. At 40 moves an hour even a half-speed fleet of two keeps up.

**Restore:** nothing to undo.

**Lines that explain it:** `tools/factory_quote.py` 118-125 (a number's first cited line must hold it, as a whole
token) and `quote/factory_inputs.yaml` 59-62: `speed_m_per_s` cites `nav2_params.yaml:170`, the velocity smoother's
top speed, "a configured limit, not a measured average speed". Lesson: a quote number cannot quietly drift away from
the robot it claims to describe; to change it you must say it is now an assumption, and the page counts it.

---

## Lab 7.3 Change the wage (the business case refuses)

**Break:** `lab_inputs labour operator_wage_inr_per_hour 185 assumed && lab_quote`.

**What you will see (run 2026-11-29):** no page. The tool stops with

```
error: the business case base (2 shifts, 6 days, legal minimum, list price) differs from the quote inputs; change scenarios.yaml or tools/business_case.py:BASE together with factory_inputs.yaml
```

The quote alone would have built: the refusal comes from the "When an AMR pays off" section, whose every row is
"the base quote with one change". With the wage moved, the base row and the quote above it would disagree on the
same page.

**Restore:** nothing to undo. To study a higher wage the right way, read the existing `ASI upper` column of the
payback table in `quote/factory-quote.md` (that scenario is already a full run with the wage changed).

**Lines that explain it:** `tools/business_case.py` 378-382:

```python
    # Every row is "the base quote with one change", so the base must BE the quote on the page.
    quote = fq.build_quote(entries)
    if case.get().payback_months != quote.payback_months:
        raise fq.InputError(
            "the business case base (2 shifts, 6 days, legal minimum, list price) differs from the quote inputs; "
```

and `quote/factory_inputs.yaml` 77-80 (the wage, sourced to `quote/sources.md:8`, the central minimum wage).
