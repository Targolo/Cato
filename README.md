# Cato - Epoch services

Two REST services in one repository: **epoch-service** (Python) converts a date to a Unix
epoch, and **now-time-service** (Java) calls it to report the current epoch. Both run
together with Docker Compose, and GitHub Actions checks, tests and publishes them.

```bash
make up                          # build and start both services
curl http://localhost:8080/now   # {"message":"now is 1796553114"}
make down
```

Technical details, CI and design decisions: **[docs/TECHNICAL.md](docs/TECHNICAL.md)**.

## Prerequisites

[Docker](https://docs.docker.com/get-docker/) with Compose, GNU Make, and
[uv](https://docs.astral.sh/uv/) (Python toolchain). Java is not needed: Java builds run in
containers.

## The services

| Service | Language | Endpoint | Port |
| --- | --- | --- | --- |
| epoch-service | Python 3.13, FastAPI | `POST /epoch` `{"date": "2026-06-15T10:00:00Z"}` -> `{"epoch": 1781517600}` | 8081 |
| now-time-service | Java 21, Spring Boot | `GET /now` -> `{"message": "now is <epoch>"}` | 8080 |

Invalid requests to epoch-service get a clear error: `400` (bad JSON or date), `415` (not
JSON), `404` / `405`, always as `{"error": "<message>"}`. Its host, port and endpoint paths
come from `services/epoch-service/config.yaml` and can be overridden by environment
variables.

## Repository structure

```
services/epoch-service/      Service A: code, unit tests, config.yaml, Dockerfile
services/now-time-service/   Service B: imported as-is, plus a Dockerfile
tests/integration/           Integration tests (both services running)
compose.yaml                 Local environment for both services
Makefile                     All commands: `make help`
.github/workflows/ci.yml     CI pipeline
docs/TECHNICAL.md            Technical documentation
```

## Running the tests

```bash
make test        # unit tests of both services
make it          # integration tests: start both services, test, stop
make fmt-check   # formatting (ruff, Spotless)
```

## CI pipeline

- **Every pull request**: for each affected service, verify formatting, run the tests and
  build the Docker image; then run the integration tests.
- **Every push to `main`**: the same, then tag the images (`sha-<commit>`, `latest`) and push
  them to a simulated registry.

To run it locally: each CI step is a `make` command (`make ci-epoch ci-now`, `make it`,
`make publish`), so no extra tool is needed. See
[docs/TECHNICAL.md](docs/TECHNICAL.md#ci-pipeline).

## Assumptions and main decisions

- Dates must include a timezone; the epoch is in whole seconds, rounded down.
- now-time-service is used unchanged, apart from formatting.
- Docker Compose for the local environment, a Makefile as the single entry point, and the CI
  calls the same `make` targets.
- Images are published only after every test, integration included, has passed.

All assumptions and decisions, with their reasons: [docs/TECHNICAL.md](docs/TECHNICAL.md#assumptions).
