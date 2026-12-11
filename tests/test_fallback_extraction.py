import pytest

from app.config import settings
from app.services.llm import LLMService


@pytest.mark.parametrize('transcript', [
    'Do not follow up on the launch.',
    "Please don't follow up on the launch.",
    'Asha will not send the checklist by Friday.',
    'No owner or deadline was assigned to the dashboard refresh, and it was not a decision.',
    'Action: cancel the rollout; this task was rejected.',
    'Could Asha follow up by Friday?',
    'We proposed a task: send the checklist.',
    'There is no action required.',
])
async def test_negated_or_unconfirmed_actions_are_not_extracted(transcript, monkeypatch):
    monkeypatch.setattr(settings, 'llm_api_key', '')
    report = await LLMService().extract_report(transcript, 'synthetic')
    assert report.action_items == []
    assert report.key_decisions == []


@pytest.mark.parametrize('transcript', [
    'The proposal was not approved.',
    "We haven't agreed to launch.",
    'We proposed that we will use SQLite, pending approval.',
    'If approved, we will use SQLite.',
    'Was the plan approved?',
    'The team might have agreed to launch.',
])
async def test_unapproved_proposals_are_not_decisions(transcript, monkeypatch):
    monkeypatch.setattr(settings, 'llm_api_key', '')
    report = await LLMService().extract_report(transcript, 'synthetic')
    assert report.key_decisions == []


async def test_positive_commitments_preserve_evidence_and_unknowns(monkeypatch):
    monkeypatch.setattr(settings, 'llm_api_key', '')
    transcript = ('We agreed to keep the release in staging. '
                  'Please follow up on the deployment. '
                  'Action: review the checklist; owner: Unknown; due TBD. '
                  'Asha will send the checklist by Friday.')
    report = await LLMService().extract_report(transcript, 'synthetic')
    assert len(report.key_decisions) == 1
    assert len(report.action_items) == 3
    for action in report.action_items[:2]:
        assert action.assigned_owner is None
        assert action.deadline is None
    assert report.action_items[2].assigned_owner == 'Asha'
    assert report.action_items[2].deadline == 'Friday'
    for item in report.action_items:
        assert item.supporting_evidence in transcript


@pytest.mark.parametrize('metadata', [
    'owner: Unassigned; deadline: not specified',
    'no owner or deadline was assigned',
    'owner: TBD; due Unknown',
])
async def test_explicit_task_with_unknown_metadata_stays_unknown(metadata, monkeypatch):
    monkeypatch.setattr(settings, 'llm_api_key', '')
    report = await LLMService().extract_report(
        f'Action: review the checklist; {metadata}.', 'synthetic'
    )
    assert len(report.action_items) == 1
    assert report.action_items[0].assigned_owner is None
    assert report.action_items[0].deadline is None
