import pytest
from sgpal import commerce


@pytest.fixture
def fixed_shop(monkeypatch):
    """Stable legacy prices for transaction, account and room regression tests."""
    monkeypatch.setattr(commerce, 'daily_shop', lambda: {
        'day': '2026-12-10', 'refreshes_at': '2026-12-11T00:00:00+08:00',
        'items': commerce.BASE_ITEMS})
