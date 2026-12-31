"""Unit tests for Twitch chat velocity & hype spike detection edge cases."""

import importlib.util
import json
from pathlib import Path

_MODULE_PATH = Path(__file__).resolve().parents[1] / "src" / "twitch_clipper" / "hype_detector.py"
_SPEC = importlib.util.spec_from_file_location("hype_detector", _MODULE_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)
detect_hype_moments = _MOD.detect_hype_moments


def _write_chat(tmp_path: Path, comments: list[dict]) -> str:
    chat_path = tmp_path / "chat.json"
    chat_path.write_text(json.dumps({"comments": comments}), encoding="utf-8")
    return str(chat_path)


def _baseline_comments(
    start_sec: float = 300.0,
    end_sec: float = 900.0,
    step_sec: float = 15.0,
    per_step: int = 1,
) -> list[dict]:
    comments = []
    offset = start_sec
    idx = 0
    while offset <= end_sec:
        for _ in range(per_step):
            comments.append(
                {
                    "content_offset_seconds": offset,
                    "commenter": {"name": f"viewer_{idx}"},
                    "message": {"body": "nice play"},
                }
            )
            idx += 1
        offset += step_sec
    return comments


def test_min_messages_per_window_gates_low_volume_hype_spike(tmp_path: Path) -> None:
    comments = _baseline_comments()
    # 6 heavily emote-weighted messages at t=602s beat sigma threshold, but stay below min_messages_per_window=16
    for i in range(6):
        comments.append(
            {
                "content_offset_seconds": 602.0 + i * 0.2,
                "commenter": {"name": f"hype_{i}"},
                "message": {"body": "OMEGALUL KEKW POG"},
            }
        )
    chat_file = _write_chat(tmp_path, comments)

    assert (
        detect_hype_moments(
            chat_file,
            min_spike_sigma=1.5,
            min_messages_per_window=16,
            viewers=0,
        )
        == []
    )

    moments = detect_hype_moments(
        chat_file,
        min_spike_sigma=1.5,
        min_messages_per_window=6,
        viewers=0,
    )
    assert len(moments) == 1
    assert 595 <= moments[0]["peak_sec"] <= 610
    assert moments[0]["msg_count_15s"] >= 6
    assert moments[0]["min_msgs_required"] == 6


def test_min_spike_sigma_filters_moderate_bursts(tmp_path: Path) -> None:
    comments = _baseline_comments()
    for i in range(18):
        comments.append(
            {
                "content_offset_seconds": 602.0 + i * 0.1,
                "commenter": {"name": f"burst_{i}"},
                "message": {"body": "POG"},
            }
        )
    chat_file = _write_chat(tmp_path, comments)

    moderate = detect_hype_moments(
        chat_file,
        min_spike_sigma=2.0,
        min_messages_per_window=10,
        viewers=0,
    )
    assert len(moderate) == 1
    z_score = moderate[0]["z_score"]
    assert z_score >= 2.0

    strict = detect_hype_moments(
        chat_file,
        min_spike_sigma=z_score + 1.0,
        min_messages_per_window=10,
        viewers=0,
    )
    assert strict == []


def test_uniform_baseline_zero_std_and_bot_filtering(tmp_path: Path) -> None:
    # Uniform stream with 2 messages every 5s -> std_score == 0; bot spam must be ignored.
    comments = _baseline_comments(start_sec=300.0, end_sec=700.0, step_sec=5.0, per_step=2)
    for i in range(25):
        comments.append(
            {
                "content_offset_seconds": 502.0 + i * 0.1,
                "commenter": {"name": "Nightbot"},
                "message": {"body": "OMEGALUL POGGERS"},
            }
        )
    chat_file = _write_chat(tmp_path, comments)

    moments = detect_hype_moments(
        chat_file,
        min_spike_sigma=2.6,
        min_messages_per_window=16,
        viewers=0,
    )
    assert moments == []
