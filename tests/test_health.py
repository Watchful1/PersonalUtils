from personal_utils.health import FailureStreak


def test_short_streak_is_silent():
	streak = FailureStreak(alert_after=3)
	assert streak.record(["boom"]) is None
	assert streak.record(["boom"]) is None
	assert streak.record([]) is None


def test_long_streak_alerts_once_and_again_on_recovery():
	streak = FailureStreak(alert_after=3)
	streak.record(["a"])
	streak.record(["b"])
	assert "c: last" in streak.record(["first", "c: last"])
	assert streak.record(["d"]) is None
	assert streak.record([]) == "PersonalUtils is working again"
	assert streak.record([]) is None
