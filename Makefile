.PHONY: up down logs ps config
up:
	docker compose up --build -d
down:
	docker compose down
logs:
	docker compose logs -f
ps:
	docker compose ps
config:
	docker compose config
