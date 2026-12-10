import re
from datetime import date

MONTHS = [
    "stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca",
    "lipca", "sierpnia", "września", "października", "listopada", "grudnia",
]


def describe_date(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year} ({day:%d.%m.%Y})"


def date_visible(day: date, text: str) -> bool:
    month = MONTHS[day.month - 1]
    formats = [
        rf"{day:%Y-%m-%d}",
        rf"0?{day.day} {month}",
        rf"0?{day.day} {month[:3]}\b",
        rf"0?{day.day}[./-]{day:%m}",
    ]
    return re.search(rf"(?<!\d)({'|'.join(formats)})", text, re.IGNORECASE) is not None
