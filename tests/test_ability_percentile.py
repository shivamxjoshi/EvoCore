from abilities.percentile import run


def test_nearest_rank_percentile():
    assert run({"values": [1, 2, 3, 4], "percentile": 75}) == {"value": 3}
