from math import isfinite
from typing import Any, Dict


def process_input(number: int) -> Dict[str, Any]:
    # Deterministic business logic for demo: compute factorial-like operation
    # and some mathematical transformations
    result = number * 2 + 10
    factorial_like = 1
    for i in range(1, min(number + 1, 10)):  # Limit to avoid large numbers
        factorial_like *= i

    return {
        "input_number": number,
        "doubled": number * 2,
        "result": result,
        "factorial_like": factorial_like,
        "is_even": number % 2 == 0,
        "square": number ** 2
    }
