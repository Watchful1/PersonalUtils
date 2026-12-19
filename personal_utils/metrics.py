"""The gauges, and their push to VictoriaMetrics."""

import requests
from prometheus_client import CollectorRegistry, Gauge, generate_latest

JOB = "personal-utils"


class Metrics:
	def __init__(self) -> None:
		self.registry = CollectorRegistry()
		self.inbox_size = Gauge("bot_inbox_size", "Unread inbox items", ["type"], registry=self.registry)
		self.karma = Gauge("bot_karma", "Karma totals", ["type"], registry=self.registry)
		self.scores = Gauge("bot_reddit_scores", "Smoothed scores of recent comments and posts", ["id", "type"], registry=self.registry)
		self.account_banned = Gauge("bot_account_banned", "1 while an account is shadowbanned or suspended", ["username"], registry=self.registry)

	def text(self) -> str:
		return generate_latest(self.registry).decode()

	def push(self, url: str) -> None:
		"""Sends every gauge to VictoriaMetrics' Prometheus text import."""
		response = requests.post(url, params={"extra_label": f"job={JOB}"}, data=self.text(), timeout=10)
		response.raise_for_status()
