"""A supplier who is a natural person: neutral label in name, the person's
name in private_name."""
from fontem_event_schemas import builders, validate


def test_a_natural_person_validates_with_a_private_name():
    payload = builders.upsert_company(
        gmr_id="5f1c1d7e-1a1b-5c1d-9e1f-0a1b2c3d4e5f", name="Pessoa singular", country="PRT",
        identity={"entity_kind": "NATURAL_PERSON", "private_name": "Filomena Guimarães Ferreira"})
    assert payload["private_name"] == "Filomena Guimarães Ferreira"
    validate("UpsertCompany", 1, payload)
