"""Builder coverage for the value-quality fields on upsert_contract.

The schema/example tests validate shapes; this exercises the builder
itself — that it threads the new value-quality fields through, drops
None/empty, and that its output validates against the schema (including
the bool fields, which must survive even when False).
"""
import pytest

from fontem_event_schemas import builders, validate
from fontem_event_schemas.validate import EventValidationError


def test_upsert_contract_threads_value_quality_fields():
    """All value-quality fields land on the payload and it validates."""
    p = builders.upsert_contract(
        ted_notice_id="35ecc2b8",
        title="AQUISICAO DE AERONAVES",
        value_eur=7_274_615.93,
        value_currency="EUR",
        value_original=7_274_615.93,
        estimated_value_eur=7_317_073.17,
        value_payable_eur=7_274_615_930.0,
        value_confidence=0.71,
        value_confidence_consistency=0.71,
        value_confidence_plausibility=1.0,
        value_quality_flag="ok",
        value_low_confidence=False,
        value_payable_discrepancy=True,
        cpv="35611500",
        country="PRT",
    )
    assert p["estimated_value_eur"] == 7_317_073.17
    assert p["value_payable_eur"] == 7_274_615_930.0
    assert p["value_confidence"] == 0.71
    assert p["value_quality_flag"] == "ok"
    # False bool must be preserved (it is meaningful: kept and counted).
    assert p["value_low_confidence"] is False
    assert p["value_payable_discrepancy"] is True
    validate("UpsertContract", 1, p)  # raises on failure


def test_upsert_contract_flagged_value_validates():
    """A flagged (low-confidence) contract payload validates."""
    p = builders.upsert_contract(
        ted_notice_id="greek-drama",
        value_eur=1_073_062_200_000.0,
        estimated_value_eur=1_083_901.24,
        value_confidence=0.0,
        value_quality_flag="implausible_magnitude",
        value_low_confidence=True,
    )
    assert p["value_low_confidence"] is True
    assert p["value_quality_flag"] == "implausible_magnitude"
    validate("UpsertContract", 1, p)


def test_upsert_contract_omits_unset_value_quality_fields():
    """Unset value-quality fields are omitted from the payload."""
    p = builders.upsert_contract(ted_notice_id="minimal")
    for k in (
        "estimated_value_eur", "value_payable_eur", "value_confidence",
        "value_quality_flag", "value_low_confidence",
        "value_payable_discrepancy",
    ):
        assert k not in p
    validate("UpsertContract", 1, p)


def test_upsert_contract_threads_integrity_fields():
    """Tender-integrity fields land on the payload and it validates."""
    p = builders.upsert_contract(
        ted_notice_id="integrity-1",
        procedure_type="open",
        tenders_received=1,
        award_criterion_type="price",
        submission_deadline="2026-03-01",
        is_framework=False,
        eu_funded=True,
        funding_programme="RRF",
    )
    assert p["procedure_type"] == "open"
    assert p["tenders_received"] == 1            # single-bidder signal
    assert p["award_criterion_type"] == "price"
    assert p["submission_deadline"] == "2026-03-01"
    assert p["is_framework"] is False            # meaningful False preserved
    assert p["eu_funded"] is True
    assert p["funding_programme"] == "RRF"
    validate("UpsertContract", 1, p)             # raises on failure


def test_upsert_contract_threads_modification_before_values():
    """The pre-modification before-values thread through and validate —
    the corruption-signal delta pairs value_before_* with value_*
    (here the €1,092 -> €2,184 doubling from a real legacy F20)."""
    p = builders.upsert_contract(
        ted_notice_id="24082-2024",
        value_eur=2184.6,
        value_currency="EUR",
        value_original=2184.6,
        value_before_eur=1092.3,
        value_before_original=1092.3,
    )
    assert p["value_before_eur"] == 1092.3
    assert p["value_before_original"] == 1092.3
    validate("UpsertContract", 1, p)


def test_upsert_contract_omits_unset_before_values():
    """Non-modification contracts carry no before-values."""
    p = builders.upsert_contract(ted_notice_id="minimal")
    assert "value_before_eur" not in p
    assert "value_before_original" not in p


def test_upsert_investment_fund_validates_and_omits_unset():
    from fontem_event_schemas import validate
    from fontem_event_schemas.builders import upsert_investment_fund
    payload = upsert_investment_fund(
        gmr_id="0b6cbfa6-6a30-5efc-9b4f-3e56d0f3f5a2",
        name="EXAMPLE UCITS FUND",
        lei="2138008K5B3Z4E8DHN12",
        fund_type="Open-End Fund",
    )
    assert "country" not in payload      # unset fields stay absent
    assert payload["fund_type"] == "Open-End Fund"
    validate("UpsertInvestmentFund", 1, payload)   # raises on failure


def test_upsert_listing_threads_security_type():
    from fontem_event_schemas import validate
    from fontem_event_schemas.builders import upsert_listing
    payload = upsert_listing(
        ticker="EGL", company_gmr_id="0b6cbfa6-6a30-5efc-9b4f-3e56d0f3f5a2",
        exchange="PL", security_type="Common Stock",
    )
    assert payload["security_type"] == "Common Stock"
    validate("UpsertListing", 1, payload)


def test_upsert_listing_omits_unset_security_type():
    from fontem_event_schemas.builders import upsert_listing
    payload = upsert_listing(
        ticker="EGL", company_gmr_id="0b6cbfa6-6a30-5efc-9b4f-3e56d0f3f5a2",
    )
    assert "security_type" not in payload


def test_fund_security_type_taxonomy():
    from fontem_event_schemas.securities import (
        COMPANY_SECURITY_TYPES2,
        FUND_SECURITY_TYPES2,
        is_fund_security_type,
    )
    assert "Common Stock" in COMPANY_SECURITY_TYPES2
    assert "Mutual Fund" in FUND_SECURITY_TYPES2
    assert not COMPANY_SECURITY_TYPES2 & FUND_SECURITY_TYPES2
    assert is_fund_security_type("Open-End Fund")
    assert is_fund_security_type("ETP")
    assert not is_fund_security_type("Common Stock")
    assert not is_fund_security_type(None)


def test_upsert_contract_threads_quarantine_fields():
    from fontem_event_schemas import validate
    from fontem_event_schemas.builders import upsert_contract
    payload = upsert_contract(
        ted_notice_id="n-1",
        value_quarantined=True,
        value_quarantine_reason="implausible_magnitude",
    )
    assert payload["value_quarantined"] is True
    assert payload["value_quarantine_reason"] == "implausible_magnitude"
    validate("UpsertContract", 1, payload)
    # unset stays absent — a normal contract carries neither key
    clean = upsert_contract(ted_notice_id="n-2")
    assert "value_quarantined" not in clean


def test_upsert_company_threads_gleif_identity_block():
    """Real GLEIF values (Carlsberg A/S, LEI 5299001O0WJQYB5GYZ19) —
    the identity block is stored verbatim; unset fields stay absent."""
    from fontem_event_schemas import validate
    from fontem_event_schemas.builders import upsert_company
    p = upsert_company(
        gmr_id="00000000-0000-5000-8000-000000000001",
        name="CARLSBERG A/S", country="DNK",
        lei="5299001O0WJQYB5GYZ19", postal_code="1799",
        identity={
            "entity_kind": "GENERAL",
            "registered_as": "61056416", "registered_at": "RA000170",
            "jurisdiction": "DK", "registration_status": "ISSUED",
            "entity_creation_date": "1999-10-16",
            "address": "J.C. Jacobsens Gade 1", "city": "København V",
            "region": "DK-84",
            "aliases": ["Carlsberg Group"],
        },
    )
    assert p["entity_kind"] == "GENERAL"
    assert p["registered_as"] == "61056416"
    assert p["registered_at"] == "RA000170"
    assert p["aliases"] == ["Carlsberg Group"]
    validate("UpsertCompany", 1, p)
    # an EDGAR/other-source company that says nothing about kind carries
    # NO entity_kind key — silence, not a guess.
    silent = upsert_company(gmr_id="00000000-0000-5000-8000-000000000002",
                            name="Some LLC", cik="0000320193")
    assert "entity_kind" not in silent
    assert "aliases" not in silent
    validate("UpsertCompany", 1, silent)


