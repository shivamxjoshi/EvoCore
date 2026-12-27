from abilities.retry_delay import run


def test_retry_delay_is_exponential_and_capped():
    assert run({"attempt": 3, "base_seconds": 2, "max_seconds": 10}) == {"delay_seconds": 10}
