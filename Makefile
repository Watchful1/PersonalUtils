# On the box: `make deploy` after a push to master. Nothing deploys by itself.
.PHONY: deploy up once stored alert-test logs ps test

deploy:
	git pull --ff-only
	$(MAKE) up

up:
	docker compose up -d --build
	docker compose ps

# One loop with the real account: prints the gauges and any alert, sends nothing.
once:
	docker compose run --rm --build bot --once

# How many of the bot's series VictoriaMetrics holds right now.
stored:
	docker compose exec bot python -c "import requests; r = requests.get('http://infra-victoriametrics:8428/api/v1/query', params={'query': 'count({job=\"personal-utils\"})'}, timeout=10).json()['data']['result']; print('series stored:', r[0]['value'][1] if r else 0)"

# Sends one test message through the running bot's Discord webhook.
alert-test:
	docker compose exec bot python -c "import os; from personal_utils.__main__ import discord_notifier; discord_notifier(os.environ['DISCORD_WEBHOOK_URL'])('PersonalUtils alert test')"

logs:
	docker compose logs -f --tail 100

ps:
	docker compose ps

test:
	python -m pytest
