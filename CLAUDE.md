# Bookstore microservices: instructions for Claude Code

I am a beginner student; this is a university assignment.

## How to work with me
- Always reply in **simple Persian (Farsi)**. Keep technical terms in English.
- Explain what you are about to do and why **before** doing it.
- Work in small phases. **Stop for my confirmation at the end of each phase.** Do not build everything in one go.
- Before each phase: explain the plan in a few simple Persian sentences.
- After each phase: give the exact commands to run and test it, the expected output, and a short English note I can copy into my report (what, why, challenges).
- Commit after each working phase with a clear, meaningful message, and push to `main`.
- If something is ambiguous, ask me instead of guessing.
- I use **Windows** (project folder `E:\bookstore-microservices`) with Docker Desktop. Give commands that work in Command Prompt.

## Assignment (grading weights)
1. Design (10%): architecture diagram, API contracts (OpenAPI), database design, tech stack.
2. Services (40%): User, Product, Order, Payment, Notification.
3. Communication and fault tolerance (15%): REST between services, RabbitMQ between Order and Notification, retries and circuit breaker.
4. Docker and deployment (20%): one Dockerfile per service, docker-compose, Kubernetes (Minikube) manifests, Ingress as the single entry point.
5. CI/CD and monitoring (10%): GitHub Actions pipeline, Prometheus and Grafana with at least one alert.
6. Testing and report (5%): unit and integration tests, a k6 load test, final report of at most 2000 words.

Deliverables: this GitHub repo with all code and configs, a README that explains how to run everything with `docker compose up`, API docs, and notes for the report.

No UI/frontend is required (Swagger `/docs` pages are enough).

## Hard rules
- Python 3.9 compatible code only (`Optional[X]`, not `X | None`). FastAPI services.
- `user-service/` existing files (`main.py`, `models.py`, `schemas.py`, `security.py`, `database.py`) are **frozen**: do not modify, rename, reformat or delete them. The one allowed change (`DATABASE_URL` from env, SQLite-only `check_same_thread`) is already done. New files may be added there.
- `GET/PUT /profile` do not exist in user-service. Do not add them.
- Never touch `venv/` folders. Never commit `.env`, secrets or `*.db` files. Only append to `.gitignore`.
- Secrets come from environment variables, with safe dev defaults only inside docker-compose (never hardcoded in service code).
- Each service has its own database and only calls other services' APIs.
- Keep code simple and readable with short comments.
- Same file layout in every service (`main.py`, `database.py`, `models.py`, `schemas.py`). Every service exposes `GET /health` and `/metrics`.

## Current status
Phases 1-5 are **done** and pushed:

| Service | Port | Database | Notes |
|---|---|---|---|
| user-service | 8000 | Postgres `user_db` | frozen code; `serve.py` adds `/metrics` (Docker runs `serve:app`) |
| product-service | 8001 | MongoDB `product_db` | JWT for POST/PUT/DELETE; reads public; `decrease-stock` is internal (no JWT, atomic, 409 if not enough) |
| payment-service | 8002 | Postgres `payment_db` | `FAILURE_RATE` env (default 0.2); returns 201 with `status` SUCCESS/FAILED and a `message`; no JWT (internal) |
| order-service | 8003 | Postgres `order_db` | `clients.py`: tenacity retry + one pybreaker per service, 503 when down/circuit open; `messaging.py`: publishes `order_placed` **only for PAID orders**; `PUT /orders/{id}/status` = owner only |
| notification-service | 8004 | none | pika consumer of durable queue `order_placed`, manual ack, logs `[EMAIL SENT]`; counters `notifications_sent_total`, `notifications_failed_total` |

- `docker-compose.yml`: one Postgres (init script `postgres/init-databases.sql`), MongoDB, RabbitMQ (UI on 15672), all services with healthchecks. Verified from a clean clone and on my Windows PC.
- RabbitMQ healthcheck is a TCP check on 5672 on purpose (`rabbitmq-diagnostics` as root caused an `.erlang.cookie` eacces race).
- Tests: `python -m pytest -q` in each service folder (deps in `requirements-dev.txt`).

## Remaining phases
6. Kubernetes manifests in `k8s/` (Deployments, Services, ConfigMap, Secret, Ingress with path routing to each service), tested on Minikube. Include Minikube install/run steps for Windows.
7. GitHub Actions in `.github/workflows/`: on push, install deps, run pytest per service, build Docker images.
8. Monitoring in `monitoring/`: Prometheus scrape config, Grafana datasource and one dashboard, one alert rule (service down or high error rate).
9. k6 load test script, README with run instructions and an architecture section, API docs notes.