def test_upsert_contract_threads_match_provenance():
    from fontem_event_schemas import validate
    from fontem_event_schemas.builders import upsert_contract
    exact = upsert_contract(ted_notice_id="n-1", company_gmr_id="g1",
                            match_tier="lei", match_confidence=1.0,
                            match_layer=2)
    assert exact["match_tier"] == "lei"
    assert exact["match_confidence"] == 1.0
    validate("UpsertContract", 1, exact)
    # a contract with no resolved company carries no provenance
    bare = upsert_contract(ted_notice_id="n-2")
    assert "match_tier" not in bare
    validate("UpsertContract", 1, bare)


def test_upsert_sanctioned_entity_threads_subject_type():
    from fontem_event_schemas.builders import upsert_sanctioned_entity
    from fontem_event_schemas.validate import validate as _validate

    person = upsert_sanctioned_entity(
        entity_id="p-1", eu_reference="EU.1.1", name="Jane Doe",
        subject_type="person", nationality="RUS",
    )
    assert person["subject_type"] == "person"
    _validate("UpsertSanctionedEntity", 1, person)

    entity = upsert_sanctioned_entity(
        entity_id="e-1", eu_reference="EU.2.2", name="ACME OAO",
        subject_type="entity",
    )
    _validate("UpsertSanctionedEntity", 1, entity)

    # pre-2026-07-14 producers say nothing about subject type — silence,
    # not a guess, and still valid.
    silent = upsert_sanctioned_entity(entity_id="s-1", eu_reference="EU.3.3")
    assert "subject_type" not in silent
    _validate("UpsertSanctionedEntity", 1, silent)

def test_upsert_petition_validates_and_omits_unset():
    from fontem_event_schemas.builders import upsert_petition
    from fontem_event_schemas.validate import validate as _validate

    full = upsert_petition(
        system="eu-eci", petition_id="ECI(2024)000007",
        title="Stop Destroying Videogames", status="ANSWERED",
        registration_date="2024-06-19", total_supporters=1294188,
        organizer_names=["Daniel ONDRUSKA"], organizer_roles=["REPRESENTATIVE"],
        registration_decision_celex="32024D1824", answer_refs=["C(2026)4110"],
    )
    assert full["total_supporters"] == 1294188
    _validate("UpsertPetition", 1, full)

    bare = upsert_petition(system="eu-eci", petition_id="ECI(2026)000001")
    assert "title" not in bare
    _validate("UpsertPetition", 1, bare)


def test_a_petition_carries_every_language_the_register_publishes():
    """The ECI register publishes official versions in up to 24 languages,
    one of them the original: all of them travel, plus the full texts."""
    link = "https://eci.ec.europa.eu/045/public/?lg="
    versions = {lang: {"title": f"Titre {lang}", "objectives": "Long text.\n• point",
                       "annex_text": "Annexe", "support_link": link + lang}
                for lang in ("bg", "cs", "da", "de", "el", "en", "es", "et", "fi", "fr", "ga",
                             "hr", "hu", "it", "lt", "lv", "mt", "nl", "pl", "pt", "ro", "sk",
                             "sl", "sv")}
    p = builders.upsert_petition(
        system="eu-eci", petition_id="ECI(2021)000006", title="Save Cruelty Free Cosmetics",
        title_lang="en", objectives="With the EU ban on cosmetics tests..." * 40,
        versions=versions, categories=["ENV", "SANTE"], register_id=1295,
        supporter_countries=["NL", "FR"], supporter_counts=[40695, 0],
        verified_supporters=1217916, partially_registered=False, total_supporters=0,
        sponsor_names=["Eurogroup for Animals", "[ANONYMIZED]"],
        sponsor_amounts_eur=[25099.38, 0.0], sponsor_private=[False, True],
    )
    assert len(p["versions"]) == 24 and len(p["objectives"]) > 500
    # Zero and False are facts, not absences.
    assert p["total_supporters"] == 0 and p["partially_registered"] is False
    validate("UpsertPetition", 1, p)


def test_a_petition_version_must_be_keyed_by_a_language_code():
    """Sinks write title_<lang>: a key that is not a lower-case code is refused."""
    p = builders.upsert_petition(system="eu-eci", petition_id="ECI(2021)000006",
                                 versions={"EN": {"title": "Upper-case key"}})
    with pytest.raises(EventValidationError):
        validate("UpsertPetition", 1, p)


def test_a_misspelled_petition_field_is_refused_by_the_builder():
    """Caught at the producer, not as a DLQ entry in every sink."""
    with pytest.raises(TypeError, match="objectivs"):
        builders.upsert_petition(system="eu-eci", petition_id="p-1", objectivs="typo")


def test_a_lobbying_goal_translation_and_its_summaryvalidate():
    """What the translation service publishes for a registrant's goals."""
    goals = "Die Interessen der deutschen Brauwirtschaft gegenüber der EU vertreten."
    t = builders.translate_disclosure_text(
        system="eu-lobbying", disclosure_id="1234567890-12", field="goals", text=goals,
        translations={"en": "Representing the German brewing industry towards the EU.",
                      "fr": " "},
        source_lang_origin="detected", source_lang="de",
        detected_by="nebius:deepseek-ai/DeepSeek-V4-Flash-0731", method="linguistics:nebius")
    assert set(t["translations"]) == {"en"}                       # blank dropped
    validate("TranslateDisclosureText", 1, t)
    s = builders.summarize_disclosure_text(
        system="eu-lobbying", disclosure_id="1234567890-12", field="goals", text=goals,
        summaries={"de": "Vertritt die deutsche Brauwirtschaft.",
                   "en": "Represents German brewers."},
        source_lang_origin="detected", source_lang="de")
    validate("SummarizeDisclosureText", 1, s)


@pytest.mark.parametrize("field", ["Goals", "goals;drop", "g", "detail goals", ""])
def test_a_disclosure_text_field_must_be_a_plain_identifier(field):
    """Sinks build property names from it (detail_<field>_<lang>)."""
    t = builders.translate_disclosure_text(
        system="eu-lobbying", disclosure_id="1", field=field, text="x",
        translations={"en": "x"}, source_lang_origin="unknown")
    with pytest.raises(EventValidationError):
        validate("TranslateDisclosureText", 1, t)


def test_a_petition_summary_validates_and_needs_the_text_it_summarises():
    """The summarised text travels so a sink can drop a stale summary."""
    s = builders.summarize_petition_objectives(
        system="eu-eci", petition_id="ECI(2024)000007", objectives="Require publishers...",
        summaries={"en": "Asks the EU to stop publishers disabling games people bought."},
        source_lang="en", method="linguistics:nebius")
    validate("SummarizePetitionObjectives", 1, s)
    s.pop("objectives")
    with pytest.raises(EventValidationError):
        validate("SummarizePetitionObjectives", 1, s)


