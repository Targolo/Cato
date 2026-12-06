# Technical documentation

Details behind the [README](../README.md): how each piece works and why it was built this way.

- [Architecture](#architecture)
- [epoch-service](#epoch-service)
- [now-time-service](#now-time-service)
- [Local environment](#local-environment)
- [Tests](#tests)
- [CI pipeline](#ci-pipeline)
- [Assumptions](#assumptions)
- [Design decisions](#design-decisions)
- [Known limitations and next steps](#known-limitations-and-next-steps)

## Architecture

```
            GET /now                     POST /epoch {"date": ...}
  client ------------> now-time-service ---------------------------> epoch-service
         <------------   (Java, :8080)  <---------------------------   (Python, :8081)
  {"message": "now is N"}                       {"epoch": N}
```

now-time-service takes the current time, asks epoch-service to convert it, and wraps the
result in a message. Both run as containers on one Docker Compose network.

## epoch-service

Python 3.13, [FastAPI](https://fastapi.tiangolo.com/) served by uvicorn. Code in
`services/epoch-service/epoch_service/`: `config.py` (configuration), `app.py` (HTTP API),
`__main__.py` (entry point: `python -m epoch_service`).

### API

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

Defaults live in `services/epoch-service/config.yaml`; each value can be overridden by an
environment variable.

| Setting | Default | Environment variable |
| --- | --- | --- |
| Config file | `config.yaml` | `EPOCH_SERVICE_CONFIG` |
| Listen host | `0.0.0.0` | `EPOCH_SERVICE_HOST` |
| Listen port | `8081` | `EPOCH_SERVICE_PORT` |
| Epoch endpoint | `/epoch` | `EPOCH_SERVICE_EPOCH_PATH` |
| Health endpoint | `/health` | `EPOCH_SERVICE_HEALTH_PATH` |

### Running it alone, without Docker

```bash
cd services/epoch-service
uv sync                          # creates .venv with Python 3.13 and the dependencies
uv run python -m epoch_service   # listens on http://localhost:8081
```

## now-time-service

Java 21, Spring Boot, built with Gradle. Imported as-is from
[roniadmon/Cato-Networks-Devops-Apps-Home-Assignment](https://github.com/roniadmon/Cato-Networks-Devops-Apps-Home-Assignment)
at commit `ee62f41`, then only reformatted. Its original documentation is in
[services/now-time-service/README.md](../services/now-time-service/README.md). Its scripts
(`run-local.sh`, a mock epoch server) are kept but not used: Compose runs it against the real
epoch-service. It reads the epoch-service URL from `EPOCH_BASEURL`.

## Local environment

`make up` runs `docker compose up -d --build --wait`:

1. Builds both images (cached after the first run).
2. Starts epoch-service; its health check polls `/health`.
3. Starts now-time-service only once epoch-service is healthy (`depends_on: service_healthy`).
4. now-time-service is healthy once `GET /now` succeeds, which proves the call to
   epoch-service works.
5. `--wait` returns only when both are healthy.

| Service | From the host | Inside the Compose network |
| --- | --- | --- |
| epoch-service | `http://localhost:8081` | `http://epoch-service:8081` |
| now-time-service | `http://localhost:8080` | `http://now-time-service:8080` |

Service-to-service communication relies on Compose's built-in DNS: `compose.yaml` sets
`EPOCH_BASEURL=http://epoch-service:8081` for now-time-service. Ports are published on
`127.0.0.1` only.

Docker images used:

| Image | Used for |
| --- | --- |
| `python:3.13-slim` | epoch-service runtime |
| `ghcr.io/astral-sh/uv:0.13` | Provides the `uv` binary in the epoch-service image |
| `gradle:8.14-jdk21` | now-time-service build, tests and formatting (also on the host, via `make`) |
| `eclipse-temurin:21-jre` | now-time-service runtime |
| `registry:2` | Local registry used to simulate image publishing |

## Tests

| Command | What | How |
| --- | --- | --- |
| `make test-epoch` | epoch-service unit tests | pytest, FastAPI's in-process test client |
| `make test-now` | now-time-service unit tests | `gradle test` in the `gradle:8.14-jdk21` container |
| `make it` | Integration tests | `make up`, pytest on `tests/integration/`, `make down` |
| `make fmt-check` | Formatting of everything | ruff (Python), Spotless with google-java-format (Java) |

The integration tests (`tests/integration/`, Python standard library only) run against the
real containers:

- **`GET /now` returns the current epoch.** now-time-service does not compute the epoch
  itself, so a value within 5 seconds of the test's own clock proves that the call to
  epoch-service went through and returned the right result. Checking only the message format
  would also pass against a mock.
- **The epoch-service container answers the assignment's example** (`1781517600`), which
  checks the image, not only the code.

`make it` always stops the services, and prints their logs when a test fails. The URLs can be
overridden with `NOW_TIME_SERVICE_URL` and `EPOCH_SERVICE_URL`.

## CI pipeline

`.github/workflows/ci.yml`, on GitHub Actions. It only calls `make` targets.

```
changes -> service (epoch, now) -> integration -> publish (epoch, now)
                                                   main only
```

| Job | Runs on | Does |
| --- | --- | --- |
| `changes` | PR, main | [dorny/paths-filter](https://github.com/dorny/paths-filter) lists the affected services |
| `service` | PR, main | One parallel run per affected service: `make ci-epoch` / `make ci-now` = format check, unit tests, image build |
| `integration` | PR, main | `make fmt-check-it it`: both services in Compose, integration tests |
| `publish` | main only | One run per affected service: `make publish-<service>` = tag and push to a simulated registry |

**Affected services.** A service is affected when a file under `services/<service>/` changed,
or a shared file that drives every build: `Makefile`, the workflow, `tests/integration/`.
A documentation-only change runs no service job.

**Image tags.** `sha-<short commit>` (immutable, traces the image to its commit) and `latest`
(moving pointer to the newest build of `main`).

**Simulated publishing.** `make publish-*` starts Docker's open-source registry (`registry:2`)
on `localhost:5050` and pushes both tags to it: a real `docker push`, to a throwaway registry.
The job summary lists the pushed images. A real registry (GHCR, ECR, Docker Hub) would only
need a login step and a different `REGISTRY` value.

**Running it locally.** Not required by the assignment, so there is no
[act](https://github.com/nektos/act) setup. Every job is a `make` command:

```bash
make ci-epoch ci-now                      # service jobs
make fmt-check-it it                      # integration job
make publish                              # publish job
curl http://localhost:5050/v2/_catalog    # what was pushed
```

## Assumptions

- **Dates must carry a timezone** (`Z` or an offset). A date without one does not identify a
  single instant, so it is rejected with 400 rather than assumed to be UTC.
- **The epoch is in whole seconds, rounded down** (also before 1970: `1969-12-31T23:59:59.5Z`
  gives `-1`). Fractional seconds are accepted, since now-time-service sends them.
- **The API contract is fixed by the assignment and by now-time-service**: `POST /epoch`,
  `{"date": ...}` in, `{"epoch": ...}` out, default port 8081.
- **now-time-service is someone else's code**: imported unchanged apart from formatting.
- **"Publishing" means pushing to a registry**, simulated with a local `registry:2`.

## Design decisions

### epoch-service

- **Python with FastAPI**: small, readable, with an in-process test client.
- **Request body parsed by hand**, not with a Pydantic model: each failure gets its own status
  and message (FastAPI's default is a generic 422), and Pydantic would also accept
  `"1781517600"` as a date.
- **`datetime.fromisoformat`** (standard library) parses ISO-8601 with `Z`, offsets and any
  number of fractional digits.
- **`GET /health`** for container health checks.

### Monorepo and local environment

- **Docker Compose**, not Kubernetes: one command, nothing to install beyond Docker, and
  built-in DNS for service-to-service calls. Kubernetes would add setup for no gain here.
- **A Makefile is the single entry point** for local work and CI.
- **Java tooling runs in a container** (`gradle:8.14-jdk21`): no JDK on the host, and no
  Gradle wrapper, since the image already pins Gradle and Java.
- **Multi-stage image** for now-time-service: the final image has the JRE and the jar only.
- **Both images run as a non-root user** (`nobody`).
- **Ports bound to `127.0.0.1`**: reachable from the host, not from the network.
- **now-time-service imported in its own commit**, then reformatted in another, so the
  history shows what came from outside and what is formatting only.

### CI

- **The workflow calls `make` targets only**: one definition per step, identical locally and
  in CI.
- **Affected services as a matrix**: unaffected services are skipped, affected ones run in
  parallel.
- **Formatting checked for every service**: `ruff format --check` and Spotless
  (google-java-format), which lives in the Gradle build so it runs the same everywhere.
- **Publishing is the last job, after the integration tests**: nothing is published unless
  every test passed. It rebuilds the images from the same commit (each job runs on a fresh
  machine) rather than passing them between jobs.
- **Registry on port 5050**: macOS uses 5000 for AirPlay Receiver.
- **Actions pinned by version tag**, except `astral-sh/setup-uv`, pinned by commit SHA
  because it no longer publishes a major-version tag.

## Known limitations and next steps

- **Rebuilds in `publish` re-download Gradle dependencies.** Maven Central can rate-limit
  shared CI runners (HTTP 429): it happened once, and a re-run of the job passed. Next step:
  cache Gradle dependencies and Docker layers in CI, or push once to a registry and promote
  the tested image instead of rebuilding.
- **now-time-service returns a generic 500 when epoch-service fails.** A 502/503 with a clear
  message would be better; left as is because it is the imported service's code. Same for a
  deprecation warning at build time (`setOutputStreaming`).
- **Production**: a real registry, version tags, image scanning and signing, Kubernetes with
  readiness/liveness probes instead of Compose health checks, and third-party actions pinned
  by commit SHA with Dependabot.
