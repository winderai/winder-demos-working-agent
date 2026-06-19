"""The Usage value object: accumulation and round-tripping through the cache format."""

from invoice_agent.usage import Usage


def test_plus_sums_input_and_output_apart() -> None:
    total = Usage(input_tokens=10, output_tokens=4).plus(Usage(input_tokens=3, output_tokens=6))
    assert total == Usage(input_tokens=13, output_tokens=10)
    assert total.total_tokens == 23


def test_plus_does_not_mutate_either_operand() -> None:
    start = Usage(input_tokens=1, output_tokens=1)
    start.plus(Usage(input_tokens=9, output_tokens=9))
    assert start == Usage(input_tokens=1, output_tokens=1)


def test_dict_round_trip() -> None:
    usage = Usage(input_tokens=120, output_tokens=45)
    assert Usage.from_dict(usage.as_dict()) == usage
