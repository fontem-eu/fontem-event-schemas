"""What tender notices say of a company record, carried whole."""
import pytest

from fontem_event_schemas import EventValidationError, builders, validate

GID = "56ab66d0-e14a-59e5-9b82-e066e9483c45"

PROFILE = {
    "notice_postal_codes": ["94523", "31000"], "notice_cities": ["RUNGIS CEDEX", "Toulouse"],
    "notice_nuts": ["FR107"], "notice_websites": ["trescal.com"],
    "notice_email_domains": ["trescal.com"], "notice_size": "large", "notice_listed": False,
    "notice_natural_person": False, "notice_owner_countries": ["FRA"],
}


def test_a_profile_is_carried_and_valid():
    payload = builders.upsert_company(gmr_id=GID, notice_profile=PROFILE)
    validate("UpsertCompany", 1, payload)
    assert payload["notice_postal_codes"] == ["94523", "31000"]
    assert payload["notice_listed"] is False


def test_what_a_profile_leaves_out_is_cleared():
    payload = builders.upsert_company(gmr_id=GID, notice_profile={"notice_cities": ["Toulouse"],
                                                                  "notice_websites": []})
    validate("UpsertCompany", 1, payload)
    assert payload["notice_websites"] is None and payload["notice_postal_codes"] is None
    assert set(builders.NOTICE_PROFILE_FIELDS) <= set(payload)


def test_no_profile_says_nothing_of_it():
    payload = builders.upsert_company(gmr_id=GID, name="Trescal")
    assert not set(builders.NOTICE_PROFILE_FIELDS) & set(payload)


def test_an_unknown_profile_field_is_refused():
    with pytest.raises(ValueError):
        builders.upsert_company(gmr_id=GID, notice_profile={"notice_street": ["Rue X 1"]})


@pytest.mark.parametrize("wrong", [
    {"notice_owner_countries": ["FR"]}, {"notice_postal_codes": "94523"},
    {"notice_websites": [f"x{i}.eu" for i in range(21)]}])
def test_a_wrong_profile_is_refused(wrong):
    with pytest.raises(EventValidationError):
        validate("UpsertCompany", 1, builders.upsert_company(gmr_id=GID, notice_profile=wrong))
