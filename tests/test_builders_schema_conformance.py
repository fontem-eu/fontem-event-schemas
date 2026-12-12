"""Every builder must emit a payload its own schema accepts.

Two of the seventeen builders had tests. The rest were published to the
event log on trust: a builder that emits a field the schema forbids, or
omits one it requires, produces events that every sink rejects into the
DLQ — and nothing here would have caught it, because the schema-parity
tests pin the *schemas* to each other, not the builders to the schemas.

Each case below is the minimal call a producer actually makes. If a
schema gains a required field, or a builder starts emitting a stray key,
these fail at the builder rather than in production.
"""
from __future__ import annotations

import pytest

from fontem_event_schemas import builders, validate

# (event_type, builder, minimal kwargs a real producer passes)
_CASES = [
    ("UpsertSanctionedEntity", builders.upsert_sanctioned_entity,
     {"entity_id": "e-1", "eu_reference": "EU.27.1"}),
    ("UpsertFiling", builders.upsert_filing,
     {"gmr_id": "g-1", "year": 2026, "source": "edgar"}),
    ("UpsertCompany", builders.upsert_company,
     {"gmr_id": "g-1", "name": "ACME S.A.", "country": "PRT"}),
    ("UpsertInvestmentFund", builders.upsert_investment_fund,
     {"gmr_id": "g-2", "name": "Fund I"}),
    ("UpsertListing", builders.upsert_listing,
     {"ticker": "ACME", "company_gmr_id": "g-1"}),
    ("UpsertAuthority", builders.upsert_authority,
     {"authority_id": "a-1", "name": "Camara Municipal"}),
    ("UpsertTaxonomyCode", builders.upsert_taxonomy_code,
     {"system": "cpv", "code": "35611500"}),
    ("UpsertRelationship", builders.upsert_relationship,
     {"src_iri": "urn:a", "dst_iri": "urn:b", "predicate": "SUBSIDIARY_OF"}),
    ("UpsertDisclosure", builders.upsert_disclosure,
     {"system": "cdp", "disclosure_id": "d-1"}),
    ("UpsertExchangeRate", builders.upsert_exchange_rate,
     {"base": "USD", "target": "EUR", "date": "2026-08-26", "rate": 0.92}),
    ("UpsertTradeFlow", builders.upsert_trade_flow,
     {"reporter": "HUN", "partner": "RUS", "product": "2709", "flow": "import",
      "year": 2026, "monthly_value_eur": [65482901.67] + [0] * 11,
      "monthly_quantity_kg": [168243000] + [0] * 11}),
    ("UpsertTradeTotal", builders.upsert_trade_total,
     {"reporter": "HUN", "partner": "RUS", "flow": "import", "year": 2026,
      "monthly_value_eur": [412000000.5] + [0] * 11,
      "monthly_quantity_kg": [782000000] + [0] * 11}),
    ("UpsertArmedConflict", builders.upsert_armed_conflict,
     {"conflict_id": 13243, "location": "Russia (Soviet Union), Ukraine",
      "side_a": "Government of Russia (Soviet Union)",
      "side_b": "Government of Ukraine", "incompatibility": 3,
      "years": {2022: (2, 2)},
      "episodes": [{"start_date": "2022-02-24", "start_precision": 1}],
      "participants": [], "version": "26.1"}),
    ("UpsertTerritorialChange", builders.upsert_territorial_change,
     {"change_id": 890, "year": 2014, "version": "6"}),
    ("TranslateAuthorityName", builders.translate_authority_name,
     {"authority_id": "a-1", "name": "Câmara",
      "translations": {"en": "City Council"}}),
    ("TranslateContractTitle", builders.translate_contract_title,
     {"contract_key": "344226-2021", "ted_notice_id": "344226-2021",
      "title": "Roboty budowlane", "translations": {"en": "Construction works"},
      "source_lang_origin": "stated", "source_lang": "pl"}),
    ("RetireContractNotice", builders.retire_contract_notice,
     {"ted_notice_id": "2019/S 200-484950", "superseded_by": "484950-2019"}),
    ("RetireRegisterContract", builders.retire_register_contract,
     {"contract_key": "decp-fr:a", "source": "decp-fr", "superseded_by": "decp-fr:b"}),
    ("RetractRelationship", builders.retract_relationship,
     {"src_iri": "http://data.fontem.eu/id/Company/a", "dst_iri": "http://data.fontem.eu/id/Company/b",
      "predicate": "owns", "source_dataset": "amf-bdif"}),
    ("RetractMintedEntity", builders.retract_minted_entity,
     {"entity_iri": "http://data.fontem.eu/id/Person/a", "source_dataset": "amf-bdif"}),
    ("MapVenueCodes", builders.map_venue_codes,
     {"mic": "XLIS", "openfigi_codes": ["PL"], "yahoo_exchange": "LIS",
      "yahoo_suffix": "LS", "openfigi_probes": 5, "openfigi_answers": 5,
      "yahoo_probes": 8, "yahoo_agreeing": 7, "mapped_at": "2026-11-23"}),
    ("UpsertVenue", builders.upsert_venue,
     {"mic": "ENXL", "operating_mic": "XLIS", "level": "SGMT",
      "name": "EURONEXT ACCESS LISBON", "status": "ACTIVE",
      "market_category": "MLTF", "country_iso2": "PT", "country": "PRT",
      "created": "2007-08-27", "updated": "2023-10-23"}),
    ("UnlinkListing", builders.unlink_listing,
     {"ticker": "B9Y", "company_gmr_id": "cd4d1c19-4e75-5a8e-8fb8-3b2fdb315b8a",
      "exchange": "GR", "isin": "GB0002869419",
      "owner_leis": ["213800W7Q4V2ZI8LIW31"]}),
    ("TranslateDisclosureTitle", builders.translate_disclosure_title,
     {"system": "eu-cohesion", "disclosure_id": "Q7", "title": "Fondų fondas",
      "translations": {"en": "Fund of Funds"}, "source_lang_origin": "detected",
      "source_lang": "lt", "detected_by": "nebius:google/gemma-3-27b-it"}),
    ("AssertSameAs", builders.assert_same_as,
     {"a_iri": "urn:a", "b_iri": "urn:b", "confidence": 0.97,
      "method": "lei_exact"}),
    ("UpsertPetition", builders.upsert_petition,
     {"system": "eci", "petition_id": "p-1"}),
    ("SummarizePetitionObjectives", builders.summarize_petition_objectives,
     {"system": "eu-eci", "petition_id": "p-1", "objectives": "Stop it.",
      "summaries": {"en": "Asks to stop it."}}),
    ("TranslateDisclosureText", builders.translate_disclosure_text,
     {"system": "eu-lobbying", "disclosure_id": "d-1", "field": "goals",
      "text": "Vertreten.", "translations": {"en": "Representing."},
      "source_lang_origin": "detected", "source_lang": "de"}),
    ("SummarizeDisclosureText", builders.summarize_disclosure_text,
     {"system": "eu-lobbying", "disclosure_id": "d-1", "field": "goals",
      "text": "Vertreten.", "summaries": {"de": "Vertritt.", "en": "Represents."}}),
    ("RetractSameAs", builders.retract_same_as,
     {"a_iri": "urn:a", "b_iri": "urn:b",
      "reason": "different registration numbers"}),
    ("UpsertFrameworkAgreement", builders.upsert_framework_agreement,
     {"framework_id": "afc0e4f6-c140-435b-8f60-b1bf37e6860e"}),
    ("UpsertDataSource", builders.upsert_data_source,
     {"source_id": "fr-company-register", "name": "Registre national des entreprises",
      "scope": "national", "status": "planned", "status_note": "France validation (#817)",
      "country": "FRA", "theme": "corporate", "summary": "Every French company and its officers.",
      "publisher": "INPI", "url": "https://data.inpi.fr/", "licence": "INPI RNE licence",
      "access": "API/SFTP with an account", "update_freq": "daily", "producer": "register_fr",
      "cronjobs": ["etl-register-fr"], "dataset_keys": ["fr_rne"],
      "issue": "https://contribute.void42.internal/fontem/gitops/issues/817",
      "last_loaded_at": "2026-12-05T15:33:18Z"}),
    ("UpsertSourceCategory", builders.upsert_source_category,
     {"category_id": "company_register", "name": "National company register",
      "description": "Companies, their officers and, in some countries, their shareholders.",
      "theme": "corporate"}),
    ("UpsertPerson", builders.upsert_person,
     {"gmr_id": "3f1c1f0e-8a8e-5c55-9b7f-0d6f1b2b7a10", "name": "Mārtiņš Balodis",
      "first_name": "Mārtiņš", "last_name": "Balodis", "nationality": "LVA",
      "country": "LVA", "id_number": "270389-*****", "source_dataset": "lv_business_register",
      "ftm_id": "lv-00003dc2039bb49acba36b9bcc0b9fe288faf562", "aliases": ["Balodis Mārtiņš"]}),
]


