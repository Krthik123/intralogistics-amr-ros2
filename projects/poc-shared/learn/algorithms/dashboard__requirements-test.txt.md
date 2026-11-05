# Algorithm card: dashboard/requirements-test.txt

## 1. Purpose

Adds the test tools on top of the runtime pins, so the schema and dashboard tests can run on any PC.

## 2. Inputs and outputs

- Input: `pip install -r requirements-test.txt` inside the venv.
- Output: jsonschema (checks messages against the official schemas), httpx2 (the HTTP client FastAPI's TestClient uses), pytest.

## 3. Algorithm

1. Include the runtime file with `-r requirements.txt`, so one install gives the app and the tests. `dashboard/requirements.txt:fastapi`
2. Pin jsonschema 4.26.0: the validator that checks every built message against the official 3.0.0 schemas. `tests/test_vda5050_schema.py:validator_for`
3. Pin httpx2 2.16.0: Starlette warns that the old httpx package is replaced by httpx2 for TestClient. `tests/test_dashboard.py:client`
4. Pin pytest 9.2.0: runs both test files. `tests/test_dashboard.py:test_index_page_is_served`

## 4. Parameters and decisions

- Versions checked on 2026-11-05 (pip index). Coder's choice.

## 5. What breaks

- httpx 0.28 instead of httpx2: the TestClient works but prints a deprecation warning.
- jsonschema older than 4.18: the 2020-12 draft is not known and the schema check fails.

## 6. Diagram

```mermaid
flowchart LR
    A[requirements-test.txt] --> B[includes requirements.txt]
    A --> C[jsonschema]
    A --> D[httpx2]
    A --> E[pytest]
```
