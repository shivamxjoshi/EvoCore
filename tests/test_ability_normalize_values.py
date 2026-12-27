from abilities.normalize_values import run


def test_min_max_normalization():
    assert run({"values": [2, 4, 6]}) == {"values": [0.0, 0.5, 1.0]}


def test_constant_values_normalize_to_zero():
    assert run({"values": [3, 3]}) == {"values": [0.0, 0.0]}
