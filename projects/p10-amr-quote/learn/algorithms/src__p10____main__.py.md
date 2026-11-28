# Algorithm card: src/p10/__main__.py

## 1. Purpose

The command line: `python3 -m p10 quote` turns a floor file and a decisions file into a quote; `python3 -m p10 world` turns a floor file into a Gazebo world. It decides the exit status a shell script can read.

## 2. Inputs and outputs

- Inputs: a floor file path (JSON, see `contracts/p10_types.py` `FLOOR_FILE_FORMAT`), a decisions file path (YAML), an output folder, optional `--seed` (integer).
- Outputs: lines on stdout (`refused: <key> is empty`, the search table, `wrote <path>`), messages on stderr (`error: ...`), and an exit status: 0 success, 1 a decisions, floor or file error, 2 refused.

## 3. Algorithm

1. Read the decisions file. A bad value or a missing key stops with status 1 and the key named. `src/p10/__main__.py:_cmd_quote`
2. Apply a `--seed` override to the simulation seed only. `src/p10/__main__.py:_cmd_quote`
3. If any rupee value is still empty, print one `refused:` line per empty key and stop with status 2. This runs before the floor is read, so a refusal never needs the simulator. `src/p10/__main__.py:_cmd_quote`
4. Load the floor, run the fleet search, print the search table, and price the smallest fleet that meets the target (C1 and C2 functions). `src/p10/__main__.py:_cmd_quote`
5. Build the report and write both files, printing one `wrote` line for each. `src/p10/__main__.py:_cmd_quote`
6. For `world`: load the floor and write the Gazebo SDF text to the given file. `src/p10/__main__.py:_cmd_world`
7. Read the sub-command from the command line and call it; the `main` function returns the status for `sys.exit`. `src/p10/__main__.py:main`

## 4. Parameters and decisions

- Exit codes 0, 1, 2: Decision from SPEC.md section 3 (refusal is status 2, a demo must show it).
- The "demo" name rule for example inputs: see the quote card. Coder choice.
- Imports of the C1 and C2 modules happen inside the functions, so the refusal works before those modules are loaded. Coder choice.

## 5. What breaks

- A refusal printed with status 0: a script would treat an empty quote as a success. The refusal returns 2 and the test checks it.
- The search table printed after the refusal: none is printed; the refusal stops first, so no number reaches the screen.
- A floor error printed as a traceback: the buyer gets no clear message. Step 4 turns the error into status 1 with the message.

## 6. Diagram

```mermaid
flowchart TD
    A[argv] --> B{sub-command}
    B -->|quote| C[read decisions]
    C -->|bad| X1[status 1]
    C --> D{rupee empty?}
    D -->|yes| X2[refused, status 2]
    D -->|no| E[floor, search, cost]
    E --> F[write files]
    B -->|world| G[floor to SDF]
```
