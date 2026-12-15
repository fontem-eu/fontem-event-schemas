"""Typed builders for common event payloads.

Producers should prefer these over hand-rolling dicts: they keep
the field set in lockstep with the schema and let mypy / IDE flag
typos at edit time. Each returns a dict conforming to the
corresponding JSON Schema.
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from .loader import load_schema


def upsert_sanctioned_entity(
    *,
    entity_id: str,
    eu_reference: str,
    name: str | None = None,
    aliases: list[str] | None = None,
    nationality: str | None = None,
    designation_date: str | None = None,
    sanction_regime: str | None = None,
    legal_basis: str | None = None,
    listing_reason: str | None = None,
    subject_type: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertSanctionedEntity payload (v1)."""
    out: dict[str, Any] = {
        "entity_id":    entity_id,
        "eu_reference": eu_reference,
    }
    for k, v in (
        ("name", name), ("aliases", aliases),
        ("nationality", nationality),
        ("designation_date", designation_date),
        ("sanction_regime", sanction_regime),
        ("legal_basis", legal_basis),
        ("listing_reason", listing_reason),
        ("subject_type", subject_type),
    ):
        if v is not None and v != "":
            out[k] = v
    return out


# The identity texts an ESEF report tags (0.33.0); every other optional
# Filing field is a number.
FILING_TEXT_FIELDS = frozenset({
    "reporting_entity_name", "parent_name", "ultimate_parent_name", "legal_form",
    "domicile", "country_of_incorporation", "registered_office",
    "principal_place_of_business",
})


def upsert_filing(
    *,
    gmr_id: str,
    year: int,
    source: str,
    filing_date: str | None = None,
    currency: str | None = None,
    **financials: float | str | None,
) -> dict[str, Any]:
    """Build an UpsertFiling payload (v1).

    ``currency`` is the ISO 4217 code the amounts are in. ``financials``
    accepts any of the optional Filing fields: the numbers (revenue,
    net_income, dividends_paid_nci, …) as floats, the FILING_TEXT_FIELDS
    (parent_name, …) as stripped strings. None, missing and blank values are
    dropped so the JSON stays compact and schema-clean.
    """
    out: dict[str, Any] = {
        "gmr_id": gmr_id, "year": year, "source": source,
    }
    if filing_date:
        out["filing_date"] = filing_date
    if currency:
        out["currency"] = currency
    for k, v in financials.items():
        if v is None:
            continue
        if k in FILING_TEXT_FIELDS:
            text = str(v).strip()
            if text:
                out[k] = text
        else:
            out[k] = float(v)
    return out


# GLEIF identity block (LEI-CDF v3.1) — carried on `identity`. Stored
# verbatim from the source, never inferred; a source that says nothing
# about a field simply omits it. `aliases` is a list; every other key is
# a scalar mapped straight onto the schema.
COMPANY_IDENTITY_FIELDS = (
    "entity_kind", "registered_as", "registered_at", "jurisdiction",
    "registration_status", "entity_creation_date", "address", "city",
    "region", "hq_address", "hq_city", "hq_region", "hq_country",
    "hq_postal_code", "aliases", "nuts", "activity_code", "size_category",
    "share_capital", "share_capital_currency", "struck_off_date",
)


# What tender notices say of a record (TED), as a whole: upsert_company's
# `notice_profile` emits every one of these keys, so a profile replaces the
# last one and a field no notice states any more is cleared (null).
NOTICE_PROFILE_FIELDS = (
    "notice_postal_codes", "notice_cities", "notice_nuts", "notice_websites",
    "notice_email_domains", "notice_size", "notice_listed", "notice_natural_person",
    "notice_owner_countries",
)


def upsert_company(
    *,
    gmr_id: str,
    name: str | None = None,
    country: str | None = None,
    lei: str | None = None,
    vat: str | None = None,
    cik: str | None = None,
    active: bool | None = None,
    legal_form: str | None = None,
    postal_code: str | None = None,
    identity: "Mapping[str, Any] | None" = None,
    notice_profile: "Mapping[str, Any] | None" = None,
) -> dict[str, Any]:
    """Build an UpsertCompany payload (v1).

    `notice_profile` is what tender notices say of the record, whole (see
    ``NOTICE_PROFILE_FIELDS``): every field is emitted, an empty or missing
    one as null, which clears it. Unknown keys fail, as for `identity`.

    `identity` bundles the optional GLEIF identity block — see
    ``COMPANY_IDENTITY_FIELDS``. Keys map straight onto the schema;
    None/"" values drop out and `aliases` is emitted only when non-empty.
    Unknown keys are forwarded and fail schema validation loudly rather
    than being silently swallowed."""
    out: dict[str, Any] = {"gmr_id": gmr_id}
    for k, v in (
        ("name", name), ("country", country), ("lei", lei),
        ("vat", vat), ("cik", cik), ("active", active),
        ("legal_form", legal_form), ("postal_code", postal_code),
    ):
        if v is not None and v != "":
            out[k] = v
    for k, v in (identity or {}).items():
        if k == "aliases":
            if v:
                out["aliases"] = list(v)
        elif v is not None and v != "":
            out[k] = v
    if notice_profile is not None:
        out.update(_notice_profile(notice_profile))
    return out


def _notice_profile(profile: "Mapping[str, Any]") -> dict[str, Any]:
    """Every NOTICE_PROFILE_FIELDS key; an empty or missing one is null."""
    unknown = set(profile) - set(NOTICE_PROFILE_FIELDS)
    if unknown:
        raise ValueError(f"not notice profile fields: {sorted(unknown)}")
    out: dict[str, Any] = {}
    for k in NOTICE_PROFILE_FIELDS:
        v = profile.get(k)
        if isinstance(v, (list, tuple)):
            v = list(v) or None
        out[k] = None if v == "" else v
    return out


