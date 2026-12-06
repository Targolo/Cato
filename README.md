# Cato - Epoch services monorepo

> Work in progress. Sections marked _TODO_ are filled in as each part of the assignment lands.

## Prerequisites

Only Docker, `make` and `uv` are needed on the host. Java is **not** required locally: every Java
build, test and format step runs inside a Gradle container.

| Tool | Version used | Why |
| --- | --- | --- |
| Docker (with the `docker compose` plugin) | Docker 29.x, Compose 5.x | Builds and runs both services, runs Java tooling |
| GNU Make | 3.81+ | Single entry point for all commands |
| [uv](https://docs.astral.sh/uv/) | 0.13+ | Python toolchain for the epoch service (installs Python 3.13 itself) |

Docker images used:

| Image | Used for |
| --- | --- |
| `python:3.13-slim` | epoch-service runtime |
| `gradle:8.14-jdk21` | now-time-service build, tests and formatting |
| `eclipse-temurin:21-jre` | now-time-service runtime |
| `registry:2` | Local registry used to simulate image publishing in CI |

## Repository structure

```
services/
  epoch-service/          Service A - Python (FastAPI): POST /epoch
    config.yaml           Default configuration (host, port, endpoint paths)
    epoch_service/        Application code (config.py, app.py, __main__.py)
    tests/                Unit tests (pytest)
```

## Epoch service (service A)

Converts an ISO-8601 date with a timezone into a Unix epoch, in whole seconds.

```http
POST /epoch
Content-Type: application/json

{"date": "2026-06-15T10:00:00Z"}
```

```json
{"epoch": 1781517600}
```

| Status | When | Body |
| --- | --- | --- |
| 200 | Valid request | `{"epoch": <int>}` |
| 400 | Body is not JSON, `date` is missing / not a string / not ISO-8601 / has no timezone | `{"error": "<message>"}` |
| 404 | Unknown path | `{"error": "Not Found"}` |
| 405 | Wrong method, e.g. `GET /epoch` | `{"error": "Method Not Allowed"}` |
| 415 | `Content-Type` is not `application/json` | `{"error": "<message>"}` |

`GET /health` returns `{"status": "ok"}`.

### Configuration

Defaults live in `services/epoch-service/config.yaml`. Each value can be overridden by an
environment variable:

| Setting | Default | Environment variable |
| --- | --- | --- |
| Config file | `config.yaml` | `EPOCH_SERVICE_CONFIG` |
| Listen host | `0.0.0.0` | `EPOCH_SERVICE_HOST` |
| Listen port | `8081` | `EPOCH_SERVICE_PORT` |
| Epoch endpoint | `/epoch` | `EPOCH_SERVICE_EPOCH_PATH` |
| Health endpoint | `/health` | `EPOCH_SERVICE_HEALTH_PATH` |

## Running the services

### Epoch service, locally

```bash
cd services/epoch-service
uv sync                          # creates .venv with Python 3.13 and the dependencies
uv run python -m epoch_service   # listens on http://localhost:8081

curl -X POST http://localhost:8081/epoch \
  -H 'Content-Type: application/json' \
  -d '{"date": "2026-06-15T10:00:00Z"}'
```

## Running the tests

```bash
cd services/epoch-service
uv run pytest               # unit tests
uv run ruff format --check  # formatting
```

## Running the CI pipeline locally

_TODO_

## Design decisions

- **Formatting.** The CI verifies formatting for every service:
  - epoch-service (Python): `ruff format --check`.
  - now-time-service (Java): [Spotless](https://github.com/diffplug/spotless) 8.12.0 with
    google-java-format 2.0.0, run as `gradle spotlessCheck`. Spotless lives in the Gradle build
    so the same check runs locally and in CI. The imported code was reformatted once, in a
    separate commit, so the diff against the original repository stays readable.

- **Epoch service in Python with FastAPI.** Small, readable, and comes with a test client.
  The request body is parsed by hand rather than by a Pydantic model so that every failure
  gets an explicit status code and message (FastAPI's default is a generic 422).
- **Dates are parsed with `datetime.fromisoformat`** (Python standard library). It accepts
  `Z`, numeric offsets and fractional seconds of any precision. now-time-service sends
  `Instant.now()`, which has sub-second precision.
- **Dates without a timezone are rejected (400).** Such a date does not identify one instant,
  so the service refuses to guess rather than silently assume UTC.
- **The epoch is rounded down to the second**, also for dates before 1970.
- **Default port 8081**, the port now-time-service expects for the epoch service.
- **`GET /health`** endpoint, used by container health checks.

_More to come._
