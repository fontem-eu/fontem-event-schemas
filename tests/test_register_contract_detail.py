"""A register contract (Portugal's BASE) with its procedure, tender-process and
modification fields, invited firms and subcontractors, validates."""

import pytest

from fontem_event_schemas import validate
from fontem_event_schemas.builders import (contract_party, upsert_authority, upsert_company,
                                           upsert_contract)

WINNER = "5f1c1d7e-1a1b-5c1d-9e1f-0a1b2c3d4e5f"
OTHER = "6f1c1d7e-1a1b-5c1d-9e1f-0a1b2c3d4e5f"


def _contract(**over):
    kw = {
        "source": "base-pt", "source_id": "11486932", "contract_key": "base-pt:11486932",
        "title": "Lavandaria", "value_eur": 236343.29, "current_value": 251000.0,
        "legal_basis": "Artigo 20.º, n.º 1, alínea d) do CCP", "legal_regime": "CCP",
        "is_centralised": False, "is_joint_procurement": False, "is_green": True,
        "framework_id": "base-pt:5715196", "framework_id_source": "base-pt",
        "framework_title": "AQ 08/2021 - combustíveis",
        "closing_date": "2025-12-31", "end_reason": "Cumprimento",
        "documents_url": "https://example.invalid/pecas", "notice_url": "https://example.invalid/dr.pdf",
        "notice_publication_date": "2025-03-01", "submission_deadline": "2025-03-31",
        "submission_days": 30, "lot_title": "Lote 1", "tenders_received": 3,
        "award_criterion_type": "price",
        "modification_count": 2, "modification_dates": ["2025-07-01", "2025-09-01"],
        "modification_values": [240000.0, 251000.0],
        "modification_grounds": ["Trabalhos complementares", None],
        "modified_execution_days": 400,
        "parties": [contract_party(company_gmr_id=WINNER, name="CJR, Lda", role="winner", sme=True),
                    contract_party(company_gmr_id=OTHER, name="Outra, SA", role="invited"),
                    contract_party(company_gmr_id=OTHER, name="Outra, SA", role="subcontractor")],
    }
    kw.update(over)
    return upsert_contract(**kw)


def test_a_register_contract_with_its_full_detail_validates():
    payload = _contract()
    validate("UpsertContract", 1, payload)
    assert payload["modification_values"] == [240000.0, 251000.0]
    assert payload["parties"][0]["sme"] is True and payload["parties"][1]["role"] == "invited"


def test_empty_register_fields_drop_out():
    payload = _contract(direct_award_reason=None, modification_dates=[], end_reason="")
    assert "direct_award_reason" not in payload and "modification_dates" not in payload
    assert "end_reason" not in payload


def test_an_unknown_register_field_is_an_error_not_a_silent_drop():
    with pytest.raises(TypeError, match="legal_basiss"):
        _contract(legal_basiss="typo")


def test_an_unknown_party_role_fails_validation():
    payload = _contract()
    payload["parties"][1]["role"] = "observer"
    with pytest.raises(Exception):
        validate("UpsertContract", 1, payload)


def test_a_supplier_seat_and_a_buyer_activity_validate():
    validate("UpsertCompany", 1, upsert_company(gmr_id=WINNER, name="CJR", country="PRT",
                                                identity={"nuts": "PT16G"}))
    validate("UpsertAuthority", 1, upsert_authority(authority_id=OTHER, name="Câmara",
                                                    nuts="PT16G", authority_type="Autoridade local",
                                                    main_activity="Serviços públicos gerais"))
