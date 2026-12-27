from abilities.batch_items import run


def test_batches_cover_items_in_order():
    assert run({"items": [1, 2, 3], "size": 2}) == {"batches": [[1, 2], [3]]}


def test_batch_size_must_be_positive():
    import pytest

    with pytest.raises(ValueError):
        run({"items": [1], "size": 0})


def test_batch_count_is_opt_in():
    assert run({"items": [1, 2, 3], "size": 2, "include_count": True}) == {
        "batches": [[1, 2], [3]],
        "item_count": 3,
    }