def upsert_person(
    *,
    gmr_id: str,
    name: str,
    first_name: str | None = None,
    last_name: str | None = None,
    aliases: "Sequence[str] | None" = None,
    nationality: str | None = None,
    country: str | None = None,
    birth_date: str | None = None,
    id_number: str | None = None,
    source_dataset: str | None = None,
    ftm_id: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertPerson payload (v1): a natural person a national
    company register names. None/"" values drop out; `aliases` is emitted
    only when non-empty."""
    out: dict[str, Any] = {"gmr_id": gmr_id, "name": name}
    for k, v in (
        ("first_name", first_name), ("last_name", last_name),
        ("nationality", nationality), ("country", country),
        ("birth_date", birth_date), ("id_number", id_number),
        ("source_dataset", source_dataset), ("ftm_id", ftm_id),
    ):
        if v is not None and v != "":
            out[k] = v
    if aliases:
        out["aliases"] = list(aliases)
    return out


def upsert_data_source(  # pylint: disable=too-many-arguments,too-many-locals
    *,
    source_id: str,
    name: str,
    scope: str,
    status: str,
    status_note: str | None = None,
    country: str | None = None,
    theme: str | None = None,
    summary: str | None = None,
    publisher: str | None = None,
    url: str | None = None,
    licence: str | None = None,
    access: str | None = None,
    update_freq: str | None = None,
    producer: str | None = None,
    cronjobs: "Sequence[str] | None" = None,
    dataset_keys: "Sequence[str] | None" = None,
    issue: str | None = None,
    last_loaded_at: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertDataSource payload (v1): one entry of the platform's
    source catalogue. None/"" values drop out; the lists are emitted only
    when non-empty."""
    out: dict[str, Any] = {"source_id": source_id, "name": name,
                           "scope": scope, "status": status}
    for k, v in (
        ("status_note", status_note), ("country", country), ("theme", theme),
        ("summary", summary), ("publisher", publisher), ("url", url),
        ("licence", licence), ("access", access), ("update_freq", update_freq),
        ("producer", producer), ("issue", issue), ("last_loaded_at", last_loaded_at),
    ):
        if v is not None and v != "":
            out[k] = v
    for k, seq in (("cronjobs", cronjobs), ("dataset_keys", dataset_keys)):
        if seq:
            out[k] = list(seq)
    return out


def upsert_source_category(
    *,
    category_id: str,
    name: str,
    description: str | None = None,
    theme: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertSourceCategory payload (v1): a kind of national data
    source, of which each country may have an instance."""
    out: dict[str, Any] = {"category_id": category_id, "name": name}
    for k, v in (("description", description), ("theme", theme)):
        if v is not None and v != "":
            out[k] = v
    return out


def upsert_investment_fund(
    *,
    gmr_id: str,
    name: str | None = None,
    country: str | None = None,
    lei: str | None = None,
    active: bool | None = None,
    legal_form: str | None = None,
    fund_type: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertInvestmentFund payload (v1). Same gmr_id
    derivation as companies so an entity that first landed as a
    Company keeps its identity; sinks relabel the node."""
    out: dict[str, Any] = {"gmr_id": gmr_id}
    for k, v in (
        ("name", name), ("country", country), ("lei", lei),
        ("active", active), ("legal_form", legal_form),
        ("fund_type", fund_type),
    ):
        if v is not None and v != "":
            out[k] = v
    return out


def upsert_listing(
    *,
    ticker: str,
    company_gmr_id: str,
    exchange: str | None = None,
    currency: str | None = None,
    active: bool | None = None,
    isin: str | None = None,
    mic: str | None = None,
    security_type: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertListing payload (v1)."""
    out: dict[str, Any] = {
        "ticker": ticker, "company_gmr_id": company_gmr_id,
    }
    for k, v in (
        ("exchange", exchange), ("currency", currency),
        ("active", active), ("isin", isin), ("mic", mic),
        ("security_type", security_type),
    ):
        if v is not None and v != "":
            out[k] = v
    return out


def unlink_listing(  # pylint: disable=too-many-arguments
    *,
    ticker: str,
    company_gmr_id: str,
    exchange: str | None = None,
    mic: str | None = None,
    isin: str | None = None,
    owner_leis: list[str] | None = None,
    reason: str = "isin_owned_by_other_lei",
) -> dict[str, Any]:
    """Build an UnlinkListing payload (v1): withdraw ``company_gmr_id``'s
    link to the Listing an UpsertListing with the same ticker, exchange,
    mic and isin made. Emit it after the upserts that made the link."""
    out: dict[str, Any] = {
        "ticker": ticker, "company_gmr_id": company_gmr_id, "reason": reason,
    }
    for k, v in (("exchange", exchange), ("mic", mic), ("isin", isin)):
        if v is not None and v != "":
            out[k] = v
    if owner_leis:
        out["owner_leis"] = sorted(owner_leis)
    return out


_VENUE_FIELDS = (
    "operator_name", "operator_lei", "market_category", "acronym",
    "country_iso2", "country", "city", "website", "created", "updated",
    "validated", "expires", "comments", "source",
)


def upsert_venue(
    *, mic: str, operating_mic: str, level: str, name: str, status: str,
    **fields: Any,
) -> dict[str, Any]:
    """Build an UpsertVenue payload (v1): one ISO 10383 MIC record. Blank
    optional fields are dropped; an unknown field is a TypeError, not a
    payload the schema would reject later."""
    unknown = set(fields) - set(_VENUE_FIELDS)
    if unknown:
        raise TypeError(f"upsert_venue: unknown fields {sorted(unknown)}")
    out: dict[str, Any] = {"mic": mic, "operating_mic": operating_mic,
                           "level": level, "name": name, "status": status}
    for k in _VENUE_FIELDS:
        v = fields.get(k)
        if v is not None and v != "":
            out[k] = v
    return out


def map_venue_codes(  # pylint: disable=too-many-arguments
    *, mic: str, openfigi_codes, yahoo_exchange: str | None,
    yahoo_suffix: str | None, openfigi_probes: int | None = None,
    openfigi_answers: int | None = None, yahoo_probes: int | None = None,
    yahoo_agreeing: int | None = None, mapped_at: str | None = None,
    yahoo_home_share: float | None = None, yahoo_home_probes: int | None = None,
    yahoo_codes=None,
) -> dict[str, Any]:
    """Build a MapVenueCodes payload (v1). The three answers are always
    present (null / empty when none agreed) so a later mapping replaces an
    earlier one; codes are de-duplicated and sorted."""
    out: dict[str, Any] = {
        "mic": mic, "openfigi_codes": sorted(set(openfigi_codes)),
        "yahoo_exchange": yahoo_exchange or None,
        "yahoo_suffix": yahoo_suffix,
    }
    if yahoo_codes:
        out["yahoo_codes"] = sorted(set(yahoo_codes))
    for k, v in (("yahoo_home_share", yahoo_home_share),
                 ("openfigi_probes", openfigi_probes),
                 ("openfigi_answers", openfigi_answers),
                 ("yahoo_probes", yahoo_probes),
                 ("yahoo_agreeing", yahoo_agreeing), ("mapped_at", mapped_at),
                 ("yahoo_home_probes", yahoo_home_probes)):
        if v is not None:
            out[k] = v
    return out


def upsert_authority(
    *,
    authority_id: str,
    name: str | None = None,
    country: str | None = None,
    authority_type: str | None = None,
    national_id: str | None = None,
    url: str | None = None,
    postal_code: str | None = None,
    city: str | None = None,
    nuts: str | None = None,
    main_activity: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertAuthority payload (v1)."""
    out: dict[str, Any] = {"authority_id": authority_id}
    for k, v in (
        ("name", name), ("country", country),
        ("authority_type", authority_type),
        ("national_id", national_id), ("url", url),
        ("postal_code", postal_code), ("city", city), ("nuts", nuts),
        ("main_activity", main_activity),
    ):
        if v is not None and v != "":
            out[k] = v
    return out


def contract_party(
    *,
    company_gmr_id: str,
    name: str,
    role: str,
    rank: int | None = None,
    is_consortium_member: bool = False,
    tendering_party_id: str | None = None,
    match_tier: str | None = None,
    match_confidence: float | None = None,
    match_layer: int | None = None,
    sme: bool | None = None,
) -> dict[str, Any]:
    """Build one item of UpsertContract ``parties`` (v1).

    ``role`` is 'winner' (referenced by a selec-w LotResult, or legacy
    CONTRACTOR/ECONOMIC_OPERATOR), 'named_tenderer' (named in the
    notice but not in a winning result — rare, eForms only), 'invited'
    (invited to tender, a national register's prior consultation) or
    'subcontractor' (named in a register's contract modification).
    ``sme`` is the register's small/medium-enterprise mark on a winner.
    ``is_consortium_member`` marks a supplier that shares one undivided
    tender value with its co-members (grouped by ``tendering_party_id``);
    the schema default is false, so it is emitted only when True.
    ``match_*`` carry the consolidator resolution metadata, same
    semantics as the top-level fields on the contract itself.
    """
    out: dict[str, Any] = {
        "company_gmr_id": company_gmr_id, "name": name, "role": role,
    }
    if is_consortium_member:
        out["is_consortium_member"] = True
    for k, v in (
        ("rank", rank),
        ("tendering_party_id", tendering_party_id),
        ("match_tier", match_tier),
        ("match_confidence", match_confidence),
        ("match_layer", match_layer),
        ("sme", sme),
    ):
        if v is not None and v != "":
            out[k] = v
    return out


# The OPT-100 Framework Notice Identifier is a GROUPING key: every award
# notice of one framework carries the same value, so any difference in
# spelling splits one framework into several. Two spellings do differ in
# the wild. BT-125 publishes the publication number zero-padded
# ('00536632-2024' for the notice TED's own framework-notice-id index
# calls '536632-2024' — the padded form returns 0 results there), and the
# UUID form carries the publishing notice's own version as a '-NN'
# suffix, which differs between two notices of the SAME framework.
# Normalising here rather than in each producer keeps every producer on
# one key.
# No `0*` prefix in front of the `\d+`: the two are ambiguous and
# backtrack polynomially on a long run of zeros (SonarQube S5852), and
# int() below drops the padding anyway.
_PUBLICATION_NUMBER = re.compile(r"^(\d+)-(\d{4})$")
_UUID_WITH_VERSION = re.compile(
    r"^([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}"
    r"-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})-\d{2}$"
)


def normalise_framework_id(value: str | None) -> str | None:
    """Return an OPT-100 Framework Notice Identifier in grouping form.

    Unpads the publication number ('00536632-2024' -> '536632-2024')
    and drops the '-NN' version suffix of the UUID form
    ('45d7e260-...-8beea8b77-01' -> '45d7e260-...-8beea8b77'). Anything
    that matches neither form is returned unchanged — the key is
    whatever the notice published, and inventing a shape for an
    unexpected value would group notices that do not belong together.
    Idempotent, so a producer may call it on an already-normalised id.
    """
    if not value:
        return value
    v = value.strip()
    if m := _PUBLICATION_NUMBER.match(v):
        return f"{int(m.group(1))}-{m.group(2)}"
    if m := _UUID_WITH_VERSION.match(v):
        return m.group(1)
    return v


def withheld_supplier(
    *,
    name_raw: str,
    reason: str,
    role: str,
    org_id: str | None = None,
    declared_name: str | None = None,
) -> dict[str, Any]:
    """Build one item of UpsertContract ``suppliers_withheld`` (v1).

    A supplier the cleaning stage refused to turn into an entity: the
    name field held a sentence, a placeholder or other non-name text.
    It goes here instead of ``parties`` and no company is created for
    it — the sink MATCHes both ends of AWARDED_TO, so a reference to a
    company that does not exist would re-create the junk node.
    ``name_raw`` is kept verbatim (it is often the only pointer to
    where the real award is published), ``reason`` is the rule id that
    fired (e.g. ``it.notice_text_in_supplier_name``), ``role`` is what
    the supplier would have been in ``parties``, and ``org_id`` is the
    notice's own organisation id so the supplier can be found in the
    XML again. ``declared_name`` is the name the notice gives the winning
    bid itself (the eForms TenderingParty name), kept only when it differs
    from ``name_raw``: when the tenderer organisation is the e-form's
    untouched template it is the one real name the notice holds -- still
    the buyer's text, never an entity.
    """
    out: dict[str, Any] = {
        "name_raw": name_raw, "reason": reason, "role": role,
    }
    if org_id is not None and org_id != "":
        out["org_id"] = org_id
    if declared_name and declared_name.strip() and declared_name.strip() != name_raw.strip():
        out["declared_name"] = declared_name.strip()
    return out


# Fields only a national register publishes (Portugal's BASE, France's DECP):
# the procedure's legal ground, its notice and tender period, the contract's
# price form, clauses, execution and modification history. upsert_contract takes them as keywords
# named here; any other keyword is a TypeError, not a silent drop.
REGISTER_CONTRACT_FIELDS = (
    "legal_basis", "direct_award_reason", "legal_regime",
    "is_centralised", "is_joint_procurement", "is_green", "framework_title",
    "closing_date", "end_reason", "price_change_reason", "duration_change_reason",
    "documents_url", "notice_url", "notice_publication_date", "submission_days",
    "lot_title", "modification_count", "modification_dates", "modification_values",
    "modification_grounds", "modified_execution_days",
    "source_ids", "source_feeds", "price_form", "price_types",
    "purchasing_techniques", "execution_terms", "general_terms",
    "social_considerations", "environmental_considerations",
    "is_innovative", "has_advance", "advance_rate",
    "subcontracting_declared", "group_type",
    "eu_origin_share", "national_origin_share",
)


def upsert_contract(  # pylint: disable=too-many-arguments,too-many-positional-arguments,too-many-locals
    *,
    ted_notice_id: str | None = None,
    ted_publication_number: str | None = None,
    title: str | None = None,
    title_lang: str | None = None,
    authority_id: str | None = None,
    company_gmr_id: str | None = None,
    publication_date: str | None = None,
    award_date_raw: str | None = None,
    tender_result_award_date_raw: str | None = None,
    value_eur: float | None = None,
    value_currency: str | None = None,
    value_original: float | None = None,
    value_raw: str | None = None,
    value_before_eur: float | None = None,
    value_before_original: float | None = None,
    estimated_value_eur: float | None = None,
    value_payable_eur: float | None = None,
    value_confidence: float | None = None,
    value_confidence_consistency: float | None = None,
    value_confidence_plausibility: float | None = None,
    value_quality_flag: str | None = None,
    value_low_confidence: bool | None = None,
    value_payable_discrepancy: bool | None = None,
    value_quarantined: bool | None = None,
    value_quarantine_reason: str | None = None,
    value_scale_corrected: str | None = None,
    match_tier: str | None = None,
    match_confidence: float | None = None,
    match_layer: int | None = None,
    cpv: str | None = None,
    nuts: str | None = None,
    language: str | None = None,
    notice_language: str | None = None,
    country: str | None = None,
    procedure_type: str | None = None,
    tenders_received: int | None = None,
    tenders_received_raw: int | None = None,
    award_criterion_type: str | None = None,
    submission_deadline: str | None = None,
    is_framework: bool | None = None,
    framework_id: str | None = None,
    framework_id_source: str | None = None,
    framework_max_value_eur: float | None = None,
    framework_reestimated_value_eur: float | None = None,
    framework_duration_months: int | None = None,
    framework_max_operators: int | None = None,
    eu_funded: bool | None = None,
    funding_programme: str | None = None,
    procedure_id: str | None = None,
    legacy_procedure_id: str | None = None,
    tender_reference: str | None = None,
    notice_type: str | None = None,
    notice_version: str | None = None,
    eforms_sdk: str | None = None,
    notice_kind: str | None = None,
    modifies_publication_number: str | None = None,
    modifies_notice_id: str | None = None,
    current_value: float | None = None,
    is_current: bool | None = None,
    contract_key: str | None = None,
    award_ingested: bool | None = None,
    parties: list[dict[str, Any]] | None = None,
    suppliers_withheld: list[dict[str, Any]] | None = None,
    cleaning_rules: list[str] | None = None,
    source: str | None = None,
    source_id: str | None = None,
    source_procedure_id: str | None = None,
    signed_date: str | None = None,
    decision_date: str | None = None,
    contract_type: str | None = None,
    procedure_type_raw: str | None = None,
    base_price_eur: float | None = None,
    effective_price_eur: float | None = None,
    contract_status: str | None = None,
    notice_reference: str | None = None,
    execution_days: int | None = None,
    **register: Any,
) -> dict[str, Any]:
    """Build an UpsertContract payload (v1).

    ``value_scale_corrected`` marks a notice whose monetary fields were
    rescaled /1000 at load time to undo the milli-euro fixed-point leak
    in a national eForms gateway (see fontem-api scale_normalization).
    Values: "ratio" (sibling-estimate evidence) or "country_prior".

    ``ted_notice_id`` is the eForms internal UUID (the cbc:ID root
    identifier). ``ted_publication_number`` is the human-readable
    ``<seq>-<year>`` identifier TED assigns at publish time and which
    TED's public detail URL is keyed by — capturing it at ETL time
    lets readers skip the runtime UUID→pub-num search call.

    ``country`` is the alpha-3 country of the contracting authority (the
    acquirer). Cascaded onto the Contract at write time so jurisdictional
    panels can group contracts without traversing to Authority.

    Value-quality fields (all derived by ``contract_confidence``):
    ``value_eur`` is the awarded value the loader chose to trust (the
    eForms ``TotalAmount``, falling back to ``PayableAmount``).
    ``estimated_value_eur`` and ``value_payable_eur`` are the two
    cross-check signals kept alongside it. ``value_confidence`` in
    ``[0, 1]`` is consistency × plausibility; ``value_low_confidence`` is
    the boolean gate consumers use to exclude a contract from default
    aggregates. ``value_quality_flag`` explains why (ok /
    value_disagreement / implausible_magnitude / concession_negative /
    zero_value / no_awarded_value / unverified_single_signal).
    ``value_payable_discrepancy`` marks a notice whose payable disagrees
    with the stored total (an internal source inconsistency) even when the
    contract is otherwise kept.

    Contract-chain fields (all stamped from the notice XML by the
    parser, not from the search API): ``procedure_id`` (BT-04) is the
    contract identity for eForms notices and ``contract_key`` equals it;
    legacy notices are keyed by their publication number and keep the
    authority's file reference as ``legacy_procedure_id``.
    ``notice_version`` (BT-757) makes ``(ted_notice_id, notice_version)``
    the loader's skip unit. ``notice_kind`` ('award' | 'modification')
    is the normalised classification; ``notice_type`` the raw eForms
    code. A modification's back-link (BT-1501) arrives as exactly one of
    ``modifies_publication_number`` / ``modifies_notice_id``; the sink
    resolves it on write, so a modification adopts its root award's
    entity and the chain is linked from the first event. ``is_current``
    is true on the latest notice of a chain, ``current_value`` the
    contract's last restated value, and ``award_ingested`` tells whether
    the entity has seen its award yet — the sink maintains all three.

    ``parties`` is the full list of named suppliers on the notice —
    build items with ``contract_party`` so unset fields drop out. The
    top-level ``company_gmr_id`` + ``match_*`` fields are kept as the
    primary winner for backward compatibility.

    Cleaning-stage fields (data-backlog Part 5; the cleaner never
    rewrites silently, so every rule leaves the raw value and its name
    on the event): ``suppliers_withheld`` lists the suppliers the
    cleaner refused to turn into entities — build items with
    ``withheld_supplier``; each is absent from ``parties`` and has no
    company, its raw text kept as a pointer. ``cleaning_rules`` names
    every rule id that fired on the notice, in firing order and each
    once (duplicates are collapsed here; an empty list means the
    notice was cleaned and nothing fired). ``value_raw`` is the award
    amount verbatim as published, before scale correction or FX;
    ``tenders_received_raw`` is the lot's bidder count as published,
    beside the cleaned ``tenders_received``;
    ``value_quarantine_reason`` says why a value was withheld and now
    also carries cleaning rule ids such as
    ``ambiguous_scale_x100_or_x1000``.

    Watermark and provenance fields, all verbatim from the notice XML
    and persisted so the gateway-watermark census can run from the
    graph: ``award_date_raw`` (the contract's award/conclusion date,
    BT-145 / DATE_CONCLUSION_CONTRACT, kept even when a placeholder
    like ``2000-01-01`` is discarded from the typed field);
    ``tender_result_award_date_raw`` (the lot result's winner-decision
    date, BT-1451 — where the PT gateway writes its ``2000-01-01``
    watermark); ``tender_reference`` (the winning tender's id, BT-3201
    — ``0.0`` under the same watermark); ``notice_language`` (the
    declared language as published, BT-702, before normalisation to
    ``language``); ``eforms_sdk`` (the ``CustomizationID``, e.g.
    ``eforms-sdk-1.14``, the version gateway-specific rules scope on).

    Framework-agreement fields. ``framework_id`` is the normalised
    OPT-100 Framework Notice Identifier — the grouping key every award
    notice of one framework carries, the establishing notice and every
    call-off alike, so it never says which of the two a notice is.
    ``normalise_framework_id`` is applied on the way out, so the
    zero-padding a BT-125 reference publishes (``00536632-2024`` ->
    ``536632-2024``, the form TED's own framework-notice-id index
    matches) and the ``-NN`` version suffix of the UUID form never
    split one framework into several groups. ~80% of the time it names a
    call-for-competition notice, which this platform does not ingest,
    so it is a key and not a reference to a contract we hold.
    ``framework_id_source`` says which reference it was read from:
    ``"opt-100"`` (efac:SettledContract — the strong signal) or
    ``"bt-125"`` (cac:TenderingProcess — the general previous-notice
    back-link, which may name a planning notice instead).
    ``is_framework`` means the notice belongs to a framework procedure,
    not that it established one: call-offs carry it too. The terms
    below are what this notice published, with no claim about which
    notice established the framework — ``framework_max_value_eur`` is
    the ceiling (BT-118 / BT-709 — capacity, never spend, so it must
    never enter a sum), ``framework_reestimated_value_eur`` the buyer's
    re-estimate (BT-660), ``framework_duration_months`` the validity
    (BT-36) and ``framework_max_operators`` how many operators the
    framework admits (BT-113).

    Register contracts (``source="base-pt"``: Portugal's BASE; ``"decp-fr"``:
    France's DECP). They have no TED notice: ``source_id`` is the register's
    contract id and ``contract_key`` must be ``"<source>:<source_id>"``
    (``source_ids`` lists every id it goes by); the schema requires
    either ``ted_notice_id`` or those three. ``source_procedure_id`` groups
    the contracts (lots) of one procedure — the unit matched against a TED
    procedure. ``signed_date`` / ``decision_date`` are the signing and award
    decision dates (YYYY-MM-DD), ``contract_type`` and ``procedure_type_raw``
    the register's own wording, ``base_price_eur`` the procedure's base
    price (a ceiling, never spend), ``effective_price_eur`` what a closed
    contract finally cost, ``contract_status`` the register's state,
    ``notice_reference`` the national gazette notice and ``execution_days``
    the duration.
    """
    out: dict[str, Any] = {}
    if ted_notice_id is not None:
        out["ted_notice_id"] = ted_notice_id
    for k, v in (
        ("ted_publication_number", ted_publication_number),
        ("title", title), ("title_lang", title_lang),
        ("authority_id", authority_id),
        ("company_gmr_id", company_gmr_id),
        ("publication_date", publication_date),
        ("award_date_raw", award_date_raw),
        ("tender_result_award_date_raw", tender_result_award_date_raw),
        ("value_eur", value_eur), ("value_currency", value_currency),
        ("value_original", value_original),
        ("value_raw", value_raw),
        ("value_before_eur", value_before_eur),
        ("value_before_original", value_before_original),
        ("estimated_value_eur", estimated_value_eur),
        ("value_payable_eur", value_payable_eur),
        ("value_confidence", value_confidence),
        ("value_confidence_consistency", value_confidence_consistency),
        ("value_confidence_plausibility", value_confidence_plausibility),
        ("value_quality_flag", value_quality_flag),
        ("value_low_confidence", value_low_confidence),
        ("value_payable_discrepancy", value_payable_discrepancy),
        ("value_quarantined", value_quarantined),
        ("value_quarantine_reason", value_quarantine_reason),
        ("value_scale_corrected", value_scale_corrected),
        ("match_tier", match_tier),
        ("match_confidence", match_confidence),
        ("match_layer", match_layer),
        ("cpv", cpv), ("nuts", nuts), ("language", language),
        ("notice_language", notice_language),
        ("country", country),
        ("procedure_type", procedure_type),
        ("tenders_received", tenders_received),
        ("tenders_received_raw", tenders_received_raw),
        ("award_criterion_type", award_criterion_type),
        ("submission_deadline", submission_deadline),
        ("is_framework", is_framework),
        ("framework_id", normalise_framework_id(framework_id)),
        ("framework_id_source", framework_id_source),
        ("framework_max_value_eur", framework_max_value_eur),
        ("framework_reestimated_value_eur", framework_reestimated_value_eur),
        ("framework_duration_months", framework_duration_months),
        ("framework_max_operators", framework_max_operators),
        ("eu_funded", eu_funded),
        ("funding_programme", funding_programme),
        ("procedure_id", procedure_id),
        ("legacy_procedure_id", legacy_procedure_id),
        ("tender_reference", tender_reference),
        ("notice_type", notice_type),
        ("notice_version", notice_version),
        ("eforms_sdk", eforms_sdk),
        ("notice_kind", notice_kind),
        ("modifies_publication_number", modifies_publication_number),
        ("modifies_notice_id", modifies_notice_id),
        ("current_value", current_value),
        ("is_current", is_current),
        ("contract_key", contract_key),
        ("award_ingested", award_ingested),
        ("parties", parties),
        ("suppliers_withheld", suppliers_withheld),
        ("source", source),
        ("source_id", source_id),
        ("source_procedure_id", source_procedure_id),
        ("signed_date", signed_date),
        ("decision_date", decision_date),
        ("contract_type", contract_type),
        ("procedure_type_raw", procedure_type_raw),
        ("base_price_eur", base_price_eur),
        ("effective_price_eur", effective_price_eur),
        ("contract_status", contract_status),
        ("notice_reference", notice_reference),
        ("execution_days", execution_days),
    ):
        if v is not None and v != "":
            out[k] = v
    if cleaning_rules is not None:
        out["cleaning_rules"] = list(dict.fromkeys(cleaning_rules))
    unknown = sorted(set(register) - set(REGISTER_CONTRACT_FIELDS))
    if unknown:
        raise TypeError(f"upsert_contract: unknown fields {unknown}")
    for k in REGISTER_CONTRACT_FIELDS:
        v = register.get(k)
        if v is not None and v != "" and v != []:
            out[k] = list(v) if isinstance(v, (list, tuple)) else v
    return out


def framework_supplier(
    *,
    company_gmr_id: str,
    lot: str | None = None,
    rank: int | None = None,
) -> dict[str, Any]:
    """Build one item of UpsertFrameworkAgreement ``suppliers`` (v1).

    One economic operator admitted to the framework (a PARTY_TO edge).
    ``lot`` is the lot it is admitted for and ``rank`` its cbc:RankCode
    in the lot's cascade; both drop out when unknown.
    """
    out: dict[str, Any] = {"company_gmr_id": company_gmr_id}
    for k, v in (("lot", lot), ("rank", rank)):
        if v is not None and v != "":
            out[k] = v
    return out


def upsert_framework_agreement(  # pylint: disable=too-many-arguments,too-many-locals
    *,
    framework_id: str,
    buyer_authority_id: str | None = None,
    establishing_notice_id: str | None = None,
    country: str | None = None,
    ceiling_eur: float | None = None,
    ceiling_currency: str | None = None,
    ceiling_original: float | None = None,
    reestimated_value_eur: float | None = None,
    duration_start: str | None = None,
    duration_end: str | None = None,
    duration_months: int | None = None,
    cpv: str | None = None,
    lot_count: int | None = None,
    supplier_count: int | None = None,
    title: str | None = None,
    suppliers: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build an UpsertFrameworkAgreement payload (v1).

    A framework agreement as a first-class entity, keyed by the
    framework's own grouping key: ``framework_id`` is the normalised
    OPT-100 Framework Notice Identifier (an unpadded publication
    number, or the UUID form without its ``-NN`` version suffix), which
    every award notice of the framework carries, so they all converge
    on one node. It is NOT the establishing procedure's contract key:
    OPT-100 names a notice in the same ContractFolderID only 53.5% of
    the time, a different folder 17.2%, and legacy targets have no
    folder at all. It is passed through ``normalise_framework_id``, as
    on the contract side, so both ends of CALL_OFF_OF agree. Contracts
    point back at it through ``upsert_contract(framework_id=...)``.

    ``ceiling_eur`` (with ``ceiling_currency`` / ``ceiling_original``)
    is capacity, not spend — no aggregate may sum it; call-off spend is
    consumed against it. ``reestimated_value_eur`` is the buyer's later
    expectation of what will actually be called off. ``suppliers`` is
    every operator admitted to the framework — build items with
    ``framework_supplier`` — and ``supplier_count`` the number the
    notice published, which may exceed it when the cleaning stage
    withheld some. ``buyer_authority_id``, ``establishing_notice_id``
    and ``country`` are provenance — the authority and the notice this
    event was built from, not proof that that notice established the
    framework; nothing in the data tells an establishment from a
    call-off.
    """
    out: dict[str, Any] = {
        "framework_id": normalise_framework_id(framework_id),
    }
    for k, v in (
        ("buyer_authority_id", buyer_authority_id),
        ("establishing_notice_id", establishing_notice_id),
        ("country", country),
        ("ceiling_eur", ceiling_eur),
        ("ceiling_currency", ceiling_currency),
        ("ceiling_original", ceiling_original),
        ("reestimated_value_eur", reestimated_value_eur),
        ("duration_start", duration_start),
        ("duration_end", duration_end),
        ("duration_months", duration_months),
        ("cpv", cpv),
        ("lot_count", lot_count),
        ("supplier_count", supplier_count),
        ("title", title),
        ("suppliers", suppliers),
    ):
        if v is not None and v != "":
            out[k] = v
    return out


def upsert_taxonomy_code(
    *,
    system: str,
    code: str,
    label: str | None = None,
    label_lang: str | None = None,
    parent_code: str | None = None,
    level: int | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertTaxonomyCode payload (v1)."""
    out: dict[str, Any] = {"system": system, "code": code}
    for k, v in (
        ("label", label), ("label_lang", label_lang),
        ("parent_code", parent_code),
        ("level", level), ("description", description),
    ):
        if v is not None and v != "":
            out[k] = v
    return out


def upsert_relationship(
    *,
    src_iri: str,
    dst_iri: str,
    predicate: str,
    properties: dict[str, Any] | None = None,
    valid_from: str | None = None,
    valid_to: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertRelationship payload (v1)."""
    out: dict[str, Any] = {
        "src_iri": src_iri, "dst_iri": dst_iri, "predicate": predicate,
    }
    if properties:
        out["properties"] = properties
    if valid_from:
        out["valid_from"] = valid_from
    if valid_to:
        out["valid_to"] = valid_to
    return out


def upsert_disclosure(
    *,
    system: str,
    disclosure_id: str,
    company_gmr_id: str | None = None,
    disclosure_type: str | None = None,
    filed_date: str | None = None,
    year: int | None = None,
    title: str | None = None,
    title_lang: str | None = None,
    url: str | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build an UpsertDisclosure payload (v1).

    ``company_gmr_id`` is optional — some regimes (EU lobbying)
    file under non-Company registrants, in which case the
    registrant identity rides in ``details``.
    """
    out: dict[str, Any] = {
        "system": system,
        "disclosure_id": disclosure_id,
    }
    if company_gmr_id:
        out["company_gmr_id"] = company_gmr_id
    for k, v in (
        ("disclosure_type", disclosure_type),
        ("filed_date", filed_date), ("year", year),
        ("title", title), ("title_lang", title_lang), ("url", url),
    ):
        if v is not None and v != "":
            out[k] = v
    if details:
        out["details"] = details
    return out


def upsert_exchange_rate(
    *,
    base: str,
    target: str,
    date: str,
    rate: float,
    source: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertExchangeRate payload (v1)."""
    out: dict[str, Any] = {
        "base": base, "target": target,
        "date": date, "rate": float(rate),
    }
    if source:
        out["source"] = source
    return out


def upsert_trade_flow(
    *,
    reporter: str,
    partner: str,
    product: str,
    flow: str,
    year: int,
    monthly_value_eur: list[float],
    monthly_quantity_kg: list[int],
    source: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertTradeFlow payload (v1).

    The annual totals are derived here rather than passed in, so a
    payload can never state a year that disagrees with its months.
    """
    values = [round(float(v), 2) for v in monthly_value_eur]
    quantities = [int(q) for q in monthly_quantity_kg]
    out: dict[str, Any] = {
        "reporter": reporter, "partner": partner, "product": product,
        "flow": flow, "year": int(year),
        "value_eur": round(sum(values), 2),
        "quantity_kg": sum(quantities),
        "monthly_value_eur": values,
        "monthly_quantity_kg": quantities,
    }
    if source:
        out["source"] = source
    return out



def upsert_trade_total(
    *,
    reporter: str,
    partner: str,
    flow: str,
    year: int,
    monthly_value_eur: list[float],
    monthly_quantity_kg: list[int],
    source: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertTradeTotal payload (v1): a reporter's trade with one
    partner in one direction for a year, over every product.

    Shaped like ``upsert_trade_flow`` without the product, and like it
    derives the annual totals from the months.
    """
    values = [round(float(v), 2) for v in monthly_value_eur]
    quantities = [int(q) for q in monthly_quantity_kg]
    out: dict[str, Any] = {
        "reporter": reporter, "partner": partner,
        "flow": flow, "year": int(year),
        "value_eur": round(sum(values), 2),
        "quantity_kg": sum(quantities),
        "monthly_value_eur": values,
        "monthly_quantity_kg": quantities,
    }
    if source:
        out["source"] = source
    return out

def upsert_armed_conflict(  # pylint: disable=too-many-arguments
    *,
    conflict_id: int,
    location: str,
    side_a: str,
    side_b: str,
    incompatibility: int,
    years: Mapping[int, tuple],
    episodes: list[dict[str, Any]],
    participants: list[dict[str, Any]],
    version: str,
    territory_name: str | None = None,
    region: str | None = None,
    start_date: str | None = None,
    start_precision: int | None = None,
    source: str | None = None,
) -> dict[str, Any]:
    """Build an UpsertArmedConflict payload (v1): one UCDP/PRIO conflict,
    every year and episode of the release.

    ``years`` maps each year to its (intensity_level, type_of_conflict),
    or (intensity_level, type_of_conflict, side_a, side_b) to carry the
    year's party names too; the payload's aligned per-year arrays are
    derived from it here, so they cannot fall out of step. Participants
    and their years are sorted, so a re-emit of an unchanged conflict is
    byte-identical.
    """
    ordered = sorted(years)
    out: dict[str, Any] = {
        "conflict_id": int(conflict_id), "location": location,
        "side_a": side_a, "side_b": side_b,
        "incompatibility": int(incompatibility),
        "years": ordered,
        "intensity_levels": [int(years[y][0]) for y in ordered],
        "conflict_types": [int(years[y][1]) for y in ordered],
        **({"side_a_names": [years[y][2] for y in ordered],
            "side_b_names": [years[y][3] for y in ordered]}
           if all(len(years[y]) == 4 for y in ordered) else {}),
        "episodes": [{k: v for k, v in e.items() if v is not None}
                     for e in sorted(episodes, key=lambda e: e["start_date"])],
        "participants": [
            {**p, "years": sorted(p["years"])}
            for p in sorted(participants, key=lambda p: (
                p["country"], p["side"], not p["primary"]))
        ],
        "version": version,
    }
    for k, v in (("territory_name", territory_name), ("region", region),
                 ("start_date", start_date), ("start_precision", start_precision),
                 ("source", source)):
        if v is not None and v != "":
            out[k] = v
    return out


_TERRITORIAL_CHANGE_FIELDS = (
    "month", "procedure", "gainer", "gainer_code", "gainer_name",
    "loser", "loser_code", "loser_name", "entity_code", "area_km2",
    "population", "whole_unit", "independence", "military_conflict",
    "source",
)


def upsert_territorial_change(
    *, change_id: int, year: int, version: str, **fields: Any,
) -> dict[str, Any]:
    """Build an UpsertTerritorialChange payload (v1): one change of the
    Correlates of War Territorial Change data set. Every optional key of
    the schema is a keyword; None is left out, False and 0 are kept."""
    unknown = set(fields) - set(_TERRITORIAL_CHANGE_FIELDS)
    if unknown:
        raise TypeError(
            f"upsert_territorial_change: unknown field(s) {sorted(unknown)}")
    out: dict[str, Any] = {"change_id": int(change_id), "year": int(year),
                           "version": version}
    out.update({k: fields[k] for k in _TERRITORIAL_CHANGE_FIELDS
                if fields.get(k) is not None})
    return out


def translate_authority_name(
    *,
    authority_id: str,
    name: str,
    translations: dict[str, str],
    source_lang: str | None = None,
    method: str | None = None,
    translated_at: str | None = None,
) -> dict[str, Any]:
    """Build a TranslateAuthorityName payload (v1).

    Multilingual name enrichment for one authority. ``translations``
    maps ISO 639-1 code -> translated name; blank values are dropped.
    Carries the canonical ``name`` so sinks recompose derived state
    (embed_text, name_<lang> props, labels) statelessly — no read of
    prior sink state, order-independent on replay.
    """
    out: dict[str, Any] = {
        "authority_id": authority_id,
        "name": name,
        "translations": {
            k: v for k, v in translations.items() if v and str(v).strip()
        },
    }
    if source_lang:
        out["source_lang"] = source_lang
    if method:
        out["method"] = method
    if translated_at:
        out["translated_at"] = translated_at
    return out



# The translation fields both title events share, one per payload key.
def _title_translation(  # pylint: disable=too-many-arguments
    *,
    title: str,
    translations: dict[str, str],
    source_lang_origin: str,
    source_lang: str | None,
    detected_by: str | None,
    method: str | None,
    translated_at: str | None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "title": title,
        "source_lang_origin": source_lang_origin,
        "translations": {
            k: v for k, v in translations.items() if v and str(v).strip()
        },
    }
    for key, value in (("source_lang", source_lang), ("detected_by", detected_by),
                       ("method", method), ("translated_at", translated_at)):
        if value:
            out[key] = value
    return out


# One kwarg per payload key; the shared ones are validated by the schema.
def translate_contract_title(  # pylint: disable=too-many-arguments
    *,
    contract_key: str,
    ted_notice_id: str,
    title: str,
    translations: dict[str, str],
    source_lang_origin: str,
    source_lang: str | None = None,
    detected_by: str | None = None,
    method: str | None = None,
    translated_at: str | None = None,
) -> dict[str, Any]:
    """Build a TranslateContractTitle payload (v1).

    Scoped to the notice whose ``title`` was translated: a sink applies
    it to the contract only while that notice is its canonical one, and
    never creates the contract. Blank translations are dropped.
    """
    return {
        "contract_key": contract_key,
        "ted_notice_id": ted_notice_id,
        **_title_translation(
            title=title, translations=translations,
            source_lang_origin=source_lang_origin, source_lang=source_lang,
            detected_by=detected_by, method=method, translated_at=translated_at,
        ),
    }


def retract_relationship(
    *, src_iri: str, dst_iri: str, predicate: str, source_dataset: str,
    reason: str = "no_longer_asserted",
) -> dict[str, Any]:
    """Build a RetractRelationship payload (v1): take the edge out of the
    graph if ``source_dataset`` asserted it. Emit it on the edge's IRI."""
    return {"src_iri": src_iri, "dst_iri": dst_iri, "predicate": predicate,
            "source_dataset": source_dataset, "reason": reason}


def retract_minted_entity(
    *, entity_iri: str, source_dataset: str, reason: str = "no_longer_asserted",
) -> dict[str, Any]:
    """Build a RetractMintedEntity payload (v1): take an entity the
    ``source_dataset`` loader minted out of the graph, once nothing else
    holds it. Emit it on the entity's own IRI."""
    return {"entity_iri": entity_iri, "source_dataset": source_dataset, "reason": reason}


def retire_contract_notice(
    *, ted_notice_id: str, superseded_by: str,
    reason: str = "ojs_reference_twin",
) -> dict[str, Any]:
    """Build a RetireContractNotice payload (v1): take ``ted_notice_id``
    out of the graph, since the same publication is held as
    ``superseded_by``. ``reason`` says which kind of copy it is
    ('ojs_reference_twin', 'unpadded_number_twin'). Emit it on the retired
    notice's own IRI."""
    return {"ted_notice_id": ted_notice_id, "superseded_by": superseded_by,
            "reason": reason}


def retire_register_contract(
    *, contract_key: str, source: str, superseded_by: str | None = None,
    reason: str = "merged_copy",
) -> dict[str, Any]:
    """Build a RetireRegisterContract payload (v1): take a register's
    contract out of the graph -- ``superseded_by`` is the same award, held
    under another id ('merged_copy'), or the register withdrew it
    ('no_longer_published'). Emit it on the retired contract's own IRI."""
    out: dict[str, Any] = {"contract_key": contract_key, "source": source, "reason": reason}
    if superseded_by:
        out["superseded_by"] = superseded_by
    return out


# One kwarg per payload key; the shared ones are validated by the schema.
def translate_disclosure_title(  # pylint: disable=too-many-arguments
    *,
    system: str,
    disclosure_id: str,
    title: str,
    translations: dict[str, str],
    source_lang_origin: str,
    source_lang: str | None = None,
    detected_by: str | None = None,
    method: str | None = None,
    translated_at: str | None = None,
) -> dict[str, Any]:
    """Build a TranslateDisclosureTitle payload (v1). Blank translations
    are dropped; a sink never creates the disclosure."""
    return {
        "system": system,
        "disclosure_id": disclosure_id,
        **_title_translation(
            title=title, translations=translations,
            source_lang_origin=source_lang_origin, source_lang=source_lang,
            detected_by=detected_by, method=method, translated_at=translated_at,
        ),
    }


# The fields both disclosure-text events share, one per payload key.
def _disclosure_text(  # pylint: disable=too-many-arguments
    *,
    system: str,
    disclosure_id: str,
    field: str,
    text: str,
    source_lang_origin: str | None,
    source_lang: str | None,
    detected_by: str | None,
    method: str | None,
) -> dict[str, Any]:
    out: dict[str, Any] = {"system": system, "disclosure_id": disclosure_id,
                           "field": field, "text": text}
    for key, value in (("source_lang_origin", source_lang_origin),
                       ("source_lang", source_lang), ("detected_by", detected_by),
                       ("method", method)):
        if value:
            out[key] = value
    return out


def _texts(by_lang: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in by_lang.items() if v and str(v).strip()}


# One kwarg per payload key; the shared ones are validated by the schema.
def translate_disclosure_text(  # pylint: disable=too-many-arguments
    *,
    system: str,
    disclosure_id: str,
    field: str,
    text: str,
    translations: dict[str, str],
    source_lang_origin: str,
    source_lang: str | None = None,
    detected_by: str | None = None,
    method: str | None = None,
    translated_at: str | None = None,
) -> dict[str, Any]:
    """Build a TranslateDisclosureText payload (v1): translations of the
    disclosure's ``details[field]``. Blank translations are dropped; a
    sink never creates the disclosure."""
    out = _disclosure_text(system=system, disclosure_id=disclosure_id, field=field, text=text,
                           source_lang_origin=source_lang_origin, source_lang=source_lang,
                           detected_by=detected_by, method=method)
    out["translations"] = _texts(translations)
    if translated_at:
        out["translated_at"] = translated_at
    return out


# One kwarg per payload key; the shared ones are validated by the schema.
def summarize_disclosure_text(  # pylint: disable=too-many-arguments
    *,
    system: str,
    disclosure_id: str,
    field: str,
    text: str,
    summaries: dict[str, str],
    source_lang_origin: str | None = None,
    source_lang: str | None = None,
    detected_by: str | None = None,
    method: str | None = None,
    summarized_at: str | None = None,
) -> dict[str, Any]:
    """Build a SummarizeDisclosureText payload (v1): a short summary of the
    disclosure's ``details[field]`` per language, the source language's
    own included. Blank summaries are dropped."""
    out = _disclosure_text(system=system, disclosure_id=disclosure_id, field=field, text=text,
                           source_lang_origin=source_lang_origin, source_lang=source_lang,
                           detected_by=detected_by, method=method)
    out["summaries"] = _texts(summaries)
    if summarized_at:
        out["summarized_at"] = summarized_at
    return out


# One kwarg per payload key; the shared ones are validated by the schema.
def summarize_petition_objectives(  # pylint: disable=too-many-arguments
    *,
    system: str,
    petition_id: str,
    objectives: str,
    summaries: dict[str, str],
    source_lang: str | None = None,
    method: str | None = None,
    summarized_at: str | None = None,
) -> dict[str, Any]:
    """Build a SummarizePetitionObjectives payload (v1): a short summary of
    the petition's objectives per language, the source language's own
    included. Blank summaries are dropped; a sink never creates the
    petition."""
    out: dict[str, Any] = {"system": system, "petition_id": petition_id,
                           "objectives": objectives, "summaries": _texts(summaries)}
    for key, value in (("source_lang", source_lang), ("method", method),
                       ("summarized_at", summarized_at)):
        if value:
            out[key] = value
    return out


def assert_same_as(
    *,
    a_iri: str,
    b_iri: str,
    confidence: float,
    method: str,
    tier: str | None = None,
    matched_via_alias: bool = False,
    rule: str | None = None,
) -> dict[str, Any]:
    """Build an AssertSameAs payload (v1)."""
    out: dict[str, Any] = {
        "a_iri": a_iri, "b_iri": b_iri,
        "confidence": float(confidence), "method": method,
        "matched_via_alias": bool(matched_via_alias),
    }
    if tier is not None:
        out["tier"] = tier
    if rule is not None:
        out["rule"] = rule
    return out


def retract_same_as(
    *,
    a_iri: str,
    b_iri: str,
    reason: str,
    reviewer: str | None = None,
    retracted_method: str | None = None,
) -> dict[str, Any]:
    """Build a RetractSameAs payload (v1).

    Withdraws an equivalence that was actually asserted. Declining a
    review candidate is NOT a retraction — a candidate never asserted
    anything, so there is nothing to withdraw.
    """
    out: dict[str, Any] = {"a_iri": a_iri, "b_iri": b_iri, "reason": reason}
    if reviewer is not None:
        out["reviewer"] = reviewer
    if retracted_method is not None:
        out["retracted_method"] = retracted_method
    return out


def begin_graph_replace(
    *, graph_iri: str, label: str, domain: str | None = None,
) -> dict[str, Any]:
    """Build a BeginGraphReplace control payload (v1)."""
    out: dict[str, Any] = {"graph_iri": graph_iri, "label": label}
    if domain:
        out["domain"] = domain
    return out


def end_graph_replace(
    *, graph_iri: str, domain: str | None = None,
) -> dict[str, Any]:
    """Build an EndGraphReplace control payload (v1)."""
    out: dict[str, Any] = {"graph_iri": graph_iri}
    if domain:
        out["domain"] = domain
    return out


def purge_subject(
    *, graph_iri: str, subject_iri: str, reason: str,
    only_predicates: "list[str] | None" = None,
) -> dict[str, Any]:
    """Build a PurgeSubject control payload (v1).

    For subjects a sink can no longer address through its normal write
    path. A subject gets there two ways.

    The IRI is unproducible: the Virtuoso sink percent-encodes every
    subject IRI it writes, and percent-encoding is idempotent, so a
    Delete* event naming a raw non-ASCII subject encodes to the LIVE
    subject and deletes that instead — the opposite of the intent.
    ``subject_iri`` here is used byte-for-byte.

    Or the IRI is ordinary but nothing routes there any more: a renderer
    that used to write a subject family stops doing so and its leftovers
    are refreshed by no upsert and named by no Delete*. Those subjects
    are indistinguishable from live ones by IRI alone, so pass
    ``only_predicates`` — every predicate the subject may carry. The
    sink checks the store against it and refuses the purge if the
    subject holds anything else, which is what stops a mistaken event
    from deleting a record in use.

    ``reason`` is required, not optional: this is the one event that
    deletes by an IRI the normal rules cannot produce, and the log
    should say why on every occurrence.
    """
    if not reason or not reason.strip():
        raise ValueError("purge_subject requires a non-empty reason")
    payload: dict[str, Any] = {
        "graph_iri": graph_iri,
        "subject_iri": subject_iri,
        "reason": reason,
    }
    if only_predicates is not None:
        if not only_predicates:
            raise ValueError(
                "purge_subject only_predicates must be non-empty when given; "
                "an empty set would assert the subject carries no triples at "
                "all, which no purge can be based on"
            )
        payload["only_predicates"] = list(dict.fromkeys(only_predicates))
    return payload


#: UpsertPetition's optional keys, in schema order: the builder passes each
#: one through when given, so a field added to the schema needs only a name here.
_PETITION_FIELDS = (
    "title", "title_lang", "status", "objectives", "annex_text", "treaties", "website",
    "versions", "categories", "register_id", "register_url",
    "registration_date", "collection_start_date", "collection_deadline", "ongoing_date",
    "closed_date", "verification_date", "submitted_date", "answered_date",
    "withdrawn_date", "rejected_date", "insufficient_support_date",
    "insufficient_support_after_verification_date", "early_closure_date",
    "partially_registered",
    "total_supporters", "online_supporters", "supporters_updated_at",
    "supporter_countries", "supporter_counts",
    "verified_supporters", "verified_countries", "verified_counts", "verified_after_submission",
    "support_link", "organizer_names", "organizer_roles", "organizer_countries",
    "representative_country",
    "funding_total_eur", "funding_sponsor_count", "funding_updated_at", "funding_document_name",
    "sponsor_names", "sponsor_amounts_eur", "sponsor_dates", "sponsor_private",
    "sponsor_anonymized", "sponsor_other_support",
    "registration_decision_celex", "registration_decision_url",
    "registration_decision_corrigendum",
    "annex_document_name", "annex_document_id", "draft_legal_act_name", "draft_legal_act_id",
    "answer_refs", "answer_communication_url", "answer_annex_url",
    "answer_press_release_url", "answer_follow_up_url",
    "latest_update",
)


def upsert_petition(*, system: str, petition_id: str, **fields: Any) -> dict[str, Any]:
    """Build an UpsertPetition payload (v1). Every optional key of the
    schema is a keyword; None is left out, False and 0 are kept. A key the
    schema does not know is refused here rather than by every sink."""
    unknown = set(fields) - set(_PETITION_FIELDS)
    if unknown:
        raise TypeError(f"upsert_petition: unknown field(s) {sorted(unknown)}")
    out: dict[str, Any] = {"system": system, "petition_id": petition_id}
    out.update({k: fields[k] for k in _PETITION_FIELDS if fields.get(k) is not None})
    return out


# ── European Parliament plenary ───────────────────────────────────────


def _parliament(event: str, fields: Mapping[str, Any]) -> dict[str, Any]:
    """The given fields without the empty ones. An unknown field is a
    TypeError here, not a payload the schema rejects later. False and 0
    are values, not blanks."""
    known = load_schema(event)["properties"]
    unknown = set(fields) - set(known)
    if unknown:
        raise TypeError(f"{event}: unknown fields {sorted(unknown)}")
    return {k: fields[k] for k in known
            if fields.get(k) is not None and fields[k] not in ("", [], {})}


def upsert_politician(
    *, person_id: str, name: str, is_member: bool, **fields: Any,
) -> dict[str, Any]:
    """Build an UpsertPolitician payload (v1): someone who speaks or votes
    in the European Parliament's plenary, by the Parliament's number."""
    return _parliament("UpsertPolitician", {
        "person_id": person_id, "name": name, "is_member": is_member, **fields})


def upsert_legislative_procedure(
    *, process_id: str, label: str, **fields: Any,
) -> dict[str, Any]:
    """Build an UpsertLegislativeProcedure payload (v1)."""
    return _parliament("UpsertLegislativeProcedure", {
        "process_id": process_id, "label": label, **fields})


def upsert_debate(*, debate_id: str, sitting_date: str, **fields: Any) -> dict[str, Any]:
    """Build an UpsertDebate payload (v1): one plenary agenda item."""
    return _parliament("UpsertDebate", {
        "debate_id": debate_id, "sitting_date": sitting_date, **fields})


def upsert_speech(  # pylint: disable=too-many-arguments
    *, speech_id: str, sitting_date: str, kind: str, speaker_id: str,
    language: str, text: str, **fields: Any,
) -> dict[str, Any]:
    """Build an UpsertSpeech payload (v1): one contribution, in the language
    it was made in. ``text_en`` is for a translation only, so a speech made
    in English must not carry one."""
    if language == "en" and fields.get("text_en"):
        raise ValueError("upsert_speech: text_en on a speech made in English")
    return _parliament("UpsertSpeech", {
        "speech_id": speech_id, "sitting_date": sitting_date, "kind": kind,
        "speaker_id": speaker_id, "language": language, "text": text, **fields})


def upsert_parliament_vote(  # pylint: disable=too-many-arguments
    *, vote_id: str, sitting_date: str, outcome: str, votes_for: int,
    votes_against: int, votes_abstention: int, **fields: Any,
) -> dict[str, Any]:
    """Build an UpsertParliamentVote payload (v1): one roll-call decision."""
    return _parliament("UpsertParliamentVote", {
        "vote_id": vote_id, "sitting_date": sitting_date, "outcome": outcome,
        "votes_for": votes_for, "votes_against": votes_against,
        "votes_abstention": votes_abstention, **fields})
