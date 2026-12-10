from decimal import Decimal
import pytest

from src.fees import calculate_fee, calculate_transfer_breakdown


@pytest.mark.parametrize(
    ("amount", "expected_fee"),
    [
        ("2.00", Decimal("2.00")),
        ("10.00", Decimal("2.00")),
        ("30.00", Decimal("2.00")),
        ("50.00", Decimal("2.00")),
        ("66.67", Decimal("2.00")),
        ("100.00", Decimal("3.00")),
        ("1000.00", Decimal("30.00")),
    ],
)
def test_calculate_fee_brief_cases(amount: str, expected_fee: Decimal) -> None:
    assert calculate_fee(amount) == expected_fee


def test_calculate_fee_rounds_half_up_to_cents() -> None:
    assert calculate_fee("125.50") == Decimal("3.77")


def test_calculate_transfer_breakdown() -> None:
    amount, fee, total = calculate_transfer_breakdown("250.00")
    assert amount == Decimal("250.00")
    assert fee == Decimal("7.50")
    assert total == Decimal("257.50")


@pytest.mark.parametrize("invalid_amount", ["0", "-5.00", "abc", float("nan"), float("inf")])
def test_calculate_fee_rejects_invalid_values(invalid_amount) -> None:
    with pytest.raises(ValueError):
        calculate_fee(invalid_amount)


@pytest.mark.parametrize("bad_transfer_amount", ["9.99", "1000.01", "-20.00"])
def test_validate_transfer_amount_bounds(bad_transfer_amount: str) -> None:
    with pytest.raises(ValueError):
        calculate_transfer_breakdown(bad_transfer_amount)
