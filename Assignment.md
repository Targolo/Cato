Thank you for your interest in joining our team.
This assignment is designed to evaluate software engineering fundamentals, CI/CD knowledge, repository organization, and platform engineering practices.

---
# Submission
Create a Git repository containing your solution and share it with us.
Your repository should include:
- Source code
- Tests
- CI configuration
- Documentation (README)
The repository should be self-contained and easy to run.
---
# Part 1 – Epoch Service
Implement a simple REST API service in which languge you choose. the service gets an API request with the date and returns the epoch
Provide instructions for running the service locally.
Use config files to control the service, the port, the endpoints etc.
Use proper return codes with a clear msg for failures.

## API example:
### Request
```http
POST /epoch
Content-Type: application/json
```
```json
{
  "date": "2026-06-15T10:00:00Z"
}
```
### Response
```json
{
  "epoch": 1781517600
}
```
---
# Part 2 – Monorepo Structure
Extend you repository to contain two services:
Service A – Epoch Service - The service implemented in Part 1.
Service B – take this code to your repo name it now-time-service : https://github.com/roniadmon/Cato-Networks-Devops-Apps-Home-Assignment
Provide a local integration environment that allows running and testing both services together.
Requirements:
- Both services should be runnable with a single command. (Bonus: use a makefile)
- Service-to-service communication should work out of the box.
- Documentation should explain how to start the environment.
You may use any approach you prefer (Docker Compose, Kubernetes, etc.).

---
# Part 3 – CI Pipeline
Implement a CI pipeline using GitHub Actions.
For every pull request:
- Verify formatting.
- Run tests.
- Build all affected services.
## Main Branch
For every push to `main`:
- Build Docker images for affected services.
- Generate image tags.
- Simulate publishing images to a container registry.
> Note: Publishing to a real registry is not required.
---
# Part 4 – Services integration
Implement at least one integration test that validates communication between the two services.

---
# Part 5 – Documentation
Provide a README that includes:
- Repository structure
- How to run the services
- How to run tests
- How to run the CI pipeline locally (if applicable)
- Any assumptions or design decisions you made

Good luck!