def test_upsert_contract_threads_parties_with_every_field():
    """A two-member consortium plus a named tenderer round-trips through
    the builder and validates — every parties field exercised."""
    consortium_lead = builders.contract_party(
        company_gmr_id="00040372-dad6-5d34-882c-8b8624b4e734",
        name="VINCI CONSTRUCTION GRANDS PROJETS",
        role="winner", rank=1,
        is_consortium_member=True, tendering_party_id="TPA-0001",
        match_tier="lei", match_confidence=1.0, match_layer=2,
    )
    consortium_member = builders.contract_party(
        company_gmr_id="11111111-2222-5333-8444-666666666666",
        name="EIFFAGE GENIE CIVIL",
        role="winner", rank=1,
        is_consortium_member=True, tendering_party_id="TPA-0001",
        match_tier="name_country", match_confidence=0.95, match_layer=2,
    )
    tenderer = builders.contract_party(
        company_gmr_id="22222222-3333-5444-8555-777777777777",
        name="BOUYGUES TP",
        role="named_tenderer",
    )
    p = builders.upsert_contract(
        ted_notice_id="912f1717-1ace-413d-aa61-cd21cd6b95e7",
        company_gmr_id="00040372-dad6-5d34-882c-8b8624b4e734",
        match_tier="lei", match_confidence=1.0, match_layer=2,
        notice_kind="award", notice_type="can-standard",
        procedure_id="c0ffee00-1ace-413d-aa61-cd21cd6b95e7",
        contract_key="c0ffee00-1ace-413d-aa61-cd21cd6b95e7",
        current_value=12500000.0, is_current=True,
        parties=[consortium_lead, consortium_member, tenderer],
    )
    validate("UpsertContract", 1, p)  # raises on failure
    assert len(p["parties"]) == 3
    assert p["parties"][0]["is_consortium_member"] is True
    assert p["parties"][0]["tendering_party_id"] == "TPA-0001"
    assert p["parties"][0]["rank"] == 1
    assert p["parties"][1]["match_confidence"] == 0.95
    # non-consortium tenderer: default-false flag stays absent (compact)
    assert "is_consortium_member" not in p["parties"][2]
    assert "rank" not in p["parties"][2]
    # top-level primary-winner fields untouched by parties
    assert p["company_gmr_id"] == "00040372-dad6-5d34-882c-8b8624b4e734"
    assert p["match_tier"] == "lei"


def test_upsert_contract_parties_reject_unknown_key():
    """additionalProperties:false bites at the nested parties level."""
    import pytest
    from fontem_event_schemas import EventValidationError

    party = builders.contract_party(
        company_gmr_id="00040372-dad6-5d34-882c-8b8624b4e734",
        name="ACME SA", role="winner",
    )
    party["share_pct"] = 50  # not in the schema
    p = builders.upsert_contract(ted_notice_id="n-1", parties=[party])
    with pytest.raises(EventValidationError) as excinfo:
        validate("UpsertContract", 1, p)
    assert any("share_pct" in e for e in excinfo.value.errors)


def test_upsert_contract_parties_reject_bad_role():
    import pytest
    from fontem_event_schemas import EventValidationError

    p = builders.upsert_contract(
        ted_notice_id="n-1",
        parties=[{"company_gmr_id": "00040372-dad6-5d34-882c-8b8624b4e734",
                  "name": "ACME SA", "role": "loser"}],
    )
    with pytest.raises(EventValidationError):
        validate("UpsertContract", 1, p)


def test_upsert_contract_threads_modification_collapse_fields():
    """notice_kind/notice_type/procedure_id/modifies_publication_number/
    contract_key/current_value/is_current all land via the builder —
    producers no longer need the payload.update() escape hatch."""
    p = builders.upsert_contract(
        ted_notice_id="mod-1",
        notice_kind="modification", notice_type="can-modif",
        procedure_id="c0ffee00-1ace-413d-aa61-cd21cd6b95e7",
        modifies_publication_number="295342-2026",
        contract_key="c0ffee00-1ace-413d-aa61-cd21cd6b95e7",
        current_value=2184.6, is_current=True,
    )
    assert p["notice_kind"] == "modification"
    assert p["notice_type"] == "can-modif"
    assert p["modifies_publication_number"] == "295342-2026"
    assert p["contract_key"] == "c0ffee00-1ace-413d-aa61-cd21cd6b95e7"
    assert p["current_value"] == 2184.6
    assert p["is_current"] is True
    validate("UpsertContract", 1, p)
    # a superseded restatement keeps its meaningful False
    superseded = builders.upsert_contract(
        ted_notice_id="mod-0", notice_kind="modification", is_current=False,
    )
    assert superseded["is_current"] is False
    validate("UpsertContract", 1, superseded)
    # unset stays absent
    bare = builders.upsert_contract(ted_notice_id="n-2")
    for k in ("notice_kind", "notice_type", "procedure_id",
              "modifies_publication_number", "contract_key",
              "current_value", "is_current", "parties"):
        assert k not in bare
    validate("UpsertContract", 1, bare)


def test_upsert_contract_rejects_bad_notice_kind():
    import pytest
    from fontem_event_schemas import EventValidationError

    p = builders.upsert_contract(ted_notice_id="n-1", notice_kind="cancellation")
    with pytest.raises(EventValidationError):
        validate("UpsertContract", 1, p)


def test_upsert_contract_threads_contract_chain_fields():
    """A modification carries the identity stamps the parser now reads
    from the notice (2026-09 single ingest path): procedure id, version,
    the back-link in one of its two forms, and the entity-level
    award_ingested flag the sink maintains. False must survive."""
    p = builders.upsert_contract(
        ted_notice_id="5f0530ee-2f91-494f-9aed-ea56ba4245de",
        ted_publication_number="540529-2026",
        procedure_id="afc0e4f6-c140-435b-8f60-b1bf37e6860e",
        notice_version="01",
        notice_type="can-modif",
        notice_kind="modification",
        modifies_publication_number="549184-2020",
        contract_key="afc0e4f6-c140-435b-8f60-b1bf37e6860e",
        is_current=True,
        award_ingested=False,
    )
    assert p["notice_version"] == "01"
    assert p["modifies_publication_number"] == "549184-2020"
    assert "modifies_notice_id" not in p
    assert p["award_ingested"] is False
    validate("UpsertContract", 1, p)


def test_upsert_contract_back_link_as_notice_id_and_legacy_reference():
    p = builders.upsert_contract(
        ted_notice_id="x",
        modifies_notice_id="a64a67f4-a562-4014-ae25-232da2f4fa1c",
        legacy_procedure_id="EKR001152382021",
    )
    assert p["modifies_notice_id"] == "a64a67f4-a562-4014-ae25-232da2f4fa1c"
    assert p["legacy_procedure_id"] == "EKR001152382021"
    validate("UpsertContract", 1, p)


# ── cleaning stage (data-backlog Part 5) ──────────────────────────────────

_IT_JUNK_NAME = (
    "Gara aggiudicata come da determina n. 543 del 2013 pubblicata sul "
    "sito www.csc.sanita.fvg.it"
)


def test_withheld_supplier_drops_only_org_id():
    """org_id is the one optional key; None and "" both mean 'legacy
    notice, no org id' and must not be emitted as null."""
    item = builders.withheld_supplier(
        name_raw=_IT_JUNK_NAME, reason="it.notice_text_in_supplier_name",
        role="winner",
    )
    assert item == {
        "name_raw": _IT_JUNK_NAME,
        "reason": "it.notice_text_in_supplier_name",
        "role": "winner",
    }
    assert "org_id" not in builders.withheld_supplier(
        name_raw="x", reason="r", role="winner", org_id="")
    assert builders.withheld_supplier(
        name_raw="x", reason="r", role="winner", org_id="ORG-0002",
    )["org_id"] == "ORG-0002"


