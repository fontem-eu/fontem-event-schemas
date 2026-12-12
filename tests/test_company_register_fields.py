"""What a business register says of a company itself (France: INPI's RNE)."""
import pytest

from fontem_event_schemas import EventValidationError, builders, validate

GID = "56ab66d0-e14a-59e5-9b82-e066e9483c45"


def _company(**identity):
    return builders.upsert_company(gmr_id=GID, identity=identity)


def test_a_registers_capital_and_strike_off_are_carried():
    payload = _company(share_capital=150179.0, share_capital_currency="EUR",
                       struck_off_date="2024-05-31")
    validate("UpsertCompany", 1, payload)
    assert payload["share_capital"] == 150179.0


@pytest.mark.parametrize("wrong", [
    {"share_capital": -1.0}, {"share_capital": "150 179"}, {"share_capital_currency": "euros"}])
def test_a_capital_that_is_not_an_amount_is_refused(wrong):
    with pytest.raises(EventValidationError):
        validate("UpsertCompany", 1, _company(**wrong))
