# Algorithm card: tests/data/vda5050-3.0.0 (the four official schema files)

## 1. Purpose

Keeps the official VDA 5050 3.0.0 JSON schemas next to the tests, unchanged, so the message tests check against the real specification and not against a copy someone typed.

## 2. Inputs and outputs

- Input: the four files `order.schema`, `instantActions.schema`, `state.schema`, `connection.schema`, copied from the tag 3.0.0 of github.com/VDA5050/VDA5050 (folder `json_schemas`). The tag was checked on 2026-11-05.
- Output: read by `tests/test_vda5050_schema.py` and `tests/test_dashboard.py`.

## 3. Algorithm

1. Download each file from the tag, not from the `main` branch, so the content cannot change under the tests. The download is a plain HTTPS GET of the raw file. `tests/test_vda5050_schema.py:load_official`
2. Keep each file byte for byte as published; the test loader repairs the one trailing comma in memory. `tests/test_vda5050_schema.py:load_official`
3. Each schema declares the 2020-12 draft of JSON Schema in its `$schema` line; the validator is chosen from that line. `tests/test_vda5050_schema.py:validator_for`
4. Read the required lists from these files in the tests, so the bridge's constants must match them. `tests/test_vda5050_schema.py:test_mandatory_fields_match_the_official_schemas`

## 4. Parameters and decisions

- Tag 3.0.0 is the version the plan names; not a Karthik decision. Upgrading the spec means a new folder, not an edit here.
- Known differences from the plan (checked against these files): state has `activeEmergencyStop` (not `eStop`), `mobileRobotPosition` (not `agvPosition`), connectionState values HIBERNATING and CONNECTION_BROKEN, instantActions blockingType NONE only, and edges have no startNodeId or endNodeId in 3.0.0.

## 5. What breaks

- A file edited by hand: the tests pass against the edited rule, which is no longer the spec. Re-download instead.
- Downloaded from `main`: a future change can break the tests with no code change.
- The trailing comma in order.schema left unhandled: every order test fails to load the schema, which is loud, not silent.
- Schemas missing from the folder: the test fails at file open with the file name.

## 6. Diagram

```mermaid
flowchart LR
    A[GitHub tag 3.0.0] -->|download| B[tests/data/vda5050-3.0.0]
    B --> C[load_official]
    C --> D[validator]
    D --> E[bridge message tests]
```