def test_withheld_supplier_keeps_a_declared_name_that_says_more():
    """The winning bid's own name (CP's TED 43688-2026: tenderer org
    "Preencher", the bid named for Alstom and partners) is kept, trimmed,
    and validates; a blank or repeated one is not a second name."""
    alstom = ("Alstom Ferroviária Portugal, S.A., Alstom Transporte S.A.U, "
              "Domingos da Silva teixeira, S.A.")
    item = builders.withheld_supplier(
        name_raw="Preencher", reason="generic.org_is_form_placeholder",
        role="winner", org_id="ORG-0002", declared_name=f" {alstom} ")
    assert item["declared_name"] == alstom
    payload = builders.upsert_contract(
        ted_notice_id="3e1fc5e7-e77d-4306-a9f2-a29db8ebb027", contract_key="k",
        title="Aquisição de 117 veículos", suppliers_withheld=[item])
    validate("UpsertContract", 1, payload)
    for same in (None, "", "  ", "Preencher", " Preencher "):
        assert "declared_name" not in builders.withheld_supplier(
            name_raw="Preencher", reason="r", role="winner", declared_name=same)


def test_upsert_contract_threads_cleaning_stage_fields():
    """The cleaner never rewrites silently: the raw values stay on the
    event, the rules that fired are named, and a supplier it refused
    to turn into an entity is kept as text outside parties. All of it
    must reach the payload verbatim and validate."""
    withheld = builders.withheld_supplier(
        name_raw=_IT_JUNK_NAME, reason="it.notice_text_in_supplier_name",
        role="winner", org_id="ORG-0002",
    )
    p = builders.upsert_contract(
        ted_notice_id="184512-2013",
        suppliers_withheld=[withheld],
        cleaning_rules=["it.notice_text_in_supplier_name"],
        award_date_raw="2013-05-28",
        tender_result_award_date_raw="2000-01-01",
        tender_reference="0.0",
        notice_language="ITA",
        eforms_sdk="eforms-sdk-1.14",
        value_raw="24474133 EUR",
        value_quarantined=True,
        value_quarantine_reason="ambiguous_scale_x100_or_x1000",
    )
    assert p["suppliers_withheld"] == [withheld]
    assert "parties" not in p           # withheld => not a party
    assert "company_gmr_id" not in p    # ... and no company for it
    assert p["cleaning_rules"] == ["it.notice_text_in_supplier_name"]
    assert p["award_date_raw"] == "2013-05-28"
    assert p["tender_result_award_date_raw"] == "2000-01-01"
    assert p["tender_reference"] == "0.0"
    assert p["notice_language"] == "ITA"
    assert p["eforms_sdk"] == "eforms-sdk-1.14"
    assert p["value_raw"] == "24474133 EUR"
    assert p["value_quarantine_reason"] == "ambiguous_scale_x100_or_x1000"
    validate("UpsertContract", 1, p)


def test_upsert_contract_omits_unset_cleaning_stage_fields():
    p = builders.upsert_contract(ted_notice_id="minimal")
    for k in (
        "suppliers_withheld", "cleaning_rules", "award_date_raw",
        "tender_result_award_date_raw", "tender_reference",
        "notice_language", "eforms_sdk", "value_raw",
    ):
        assert k not in p
    validate("UpsertContract", 1, p)


def test_upsert_contract_cleaning_rules_keep_order_and_collapse_repeats():
    """A rule that fires once per lot is still one rule on the notice;
    an empty list is a meaningful fact (cleaned, nothing fired) and
    must survive, unlike None."""
    p = builders.upsert_contract(
        ted_notice_id="n",
        cleaning_rules=["b.rule", "a.rule", "b.rule"],
    )
    assert p["cleaning_rules"] == ["b.rule", "a.rule"]
    assert builders.upsert_contract(
        ted_notice_id="n", cleaning_rules=[])["cleaning_rules"] == []
    validate("UpsertContract", 1, p)


def test_upsert_contract_keeps_the_published_bidder_count_beside_the_reading():
    """A placeholder or an impossible count is withheld from
    tenders_received; the published figure stays on the event."""
    p = builders.upsert_contract(
        ted_notice_id="148462-2026", tenders_received=None, tenders_received_raw=2416436)
    assert "tenders_received" not in p
    assert p["tenders_received_raw"] == 2416436
    validate("UpsertContract", 1, p)


def test_upsert_contract_value_raw_zero_survives():
    """A published '0' is non-disclosure, not absence: the string "0"
    is not "" and must be kept verbatim."""
    p = builders.upsert_contract(ted_notice_id="n", value_raw="0")
    assert p["value_raw"] == "0"
    validate("UpsertContract", 1, p)


def test_upsert_contract_suppliers_withheld_rejects_unknown_key():
    """items.additionalProperties is false: a producer that slips a
    resolved company id onto a withheld supplier would recreate the
    junk node through the sink's MATCH."""
    p = builders.upsert_contract(
        ted_notice_id="n",
        suppliers_withheld=[{
            "name_raw": _IT_JUNK_NAME, "reason": "r", "role": "winner",
            "company_gmr_id": "00040372-dad6-5d34-882c-8b8624b4e734",
        }],
    )
    with pytest.raises(EventValidationError):
        validate("UpsertContract", 1, p)


def test_upsert_contract_suppliers_withheld_requires_reason_and_role():
    for item in (
        {"name_raw": _IT_JUNK_NAME, "role": "winner"},               # no reason
        {"name_raw": _IT_JUNK_NAME, "reason": "r"},                  # no role
        {"name_raw": _IT_JUNK_NAME, "reason": "r", "role": "buyer"},  # bad role
        {"name_raw": "", "reason": "r", "role": "winner"},           # empty name
    ):
        p = builders.upsert_contract(ted_notice_id="n", suppliers_withheld=[item])
        with pytest.raises(EventValidationError):
            validate("UpsertContract", 1, p)


# ── framework agreements (C6) ─────────────────────────────────────────────

_FW_ID = "afc0e4f6-c140-435b-8f60-b1bf37e6860e"
# The publication-number value form, verified by hand on real XML:
# notices 761784-2024 and 3406-2025 both carry this OPT-100 key.
_FW_PUB = "536632-2024"


def test_upsert_contract_carries_the_framework_terms_it_publishes():
    """A notice that publishes the framework's terms carries them
    alongside the OPT-100 key. It may be the notice that established
    the framework or a call-off under it — both carry is_framework and
    the identical key, and nothing in the data tells them apart."""
    p = builders.upsert_contract(
        ted_notice_id="fw-terms",
        is_framework=True,
        contract_key=_FW_ID,
        framework_id=_FW_PUB,
        framework_id_source="opt-100",
        framework_max_value_eur=4_000_000.0,
        framework_reestimated_value_eur=2_750_000.0,
        framework_duration_months=48,
        framework_max_operators=3,
    )
    assert p["is_framework"] is True
    assert p["framework_id"] == _FW_PUB
    assert p["framework_id_source"] == "opt-100"
    assert p["framework_max_value_eur"] == 4_000_000.0
    assert p["framework_reestimated_value_eur"] == 2_750_000.0
    assert p["framework_duration_months"] == 48
    assert p["framework_max_operators"] == 3
    validate("UpsertContract", 1, p)


def test_framework_key_does_not_distinguish_establishment_from_call_off():
    """Verified on real XML: notices 761784-2024 and 3406-2025 both
    carry OPT-100 536632-2024. Whatever role a notice plays, the key is
    the same value, so no consumer may read an ordering out of it."""
    establishing = builders.upsert_contract(
        ted_notice_id="761784-2024", is_framework=True,
        framework_id=_FW_PUB, framework_id_source="opt-100",
        framework_max_value_eur=4_000_000.0,
    )
    call_off = builders.upsert_contract(
        ted_notice_id="3406-2025", is_framework=True,
        framework_id=_FW_PUB, framework_id_source="opt-100",
        value_eur=120_000.0,
    )
    assert establishing["framework_id"] == call_off["framework_id"]
    for k in ("framework_max_value_eur", "framework_reestimated_value_eur",
              "framework_duration_months", "framework_max_operators"):
        assert k not in call_off
    validate("UpsertContract", 1, establishing)
    validate("UpsertContract", 1, call_off)