@pytest.mark.parametrize("event_type,builder,kwargs",
                         _CASES, ids=[c[0] for c in _CASES])
def test_builder_output_validates_against_its_schema(event_type, builder, kwargs):
    validate(event_type, 1, builder(**kwargs))


def test_begin_graph_replace_validates():
    validate("BeginGraphReplace", 1, builders.begin_graph_replace(
        graph_iri="urn:graph:ted", label="TED"))


def test_end_graph_replace_validates():
    validate("EndGraphReplace", 1, builders.end_graph_replace(
        graph_iri="urn:graph:ted"))


def test_graph_replace_bracket_agrees_on_the_graph_iri():
    """The sink pairs these by graph_iri; a mismatch strands the replace
    bracket open and the graph never swaps."""
    begin = builders.begin_graph_replace(graph_iri="urn:g", label="L")
    end = builders.end_graph_replace(graph_iri="urn:g")
    assert begin["graph_iri"] == end["graph_iri"]


# ── null hygiene ──────────────────────────────────────────────────────────
# Unset optionals must be absent, not present-and-null. A sink that does
# `if "field" in payload` would otherwise overwrite good data with None,
# and several schemas type their optionals without allowing null.

@pytest.mark.parametrize("event_type,builder,kwargs",
                         _CASES, ids=[c[0] for c in _CASES])
