"""A contract of France's essential procurement data (DECP): its clauses, the
ids its feeds give it, and the retirement of a copy merged into another."""

import pytest

from fontem_event_schemas import EventValidationError, builders, validate

KEY = "decp-fr:200070324000212023-010SER_71241000"


def _contract(**over):
    fields = {
        "source": "decp-fr", "source_id": "200070324000212023-010SER_71241000",
        "contract_key": KEY, "source_procedure_id": "200070324:2023-12:etude-de-faisabilite",
        "source_ids": ["200070324000212023-010SER_71241000", "20007032400021202301000_71241000"],
        "source_feeds": ["pes_marche_2024", "pes_marche_legacy"],
        "title": "Etude de faisabilité", "title_lang": "fr", "country": "FRA",
        "value_eur": 397833.0, "value_currency": "EUR", "current_value": 424158.89,
        "signed_date": "2023-12-21", "price_form": "Forfaitaire",
        "price_types": "Définitif révisable", "purchasing_techniques": "Sans objet",
        "execution_terms": "Tranches", "general_terms": "Prestations intellectuelles",
        "social_considerations": "Clause sociale", "environmental_considerations": "Critère environnemental",
        "is_green": True, "is_innovative": False, "has_advance": True, "advance_rate": 0.05,
        "subcontracting_declared": False, "group_type": "Conjoint",
        "eu_origin_share": 1.0, "national_origin_share": 0.4,
        "parties": [builders.contract_party(company_gmr_id="5f1c1d7e-1a1b-5c1d-9e1f-0a1b2c3d4e5f",
                                            name="Bureau Exemple", role="winner", sme=True)],
    }
    fields.update(over)
    return builders.upsert_contract(**fields)


def test_a_decp_contract_validates_with_its_clauses():
    payload = _contract()
    validate("UpsertContract", 1, payload)
    assert payload["source_ids"][1].endswith("00_71241000")
    assert payload["is_innovative"] is False and payload["advance_rate"] == 0.05


def test_a_supplier_carries_its_activity_and_size():
    payload = builders.upsert_company(
        gmr_id="5f1c1d7e-1a1b-5c1d-9e1f-0a1b2c3d4e5f", name="Bureau Exemple", country="FRA",
        identity={"registered_as": "429157001", "activity_code": "71.12B", "size_category": "PME"})
    validate("UpsertCompany", 1, payload)
    assert payload["size_category"] == "PME"


def test_a_merged_copy_names_what_stays():
    validate("RetireRegisterContract", 1, builders.retire_register_contract(
        contract_key=KEY, source="decp-fr", superseded_by="decp-fr:other"))
    with pytest.raises(EventValidationError):
        validate("RetireRegisterContract", 1, builders.retire_register_contract(
            contract_key=KEY, source="decp-fr"))


def test_a_withdrawn_contract_needs_no_successor():
    validate("RetireRegisterContract", 1, builders.retire_register_contract(
        contract_key=KEY, source="decp-fr", reason="no_longer_published"))


def test_only_a_register_retires_its_contracts():
    with pytest.raises(EventValidationError):
        validate("RetireRegisterContract", 1, builders.retire_register_contract(
            contract_key="b9aa7947", source="ted", reason="no_longer_published"))


def test_a_call_off_names_its_framework_and_a_repeated_ceiling_its_doubt():
    payload = _contract(framework_id="decp-fr:200070324:2021AC04", framework_id_source="decp-fr",
                        value_low_confidence=True, value_quality_flag="repeated_ceiling")
    validate("UpsertContract", 1, payload)
