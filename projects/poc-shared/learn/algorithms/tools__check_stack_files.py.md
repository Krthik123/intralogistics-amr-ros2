# Algorithm card: tools/check_stack_files.py

## 1. Purpose

Catch shared-stack mistakes before a container starts: a service missing from the compose file, a port published on all network interfaces, or a broker with no explicit listener. It runs in under a second with no Docker.

## 2. Inputs and outputs

- Input: `docker-compose.yml` (YAML) and `mosquitto/mosquitto.conf` (text), both in `projects/poc-shared`.
- Output: a line `stack files OK` and exit 0, or a `FAIL` line per problem and exit 1.
- Units: none.

## 3. Algorithm

1. Read the compose file as YAML into a nested dictionary (services, each with its settings). `tools/check_stack_files.py:check_compose`
2. Compare the set of service names with the three required ones (`broker`, `amr`, `dashboard`). A missing name is a problem; an extra name is not. `tools/check_stack_files.py:check_compose`
3. For every `ports` entry of every service, check the text starts with `127.0.0.1:`. A bare `1883:1883` would publish on all interfaces. `tools/check_stack_files.py:check_compose`
4. Read the Mosquitto config line by line, strip spaces, and look for the exact line `listener 1883`. A missing line means no listener is declared. `tools/check_stack_files.py:check_mosquitto`
5. Run both checks and combine the problems into one list; the exit code is 1 when the list is not empty. `tools/check_stack_files.py:main`

## 4. Parameters and decisions

- Required service names and the loopback prefix: copied from the card for the compose file; change them together.
- No Karthik decision lives here.

## 5. What breaks

- A service renamed in the compose file but not here: the check fails although the stack works. Update the required set with the rename.
- A port written with a different host address (for example `localhost:`): the check reports it, which is correct but worth a look.
- The check passes but the broker still fails: the check reads text, not the running broker. `docker compose up broker` and `docker compose logs broker` show the real state.

## 6. Diagram

```mermaid
flowchart LR
    A[docker-compose.yml] --> B[check services present]
    A --> C[check ports on 127.0.0.1]
    D[mosquitto.conf] --> E[check listener 1883]
    B --> F[exit 0 or FAIL lines]
    C --> F
    E --> F
```
