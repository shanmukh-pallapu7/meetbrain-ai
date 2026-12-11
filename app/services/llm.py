import json
import re
from typing import Any

import httpx

from app.config import settings
from app.models import (
    ActionItem,
    Decision,
    MeetingReport,
    OpenQuestion,
)
from app.services.storage import Storage, UsageLimitExceeded


class LLMRateLimitError(Exception):
    def __init__(self, retry_after: str | None = None):
        super().__init__("Groq rate limit or usage quota reached.")
        self.retry_after = retry_after


class LLMProviderError(Exception):
    pass


def _ids() -> tuple[str, str]:
    import uuid

    return str(uuid.uuid4()), str(uuid.uuid4())


class LLMService:
    async def extract_report(
        self, transcript: str, meeting_id: str, max_retries: int = 2
    ) -> MeetingReport:
        if settings.llm_api_key:
            prompt = (
                "Extract structured meeting information. Return only valid JSON with this exact schema: "
                '{"summary": string, "key_decisions": [{"decision_description": string, '
                '"conditions": [string], "supporting_evidence": string}], '
                '"action_items": [{"task_description": string, "assigned_owner": string or null, '
                '"deadline": string or null, "dependencies": [string], "supporting_evidence": string}], '
                '"open_questions": [{"question": string, "supporting_evidence": string}]}. '
                "Include every listed field for each object; use null for unknown owner or deadline and empty arrays when needed. "
                "Do not invent owners or deadlines. Preserve conditions and supporting evidence from the transcript.\n\n"
                f"Transcript:\n{transcript[:18000]}"
            )
            last_error = None
            for _ in range(max_retries + 1):
                try:
                    data = await self._chat(prompt, temperature=0.1)
                    return self._parse_report(data, meeting_id)
                except (LLMRateLimitError, UsageLimitExceeded):
                    raise
                except Exception as exc:
                    last_error = exc
            raise ValueError(
                f"Structured extraction failed after retries: {last_error}"
            )
        return self._fallback_report(transcript, meeting_id)

    async def answer_question(
        self, question: str, chunks: list[dict]
    ) -> tuple[str, bool, int]:
        evidence = "\n\n".join(
            f"[{chunk['id']}] {chunk['chunk_text']}" for chunk in chunks[:8]
        )
        if not evidence:
            return (
                "The answer could not be found in the authorized meeting transcripts.",
                False,
                0,
            )
        if settings.llm_api_key:
            prompt = (
                "Answer only using the evidence below. Cite relevant chunk IDs in brackets. "
                "If the evidence is insufficient, say that the answer could not be found. "
                f"Question: {question}\nEvidence:\n{evidence}"
            )
            result = await self._chat(prompt, temperature=0.1)
            found = "could not be found" not in result.lower()
            tokens = max(1, len(result.split()))
            return result, found, tokens
        terms = set(re.findall(r"[a-z0-9]+", question.lower()))
        matched = [
            chunk
            for chunk in chunks
            if terms.intersection(
                set(re.findall(r"[a-z0-9]+", chunk["chunk_text"].lower()))
            )
        ]
        if not matched:
            return (
                "The answer could not be found in the authorized meeting transcripts.",
                False,
                0,
            )
        return (
            matched[0]["chunk_text"][:1500],
            True,
            len(matched[0]["chunk_text"].split()),
        )

    async def follow_up(
        self,
        meeting_title: str,
        report: MeetingReport,
        recipient: str | None,
        tone: str,
    ) -> dict:
        actions = (
            "\n".join(
                f"- {action.task_description} (Owner: {action.assigned_owner or 'Unassigned'}; Deadline: {action.deadline or 'Not specified'})"
                for action in report.action_items
            )
            or "- No action items identified"
        )
        decisions = (
            "\n".join(
                f"- {decision.decision_description}"
                for decision in report.key_decisions
            )
            or "- No key decisions identified"
        )
        body = (
            f"Hi {recipient or 'Team'},\n\n"
            f"Following up on {meeting_title}.\n\n"
            "Key decisions:\n" + decisions + "\n\n"
            "Action items:\n" + actions + "\n\n"
            "Please review and confirm any updates.\n\n"
            "Best,\nMeetBrain AI"
        )
        if settings.llm_api_key:
            prompt = (
                f"Write a {tone} follow-up email for meeting '{meeting_title}'. "
                "Use only these facts and do not invent details.\n"
                f"Decisions:\n{decisions}\nAction items:\n{actions}\nRecipient: {recipient or 'Team'}"
            )
            body = await self._chat(prompt, temperature=0.2)
        return {"subject": f"Follow-up: {meeting_title}", "body": body}

    async def _chat(self, prompt: str, temperature: float) -> str:
        Storage(settings.db_path).reserve_deployment_llm_call(
            settings.max_daily_llm_calls
        )
        headers = {
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.llm_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
        }
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                if response.status_code == 429:
                    raise LLMRateLimitError(response.headers.get("Retry-After"))
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
        except LLMRateLimitError:
            raise
        except httpx.HTTPError as exc:
            raise LLMProviderError("The LLM provider request failed.") from exc
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            raise LLMProviderError(
                "The LLM provider returned an invalid response."
            ) from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMProviderError("The LLM provider returned an empty response.")
        return content

    def _parse_report(self, text: str, meeting_id: str) -> MeetingReport:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            raise ValueError("LLM did not return JSON")
        raw = json.loads(match.group(0))
        action_items = []
        for item in raw.get("action_items", []):
            action_items.append(
                ActionItem(
                    id=str(__import__("uuid").uuid4()),
                    meeting_id=meeting_id,
                    task_description=item["task_description"],
                    assigned_owner=item.get("assigned_owner") or None,
                    deadline=item.get("deadline") or None,
                    dependencies=item.get("dependencies", []),
                    supporting_evidence=item.get("supporting_evidence", ""),
                )
            )
        decisions = []
        for item in raw.get("key_decisions", []):
            decisions.append(
                Decision(
                    id=str(__import__("uuid").uuid4()),
                    meeting_id=meeting_id,
                    decision_description=item["decision_description"],
                    conditions=item.get("conditions", []),
                    supporting_evidence=item.get("supporting_evidence", ""),
                )
            )
        questions = [
            OpenQuestion(
                question=item["question"] if isinstance(item, dict) else str(item),
                supporting_evidence=(
                    item.get("supporting_evidence", "")
                    if isinstance(item, dict)
                    else ""
                ),
            )
            for item in raw.get("open_questions", [])
        ]
        return MeetingReport(
            summary=raw["summary"],
            key_decisions=decisions,
            action_items=action_items,
            open_questions=questions,
        )

    def _fallback_report(self, transcript: str, meeting_id: str) -> MeetingReport:
        sentences = [
            s.strip() for s in re.split(r"(?<=[.!?])\s+", transcript) if s.strip()
        ]
        summary = " ".join(sentences[:5])
        if len(summary) > 1500:
            summary = summary[:1497] + "..."

        decisions = []
        action_items = []
        questions = []
        for sentence in sentences:
            evidence = sentence
            lower = sentence.lower()
            if any(
                word in lower for word in ("decided", "agreed", "approved", "will use")
            ):
                decisions.append(
                    Decision(
                        id=str(__import__("uuid").uuid4()),
                        meeting_id=meeting_id,
                        decision_description=sentence,
                        supporting_evidence=evidence,
                    )
                )
            if any(
                word in lower
                for word in ("action", "todo", "task", "follow up", "deadline", "owner")
            ):
                owner = None
                deadline = None
                owner_match = re.search(
                    r"\b(?:owner|assigned to|responsible)\s*[:\-]\s*([A-Z][A-Za-z ]{1,30})",
                    sentence,
                )
                deadline_match = re.search(
                    r"\b(?:by|before|due)\s+([A-Z][A-Za-z0-9, /-]{2,30})", sentence
                )
                if owner_match:
                    owner = owner_match.group(1).strip()
                if deadline_match:
                    deadline = deadline_match.group(1).strip()
                action_items.append(
                    ActionItem(
                        id=str(__import__("uuid").uuid4()),
                        meeting_id=meeting_id,
                        task_description=sentence,
                        assigned_owner=owner,
                        deadline=deadline,
                        supporting_evidence=evidence,
                    )
                )
            if "?" in sentence:
                questions.append(
                    OpenQuestion(question=sentence, supporting_evidence=evidence)
                )
        return MeetingReport(
            summary=summary,
            key_decisions=decisions,
            action_items=action_items,
            open_questions=questions,
        )
