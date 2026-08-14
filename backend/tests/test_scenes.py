from app.core.scenes import boundary_from_values


def test_boundary_from_values_preserves_times_and_frames():
    b = boundary_from_values(2, 1.0, 3.5, 24, 84)
    assert b.index == 2
    assert b.start_seconds == 1.0
    assert b.end_seconds == 3.5
    assert b.start_frame == 24
    assert b.end_frame == 84
