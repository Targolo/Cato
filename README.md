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
| `ghcr.io/astral-sh/uv:0.13` | Provides the `uv` binary in the epoch-service image |
| `gradle:8.14-jdk21` | now-time-service build, tests and formatting |
| `eclipse-temurin:21-jre` | now-time-service runtime |
| `registry:2` | Local registry used to simulate image publishing in CI |

## Repository structure

```
.github/workflows/ci.yml  CI pipeline (GitHub Actions)
Makefile                  Single entry point: `make help`
compose.yaml              Local integration environment (both services)
services/
  epoch-service/          Service A - Python (FastAPI): POST /epoch
    config.yaml           Default configuration (host, port, endpoint paths)
    epoch_service/        Application code (config.py, app.py, __main__.py)
    tests/                Unit tests (pytest)
    Dockerfile
  now-time-service/       Service B - Java 21 / Spring Boot: GET /now
    src/                  Application code and unit tests
    Dockerfile            Multi-stage: Gradle build, then JRE runtime
    README.md             The service's original documentation
tests/
  integration/            Integration tests: both services running together
```

now-time-service was imported as-is from
[roniadmon/Cato-Networks-Devops-Apps-Home-Assignment](https://github.com/roniadmon/Cato-Networks-Devops-Apps-Home-Assignment)
at commit `ee62f41`. Its own scripts (`scripts/run-local.sh`, the mock epoch server) are kept
but are not needed in this repository: Docker Compose runs it against the real epoch service.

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

### Both services together (recommended)

```bash
make up      # builds both images, starts them, waits until both are healthy
curl http://localhost:8080/now
# {"message":"now is 1796553114"}
make down    # stops and removes the containers
```

The first `make up` takes a few minutes (Gradle downloads its dependencies); later runs reuse
the Docker build cache.

| Service | URL from the host | URL inside the Compose network |
| --- | --- | --- |
| epoch-service | `http://localhost:8081` | `http://epoch-service:8081` |
| now-time-service | `http://localhost:8080` | `http://now-time-service:8080` |

now-time-service finds epoch-service through `EPOCH_BASEURL=http://epoch-service:8081`, set in
`compose.yaml`. `make logs` follows the logs of both.

### Epoch service alone, without Docker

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
make test         # unit tests of both services
make test-epoch   # epoch-service only (pytest, via uv)
make test-now     # now-time-service only (Gradle, in a container)

make fmt-check    # verify formatting (ruff for Python, Spotless for Java)
make fmt          # apply formatting

make it           # integration tests: starts both services, runs the tests, stops the services
```

### Integration tests

`tests/integration/` runs against the real containers started by `make up`:

- **`GET /now` on now-time-service returns the current epoch.** now-time-service does not
  compute the epoch itself, so a value within a few seconds of the test's own clock proves
  that the call to epoch-service went through and returned the right result.
- **epoch-service's container answers the assignment's example** (`2026-06-15T10:00:00Z` ->
  `1781517600`), which checks the image itself, not only the code.

`make it` always stops the services afterwards, and prints their logs when a test fails.
The tests use only the Python standard library; the URLs can be overridden with
`NOW_TIME_SERVICE_URL` and `EPOCH_SERVICE_URL`.

## CI pipeline

`.github/workflows/ci.yml`, on GitHub Actions:

| Trigger | For each affected service |
| --- | --- |
| Every pull request | Verify formatting, run unit tests, build the Docker image |
| Every push to `main` | The same, then, once the integration tests pass, tag the image and push it to a simulated registry |

1. **`changes` job** - [dorny/paths-filter](https://github.com/dorny/paths-filter) lists the
   affected services: a service is affected when a file under `services/<service>/` changed,
   or the `Makefile` or the workflow itself (they drive every build).
2. **`service` job** - a matrix with one run per affected service, in parallel. It runs
   `make ci-epoch` or `make ci-now` (format check, tests, image build).
3. **`integration` job** - after the `service` jobs succeed: `make fmt-check-it it`, i.e. both
   services in Docker Compose plus the integration tests.
4. **`publish` job** - `main` only, after the integration job succeeds: a matrix again, one
   `make publish-<service>` per affected service. Nothing is published unless every test passed.

```
changes -> service (epoch, now) -> integration -> publish (epoch, now)   [publish: main only]
```

The integration tests count as a change to both services, since they exercise both.

**Image tags.** Each image gets two tags: `sha-<short commit>` (immutable, traces the image
to its commit) and `latest` (moving pointer to the newest build of `main`).

**Simulated publishing.** `make publish-*` starts Docker's open-source registry (`registry:2`)
in a container on `localhost:5050` and pushes both tags to it: a real `docker push`, to a
throwaway registry. The job summary lists the pushed images. Publishing to a real registry
(GHCR, ECR, Docker Hub) would only need a login step and a different `REGISTRY` value.

## Running the CI pipeline locally

Not required by the assignment, so there is no `act` setup. The workflow only calls `make`
targets, so every CI step can be run locally with the same command:

```bash
make ci-epoch ci-now    # what the pull request pipeline runs
make fmt-check-it it    # the integration job
make publish            # what main adds: tag and push to the local registry
curl http://localhost:5050/v2/_catalog    # list what was pushed
```

## Design decisions

- **Formatting.** The CI verifies formatting for every service:
  - epoch-service (Python): `ruff format --check`.
  - now-time-service (Java): [Spotless](https://github.com/diffplug/spotless) 8.12.0 with
    google-java-format 2.0.0, run as `gradle spotlessCheck`. Spotless lives in the Gradle build
    so the same check runs locally and in CI. The imported code was reformatted once, in a
    separate commit, so the diff against the original repository stays readable.
- **The CI calls `make` targets, never raw commands.** One definition of each step, so what
  passes locally passes in CI.
- **Affected services via path filters**, run as a matrix: an unaffected service is skipped
  entirely, and affected ones run in parallel.
- **Registry on port 5050**, because macOS uses port 5000 for AirPlay Receiver.
- **The integration test checks the value, not just the shape.** Asserting only
  `now is <number>` would also pass against a mock; comparing with the current time proves
  the real epoch-service answered.
- **Publishing is gated on every test, integration included**, so it is its own job at the
  end of the pipeline. Each job runs on a fresh runner, so `publish` rebuilds the image from
  the same commit rather than passing it between jobs: simpler, at the cost of a rebuild.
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
- **Docker Compose for the local environment.** One command, nothing to install beyond
  Docker, and Compose's built-in DNS gives service-to-service communication out of the box.
  Kubernetes (kind, minikube) would add setup for no gain at this scale.
- **Health checks drive startup order.** now-time-service starts only once epoch-service
  answers `/health`; it is itself healthy only when `GET /now` succeeds, which proves the
  call to epoch-service works. `make up` uses `docker compose up --wait`, so it returns only
  when both services are ready.
- **Multi-stage image for now-time-service.** The JDK and Gradle stay in the build stage; the
  final image contains only the JRE and the jar.
- **Both images run as a non-root user** (`nobody`).
- **Ports are published on `127.0.0.1` only.** Both services are reachable from this machine
  (handy to call epoch-service directly), not from the rest of the network.
- **No Gradle wrapper.** Every Gradle command runs in the `gradle:8.14-jdk21` image, which
  pins the Gradle and Java versions, so a wrapper would add files without adding anything.
- **now-time-service code is unchanged** (apart from formatting). It logs a deprecation
  warning (`setOutputStreaming`) at build time; I left it, as it belongs to the imported code.

_More to come._
