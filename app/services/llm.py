import json
import logging
import re
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import ValidationError

from app.config import settings
from app.models import (
    ActionItem,
    Decision,
    MeetingReport,
    MeetingReportExtraction,
    OpenQuestion,
)
from app.services.storage import Storage

logger = logging.getLogger(__name__)

MAX_EXTRACTION_RETRIES = 2
MAX_EXTRACTION_COMPLETION_TOKENS = 16_384
GROQ_STRICT_JSON_MODELS = {
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
    "meta-models/muse-spark-open",
}


@dataclass(frozen=True)
class LLMCompletion:
    content: str
    finish_reason: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class LLMRateLimitError(Exception):
    def __init__(self, retry_after: str | None = None):
        super().__init__("Groq rate limit or usage quota reached.")
        self.retry_after = retry_after


class LLMProviderError(Exception):
    pass


class LLMStructuredOutputError(ValueError):
    pass


class LLMJSONSyntaxError(LLMStructuredOutputError):
    def __init__(self, message: str, line: int, column: int):
        self.reason = message
        self.line = line
        self.column = column
        self.correction = (
            f"The previous response was invalid JSON at line {line}, column "
            f"{column} ({message}). Regenerate the complete JSON object from "
            "scratch; do not copy malformed text."
        )
        super().__init__(
            f"Structured output contained invalid JSON at line {line}, "
            f"column {column}."
        )


class LLMReportValidationError(LLMStructuredOutputError):
    def __init__(self, issues: list[tuple[str, str]]):
        self.issues = tuple(issues)
        feedback = "; ".join(f"{path}: {kind}" for path, kind in issues)
        self.correction = (
            "The previous JSON did not match the required schema. Correct these "
            f"field errors and regenerate the complete object: {feedback}."
        )
        super().__init__(
            f"Structured output failed schema validation "
            f"({len(issues)} issue(s))."
        )


class LLMTruncatedResponseError(LLMStructuredOutputError):
    def __init__(self):
        self.correction = (
            "The previous response was truncated at the output-token limit. "
            "Regenerate the complete report concisely and include every required "
            "field and array."
        )
        super().__init__(
            "The structured response was truncated at the configured output-token limit."
        )


