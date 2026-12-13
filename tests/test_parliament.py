"""European Parliament payloads: what the builders drop, keep and refuse."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from fontem_event_schemas import EventValidationError, builders, validate

_EXAMPLES = Path(__file__).parent / "examples" / "v1" / "entities"

_BUILDERS = {
    "UpsertPolitician": builders.upsert_politician,
    "UpsertLegislativeProcedure": builders.upsert_legislative_procedure,
    "UpsertDebate": builders.upsert_debate,
    "UpsertSpeech": builders.upsert_speech,
    "UpsertParliamentVote": builders.upsert_parliament_vote,
}


def _example(event: str) -> dict:
    return json.loads((_EXAMPLES / f"{event}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("event", sorted(_BUILDERS))
def test_the_builder_reproduces_the_example(event: str) -> None:
    payload = _BUILDERS[event](**_example(event))
    assert payload == _example(event)
    validate(event, 1, payload)


@pytest.mark.parametrize("event", sorted(_BUILDERS))
def test_an_unknown_field_is_refused(event: str) -> None:
    with pytest.raises(TypeError, match="email"):
        _BUILDERS[event](**_example(event), email="someone@example.eu")


def test_blank_fields_are_dropped_but_false_and_zero_are_kept() -> None:
    commissioner = builders.upsert_politician(
        person_id="101463", name="Johannes Hahn", is_member=False,
        role="Member of the Commission", country=None, mandates=[], groups=[])
    assert commissioner == {"person_id": "101463", "name": "Johannes Hahn",
                            "is_member": False, "role": "Member of the Commission"}
    vote = builders.upsert_parliament_vote(
        vote_id="MTG-PL-2021-09-15-DEC-1", sitting_date="2021-09-15",
        outcome="adopted", votes_for=612, votes_against=0, votes_abstention=0)
    assert (vote["votes_against"], vote["votes_abstention"]) == (0, 0)


def test_a_speech_made_in_english_carries_no_english_translation() -> None:
    speech = {**_example("UpsertSpeech"), "language": "en"}
    with pytest.raises(ValueError, match="made in English"):
        builders.upsert_speech(**speech)


def test_a_speech_needs_its_words() -> None:
    speech = builders.upsert_speech(**{**_example("UpsertSpeech"), "text": ""})
    with pytest.raises(EventValidationError):
        validate("UpsertSpeech", 1, speech)
