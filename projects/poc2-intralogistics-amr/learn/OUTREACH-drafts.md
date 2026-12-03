# Internship outreach drafts: 15 Indian robotics and factory-automation companies

**Draft, 2026-11-29, night Flow 2 (backlog Q17). Nothing is sent.** Karthik sends each one himself, after step 9
(repo link + video), and only the ones he picks. Every company comes from
`data/market/company-profiles-websites-careers-hiring.csv` in the main repo; products, cities and customers are from
that file's own columns (each sourced there). Careers pages were **opened today** (2026-11-29, 05:40-05:50 IST) with a
plain fetch, and the JavaScript-only pages in a browser; "seen today" quotes what the page said.

## Rules used (from `docs/research/offers-2026-11/B-portfolio-resume-github.md`, section 4)

- Length: "Emails that fell within the 50 to 125-word range achieved the highest response rates" (Boomerang, old study).
- No attachment in a first email: "Never use attachments in a first-touch cold email" (Mailpool).
- One link at most ("including a link in the first email cuts replies from Microsoft 365-hosted prospects in half",
  RocketSDR): each draft carries one `<repo link>`, which holds the video.
- Formula: a specific hook, one or two lines of proof, a low-friction ask.
- Honesty: every proof line says simulation, and none claims the robot has driven a mission (it has not; only the
  SLAM map ran live, see `learn/PORTFOLIO-draft.md`).

## NIT Trichy alumni route

`data/market/people-at-robotics-companies.csv` (191 people) holds **no** NIT Trichy alumni, and no school column, so
no alumnus is named below. The route per company is: LinkedIn search `"<company>" "NIT Trichy"` (or
"National Institute of Technology, Tiruchirappalli") from Karthik's own account, then a short note to that alumnus
before or instead of the cold email (memory: "use NIT Trichy alumni as the warm referral route"). Not searched tonight:
it needs his LinkedIn login and is an outward-facing step.

## The 15, at a glance

Fit = how close the product is to POC2 (A = mobile robots in factories or warehouses, B = factory automation where
integration and safety skills carry over, C = robot arms or humanoids, a stretch).

| # | Company | City | Fit | Careers page, seen today | Intern route |
|---|---|---|---|---|---|
| 1 | Ati Robotics (formerly Ati Motors) | Bengaluru | A | Two roles: Lab Technician (Bangalore, 2 years), Field Robotics Technician (Michigan City, 0-2 years); "Send Us Your Resume" for any role | Speculative; field role shows they hire 0-2 years |
| 2 | ANSCER Robotics | Bengaluru | A | "Currently we don't have any open jobs"; candidate portal to register | Speculative; register on the portal |
| 3 | GOAT Robotics | Coimbatore | A | One open role: Electrical Design Engineer | Speculative |
| 4 | Addverb | Noida | A | Many full-time roles (Automation Engineer, Animation & Simulation Engineer, DevOps ...); no intern posting | Speculative |
| 5 | Unbox Robotics | Pune | A | Culture page; no role list readable | Speculative |
| 6 | Hachidori Robotics | Bengaluru | A | One role: Sales Engineer | Speculative |
| 7 | Alphadroid | Noida | A | Page keywords include "Robotics Internship"; no posting readable | Possible |
| 8 | Peppermint Robotics | Mumbai | A | **"INTERNSHIPS We want to talk to you. If you've shipped something that runs in a physical space, whether a robot, a control system, or an IoT platform, we want to hear from you."** | **Open call for interns** |
| 9 | GreyOrange | Gurugram HQ | A | "82 openings found", first page senior (5-15 years), no intern | Speculative |
| 10 | Anzo Controls | Neemrana | B | Four full-time roles: Engineer - Robotics, Engineer - Controls, Robotics Engineer, Automation Engineer | Speculative; integrator, good field-role fit |
| 11 | ACE Robotics | Chennai | B | **"MBA & BE Freshers, EXPERIENCE 0-1 years, LOCATION Chennai"**; "Send your CV to our HR team and include the position title in your email subject" (hr@ address on the page) | **Freshers role open** |
| 12 | Systemantics | Bengaluru | C | Intern testimonials: "Systemantics is the best place to intern from if you are interested in Robotics" | Takes interns (no live posting seen) |
| 13 | CynLr | Bengaluru | C | **"Freshers or Internship"** is a role group on the careers page | **Intern track exists** |
| 14 | Perceptyne | Hyderabad | C | Many roles incl. **Field Application Engineer**, Robotics Research Engineer, Embedded Software Engineer; no intern posting | Speculative; field role fits |
| 15 | Mowito | Bengaluru | C | No careers page (`/careers` returned 404); website only | Speculative, to the founder |

