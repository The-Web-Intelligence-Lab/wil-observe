from experiments.temporal_benchmark import benchmark


def test_reference_price_transitions():
    assert benchmark() == {
        "observations": 28,
        "tp": 5,
        "fp": 0,
        "fn": 0,
        "negative_steps": 13,
        "traceable": 5,
        "repeatable": True,
    }
