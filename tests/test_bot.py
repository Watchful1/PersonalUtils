"""The loop against a fake Reddit: what the gauges and alerts end up as."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import prawcore
import pytest

from personal_utils.bans import Account, Status
from personal_utils.bot import Bot, check_status

NOW = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)


def not_found():
	return prawcore.exceptions.NotFound(SimpleNamespace(status_code=404))


class FakeRedditor:
	"""Fetches lazily like PRAW's Redditor: a missing attribute triggers the
	request, which is where a shadowbanned account's 404 comes from."""

	def __init__(self, about):
		self._about = about

	def __getattr__(self, name):
		if isinstance(self._about, Exception):
			raise self._about
		try:
			return self._about[name]
		except KeyError:
			raise AttributeError(name) from None


class FakeListing:
	def __init__(self, items):
		self.items = items

	def new(self, limit):
		return self.items[:limit]


def item(item_id, score, age_days):
	return SimpleNamespace(id=item_id, score=score, created_utc=(NOW - timedelta(days=age_days)).timestamp())


class FakeReddit:
	def __init__(self, unread=(), comments=(), submissions=(), redditors=None, karma=(0, 0)):
		self._redditors = redditors or {}
		self.inbox = SimpleNamespace(unread=lambda limit: [SimpleNamespace(fullname=f) for f in unread])
		me = SimpleNamespace(
			comments=FakeListing(list(comments)),
			submissions=FakeListing(list(submissions)),
			comment_karma=karma[0],
			link_karma=karma[1],
		)
		self.user = SimpleNamespace(me=lambda use_cache=True: me)

	def redditor(self, name):
		return FakeRedditor(self._redditors.get(name, {"id": "abc"}))


def sample(bot, name, **labels):
	return bot.metrics.registry.get_sample_value(name, labels)


def make_bot(reddit, usernames=()):
	alerts = []
	return Bot(reddit, [Account(u) for u in usernames], alerts.append), alerts


def test_check_status_tells_the_three_cases_apart():
	reddit = FakeReddit(redditors={"gone": not_found(), "bad": {"name": "bad", "is_suspended": True}})
	assert check_status(reddit, "fine") is Status.OK
	assert check_status(reddit, "gone") is Status.SHADOWBANNED
	assert check_status(reddit, "bad") is Status.SUSPENDED


def test_check_status_lets_other_errors_through():
	reddit = FakeReddit(redditors={"x": prawcore.exceptions.ServerError(SimpleNamespace(status_code=500))})
	with pytest.raises(prawcore.exceptions.ServerError):
		check_status(reddit, "x")


def test_inbox_counts_comments_and_messages():
	bot, _ = make_bot(FakeReddit(unread=["t1_a", "t1_b", "t4_c", "t3_other"]))
	assert bot.run_once(NOW) == []
	assert sample(bot, "bot_inbox_size", type="comments") == 2
	assert sample(bot, "bot_inbox_size", type="messages") == 1


def test_karma():
	bot, _ = make_bot(FakeReddit(karma=(277109, 105193)))
	bot.run_once(NOW)
	assert sample(bot, "bot_karma", type="comment") == 277109
	assert sample(bot, "bot_karma", type="submission") == 105193


def test_scores_cover_recent_items_only_and_expire():
	reddit = FakeReddit(
		comments=[item("c_new", 7, 1), item("c_old", 9, 3)],
		submissions=[item("s_new", 100, 4), item("s_old", 50, 6)],
	)
	bot, _ = make_bot(reddit)
	bot.run_once(NOW)
	assert sample(bot, "bot_reddit_scores", id="c_new", type="comment") == 7
	assert sample(bot, "bot_reddit_scores", id="c_old", type="comment") is None
	assert sample(bot, "bot_reddit_scores", id="s_new", type="submission") == 100
	assert sample(bot, "bot_reddit_scores", id="s_old", type="submission") is None

	bot.run_once(NOW + timedelta(days=1, hours=1))
	assert sample(bot, "bot_reddit_scores", id="c_new", type="comment") is None
	assert sample(bot, "bot_reddit_scores", id="s_new", type="submission") is None


def test_ban_alert_and_gauge_and_hourly_recheck():
	redditors = {"gone": not_found()}
	bot, alerts = make_bot(FakeReddit(redditors=redditors), ["fine", "gone"])
	assert bot.run_once(NOW) == []
	assert alerts == ["u/gone has been shadowbanned"]
	assert sample(bot, "bot_account_banned", username="gone") == 1
	assert sample(bot, "bot_account_banned", username="fine") == 0

	del redditors["gone"]
	bot.run_once(NOW + timedelta(minutes=30))
	assert len(alerts) == 1  # not due yet
	bot.run_once(NOW + timedelta(hours=1))
	assert alerts[-1] == "u/gone is no longer shadowbanned"
	assert sample(bot, "bot_account_banned", username="gone") == 0


def test_reddit_error_on_one_account_is_not_a_ban_and_spares_the_rest():
	redditors = {"flaky": prawcore.exceptions.ServerError(SimpleNamespace(status_code=500)), "gone": not_found()}
	bot, alerts = make_bot(FakeReddit(redditors=redditors), ["flaky", "gone"])
	errors = bot.run_once(NOW)
	assert len(errors) == 1 and errors[0].startswith("update_bans: ServerError")
	assert alerts == ["u/gone has been shadowbanned"]
	assert bot.accounts[0].checked is None  # tried again next loop


def test_one_failing_step_leaves_the_others_working():
	reddit = FakeReddit(unread=["t1_a"], karma=(5, 6))
	reddit.user = SimpleNamespace(me=lambda use_cache=True: (_ for _ in ()).throw(not_found()))
	bot, _ = make_bot(reddit, ["fine"])
	errors = bot.run_once(NOW)
	assert [e.split(":")[0] for e in errors] == ["update_scores", "update_karma"]
	assert sample(bot, "bot_inbox_size", type="comments") == 1
	assert sample(bot, "bot_account_banned", username="fine") == 0


def test_metrics_text_is_prometheus_exposition():
	bot, _ = make_bot(FakeReddit(karma=(1, 2)))
	bot.run_once(NOW)
	assert 'bot_karma{type="comment"} 1.0' in bot.metrics.text()
