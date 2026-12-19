# On the box: `make deploy` after a push to master. Nothing deploys by itself.
.PHONY: deploy up once logs ps test

deploy:
	git pull --ff-only
	$(MAKE) up

up:
	docker compose up -d --build
	docker compose ps

# One loop with the real account: prints the gauges and any alert, sends nothing.
once:
	docker compose run --rm --build bot --once

logs:
	docker compose logs -f --tail 100

ps:
	docker compose ps

test:
	python -m pytest
