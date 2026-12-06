# Single entry point for local work and CI. Run `make help` for the list of targets.
# Per-service targets end in -epoch (epoch-service) or -now (now-time-service).

EPOCH_DIR := services/epoch-service
NOW_DIR   := services/now-time-service
IT_DIR    := tests/integration

# The integration tests reuse the Python tools (pytest, ruff) pinned by epoch-service.
UV_TOOLS := uv run --project $(EPOCH_DIR)

# Java tooling runs in a container, so the host needs no JDK. The named volume
# caches Gradle dependencies between runs.
GRADLE := docker run --rm -v cato-gradle-cache:/home/gradle/.gradle \
	-v "$(CURDIR)/$(NOW_DIR)":/app -w /app gradle:8.14-jdk21 gradle --no-daemon -q

# Images are tagged with the commit (immutable) and `latest` (moving pointer).
REGISTRY ?= localhost:5050
TAG      ?= sha-$(shell git rev-parse --short HEAD)

.PHONY: help up down logs test test-epoch test-now fmt fmt-epoch fmt-now \
	fmt-check fmt-check-epoch fmt-check-now build build-epoch build-now \
	registry publish publish-epoch publish-now ci-epoch ci-now \
	fmt-it fmt-check-it it

help:
	@echo "Local environment"
	@echo "  up / down / logs    Start (and wait until healthy) / stop / follow both services"
	@echo "Checks (all services, or one with the -epoch / -now suffix)"
	@echo "  fmt                 Apply formatting"
	@echo "  fmt-check           Verify formatting"
	@echo "  test                Unit tests"
	@echo "  build               Build Docker images, tagged $(REGISTRY)/<service>:$(TAG) and :latest"
	@echo "  publish             Push images to the local registry at $(REGISTRY)"
	@echo "Integration"
	@echo "  it                  Start both services, run the integration tests, stop the services"
	@echo "CI"
	@echo "  ci-epoch / ci-now   What CI runs for one service: fmt-check, test, build"

# --- Local environment -------------------------------------------------------

up:
	docker compose up -d --build --wait
	@echo "Ready: curl http://localhost:8080/now"

down:
	docker compose down

logs:
	docker compose logs -f

# --- Formatting --------------------------------------------------------------

fmt: fmt-epoch fmt-now fmt-it
fmt-epoch:
	cd $(EPOCH_DIR) && uv run ruff format
fmt-now:
	$(GRADLE) spotlessApply
fmt-it:
	$(UV_TOOLS) ruff format $(IT_DIR)

fmt-check: fmt-check-epoch fmt-check-now fmt-check-it
fmt-check-epoch:
	cd $(EPOCH_DIR) && uv run ruff format --check
fmt-check-now:
	$(GRADLE) spotlessCheck
fmt-check-it:
	$(UV_TOOLS) ruff format --check $(IT_DIR)

# --- Tests -------------------------------------------------------------------

test: test-epoch test-now
test-epoch:
	cd $(EPOCH_DIR) && uv run pytest -q
test-now:
	$(GRADLE) test

# Always stops the services, even when the tests fail; prints their logs on failure.
it:
	@$(MAKE) up && $(UV_TOOLS) pytest -q $(IT_DIR); status=$$?; \
	if [ $$status -ne 0 ]; then docker compose logs; fi; \
	$(MAKE) down; exit $$status

# --- Images ------------------------------------------------------------------

build: build-epoch build-now
build-epoch:
	docker build -t $(REGISTRY)/epoch-service:$(TAG) -t $(REGISTRY)/epoch-service:latest $(EPOCH_DIR)
build-now:
	docker build -t $(REGISTRY)/now-time-service:$(TAG) -t $(REGISTRY)/now-time-service:latest $(NOW_DIR)

# Simulated container registry: Docker's open-source registry, run locally.
# Port 5050
registry:
	@docker start cato-registry >/dev/null 2>&1 || \
		docker run -d --name cato-registry -p 127.0.0.1:5050:5000 registry:2
	@for i in 1 2 3 4 5 6 7 8 9 10; do curl -fs http://$(REGISTRY)/v2/ >/dev/null && exit 0; sleep 1; done; \
		echo "registry did not start" >&2; exit 1

publish: publish-epoch publish-now
publish-epoch: registry build-epoch
	docker push $(REGISTRY)/epoch-service:$(TAG)
	docker push $(REGISTRY)/epoch-service:latest
publish-now: registry build-now
	docker push $(REGISTRY)/now-time-service:$(TAG)
	docker push $(REGISTRY)/now-time-service:latest

# --- CI ----------------------------------------------------------------------

ci-epoch: fmt-check-epoch test-epoch build-epoch
ci-now: fmt-check-now test-now build-now
