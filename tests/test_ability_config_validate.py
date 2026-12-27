from abilities.config_validate import run


def test_target_capability_returns_input_as_result():
    assert run({'value': 1}) == {'result': {'value': 1}}
