"""Alerts when the bot itself keeps failing, so a dead ban check is noticed."""

ALERT_AFTER = 30


class FailureStreak:
	"""Counts consecutive failed loops. Reddit fails a loop now and then, so
	only a streak alerts, once, and its end alerts once more."""

	def __init__(self, alert_after: int = ALERT_AFTER) -> None:
		self.alert_after = alert_after
		self.count = 0

	def record(self, errors: list[str]) -> str | None:
		if errors:
			self.count += 1
			if self.count == self.alert_after:
				return f"PersonalUtils has failed {self.count} loops in a row. Last error: {errors[-1]}"
			return None
		alerted = self.count >= self.alert_after
		self.count = 0
		return "PersonalUtils is working again" if alerted else None