def test_framework_id_is_normalised_to_one_grouping_form():
    """BT-125 publishes the same notice zero-padded, and the UUID form
    carries a per-notice '-NN' version. Either spelling reaching the
    log would split one framework into several groups, so the builder
    normalises both on the way out."""
    padded = builders.upsert_contract(
        ted_notice_id="bt125", framework_id="00536632-2024",
        framework_id_source="bt-125",
    )
    assert padded["framework_id"] == _FW_PUB
    versioned = builders.upsert_contract(
        ted_notice_id="uuid-form",
        framework_id="45d7e260-cdfb-4ae3-a3d9-fdc8beea8b77-01",
    )
    assert versioned["framework_id"] == (
        "45d7e260-cdfb-4ae3-a3d9-fdc8beea8b77")
    # Idempotent, and an unexpected shape is left exactly as published:
    # inventing a shape for it would group notices that do not belong
    # together.
    assert builders.normalise_framework_id(_FW_PUB) == _FW_PUB
    assert builders.normalise_framework_id("FA-2024/17") == "FA-2024/17"
    assert builders.normalise_framework_id(None) is None
    validate("UpsertContract", 1, padded)
    validate("UpsertContract", 1, versioned)


def test_framework_agreement_normalises_the_same_key():
    """Both ends of CALL_OFF_OF must land on the same node key."""
    p = builders.upsert_framework_agreement(framework_id="00536632-2024")
    assert p["framework_id"] == _FW_PUB
    validate("UpsertFrameworkAgreement", 1, p)


def test_upsert_contract_rejects_an_unknown_framework_id_source():
    """opt-100 (strong) and bt-125 (fallback) are the two references the
    parser reads; a third value would leave consumers unable to weigh
    the link."""
    p = builders.upsert_contract(
        ted_notice_id="n", framework_id=_FW_PUB,
        framework_id_source="same-folder",
    )
    with pytest.raises(EventValidationError):
        validate("UpsertContract", 1, p)


def test_upsert_contract_omits_unset_framework_fields():
    p = builders.upsert_contract(ted_notice_id="no-framework-reference")
    for k in ("framework_id", "framework_id_source"):
        assert k not in p     # absent is unknown, never 'no framework'
    validate("UpsertContract", 1, p)


def test_upsert_contract_rejects_negative_framework_counts():
    for kw in ({"framework_duration_months": -1},
               {"framework_max_operators": -1}):
        p = builders.upsert_contract(ted_notice_id="n", **kw)
        with pytest.raises(EventValidationError):
            validate("UpsertContract", 1, p)


def test_framework_supplier_drops_unset_lot_and_rank():
    assert builders.framework_supplier(
        company_gmr_id="g") == {"company_gmr_id": "g"}
    assert builders.framework_supplier(
        company_gmr_id="g", lot="", rank=None) == {"company_gmr_id": "g"}
    assert builders.framework_supplier(
        company_gmr_id="g", lot="LOT-0001", rank=2,
    ) == {"company_gmr_id": "g", "lot": "LOT-0001", "rank": 2}


def test_upsert_framework_agreement_threads_every_field():
    suppliers = [
        builders.framework_supplier(
            company_gmr_id="00040372-dad6-5d34-882c-8b8624b4e734",
            lot="LOT-0001", rank=1),
        builders.framework_supplier(
            company_gmr_id="11111111-2222-5333-8444-666666666666",
            lot="LOT-0002"),
    ]
    p = builders.upsert_framework_agreement(
        framework_id=_FW_ID,
        buyer_authority_id="11111111-2222-5333-8444-555555555555",
        establishing_notice_id="7c1e2d3f-4a5b-4c6d-8e7f-90a1b2c3d4e5",
        country="PRT",
        ceiling_eur=4_000_000.0,
        ceiling_currency="EUR",
        ceiling_original=4_000_000.0,
        reestimated_value_eur=2_750_000.0,
        duration_start="2025-01-01",
        duration_end="2028-12-31",
        duration_months=48,
        cpv="30190000",
        lot_count=2,
        supplier_count=3,
        title="Acordo-quadro",
        suppliers=suppliers,
    )
    assert p["framework_id"] == _FW_ID
    assert p["ceiling_eur"] == 4_000_000.0
    assert p["reestimated_value_eur"] == 2_750_000.0
    assert p["duration_months"] == 48
    assert p["lot_count"] == 2
    assert p["supplier_count"] == 3      # published count may exceed ...
    assert len(p["suppliers"]) == 2      # ... the resolved set
    assert p["suppliers"] == suppliers
    validate("UpsertFrameworkAgreement", 1, p)


def test_upsert_framework_agreement_minimal_and_omits_unset():
    p = builders.upsert_framework_agreement(framework_id=_FW_ID, title="")
    assert p == {"framework_id": _FW_ID}
    validate("UpsertFrameworkAgreement", 1, p)


def test_upsert_framework_agreement_rejects_unknown_and_malformed():
    with pytest.raises(EventValidationError):
        validate("UpsertFrameworkAgreement", 1, {})            # no id
    with pytest.raises(EventValidationError):
        validate("UpsertFrameworkAgreement", 1,
                 {"framework_id": _FW_ID, "value_eur": 1.0})   # not a contract
    with pytest.raises(EventValidationError):
        validate("UpsertFrameworkAgreement", 1, {
            "framework_id": _FW_ID,
            "suppliers": [{"company_gmr_id": "g", "name": "ACME"}],
        })                                                     # stray item key
    with pytest.raises(EventValidationError):
        validate("UpsertFrameworkAgreement", 1, {
            "framework_id": _FW_ID, "suppliers": [{"lot": "LOT-0001"}],
        })                                                     # id required
    with pytest.raises(EventValidationError):
        validate("UpsertFrameworkAgreement", 1,
                 {"framework_id": _FW_ID, "lot_count": -1})


def test_upsert_contract_carries_the_title_language():
    """The notice's own word for the title's language, ISO 639-1."""
    p = builders.upsert_contract(ted_notice_id="324264-2024",
                                 title="lavori di manutenzione", title_lang="it")
    assert p["title_lang"] == "it"
    validate("UpsertContract", 1, p)


def test_upsert_contract_omits_an_unknown_title_language():
    """No recognisable code on the notice means no claim on the payload."""
    p = builders.upsert_contract(ted_notice_id="n", title="t", title_lang=None)
    assert "title_lang" not in p
    validate("UpsertContract", 1, p)


@pytest.mark.parametrize("bad", ["ITA", "HU", "english", "e"])
def test_upsert_contract_rejects_a_title_language_that_is_not_iso_639_1(bad):
    """Verbatim TED codes must be normalised before they reach the log."""
    p = builders.upsert_contract(ted_notice_id="n", title="t", title_lang=bad)
    with pytest.raises(EventValidationError):
        validate("UpsertContract", 1, p)


def test_upsert_disclosure_carries_a_stated_title_language():
    """Kohesio's English-name column states its language; the payload says so."""
    p = builders.upsert_disclosure(system="eu-cohesion", disclosure_id="Q7430931",
                                   title="Fund of Funds", title_lang="en")
    assert p["title_lang"] == "en"
    validate("UpsertDisclosure", 1, p)