Dropped tonight: **Svaya Robotics** (its website redirected to an "Account Suspended" page) and **Novus HiTech**
(no careers page, `/careers` 404, and too little in the dataset to tie a POC2 detail to).

## The emails

Subject lines are short and say what is inside. `<repo link>` is the one link (repo with the video at the top).
Word counts are of the body.

### 1. Ati Robotics: Sherpa AMRs in auto plants (Bosch, TVS, CEAT, Hyundai)
**To:** careers ("Send Us Your Resume") or the founder on LinkedIn. **Subject:** Factory AMR in simulation, asking about field internships

> Your careers page says the work happens "in real factories — not simulations". Mine is still a simulation, which is
> why I am writing. I built the software for a factory parts robot in ROS 2, tested but not yet driven: Nav2 with
> keepout and slow zones and a Collision Monitor,
> a pick-up -> drop-off -> dock mission, and a VDA 5050 link to a fleet dashboard. I also costed it for an Indian plant
> and found utilisation, not robot price, decides payback. I am a B.Tech ECE student at NIT Trichy. Would you take me
> as an intern on the field or integration side, to learn what breaks on a real floor? <repo link>

(113 words)

### 2. ANSCER Robotics: AMRs for material handling in factories
**To:** candidate portal (no open roles today) + a founder on LinkedIn. **Subject:** Intern request: ROS 2 factory AMR project

> ANSCER builds AMRs for material handling in factories, which is exactly what my project simulates. In ROS 2 and
> Gazebo I built a parts robot that maps the hall with SLAM (back within 4 cm after a full loop) and is set up to plan
> with Nav2 around keepout zones and dock on a charger; those parts pass tests without the simulator and drive next.
> I am a B.Tech ECE student at NIT Trichy. Your careers page has no openings today; if an internship opens, could I be
> considered? <repo link>

(91 words)

### 3. GOAT Robotics: GT 250 and GTX industrial AMRs, Coimbatore
**To:** careers page / founder on LinkedIn. **Subject:** Tamil Nadu student, factory AMR project, internship?

> GOAT's GTX AMRs move material inside factories; my ROS 2 project builds the same in simulation, tested but not yet
> driven: a machine-to-assembly-
> line mission with retries and auto-docking, Nav2 speed and keepout zones, and a Collision Monitor slow/stop layer.
> While building it I found and fixed a gap where recovery moves skipped the Collision Monitor. I am a B.Tech ECE
> student at NIT Trichy, a short trip from Coimbatore. Could I intern with your deployment or software team?
> <repo link>

(81 words)

### 4. Addverb: warehouse automation and intralogistics, Noida
**To:** careers.addverb.com / an engineering lead on LinkedIn. **Subject:** VDA 5050 fleet link project, internship request

> Addverb ties many robots into one intralogistics system, so the fleet side of my project may interest you. I built a
> VDA 5050 3.0.0 bridge between a fleet dashboard and a ROS 2 robot over MQTT; an end-to-end test sends a dashboard
> order through an in-memory broker to a Nav2 goal and checks every message against the official schemas. I am a B.Tech ECE
> student at NIT Trichy. Do you take interns in automation or simulation engineering? <repo link>

(79 words)

### 5. Unbox Robotics: UnboxSort, software-defined warehouse sorting, Pune
**To:** careers page / founder on LinkedIn. **Subject:** Robotics student, warehouse robot software, internship?

> UnboxSort is software-defined robotics, and the software is where I have spent my time. My ROS 2 warehouse robot
> keeps every setting checkable: mission retry rules come from a config file, quote inputs are refused if their cited
> source line does not hold the number, and 204 tests run without the simulator. I am a B.Tech ECE student at NIT
> Trichy. Could I intern on your robot software or testing team? <repo link>

(73 words)

### 6. Hachidori Robotics: AMRs, AGVs and vision-guided systems, Bengaluru
**To:** careers page / founder on LinkedIn. **Subject:** Intralogistics AMR project, internship request

> Hachidori delivers AMRs for intralogistics; I have been learning that work by building one in simulation. My ROS 2
> robot is built to carry parts from a machine to an assembly line, dock on its charger with the docking error logged
> in metres, and take jobs from a fleet dashboard; it passes its tests and drives next. I also sized the fleet and chargers for an Indian plant in rupees.
> I am a B.Tech ECE student at NIT Trichy. Would you consider me for an internship? <repo link>

(88 words)

