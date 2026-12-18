# FastAPI Microservices E-Commerce Platform

A learning-oriented backend portfolio project demonstrating independently deployed FastAPI services, API gateway routing, JWT authentication, PostgreSQL database ownership, Redis caching, Docker Compose, and GitHub Actions.

## Architecture

- **API Gateway**: public entry point on port 8000; forwards `/auth`, `/products`, and `/orders`.
- **Auth Service**: registration, login, signed JWT access tokens, and current-user endpoint.
- **Product Service**: product creation/list/detail, admin-only product creation and stock adjustment, Redis list caching.
- **Order Service**: creates orders after checking product availability and lists the authenticated user's orders.
- **PostgreSQL**: one PostgreSQL server with three separately owned databases (`auth_db`, `product_db`, `order_db`).
- **Redis**: product-list cache.

Each service owns its schema and database. The shared PostgreSQL server is for local development convenience; production deployments can use separate database instances.

## Requirements

- Docker Desktop / Docker Engine with Docker Compose v2
- Git
- Optional: Python 3.12 for running individual services outside Docker

## Quick start

1. Clone the repository.
2. Copy `.env.example` to `.env`.
3. Change `JWT_SECRET` to a long random value.
4. Start all containers:

   ```bash
   docker compose up --build -d
   docker compose ps
   ```

5. Open the interactive API documentation:

   - Gateway: http://localhost:8000/docs
   - Auth service (internal to Compose): http://localhost:8001/docs
   - Product service (internal): http://localhost:8002/docs
   - Order service (internal): http://localhost:8003/docs

The gateway is the intended client entry point. Only port 8000 is published to the host.

## Test the workflow

### 1. Register a customer

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"customer@example.com","password":"a-strong-password-123"}'
```

### 2. Login

```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"customer@example.com","password":"a-strong-password-123"}'
```

Copy the `access_token` from the response.

### 3. Create an admin account for product creation

For this starter, new registrations receive the `customer` role. To create an admin in a local development database, connect to `auth_db` and update the user's role:

```bash
docker compose exec postgres psql -U app -d auth_db
```

Then run:

```sql
UPDATE users SET role = 'admin' WHERE email = 'customer@example.com';
```

Login again to obtain a token containing the admin role. Never expose this manual role-promotion approach in a public production system; use a protected administrative workflow.

### 4. Create a product

```bash
curl -X POST http://localhost:8000/products \
  -H "Authorization: Bearer YOUR_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Mechanical Keyboard","description":"Hot-swappable keyboard","price":79.99,"stock":10}'
```

### 5. List products

```bash
curl http://localhost:8000/products
```

### 6. Create an order

```bash
curl -X POST http://localhost:8000/orders \
  -H "Authorization: Bearer YOUR_CUSTOMER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"product_id":1,"quantity":2}'
```

### 7. View your orders

```bash
curl http://localhost:8000/orders \
  -H "Authorization: Bearer YOUR_CUSTOMER_TOKEN"
```

## Useful commands

```bash
docker compose logs -f
docker compose logs -f auth-service
docker compose restart product-service
docker compose down
docker compose down -v   # WARNING: deletes local database volume
docker compose config -q
```

## Project structure

```text
services/
  auth_service/       # identity and JWT
  product_service/    # catalog and Redis cache
  order_service/      # order creation and history
api_gateway/          # external HTTP entry point
infrastructure/
  postgres/           # database initialization
.github/workflows/    # CI workflow
docker-compose.yml
.env.example
pyproject.toml
README.md
```

## Engineering notes and known limitations

This is a runnable portfolio foundation, not a claim of production certification.

- Tables are created at service startup for simplicity. Add Alembic migrations before evolving schemas in a team or production environment.
- JWT tokens are signed and validated by services. Use a secrets manager, key rotation, short-lived access tokens, refresh-token rotation, and preferably asymmetric signing for production.
- The demo uses synchronous SQLAlchemy sessions and synchronous endpoints. This is deliberate for a straightforward, reliable starter; do not perform blocking database work inside `async def` handlers.
- Product availability is checked before order creation, but the check and order write are not an atomic cross-service stock reservation. Add an inventory service, idempotency keys, transactional outbox, and saga/compensation flow before using this for real commerce.
- Redis is an optional cache; the product API falls back to PostgreSQL if Redis is unavailable.
- Add rate limiting, structured logs, tracing, security headers, CORS policy, request IDs, pagination, and stronger integration tests before public deployment.
- Add RabbitMQ/Celery only when you introduce durable asynchronous workflows such as order notifications and fulfillment events. They are intentionally not wired into this first runnable baseline.

## Recommended next upgrades

1. Alembic migrations per service.
2. Refresh-token and password-reset workflows.
3. Inventory service with atomic stock reservation.
4. RabbitMQ event-driven order lifecycle and transactional outbox.
5. Celery workers for email and notifications.
6. Pytest integration tests using disposable databases.
7. Prometheus metrics and Grafana dashboards.
8. OpenTelemetry distributed tracing.
9. Rate limiting and centralized structured logging.
10. Kubernetes deployment manifests and Helm chart.

## License

MIT (add a LICENSE file before publishing if you choose this license).