def test_upsert_disclosure_omits_an_unstated_title_language():
    """A programme-language fallback title does not say which language it is."""
    p = builders.upsert_disclosure(system="eu-cohesion", disclosure_id="Q1", title="t")
    assert "title_lang" not in p
    validate("UpsertDisclosure", 1, p)


# ── title translations ─────────────────────────────────────────────


def _contract_translation(**over):
    kwargs = {"contract_key": "344226-2021", "ted_notice_id": "344226-2021",
              "title": "Roboty budowlane", "translations": {"en": "Construction works"},
              "source_lang_origin": "stated", "source_lang": "pl"}
    kwargs.update(over)
    return builders.translate_contract_title(**kwargs)


def test_a_title_translation_drops_blank_values_and_unset_fields():
    payload = _contract_translation(translations={"en": "Works", "de": " ", "fr": ""},
                                    source_lang=None)
    assert payload["translations"] == {"en": "Works"}
    assert "source_lang" not in payload and "detected_by" not in payload


@pytest.mark.parametrize("bad", [
    {"translations": {}},                        # nothing translated
    {"source_lang_origin": "guessed"},           # only stated / detected / unknown
    {"source_lang": "pol"},                      # ISO 639-1 or 'und'
    {"translations": {"eng": "Works"}},          # keys are ISO 639-1 codes
])
def test_a_title_translation_the_schema_refuses(bad):
    payload = _contract_translation()
    payload.update(bad)
    with pytest.raises(EventValidationError):
        validate("TranslateContractTitle", 1, payload)


def test_a_disclosure_title_translation_is_keyed_like_the_disclosure():
    payload = builders.translate_disclosure_title(
        system="eu-cohesion", disclosure_id="Q7", title="Fondų fondas",
        translations={"en": "Fund of Funds"}, source_lang_origin="detected",
        source_lang="lt", detected_by="nebius:google/gemma-3-27b-it")
    validate("TranslateDisclosureTitle", 1, payload)
    assert (payload["system"], payload["disclosure_id"]) == ("eu-cohesion", "Q7")


def _trade_flow(**overrides):
    kwargs = {"reporter": "SVK", "partner": "RUS", "product": "2709",
              "flow": "import", "year": 2026,
              "monthly_value_eur": [141791733.718, 0.105] + [0] * 10,
              "monthly_quantity_kg": [380341000, 7] + [0] * 10,
              "source": "eurostat-comext"}
    kwargs.update(overrides)
    return builders.upsert_trade_flow(**kwargs)


def test_a_trade_flow_partner_may_be_a_eurostat_pseudo_code():
    """Stores and provisions (QS) is trade with no ISO country."""
    validate("UpsertTradeFlow", 1, _trade_flow(partner="QS"))


def test_a_trade_flow_derives_its_annual_totals_from_the_months():
    payload = _trade_flow()
    validate("UpsertTradeFlow", 1, payload)
    assert payload["monthly_value_eur"][:2] == [141791733.72, 0.1]
    assert payload["value_eur"] == 141791733.82
    assert payload["quantity_kg"] == 380341007


@pytest.mark.parametrize("bad", [
    {"monthly_value_eur": [1.0] * 11},           # a year is twelve months
    {"monthly_quantity_kg": [-1] + [0] * 11},    # customs mass is never negative
    {"flow": "re-export"},                       # import or export only
    {"reporter": "HU"},                          # alpha-3, the graph convention
    {"partner": "Q1"},                           # letters only
    {"product": "TOTAL"},                        # the all-products total is not a product
])
def test_a_trade_flow_the_schema_refuses(bad):
    payload = _trade_flow()
    payload.update(bad)
    with pytest.raises(EventValidationError):
        validate("UpsertTradeFlow", 1, payload)


def _trade_total(**overrides):
    kwargs = {"reporter": "DEU", "partner": "RUS", "flow": "export", "year": 2014,
              "monthly_value_eur": [3016411908.334, 0.105] + [0] * 10,
              "monthly_quantity_kg": [1210000000, 7] + [0] * 10,
              "source": "eurostat-comext"}
    kwargs.update(overrides)
    return builders.upsert_trade_total(**kwargs)


def test_a_trade_total_derives_its_annual_totals_from_the_months():
    payload = _trade_total()
    validate("UpsertTradeTotal", 1, payload)
    assert payload["monthly_value_eur"][:2] == [3016411908.33, 0.1]
    assert payload["value_eur"] == 3016411908.43
    assert payload["quantity_kg"] == 1210000007
    assert "product" not in payload


@pytest.mark.parametrize("bad", [
    {"product": "2709"},                         # a total is over every product
    {"monthly_value_eur": [1.0] * 13},           # a year is twelve months
    {"monthly_value_eur": [-1.0] + [0] * 11},    # offsets are not trade
    {"flow": "transit"},                         # import or export only
    {"reporter": "DE"},                          # alpha-3, the graph convention
    {"year": 1987},                              # Comext's HS years start in 1988
])
def test_a_trade_total_the_schema_refuses(bad):
    payload = _trade_total()
    payload.update(bad)
    with pytest.raises(EventValidationError):
        validate("UpsertTradeTotal", 1, payload)


def _armed_conflict(**overrides):
    kwargs = {
        "conflict_id": 393, "location": "Georgia",
        "side_a": "Government of Georgia", "side_b": "Republic of South Ossetia",
        "incompatibility": 1, "territory_name": "South Ossetia", "region": "1",
        "start_date": "1992-05-12", "start_precision": 1,
        "years": {2008: (1, 4), 1992: (1, 3), 2004: (1, 3)},
        "episodes": [
            {"start_date": "2008-08-12", "start_precision": 2,
             "end_date": "2008-11-09", "end_precision": None},
            {"start_date": "1992-06-08", "start_precision": 1,
             "end_date": "1992-08-14", "end_precision": None},
        ],
        "participants": [
            {"country": "RUS", "side": "B", "primary": False,
             "name": "Government of Russia (Soviet Union)", "gwno": 365, "years": [2008]},
            {"country": "GEO", "side": "A", "primary": True,
             "name": "Government of Georgia", "gwno": 372, "years": [2008, 1992, 2004]},
        ],
        "version": "26.1", "source": "ucdp-prio-acd",
    }
    kwargs.update(overrides)
    return builders.upsert_armed_conflict(**kwargs)


def test_an_armed_conflict_keeps_its_years_aligned_and_ordered():
    payload = _armed_conflict()
    validate("UpsertArmedConflict", 1, payload)
    assert payload["years"] == [1992, 2004, 2008]
    assert payload["intensity_levels"] == [1, 1, 1]
    assert payload["conflict_types"] == [3, 3, 4]     # internationalized in 2008
    assert [e["start_date"] for e in payload["episodes"]] == ["1992-06-08", "2008-08-12"]
    assert "end_precision" not in payload["episodes"][0]
    assert [(p["country"], p["side"], p["primary"]) for p in payload["participants"]] == [
        ("GEO", "A", True), ("RUS", "B", False)]
    assert payload["participants"][0]["years"] == [1992, 2004, 2008]


def test_an_unchanged_conflict_builds_the_same_payload():
    shuffled = _armed_conflict(participants=list(reversed(_armed_conflict()["participants"])))
    assert shuffled == _armed_conflict()


@pytest.mark.parametrize("bad", [
    {"participants": [{"country": "RU", "side": "A", "primary": True,
                       "name": "Government of Russia", "years": [2008]}]},  # alpha-3
    {"participants": [{"country": "RUS", "side": "C", "primary": True,
                       "name": "Government of Russia", "years": [2008]}]},  # two sides
    {"incompatibility": 4},                                   # territory, government or both
    {"episodes": []},                                         # a conflict has an episode
])
def test_an_armed_conflict_rejects(bad):
    payload = _armed_conflict()
    payload.update(bad)
    with pytest.raises(EventValidationError):
        validate("UpsertArmedConflict", 1, payload)


