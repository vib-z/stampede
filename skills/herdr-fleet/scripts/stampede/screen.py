"""The screen brief downloaded by the local recording editor."""
from typing import NamedTuple


class ScreenBrief(NamedTuple):
    ask: str
    pictures: tuple


def decode(ask: str) -> ScreenBrief:
    """Return the text for the lead and ordered PNG bytes for the job folder."""
    return ScreenBrief(ask, ())
