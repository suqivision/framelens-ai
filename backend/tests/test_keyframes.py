import numpy as np

from app.core.keyframes import candidate_timestamps, select_hero_timestamp
from app.core.scenes import boundary_from_values


def test_candidate_timestamps_stay_inside_shot_edges():
    b = boundary_from_values(0, 10.0, 14.0, 240, 336)
    ts = candidate_timestamps(b)
    assert 10.0 < ts["start"] < ts["middle"] < ts["end"] < 14.0
    assert ts["middle"] == 12.0


def test_select_hero_timestamp_falls_back_to_midpoint_without_samples():
    b = boundary_from_values(0, 2.0, 6.0, 48, 144)
    assert select_hero_timestamp(b, []) == 4.0


def test_select_hero_prefers_sharper_stable_frame():
    b = boundary_from_values(0, 0.0, 4.0, 0, 96)
    flat = np.full((32, 32, 3), 120, dtype=np.uint8)
    sharp = flat.copy()
    sharp[::2, ::2] = 255
    sharp[1::2, 1::2] = 0
    samples = [(1.5, flat), (2.0, sharp), (2.5, flat)]
    assert select_hero_timestamp(b, samples) == 2.0


def test_candidate_end_timestamp_targets_last_decodable_frame_not_exclusive_boundary():
    # 18 frames at 12 fps span [0.0, 1.5), so the last real frame starts at 17/12.
    b = boundary_from_values(1, 0.75, 1.5, 9, 18)

    ts = candidate_timestamps(b)

    assert ts["end"] <= 17 / 12
    assert ts["end"] > ts["middle"]


def test_single_frame_shot_samples_only_the_decodable_frame_start():
    b = boundary_from_values(0, 0.0, 1 / 30, 0, 1)

    ts = candidate_timestamps(b)

    assert ts == {"start": 0.0, "middle": 0.0, "end": 0.0}
