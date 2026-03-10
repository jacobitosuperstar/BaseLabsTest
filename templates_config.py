"""
Shared Jinja2 templates instance with custom filters.
Import `templates` from here — never instantiate Jinja2Templates elsewhere.
"""

from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="templates")


def _currency(value) -> str:
    if value is None:
        return "$0.00"
    try:
        return f"${float(value):,.2f}"
    except (TypeError, ValueError):
        return "$0.00"


def _percent(value) -> str:
    if value is None:
        return "0.00%"
    try:
        return f"{float(value):.2f}%"
    except (TypeError, ValueError):
        return "0.00%"


templates.env.filters["currency"] = _currency
templates.env.filters["percent"] = _percent
