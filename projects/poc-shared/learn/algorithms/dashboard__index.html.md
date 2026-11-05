# Algorithm card: dashboard/index.html

## 1. Purpose

The one page of the dashboard: shows the robot state, the POC1 state, the metrics and the links to the tools, and has two forms that send orders.

## 2. Inputs and outputs

- Input: JSON from `GET /api/status`, `GET /api/metrics` and `GET /api/config` (see `dashboard/app.py`).
- Input from the user: an order in plain words (up to 300 characters), and stations written as lines of `x,y,theta` (metres and radians).
- Output: `POST /api/orders` and `POST /api/amr/orders` bodies; the result is shown as text.
- Refresh: every 2 seconds.

## 3. Algorithm

1. Load the config first and fill the Foxglove and rerun links from it, so the links always match decisions.yaml. `dashboard/app.py:create_app`
2. Every two seconds, read the status and draw the robot rows: the connection plus each chosen field. Missing values show as "none", not as zero. `dashboard/app.py:create_app`, `dashboard/app.py:summarize_robot`
3. Draw the POC1 state rows from the latest omnisort state message (status, order, sub-task, retries). `dashboard/app.py:create_app`
4. Read the metrics and draw one row per source; rates are shown as percentages (a 0.9 becomes 90 %). `dashboard/app.py:create_app`
5. On the POC1 form, send the text as `{"text": ...}` and show the server's answer or the reason it was refused. `dashboard/app.py:create_app`
6. On the AMR form, parse each non-empty line into x, y and theta (theta defaults to 0), and send the list. `dashboard/app.py:create_app`
7. Write every server value with textContent, never innerHTML, so an order text containing HTML cannot run as a script. This is the page's only defence and it is the one that matters.
8. Show the broker as connected (green) or not connected (red), so a silent stall is visible. `dashboard/app.py:create_app`

## 4. Parameters and decisions

- Refresh 2000 ms: coder's choice; faster loads the server, slower hides changes.
- Default station text "2.0,1.0,0" and "5.0,1.0,0" and default order text: examples only.
- Colours follow the system light or dark setting, with a light and a dark token set.

## 5. What breaks

- innerHTML used for server values: an order text with a script tag runs in the page. Keep textContent.
- A line in the station box with a comma missing: theta becomes 0 by default, and the robot visits the station with the wrong heading without an error.
- Refresh interval too short: the server answers every request; the page can flicker.
- No "not connected" state: the page would show old values as if live.

## 6. Diagram

```mermaid
flowchart LR
    A[Page load] --> B[GET config]
    B --> C[set links]
    D[timer 2 s] --> E[GET status and metrics]
    E --> F[draw rows with textContent]
    G[POC1 form] --> H[POST orders]
    I[AMR form] --> J[POST amr orders]
```