class LLMService:
    async def extract_report(
        self, transcript: str, meeting_id: str, max_retries: int = 2
    ) -> MeetingReport:
        if not settings.llm_api_key:
            return self._fallback_report(transcript, meeting_id)

        schema = MeetingReportExtraction.model_json_schema()
        response_format = self._structured_response_format(schema)
        system_prompt = (
            "Extract only facts explicitly supported by the meeting transcript. "
            "Do not infer or fabricate decisions, action items, owners, deadlines, "
            "conditions, or open questions. Use null for an unstated owner or "
            "deadline, empty arrays when no entries exist, and preserve concise "
            "supporting evidence. Return only the required structured output."
        )
        if response_format["type"] == "json_object":
            system_prompt += (
                "\nThe JSON object must match this JSON Schema exactly:\n"
                + json.dumps(schema, separators=(",", ":"))
            )

        user_prompt = f"Meeting transcript:\n{transcript}"
        retries = min(max(0, max_retries), MAX_EXTRACTION_RETRIES)
        max_tokens = settings.llm_max_completion_tokens

        for attempt in range(retries + 1):
            completion = await self._chat(
                user_prompt,
                temperature=0,
                system_prompt=system_prompt,
                response_format=response_format,
                max_completion_tokens=max_tokens,
            )

            if completion.finish_reason in {"length", "max_tokens"}:
                error = LLMTruncatedResponseError()
                can_retry = (
                    attempt < retries
                    and max_tokens < MAX_EXTRACTION_COMPLETION_TOKENS
                )
                logger.warning(
                    "Structured extraction truncated model=%s attempt=%d/%d "
                    "response_chars=%d finish_reason=%s completion_tokens=%s "
                    "retrying=%s",
                    settings.llm_model,
                    attempt + 1,
                    retries + 1,
                    len(completion.content),
                    completion.finish_reason,
                    completion.completion_tokens,
                    can_retry,
                )
                if not can_retry:
                    raise error
                max_tokens = min(
                    max_tokens * 2, MAX_EXTRACTION_COMPLETION_TOKENS
                )
                system_prompt += f"\n{error.correction}"
                continue

            try:
                return self._parse_report(completion.content, meeting_id)
            except LLMJSONSyntaxError as exc:
                can_retry = attempt < retries
                logger.warning(
                    "Structured extraction parse failed model=%s attempt=%d/%d "
                    "category=json_syntax error=%s line=%d column=%d "
                    "response_chars=%d finish_reason=%s completion_tokens=%s "
                    "retrying=%s",
                    settings.llm_model,
                    attempt + 1,
                    retries + 1,
                    exc.reason,
                    exc.line,
                    exc.column,
                    len(completion.content),
                    completion.finish_reason,
                    completion.completion_tokens,
                    can_retry,
                )
                if not can_retry:
                    raise
                system_prompt += f"\n{exc.correction}"
            except LLMReportValidationError as exc:
                can_retry = attempt < retries
                logger.warning(
                    "Structured extraction validation failed model=%s "
                    "attempt=%d/%d category=schema_validation issue_count=%d "
                    "issue_types=%s response_chars=%d finish_reason=%s "
                    "completion_tokens=%s retrying=%s",
                    settings.llm_model,
                    attempt + 1,
                    retries + 1,
                    len(exc.issues),
                    sorted({kind for _, kind in exc.issues}),
                    len(completion.content),
                    completion.finish_reason,
                    completion.completion_tokens,
                    can_retry,
                )
                if not can_retry:
                    raise
                system_prompt += f"\n{exc.correction}"

        raise RuntimeError("Structured extraction ended without a result.")

    @staticmethod
    def _structured_response_format(schema: dict[str, Any]) -> dict[str, Any]:
        host = urlparse(settings.llm_base_url).hostname
        if host == "api.groq.com" and settings.llm_model in GROQ_STRICT_JSON_MODELS:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "meeting_report_extraction",
                    "strict": True,
                    "schema": schema,
                },
            }
        return {"type": "json_object"}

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
            completion = await self._chat(prompt, temperature=0.1)
            if completion.finish_reason in {"length", "max_tokens"}:
                raise LLMTruncatedResponseError()
            result = completion.content
            found = "could not be found" not in result.lower()
            tokens = completion.completion_tokens or max(1, len(result.split()))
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
                + (f" (Conditions: {'; '.join(decision.conditions)})" if decision.conditions else "")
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
            completion = await self._chat(prompt, temperature=0.2)
            if completion.finish_reason in {"length", "max_tokens"}:
                raise LLMTruncatedResponseError()
            body = completion.content
        return {"subject": f"Follow-up: {meeting_title}", "body": body}

    async def _chat(
        self,
        prompt: str,
        temperature: float,
        *,
        system_prompt: str | None = None,
        response_format: dict[str, Any] | None = None,
        max_completion_tokens: int | None = None,
    ) -> LLMCompletion:
        Storage(settings.db_path).reserve_deployment_llm_call(
            settings.max_daily_llm_calls
        )
        headers = {
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.llm_model,
            "messages": (
                [{"role": "system", "content": system_prompt}]
                if system_prompt
                else []
            )
            + [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_completion_tokens": (
                max_completion_tokens or settings.llm_max_completion_tokens
            ),
        }
        if response_format is not None:
            payload["response_format"] = response_format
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
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("Invalid response shape")
                choices = data.get("choices")
                if not isinstance(choices, list) or not choices:
                    raise ValueError("Missing completion choice")
                choice = choices[0]
                message = choice.get("message") if isinstance(choice, dict) else None
                content = message.get("content") if isinstance(message, dict) else None
                finish_reason = (
                    choice.get("finish_reason")
                    if isinstance(choice, dict)
                    and isinstance(choice.get("finish_reason"), str)
                    else None
                )
                usage = data.get("usage")
                if not isinstance(usage, dict):
                    usage = {}
        except LLMRateLimitError:
            raise
        except httpx.HTTPError as exc:
            raise LLMProviderError("The LLM provider request failed.") from exc
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            raise LLMProviderError(
                "The LLM provider returned an invalid response."
            ) from exc
        if not isinstance(content, str):
            if finish_reason in {"length", "max_tokens"}:
                content = ""
            else:
                raise LLMProviderError(
                    "The LLM provider returned an empty response."
                )
        if not content.strip() and finish_reason not in {"length", "max_tokens"}:
            raise LLMProviderError("The LLM provider returned an empty response.")
        completion = LLMCompletion(
            content=content,
            finish_reason=finish_reason,
            prompt_tokens=self._token_count(usage.get("prompt_tokens")),
            completion_tokens=self._token_count(usage.get("completion_tokens")),
            total_tokens=self._token_count(usage.get("total_tokens")),
        )
        logger.info(
            "LLM completion model=%s finish_reason=%s prompt_tokens=%s "
            "completion_tokens=%s total_tokens=%s response_chars=%d",
            settings.llm_model,
            completion.finish_reason,
            completion.prompt_tokens,
            completion.completion_tokens,
            completion.total_tokens,
            len(completion.content),
        )
        return completion

    @staticmethod
    def _token_count(value: Any) -> int | None:
        return value if isinstance(value, int) and not isinstance(value, bool) else None

    def _parse_report(self, text: str, meeting_id: str) -> MeetingReport:
        try:
            raw = json.loads(self._unwrap_json_fence(text))
        except json.JSONDecodeError as exc:
            raise LLMJSONSyntaxError(exc.msg, exc.lineno, exc.colno) from None

        try:
            extracted = MeetingReportExtraction.model_validate(raw)
        except ValidationError as exc:
            issues = [
                (
                    ".".join(str(part) for part in error["loc"]) or "<root>",
                    error["type"],
                )
                for error in exc.errors()
            ]
            raise LLMReportValidationError(issues) from None

        action_items = [
            ActionItem(
                id=str(uuid.uuid4()),
                meeting_id=meeting_id,
                task_description=item.task_description,
                assigned_owner=item.assigned_owner,
                deadline=item.deadline,
                dependencies=item.dependencies,
                supporting_evidence=item.supporting_evidence,
            )
            for item in extracted.action_items
        ]
        decisions = [
            Decision(
                id=str(uuid.uuid4()),
                meeting_id=meeting_id,
                decision_description=item.decision_description,
                conditions=item.conditions,
                supporting_evidence=item.supporting_evidence,
            )
            for item in extracted.key_decisions
        ]
        questions = [
            OpenQuestion(
                question=item.question,
                supporting_evidence=item.supporting_evidence,
            )
            for item in extracted.open_questions
        ]
        return MeetingReport(
            summary=extracted.summary,
            key_decisions=decisions,
            action_items=action_items,
            open_questions=questions,
        )

    @staticmethod
    def _unwrap_json_fence(text: str) -> str:
        stripped = text.strip()
        match = re.fullmatch(
            r"```(?:json)?[ \t]*\r?\n?(.*?)\r?\n?```",
            stripped,
            flags=re.IGNORECASE | re.DOTALL,
        )
        return match.group(1).strip() if match else text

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
            # Conservative sentence-level extraction: uncertainty, questions and
            # negation are not evidence of a commitment. Keep the original text
            # in the summary even when it is unsafe to classify automatically.
            normalized = lower.replace("’", "'")
            # Unknown metadata must not cancel an otherwise explicit task.
            classification_text = re.sub(
                r"\b(?:owner|deadline)\s*:\s*(?:unassigned|not specified|none|unknown|tbd)\b|"
                r"\bno owner(?: or deadline)? (?:was |is )?assigned\b|"
                r"\bno deadline (?:was |is )?(?:assigned|specified|set)\b",
                "", normalized,
            )
            uncertain = bool(re.search(
                r"\b(?:not|no|never|without|unapproved|unassigned|pending|propos\w*|"
                r"suggest\w*|might|could|would|maybe|perhaps|if|unless|await\w*|"
                r"reject\w*|declin\w*|cancel\w*|defer\w*)\b|n['’]t\b|\?",
                classification_text,
            ))
            if not uncertain and re.search(
                r"\b(?:decided|agreed|approved)\b", normalized
            ):
                decisions.append(
                    Decision(
                        id=str(uuid.uuid4()),
                        meeting_id=meeting_id,
                        decision_description=sentence,
                        supporting_evidence=evidence,
                    )
                )
            # Metadata mentions alone ("owner", "deadline") are not tasks.
            commitment = re.search(
                r"(?i:\b(?:action(?: item)?|todo|task)\s*[:–-])|"
                r"(?i:\b(?:please )?follow up\b)|"
                r"\b[A-Z][a-z]+(?: [A-Z][a-z]+)? will "
                r"(?:send|share|review|prepare|update|create|deliver|complete|schedule)\b",
                sentence,
            )
            if not uncertain and commitment:
                owner = None
                deadline = None
                owner_match = re.search(
                    r"\b(?:owner|assigned to|responsible)\s*[:\-]\s*"
                    r"([A-Z][a-z]+(?: [A-Z][a-z]+)?)(?=\s*(?:[;,.]|$))",
                    sentence,
                )
                named_commitment = re.search(
                    r"\b([A-Z][a-z]+(?: [A-Z][a-z]+)?) will "
                    r"(?:send|share|review|prepare|update|create|deliver|complete|schedule)\b",
                    sentence,
                )
                deadline_match = re.search(
                    r"\b(?:by|before|due)\s+"
                    r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|"
                    r"tomorrow|today|\d{4}-\d{2}-\d{2})\b",
                    sentence, re.IGNORECASE,
                )
                if owner_match or named_commitment:
                    candidate = (owner_match or named_commitment).group(1).strip()
                    if candidate.casefold() not in {
                        "unknown", "tbd", "unassigned", "none", "team", "someone", "we", "i"
                    }:
                        owner = candidate
                if deadline_match:
                    deadline = deadline_match.group(1).strip()
                action_items.append(
                    ActionItem(
                        id=str(uuid.uuid4()),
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