### 7. Alphadroid: AMRs for Reliance, Apollo, Nestle; healthcare and retail
**To:** careers page ("Robotics Internship" appears only as a page keyword, no posting) / founder on LinkedIn. **Subject:** Robotics internship: AMR navigation and docking project

> Your AMRs work in hospitals and stores, where a robot must slow down near people and find its charger alone. My ROS 2
> project is built for both in simulation, tested but not yet driven: Nav2 speed zones, a Collision Monitor that slows and then stops the robot, and an
> auto-docking server with a measured docking error. I am a B.Tech ECE student at NIT Trichy. Are you taking robotics
> interns this season? <repo link>

(75 words)

### 8. Peppermint Robotics: autonomous cleaning robots (Mumbai airport)
**To:** the careers page's internship call. **Subject:** Internship: shipped a mobile robot stack (simulation)

> Your careers page asks for interns who have shipped something that runs in a physical space. Honestly, mine runs in
> a simulated one so far: a ROS 2 mobile robot that maps a hall with SLAM (back within 4 cm of its start) and is set
> up to navigate with Nav2 around keepout zones, slow and stop through a Collision Monitor, and dock on its charger;
> those parts pass tests and drive next. I am a B.Tech ECE student at NIT Trichy. I would like to intern on your navigation or
> field team. <repo link>

(95 words)

### 9. GreyOrange: GreyMatter fulfilment software, Gurugram
**To:** careers.greyorange.com / an engineering manager on LinkedIn. **Subject:** Student project: fleet orders to a ROS 2 robot

> GreyMatter orchestrates robots from software, and my project is a small, tested (not yet live) version of that link: a fleet dashboard
> sends VDA 5050 orders over MQTT, a bridge hands the robot one station at a time, and the robot reports its state
> every second, with a last will so the fleet knows when it drops off. I am a B.Tech ECE student at NIT Trichy. Do you
> have internships in robotics or fleet software? <repo link>

(78 words)

### 10. Anzo Controls: integrator, robots and AGVs from Neemrana
**To:** anzocontrols.com/jobs or an engineering lead. **Subject:** Automation internship: robot integration project

> Anzo builds and integrates robots, AGVs and conveyors, and integration is the part I want to learn. My ROS 2 project
> joins a simulated factory robot to a fleet dashboard (VDA 5050 over MQTT, run live) and to a cost model: it sizes robots and
> chargers for an Indian plant from the robot's measured speed and works out payback in rupees from the sourced
> minimum wage and assumed prices (three robots, two shifts at minimum wage: 1,830 months). I am a B.Tech ECE
> student at NIT Trichy. Could I intern with your robotics or controls engineers? <repo link>

(91 words)

### 11. ACE Robotics: indigenous 6-axis robots and turnkey cells, Chennai
**To:** the HR address on the careers page, subject naming the role as the page asks. **Subject:** MBA & BE Freshers: B.Tech ECE, robotics project

> Your careers page lists an opening for BE freshers in Chennai, working with customers on robot automation. I am a
> B.Tech ECE student at NIT Trichy and have been learning how automation is costed for Indian plants: my project sizes
> a robot fleet and works out payback in rupees from the sourced minimum wage, a marketplace list price and assumed costs, next to a ROS 2 factory robot in
> simulation. I would like to be considered for an internship or the freshers role. <repo link>

(85 words; graduation timing must match the role, check before sending)

### 12. Systemantics: ASYSTR cobots, Bengaluru
**To:** careers page / founder on LinkedIn. **Subject:** Internship request: robotics student, ROS 2 project

> Your interns write that they get hands-on time with a physical robot, which is the step I am missing. I have built a
> ROS 2 factory robot in simulation, with a tested mission state machine, safety zones and a fleet link, and I can
> explain each part from its diagram. I am a B.Tech ECE student at NIT Trichy. Could I join Systemantics as an intern
> and work on a real cobot? <repo link>

(74 words)

### 13. CynLr: visual object intelligence (CyRo), Bengaluru
**To:** the careers page's "Freshers or Internship" track. **Subject:** Freshers / internship track: robotics systems student

> I saw the "Freshers or Internship" track on your careers page. My background is the system around a robot rather
> than vision: a ROS 2 factory robot in simulation with SLAM, Nav2, a tested mission state machine and a VDA 5050 link
> to a fleet dashboard. I would like to learn how CyRo's perception fits into a factory line. I am a B.Tech ECE student
> at NIT Trichy. <repo link>

(70 words)

### 14. Perceptyne: industrial humanoids PR-34D and PR-9D, Hyderabad
**To:** careers page (Field Application Engineer listed) / founder on LinkedIn. **Subject:** Field application internship: robotics student

