from datetime import datetime, timedelta, timezone

from personal_utils.bans import Account, Status, parse_accounts

T0 = datetime(2026, 12, 18, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)


def test_parse_accounts_skips_comments_and_blanks():
	accounts = parse_accounts("# a comment\nRemindMeBot\n\n  u/UpdateMeBot  \n")
	assert [a.username for a in accounts] == ["RemindMeBot", "UpdateMeBot"]


def test_due_at_start_then_hourly():
	account = Account("x")
	assert account.due(T0)
	account.record(Status.OK, T0)
	assert not account.due(T0 + timedelta(minutes=59))
	assert account.due(T0 + HOUR)


def test_healthy_account_never_alerts():
	account = Account("x")
	assert account.record(Status.OK, T0) is None
	assert account.record(Status.OK, T0 + HOUR) is None


def test_ban_alerts_once_then_daily_then_on_return():
	account = Account("x")
	assert account.record(Status.SHADOWBANNED, T0) == "u/x has been shadowbanned"
	for hours in range(1, 24):
		assert account.record(Status.SHADOWBANNED, T0 + hours * HOUR) is None
	assert account.record(Status.SHADOWBANNED, T0 + 24 * HOUR) == "u/x is still shadowbanned"
	assert account.record(Status.SHADOWBANNED, T0 + 25 * HOUR) is None
	assert account.record(Status.OK, T0 + 26 * HOUR) == "u/x is no longer shadowbanned"
	assert account.record(Status.OK, T0 + 27 * HOUR) is None


def test_change_of_ban_kind_alerts_at_once():
	account = Account("x")
	account.record(Status.SHADOWBANNED, T0)
	assert account.record(Status.SUSPENDED, T0 + HOUR) == "u/x has been suspended"
