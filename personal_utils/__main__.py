import argparse
import logging
import os
import signal
import sys
from pathlib import Path

import praw
import requests

from .bans import parse_accounts
from .bot import Bot

log = logging.getLogger("personal_utils")

USER_AGENT = "PersonalUtils (by u/Watchful1)"


def discord_notifier(webhook_url: str):
	def notify(message: str) -> None:
		log.warning("Alert: %s", message)
		try:
			requests.post(webhook_url, json={"username": "PersonalUtils", "content": message}, timeout=10).raise_for_status()
		except requests.RequestException as error:
			# The error's text holds the webhook URL, which is a secret.
			log.warning("Could not send the alert to Discord: %s", type(error).__name__)

	return notify


def print_notifier(message: str) -> None:
	print(f"ALERT (not sent): {message}")


def main() -> None:
	parser = argparse.ArgumentParser(description="Greg's Reddit account monitor")
	parser.add_argument("--once", action="store_true", help="run one loop, print the gauges and alerts, send nothing")
	parser.add_argument("--accounts", default="accounts.txt", help="file of usernames to check for bans")
	args = parser.parse_args()

	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
	# Docker stops a container with SIGTERM, which Python ignores as process 1.
	signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

	reddit = praw.Reddit(
		client_id=os.environ["REDDIT_CLIENT_ID"],
		client_secret=os.environ["REDDIT_CLIENT_SECRET"],
		refresh_token=os.environ["REDDIT_REFRESH_TOKEN"],
		user_agent=USER_AGENT,
		check_for_updates=False,
	)
	accounts = parse_accounts(Path(args.accounts).read_text())

	if args.once:
		bot = Bot(reddit, accounts, print_notifier)
		errors = bot.run_once()
		print(bot.metrics.text())
		sys.exit(1 if errors else 0)

	log.info("Starting: %d accounts to check", len(accounts))
	bot = Bot(reddit, accounts, discord_notifier(os.environ["DISCORD_WEBHOOK_URL"]))
	bot.run_forever(os.environ.get("METRICS_PUSH_URL"))


if __name__ == "__main__":
	main()
