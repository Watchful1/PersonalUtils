"""Shadowban and suspension tracking. Nothing here talks to Reddit."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

CHECK_EVERY = timedelta(hours=1)
REMIND_EVERY = timedelta(hours=24)


class Status(Enum):
	OK = "ok"
	# Reddit answers 404 for the account. A deleted account looks the same.
	SHADOWBANNED = "shadowbanned"
	SUSPENDED = "suspended"


@dataclass
class Account:
	username: str
	status: Status = Status.OK
	checked: datetime | None = None
	alerted: datetime | None = None

	def due(self, now: datetime) -> bool:
		return self.checked is None or now - self.checked >= CHECK_EVERY

	def record(self, status: Status, now: datetime) -> str | None:
		"""Stores a check's result and returns the alert to send, if any.

		An account alerts when it becomes banned, once a day while it stays
		banned, and when it comes back.
		"""
		previous = self.status
		self.status = status
		self.checked = now

		if status is Status.OK:
			self.alerted = None
			if previous is not Status.OK:
				return f"u/{self.username} is no longer {previous.value}"
			return None

		if status is not previous:
			self.alerted = now
			return f"u/{self.username} has been {status.value}"
		if self.alerted is None or now - self.alerted >= REMIND_EVERY:
			self.alerted = now
			return f"u/{self.username} is still {status.value}"
		return None


def parse_accounts(text: str) -> list[Account]:
	accounts = []
	for line in text.splitlines():
		name = line.strip()
		if name and not name.startswith("#"):
			accounts.append(Account(name.removeprefix("u/")))
	return accounts
