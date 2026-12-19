from personal_utils.scores import ScoreTracker, window


def test_window_grows_with_score():
	assert [window(s) for s in (0, 9, 10, 99, 100, 499, 500)] == [25, 25, 50, 50, 75, 75, 100]


def test_record_averages_readings():
	tracker = ScoreTracker()
	assert tracker.record("comment", "a", 1) == 1
	assert tracker.record("comment", "a", 4) == 2  # 2.5 rounds to even
	assert tracker.record("comment", "a", 4) == 3


def test_old_readings_drop_out_of_the_window():
	tracker = ScoreTracker()
	for _ in range(25):
		tracker.record("comment", "a", 1)
	for _ in range(25):
		tracker.record("comment", "a", 5)
	assert tracker.record("comment", "a", 5) == 5


def test_same_id_of_different_kinds_is_kept_apart():
	tracker = ScoreTracker()
	tracker.record("comment", "a", 10)
	assert tracker.record("submission", "a", 20) == 20


def test_prune_forgets_only_missing_items_of_that_kind():
	tracker = ScoreTracker()
	tracker.record("comment", "a", 1)
	tracker.record("comment", "b", 1)
	tracker.record("submission", "a", 1)
	assert tracker.prune("comment", {"b"}) == ["a"]
	assert tracker.prune("comment", {"b"}) == []
	assert tracker.prune("submission", {"a"}) == []
