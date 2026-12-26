import json

import pytest

from src.twitch_clipper.hype_detector import detect_hype_moments


@pytest.fixture
def chat(tmp_path):
    # After the intro and outro, 15 windows remain. Each has three messages
    # except the three overlapping the burst, which have 18. Neutral text
    # keeps score equal to count, so the mean is 6 and standard deviation 6.
    comments = [
        {"content_offset_seconds": second, "message": {"body": "hello"}}
        for second in range(300, 391, 5)
        for _ in range(16 if second == 345 else 1)
    ]
    path = tmp_path / "chat.json"
    path.write_text(json.dumps({"comments": comments}), encoding="utf-8")
    return path


def test_spike_at_both_thresholds_is_included(chat):
    peak, = detect_hype_moments(chat, min_spike_sigma=2, min_messages_per_window=18)
    assert peak["msg_count_15s"] == 18
    assert peak["z_score"] == 2


def test_sigma_above_spike_rejects_enough_messages(chat):
    assert detect_hype_moments(chat, min_spike_sigma=2.01, min_messages_per_window=18) == []


def test_too_few_messages_rejects_an_otherwise_strong_spike(chat):
    assert detect_hype_moments(chat, min_spike_sigma=1, min_messages_per_window=19) == []