def test_builder_never_emits_a_null(event_type, builder, kwargs):
    payload = builder(**kwargs)
    nulls = [k for k, v in payload.items() if v is None]
    assert not nulls, f"{event_type} emitted null for {nulls}"


# ── falsy values that carry meaning ───────────────────────────────────────
# These are guarded with `is not None`, not truthiness. Rewriting one of
# them to `if value:` would silently drop the field — an inactive company
# would stay active downstream, and a level-0 taxonomy code would lose its
# level. Cheap to break, invisible when broken.

def test_active_false_survives_on_company():
    assert builders.upsert_company(
        gmr_id="g", name="X", active=False)["active"] is False


def test_active_false_survives_on_listing():
    assert builders.upsert_listing(
        ticker="T", company_gmr_id="g", active=False)["active"] is False


def test_active_false_survives_on_investment_fund():
    assert builders.upsert_investment_fund(
        gmr_id="g", name="F", active=False)["active"] is False


def test_level_zero_survives_on_taxonomy_code():
    assert builders.upsert_taxonomy_code(
        system="cpv", code="1", level=0)["level"] == 0


def test_zero_supporters_survives_on_petition():
    assert builders.upsert_petition(
        system="eci", petition_id="p", total_supporters=0
    )["total_supporters"] == 0


def test_empty_string_is_dropped_rather_than_emitted():
    """"" is how upstream spells 'absent'; storing it creates a fake value."""
    p = builders.upsert_sanctioned_entity(
        entity_id="e", eu_reference="r", name="", nationality="PT")
    assert "name" not in p
    assert p["nationality"] == "PT"
