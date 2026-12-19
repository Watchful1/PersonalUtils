"""The loop: read Reddit once a minute, set the gauges, alert on bans."""

import logging
import time
from datetime import datetime, timedelta, timezone

import prawcore
import requests

from .bans import Account, Status
from .health import FailureStreak
from .metrics import Metrics
from .scores import ScoreTracker

log = logging.getLogger("personal_utils")

LOOP_SECONDS = 60
# How long an item is tracked after it was made, and how many of the newest to read.
TRACKED = {
	"comment": (timedelta(days=2), 50),
	"submission": (timedelta(days=5), 10),
}


def describe(error: Exception) -> str:
	return f"{type(error).__name__}: {error}"


def check_status(reddit, username: str) -> Status:
	try:
		suspended = getattr(reddit.redditor(username), "is_suspended", False)
	except prawcore.exceptions.NotFound:
		return Status.SHADOWBANNED
	return Status.SUSPENDED if suspended else Status.OK


class Bot:
	def __init__(self, reddit, accounts: list[Account], notify, metrics: Metrics | None = None) -> None:
		self.reddit = reddit
		self.accounts = accounts
		self.notify = notify
		self.metrics = metrics or Metrics()
		self.scores = ScoreTracker()
		self.streak = FailureStreak()

	def update_inbox(self, now: datetime) -> None:
		counts = {"messages": 0, "comments": 0}
		for item in self.reddit.inbox.unread(limit=None):
			if item.fullname.startswith("t1_"):
				counts["comments"] += 1
			elif item.fullname.startswith("t4_"):
				counts["messages"] += 1
		for kind, count in counts.items():
			self.metrics.inbox_size.labels(type=kind).set(count)

	def update_scores(self, now: datetime) -> None:
		me = self.reddit.user.me()
		listings = {"comment": me.comments, "submission": me.submissions}
		for kind, (max_age, limit) in TRACKED.items():
			oldest = (now - max_age).timestamp()
			recent = [item for item in listings[kind].new(limit=limit) if item.created_utc > oldest]
			for item in recent:
				self.metrics.scores.labels(id=item.id, type=kind).set(self.scores.record(kind, item.id, item.score))
			for item_id in self.scores.prune(kind, {item.id for item in recent}):
				self.metrics.scores.remove(item_id, kind)

	def update_karma(self, now: datetime) -> None:
		me = self.reddit.user.me(use_cache=False)
		self.metrics.karma.labels(type="comment").set(me.comment_karma)
		self.metrics.karma.labels(type="submission").set(me.link_karma)

	def update_bans(self, now: datetime) -> None:
		"""Checks the accounts that are due. One account's error does not stop
		the others; the last one is raised once all are done."""
		last_error = None
		for account in self.accounts:
			if not account.due(now):
				continue
			try:
				alert = account.record(check_status(self.reddit, account.username), now)
			except Exception as error:
				log.warning("Could not check u/%s: %s", account.username, describe(error))
				last_error = error
				continue
			log.info("u/%s is %s", account.username, account.status.value)
			self.metrics.account_banned.labels(username=account.username).set(account.status is not Status.OK)
			if alert:
				self.notify(alert)
		if last_error:
			raise last_error

	def run_once(self, now: datetime | None = None) -> list[str]:
		"""Runs every step, each on its own so one failing leaves the rest
		working, and returns the errors."""
		now = now or datetime.now(timezone.utc)
		errors = []
		for step in (self.update_inbox, self.update_scores, self.update_karma, self.update_bans):
			try:
				step(now)
			except Exception as error:
				errors.append(f"{step.__name__}: {describe(error)}")
				log.warning("%s failed: %s", step.__name__, describe(error))
		return errors

	def run_forever(self, push_url: str | None) -> None:
		while True:
			alert = self.streak.record(self.run_once())
			if alert:
				self.notify(alert)
			if push_url:
				try:
					self.metrics.push(push_url)
				except requests.RequestException as error:
					log.warning("Metrics push failed: %s", describe(error))
			time.sleep(LOOP_SECONDS)
