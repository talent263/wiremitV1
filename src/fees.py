from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

FEE_RATE = Decimal("0.03")
MIN_FEE = Decimal("2.00")
MIN_TRANSFER_AMOUNT = Decimal("10.00")
MAX_TRANSFER_AMOUNT = Decimal("1000.00")
CENT = Decimal("0.01")


def _to_decimal(amount: Decimal | int | float | str) -> Decimal:
    if isinstance(amount, bool):
        raise ValueError("Amount must be a numeric value, not a boolean.")
    if isinstance(amount, Decimal):
        dec = amount
    elif isinstance(amount, int):
        dec = Decimal(amount)
    elif isinstance(amount, float):
        dec = Decimal(str(amount))
    elif isinstance(amount, str):
        try:
            dec = Decimal(amount.strip())
        except InvalidOperation as exc:
            raise ValueError(f"Invalid amount: {amount!r}") from exc
    else:
        raise ValueError(f"Unsupported amount type: {type(amount).__name__}")

    if not dec.is_finite():
        raise ValueError("Amount must be a finite number.")
    return dec


def calculate_fee(amount: Decimal | int | float | str) -> Decimal:
    """Calculate Wiremit transfer fee: 3% of amount, minimum USD 2.00, rounded to 2 decimals."""
    dec_amount = _to_decimal(amount)
    if dec_amount <= Decimal("0"):
        raise ValueError("Amount must be greater than 0.")

    raw_fee = (dec_amount * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return raw_fee if raw_fee >= MIN_FEE else MIN_FEE


def validate_transfer_amount(amount: Decimal | int | float | str) -> Decimal:
    """Validate transfer amount is within [USD 10.00, USD 1,000.00] and quantize to 2 decimals."""
    dec_amount = _to_decimal(amount)
    if dec_amount < MIN_TRANSFER_AMOUNT or dec_amount > MAX_TRANSFER_AMOUNT:
        raise ValueError(
            f"Transfer amount must be between USD {MIN_TRANSFER_AMOUNT} and USD {MAX_TRANSFER_AMOUNT}."
        )
    return dec_amount.quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_transfer_breakdown(
    amount: Decimal | int | float | str,
) -> tuple[Decimal, Decimal, Decimal]:
    """Validate transfer amount and return (amount_2dp, fee_2dp, total_2dp)."""
    valid_amount = validate_transfer_amount(amount)
    fee = calculate_fee(valid_amount)
    total = (valid_amount + fee).quantize(CENT, rounding=ROUND_HALF_UP)
    return valid_amount, fee, total
