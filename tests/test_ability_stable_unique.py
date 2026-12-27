from abilities.stable_unique import run


def test_stable_unique_preserves_order():
    assert run({"items": [2, 1, 2, 3, 1]}) == {"items": [2, 1, 3]}


def test_stable_unique_rejects_non_list():
    import pytest

    with pytest.raises(TypeError):
        run({"items": "not a list"})
