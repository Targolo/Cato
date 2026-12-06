# Single entry point for local work and CI. Run `make help` for the list of targets.

EPOCH_DIR := services/epoch-service
NOW_DIR   := services/now-time-service

# Java tooling runs in a container, so the host needs no JDK. The named volume
# caches Gradle dependencies between runs.
GRADLE := docker run --rm -v cato-gradle-cache:/home/gradle/.gradle \
	-v "$(CURDIR)/$(NOW_DIR)":/app -w /app gradle:8.14-jdk21 gradle --no-daemon -q

.PHONY: help up down logs build test test-epoch test-now

help:
	@echo "up          Build and start both services, wait until they are healthy"
	@echo "down        Stop and remove the containers"
	@echo "logs        Follow the logs of both services"
	@echo "build       Build the Docker images"
	@echo "test        Unit tests of both services"
	@echo "test-epoch  Unit tests of epoch-service"
	@echo "test-now    Unit tests of now-time-service"

up:
	docker compose up -d --build --wait
	@echo "Ready: curl http://localhost:8080/now"

down:
	docker compose down

logs:
	docker compose logs -f

build:
	docker compose build

test: test-epoch test-now

test-epoch:
	cd $(EPOCH_DIR) && uv run pytest -q

test-now:
	$(GRADLE) test
