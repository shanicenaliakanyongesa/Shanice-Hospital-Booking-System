from scripts.seed import seed


def test_seed_is_repeatable(db):
    first = seed(db)
    second = seed(db)
    assert first["doctors"] == 5
    assert first["patients"] == 5
    assert second == {"doctors": 0, "working_hours": 0, "patients": 0}