def test_a_territorial_change_leaves_out_what_the_data_set_does_not_know():
    payload = builders.upsert_territorial_change(
        change_id=890, year=2014, version="6", month=3, procedure=1,
        gainer="RUS", gainer_code=365, loser="UKR", loser_code=369,
        area_km2=27000.0, population=None, whole_unit=True,
        independence=False, military_conflict=True)
    validate("UpsertTerritorialChange", 1, payload)
    assert "population" not in payload
    assert payload["independence"] is False


def test_a_territorial_change_refuses_an_unknown_field():
    with pytest.raises(TypeError):
        builders.upsert_territorial_change(change_id=890, year=2014, version="6",
                                           annexed=True)


@pytest.mark.parametrize("bad", [
    {"procedure": 7},          # six procedures
    {"month": 13},
    {"gainer": "RU"},          # alpha-3
])
def test_a_territorial_change_rejects(bad):
    payload = builders.upsert_territorial_change(change_id=890, year=2014, version="6")
    payload.update(bad)
    with pytest.raises(EventValidationError):
        validate("UpsertTerritorialChange", 1, payload)


def test_an_armed_conflict_takes_every_ucdp_precision_code():
    """UCDP codes date precision 1 to 7; 7 is a start year it could not
    establish, which release 26.1 has for eight conflict years."""
    payload = _armed_conflict(start_precision=7, episodes=[
        {"start_date": "1992-06-08", "start_precision": 7}])
    validate("UpsertArmedConflict", 1, payload)
    payload["start_precision"] = 8
    with pytest.raises(EventValidationError):
        validate("UpsertArmedConflict", 1, payload)


def test_an_armed_conflict_names_its_parties_year_by_year():
    """Side B of a long intrastate episode is whoever fought that year:
    the newest year's name alone would put 2024's armed group into 2008."""
    payload = _armed_conflict(years={1992: (1, 3, "Government of Georgia", "Republic of South Ossetia"),
                                     2008: (1, 4, "Government of Georgia", "Republic of South Ossetia")})
    validate("UpsertArmedConflict", 1, payload)
    assert payload["side_b_names"] == ["Republic of South Ossetia", "Republic of South Ossetia"]
    assert "side_a_names" not in _armed_conflict()       # optional: two-tuples carry none


def test_retire_contract_notice_names_the_notice_and_what_stays():
    payload = builders.retire_contract_notice(
        ted_notice_id="2019/S 200-484950", superseded_by="484950-2019")
    assert payload == {"ted_notice_id": "2019/S 200-484950",
                       "superseded_by": "484950-2019",
                       "reason": "ojs_reference_twin"}
    validate("RetireContractNotice", 1, payload)


def test_retire_contract_notice_takes_a_number_without_its_zeros():
    validate("RetireContractNotice", 1, builders.retire_contract_notice(
        ted_notice_id="92074-2023", superseded_by="092074-2023",
        reason="unpadded_number_twin"))


def test_retire_contract_notice_takes_only_a_known_reason():
    payload = builders.retire_contract_notice(
        ted_notice_id="2019/S 200-484950", superseded_by="484950-2019",
        reason="looked_odd")
    with pytest.raises(EventValidationError):
        validate("RetireContractNotice", 1, payload)


def test_unlink_listing_names_the_listing_as_its_upsert_did():
    payload = builders.unlink_listing(
        ticker="B9Y", company_gmr_id="cd4d1c19-4e75-5a8e-8fb8-3b2fdb315b8a",
        exchange="GR", mic="", isin="GB0002869419",
        owner_leis=["213800W7Q4V2ZI8LIW31"])
    assert payload == {"ticker": "B9Y",
                       "company_gmr_id": "cd4d1c19-4e75-5a8e-8fb8-3b2fdb315b8a",
                       "exchange": "GR", "isin": "GB0002869419",
                       "reason": "isin_owned_by_other_lei",
                       "owner_leis": ["213800W7Q4V2ZI8LIW31"]}
    validate("UnlinkListing", 1, payload)


def test_unlink_listing_takes_only_a_known_reason():
    payload = builders.unlink_listing(
        ticker="B9Y", company_gmr_id="cd4d1c19-4e75-5a8e-8fb8-3b2fdb315b8a",
        reason="looked_odd")
    with pytest.raises(EventValidationError):
        validate("UnlinkListing", 1, payload)


def _xlis(**extra):
    return builders.upsert_venue(
        mic="XLIS", operating_mic="XLIS", level="OPRT",
        name="EURONEXT - EURONEXT LISBON", status="ACTIVE",
        market_category="RMKT", country_iso2="PT", country="PRT", acronym="",
        **extra)


def test_upsert_venue_drops_blank_fields():
    payload = _xlis()
    assert payload == {"mic": "XLIS", "operating_mic": "XLIS", "level": "OPRT",
                       "name": "EURONEXT - EURONEXT LISBON", "status": "ACTIVE",
                       "market_category": "RMKT", "country_iso2": "PT", "country": "PRT"}
    validate("UpsertVenue", 1, payload)


def test_upsert_venue_refuses_a_field_it_does_not_know():
    with pytest.raises(TypeError):
        _xlis(yahoo_suffix="LS")


def test_upsert_venue_takes_only_an_iso_status():
    with pytest.raises(EventValidationError):
        validate("UpsertVenue", 1, {**_xlis(), "status": "DELETED"})


def test_map_venue_codes_states_every_answer_even_none():
    payload = builders.map_venue_codes(
        mic="XNAS", openfigi_codes=["UW", "UQ", "UW"], yahoo_exchange="",
        yahoo_suffix=None, openfigi_probes=5, openfigi_answers=4)
    assert payload == {"mic": "XNAS", "openfigi_codes": ["UQ", "UW"],
                       "yahoo_exchange": None, "yahoo_suffix": None,
                       "openfigi_probes": 5, "openfigi_answers": 4}
    validate("MapVenueCodes", 1, payload)


def test_map_venue_codes_keeps_the_bare_suffix():
    payload = builders.map_venue_codes(
        mic="XNYS", openfigi_codes=["UN"], yahoo_exchange="NYQ", yahoo_suffix="")
    assert payload["yahoo_suffix"] == ""
    validate("MapVenueCodes", 1, payload)


def test_map_venue_codes_carries_the_venue_s_share_of_its_country_s_homes():
    payload = builders.map_venue_codes(
        mic="XETR", openfigi_codes=["GY"], yahoo_exchange="GER", yahoo_suffix="DE",
        yahoo_home_share=0.875, yahoo_home_probes=8)
    assert (payload["yahoo_home_share"], payload["yahoo_home_probes"]) == (0.875, 8)
    validate("MapVenueCodes", 1, payload)


def test_map_venue_codes_names_the_codes_yahoo_quotes():
    payload = builders.map_venue_codes(
        mic="XLON", openfigi_codes=["E1", "LN", "XL"], yahoo_exchange="LSE",
        yahoo_suffix="L", yahoo_codes=["LN", "LN"])
    assert payload["yahoo_codes"] == ["LN"]
    validate("MapVenueCodes", 1, payload)
    assert "yahoo_codes" not in builders.map_venue_codes(
        mic="TQEX", openfigi_codes=["T1"], yahoo_exchange=None, yahoo_suffix=None)


def test_upsert_filing_carries_its_currency():
    """The amounts' currency travels with them."""
    payload = builders.upsert_filing(
        gmr_id="9d2d9b38-844e-57dc-b350-30241dab71d0", year=2022, source="esef",
        currency="EUR", revenue=3_806e6)
    assert payload["currency"] == "EUR"
    assert payload["revenue"] == 3_806e6
    validate("UpsertFiling", 1, payload)


