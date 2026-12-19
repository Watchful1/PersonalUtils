"""Smoothed scores of recent comments and posts.

Reddit fuzzes the score it reports, more so on popular items, so the gauge
shows the average of the last readings: 25 of them under a score of 10, up to
100 from a score of 500. The readings live in memory, so an average starts
again after a restart.
"""

from collections import deque


def window(score: int) -> int:
	if score < 10:
		return 25
	if score < 100:
		return 50
	if score < 500:
		return 75
	return 100


class ScoreTracker:
	def __init__(self) -> None:
		self._readings: dict[tuple[str, str], deque[int]] = {}

	def record(self, kind: str, item_id: str, score: int) -> int:
		"""Adds a reading and returns the item's smoothed score."""
		readings = self._readings.setdefault((kind, item_id), deque())
		readings.append(score)
		while len(readings) > window(score):
			readings.popleft()
		return round(sum(readings) / len(readings))

	def prune(self, kind: str, keep: set[str]) -> list[str]:
		"""Forgets items of this kind that are not in `keep`; returns their ids."""
		gone = [item_id for (k, item_id) in self._readings if k == kind and item_id not in keep]
		for item_id in gone:
			del self._readings[(kind, item_id)]
		return gone