> You are hiring field application engineers, and field integration is the work I am preparing for. My ROS 2 project
> builds a robot's whole stack for a simulated factory, tested part by part, not yet driven end to end: mission,
> navigation, safety zones, docking, a fleet dashboard, and
> a rupee business case that shows when automation pays off on an Indian line. I am a B.Tech ECE student at NIT
> Trichy. Could I intern alongside your field team? <repo link>

(80 words)

### 15. Mowito: NeuralPick, physical AI for robot arms in manufacturing
**To:** the founder on LinkedIn (no careers page). **Subject:** Robotics internship: factory integration side

> Mowito teaches robot arms new picks from one demonstration, for an automotive and an electronics customer. Around such
> a robot there is always a cell to integrate; that is the side I have built so far: a ROS 2 factory robot in simulation
> with a tested mission, safety zones and a fleet link, plus a payback model for Indian plants. I am a B.Tech ECE
> student at NIT Trichy. Would you consider an intern for deployment work? <repo link>

(79 words)

## Before sending (checklist for Karthik)

1. Step 9 done: repo public, video at the top of the README (`learn/PORTFOLIO-draft.md`, section 2).
2. Replace `<repo link>`; send from his own address; no attachment.
3. Recheck the careers page the same day (roles change; tonight's lines are dated 2026-11-29).
4. NIT Trichy alumni search first for 1, 2, 3, 4, 8 and 9 (the A-fit companies with the most staff).
5. Follow up once after about a week (research file: Nick Singh, "Follow up 3 times").

## Accuracy pass (backlog Q19, 2026-11-29)

The rule above says no email claims the robot has driven; eight drafts broke it in present tense ("navigates",
"docks", "carries parts", "does the same in simulation"). Each claim was checked against the commits and a fresh test
run (see `learn/PORTFOLIO-draft.md`, its accuracy-pass section), and the careers quotes were refetched at about
06:00 IST with a plain fetch.

| Email | Was | Now |
|---|---|---|
| 1 Ati | "I built a factory parts robot in ROS 2:" | "I built the software for a factory parts robot in ROS 2, tested but not yet driven:" |
| 2 ANSCER | "plans with Nav2 ... and docks on a charger, with every step covered by tests" | "is set up to plan ... and dock ...; those parts pass tests without the simulator and drive next" (SLAM claim kept: it ran live) |
| 3 GOAT | "does the same in simulation" | "builds the same in simulation, tested but not yet driven" |
| 4 Addverb | "through a broker" | "through an in-memory broker" (the end-to-end test uses a fake one) |
| 6 Hachidori | "My ROS 2 robot carries parts ..., docks ..., takes jobs" | "is built to carry ..., dock ..., take jobs ...; it passes its tests and drives next" |
| 7 Alphadroid | To line: page "lists Robotics Internship among its topics"; body "does both in simulation" | "appears only as a page keyword, no posting" (it is a meta keyword, refetched); "is built for both in simulation, tested but not yet driven" |
| 8 Peppermint | "closing the loop within 4 cm", "navigates ..., slows and stops ..., docks" | "back within 4 cm of its start", "is set up to navigate, slow and stop, and dock; those parts pass tests and drive next" |
| 9 GreyOrange | "a small version of that link" | "a small, tested (not yet live) version" |
| 10 Anzo | "from sourced inputs"; fleet link with no status | "from the sourced minimum wage and assumed prices (two robots ...)"; "(tested, not yet live)": 33 of 39 quote inputs are assumed |
| 11 ACE | "from sourced wage and price figures" | "from the sourced minimum wage, a marketplace list price and assumed costs" |
| 14 Perceptyne | "puts a robot into a simulated factory end to end" | "builds a robot's whole stack for a simulated factory, tested part by part, not yet driven end to end" |

Word counts recounted (70-113, all inside the 50-125 rule). Emails 5, 12, 13 and 15 checked and unchanged.

Careers quotes refetched: Ati "in real factories — not simulations" and "Send Us Your Resume", Peppermint's internship
call, and Systemantics' two intern quotes all still on the page. Not reconfirmed with a plain fetch, because those
pages load by JavaScript: Ati's two role names and CynLr's "Freshers or Internship" group (seen in a browser for Q17).
ANSCER, GOAT, Addverb, Unbox, Hachidori, GreyOrange, Anzo, ACE and Perceptyne were not refetched; recheck all on the
day of sending (checklist item 3).

## Open questions

- Send all 15 at once, or the 5 strongest fits first (1, 2, 3, 8, 11) and learn from the replies?
- ACE's freshers role: is Karthik's graduation date inside their "0-1 years" window?