def test_upsert_filing_rejects_a_currency_that_is_not_an_iso_code():
    """A price code like GBp (pence) is no filing currency."""
    payload = builders.upsert_filing(
        gmr_id="9d2d9b38-844e-57dc-b350-30241dab71d0", year=2022, source="esef",
        currency="GBp")
    with pytest.raises(EventValidationError):
        validate("UpsertFiling", 1, payload)


def test_upsert_filing_carries_the_wider_figures_and_the_tagged_parent():
    """LVMH 2024 as the ESEF summary gives it: dividends by recipient and
    the parent chain the report names (0.33.0)."""
    payload = builders.upsert_filing(
        gmr_id="9d2d9b38-844e-57dc-b350-30241dab71d0", year=2024, source="esef",
        currency="EUR", dividends_paid_owners=6_492e6, dividends_paid_nci=556e6,
        income_taxes_paid=5_531e6, noncontrolling_interests=1_770e6,
        parent_name="Christian Dior", ultimate_parent_name=" Agache SCA ",
        legal_form="", domicile=None)
    assert payload["dividends_paid_nci"] == 556e6
    assert (payload["parent_name"], payload["ultimate_parent_name"]) == (
        "Christian Dior", "Agache SCA")
    assert "legal_form" not in payload and "domicile" not in payload
    validate("UpsertFiling", 1, payload)


def test_upsert_filing_refuses_a_text_too_long_for_an_identity():
    """A 'parent name' of a page is a misused tag, not a name."""
    payload = builders.upsert_filing(
        gmr_id="9d2d9b38-844e-57dc-b350-30241dab71d0", year=2024, source="esef",
        parent_name="x" * 501)
    with pytest.raises(EventValidationError):
        validate("UpsertFiling", 1, payload)


# ── UpsertPerson (national registers, Zucman Z2) ──────────────────────

def _person(**kw):
    base = {"gmr_id": "3f1c1f0e-8a8e-5c55-9b7f-0d6f1b2b7a10", "name": "Tatarčuka Jeļena",
            "source_dataset": "lv_business_register",
            "ftm_id": "lv-000085c1fe2822c68463368153459561c1f1f52a"}
    return builders.upsert_person(**{**base, **kw})


def test_upsert_person_validates_and_omits_unset():
    out = _person(first_name=None, last_name="", aliases=[])
    validate("UpsertPerson", 1, out)
    assert "first_name" not in out and "last_name" not in out and "aliases" not in out


@pytest.mark.parametrize("birth_date", ["1980", "1980-03", "1980-03-27"])
def test_upsert_person_takes_a_partial_birth_date(birth_date):
    validate("UpsertPerson", 1, _person(birth_date=birth_date))


@pytest.mark.parametrize("bad", [
    {"birth_date": "27.03.1980"},     # not ISO
    {"country": "lv"},                # alpha-3 only
    {"nationality": "Latvia"},
])
def test_upsert_person_rejects_malformed_fields(bad):
    with pytest.raises(EventValidationError):
        validate("UpsertPerson", 1, _person(**bad))


@pytest.mark.parametrize("missing", ["gmr_id", "name"])
def test_upsert_person_requires_an_id_and_a_name(missing):
    payload = _person()
    payload.pop(missing)
    with pytest.raises(EventValidationError):
        validate("UpsertPerson", 1, payload)


# ---- Source catalogue (UpsertDataSource / UpsertSourceCategory, 0.30.0) ----

def _source(**kw):
    base = dict(source_id="lv-company-register", name="Register of Enterprises of Latvia",
                scope="national", status="loaded", country="LVA", theme="corporate",
                summary="Every company, its people and who owns and runs them.",
                publisher="Uzņēmumu reģistrs", url="https://www.ur.gov.lv/",
                licence="CC0 1.0", access="Open bulk (daily CSV)", update_freq="monthly",
                producer="register_lv", cronjobs=["etl-register-lv"],
                dataset_keys=["lv_business_register"],
                last_loaded_at="2026-12-05T15:33:18Z")
    base.update(kw)
    return builders.upsert_data_source(**base)


def test_upsert_data_source_validates():
    validate("UpsertDataSource", 1, _source())


def test_upsert_data_source_omits_unset_and_empty_lists():
    out = _source(publisher=None, url="", cronjobs=[], dataset_keys=None, last_loaded_at=None)
    validate("UpsertDataSource", 1, out)
    for k in ("publisher", "url", "cronjobs", "dataset_keys", "last_loaded_at"):
        assert k not in out


@pytest.mark.parametrize("bad", [
    {"scope": "regional"},            # worldwide / eu / national only
    {"status": "pulled"},             # loaded / planned / not_loaded / restricted
    {"country": "lv"},                # alpha-3 only
    {"last_loaded_at": "yesterday"},
    {"source_id": "Has Spaces"},      # a slug: lower-case, digits, dash, dot, underscore
])
def test_upsert_data_source_rejects_malformed_fields(bad):
    with pytest.raises(EventValidationError):
        validate("UpsertDataSource", 1, _source(**bad))


@pytest.mark.parametrize("missing", ["source_id", "name", "scope", "status"])
def test_upsert_data_source_requires_its_identity_and_state(missing):
    payload = _source()
    payload.pop(missing)
    with pytest.raises(EventValidationError):
        validate("UpsertDataSource", 1, payload)


def test_upsert_source_category_validates_and_omits_unset():
    out = builders.upsert_source_category(category_id="company_register",
                                          name="National company register",
                                          description=None, theme="corporate")
    validate("UpsertSourceCategory", 1, out)
    assert "description" not in out


@pytest.mark.parametrize("bad", [{"category_id": "Company Register"}, {"name": ""}])
def test_upsert_source_category_rejects_malformed_fields(bad):
    payload = builders.upsert_source_category(category_id="company_register", name="X")
    payload.update(bad)
    with pytest.raises(EventValidationError):
        validate("UpsertSourceCategory", 1, payload)


def test_retract_relationship_names_the_edge_and_who_asserted_it():
    payload = builders.retract_relationship(
        src_iri="http://data.fontem.eu/id/Company/a", dst_iri="http://data.fontem.eu/id/Company/b",
        predicate="owns", source_dataset="amf-bdif")
    assert payload == {"src_iri": "http://data.fontem.eu/id/Company/a",
                       "dst_iri": "http://data.fontem.eu/id/Company/b",
                       "predicate": "owns", "source_dataset": "amf-bdif",
                       "reason": "no_longer_asserted"}
    validate("RetractRelationship", 1, payload)


def test_retract_relationship_needs_the_dataset():
    payload = builders.retract_relationship(
        src_iri="http://data.fontem.eu/id/Company/a", dst_iri="http://data.fontem.eu/id/Company/b",
        predicate="owns", source_dataset="")
    with pytest.raises(EventValidationError):
        validate("RetractRelationship", 1, payload)


def test_retract_minted_entity_names_the_entity_and_its_minter():
    payload = builders.retract_minted_entity(
        entity_iri="http://data.fontem.eu/id/Company/a", source_dataset="amf-bdif")
    assert payload == {"entity_iri": "http://data.fontem.eu/id/Company/a",
                       "source_dataset": "amf-bdif", "reason": "no_longer_asserted"}
    validate("RetractMintedEntity", 1, payload)


def test_retract_minted_entity_takes_only_a_known_reason():
    payload = builders.retract_minted_entity(
        entity_iri="http://data.fontem.eu/id/Company/a", source_dataset="amf-bdif",
        reason="looked_odd")
    with pytest.raises(EventValidationError):
        validate("RetractMintedEntity", 1, payload)
