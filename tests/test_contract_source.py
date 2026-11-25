"""A contract from a national register (Portugal's BASE) has no TED notice:
it is identified by its source, the register's own id and its contract key."""
from __future__ import annotations

import pytest

from fontem_event_schemas import EventValidationError, builders, validate


def _base(**over):
    fields = {
        "source": "base-pt", "source_id": "11486932", "contract_key": "base-pt:11486932",
        "source_procedure_id": "7256/2025",
        "title": "Prestação de Serviços de Exploração da Lavandaria",
        "authority_id": "48658cc3-899d-534f-ac62-98a035697e7c", "value_eur": 236343.29,
        "signed_date": "2025-06-05", "decision_date": "2025-05-20", "publication_date": "2025-06-09",
        "contract_type": "Aquisição de serviços", "procedure_type": "open",
        "procedure_type_raw": "Concurso público", "base_price_eur": 250000.0,
        "contract_status": "Celebrado", "notice_reference": "7256/2025", "execution_days": 365,
        "cpv": "98310000", "nuts": "PT11A", "country": "PRT", "tenders_received": 3,
        "parties": [builders.contract_party(
            company_gmr_id="5f1c1d7e-1a1b-5c1d-9e1f-0a1b2c3d4e5f",
            name="Lavandarias Exemplo, Lda", role="winner")],
    }
    fields.update(over)
    return builders.upsert_contract(**fields)


def test_a_base_contract_validates_without_a_ted_notice_id():
    payload = _base()
    assert "ted_notice_id" not in payload
    validate("UpsertContract", 1, payload)


def test_a_ted_contract_still_needs_nothing_else():
    validate("UpsertContract", 1, builders.upsert_contract(ted_notice_id="b9aa7947"))


@pytest.mark.parametrize("missing", ["source_id", "contract_key"])
def test_a_register_contract_must_name_its_id_and_key(missing):
    payload = _base()
    del payload[missing]
    with pytest.raises(EventValidationError):
        validate("UpsertContract", 1, payload)


def test_no_ted_notice_and_no_register_is_rejected():
    payload = _base()
    del payload["source"]
    with pytest.raises(EventValidationError):
        validate("UpsertContract", 1, payload)


def test_only_known_sources():
    with pytest.raises(EventValidationError):
        validate("UpsertContract", 1, _base(source="base-es"))
