"""Model adapters for structured 3-option drafting.

Provider selection is configuration-only: set ``AI_PROVIDER`` to one of
``openai``, ``gemini``, ``groq`` or ``openrouter`` with its API key. When no
key is configured the deterministic adapter produces the same structured
contract from approved knowledge, so local development and tests always pass.

Every adapter returns the strict contract::

    {
      "accept_text": "...", "reject_text": "...", "neutral_text": "...",
      "variables": {"name": "", "date": "", "time": ""},
      "recommended_option": "accept" | "reject" | "neutral",
      "reason": "..."
    }
"""
import json
import os
import re
import urllib.error
import urllib.request

RECOMMENDED = ("accept", "reject", "neutral")
VARIABLE_PATTERN = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


class AIError(Exception):
    """The configured provider failed and no fallback was allowed."""


def substitute(template, variables):
    """Replace ``{{variable}}`` placeholders with the edited values."""
    values = {str(k): str(v) for k, v in (variables or {}).items()}

    def replace(match):
        return values.get(match.group(1), "")

    return VARIABLE_PATTERN.sub(replace, template or "")


def normalize_contract(raw, *, generator):
    """Validate and complete a structured drafting payload."""
    if not isinstance(raw, dict):
        raise AIError("Model output was not a JSON object")
    texts = {
        "accept_text": str(raw.get("accept_text", "")).strip(),
        "reject_text": str(raw.get("reject_text", "")).strip(),
        "neutral_text": str(raw.get("neutral_text", "")).strip(),
    }
    if not all(texts.values()):
        raise AIError("Model output must include accept, reject and neutral texts")
    recommended = str(raw.get("recommended_option", "neutral")).strip().lower()
    if recommended not in RECOMMENDED:
        recommended = "neutral"
    variables = raw.get("variables") or {}
    if not isinstance(variables, dict):
        variables = {}
    clean_variables = {}
    for key, value in variables.items():
        if not str(key).isidentifier():
            continue
        text = str(value)[:120]
        # A model echoing its own placeholder has extracted nothing.
        if VARIABLE_PATTERN.fullmatch(text.strip()):
            text = ""
        clean_variables[key] = text
    for required in ("name", "date", "time"):
        clean_variables.setdefault(required, "")
    return {
        **texts,
        "variables": clean_variables,
        "recommended_option": recommended,
        "reason": str(raw.get("reason", "")).strip()[:255],
        "generator": generator,
    }


def _extract_json(text):
    cleaned = re.sub(r"^```(?:json)?|```$", "", str(text).strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(cleaned)
    except ValueError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise AIError("Model output did not contain JSON") from None


def _completion_content(endpoint, payload, headers, *, provider):
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers=headers,
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        raise AIError(f"{provider} request failed: {type(error).__name__}") from None
    try:
        return str(body["choices"][0]["message"]["content"]).strip()
    except (KeyError, IndexError, TypeError):
        raise AIError(f"{provider} response shape unexpected") from None


class DeterministicAdapter:
    """Structured drafting from approved knowledge when no API key exists."""

    name = "deterministic"

    def generate(self, *, message, channel, behavior, evidence=None):
        text = str(message or "")
        evidence = list(evidence or [])
        knowledge_parts = []
        if behavior is not None and behavior.knowledge_base_text:
            knowledge_parts.append(behavior.knowledge_base_text.strip())
        knowledge_parts.extend(snippet.strip() for snippet in evidence if snippet.strip())
        knowledge = " ".join(knowledge_parts) or (
            "I do not have a published answer for this yet, so I will check with the instructor."
        )
        variables = extract_variables(text)
        intent = classify_intent(text)
        tone = (behavior.tone if behavior else "") or "clear and friendly"
        short = channel == "whatsapp"

        greeting = "Hello {{name}}," if not short else "Hi {{name}},"
        signoff = "" if short else "\n\nBest regards,"
        facts = knowledge.strip() or (
            "I do not have a published answer for this yet, so I will check with the instructor."
        )

        accept_text = (
            f"{greeting}\n\nYes — {facts}\n\n"
            f"You can follow that directly{(' for ' + variables['date']) if variables['date'] else ''}.{signoff}"
        )
        reject_text = (
            f"{greeting}\n\nI am afraid I cannot confirm that request. {facts}\n\n"
            f"Please reach out to the instructor if this blocks you.{signoff}"
        )
        neutral_text = (
            f"{greeting}\n\nThanks for your message. I noted your question about "
            f"{variables['reason'] or 'your request'} and will confirm the details before committing to an answer.{signoff}"
        )

        if intent == "sensitive":
            recommended, reason = "reject", "Sensitive topic: the assistant declines and refers to the instructor."
        elif intent in ("exception", "human"):
            recommended, reason = "neutral", "Personal decision requested: hold for owner review."
        elif evidence:
            recommended, reason = "accept", "Supported by approved course evidence."
        else:
            recommended, reason = "neutral", "No approved evidence matched: owner confirmation needed."

        return normalize_contract(
            {
                "accept_text": accept_text.strip(),
                "reject_text": reject_text.strip(),
                "neutral_text": neutral_text.strip(),
                "variables": variables,
                "recommended_option": recommended,
                "reason": f"{reason} Tone: {tone}.",
            },
            generator=self.name,
        )


def classify_intent(text):
    value = str(text).casefold()
    if re.search(r"\b(grade|grades|mark|marks|medical|ill|password|personal data|appeal)\b", value):
        return "sensitive"
    if re.search(r"\b(human|person|speak|call|instructor|teacher|professor)\b", value):
        return "human"
    if re.search(
        r"\b(late|extension|extend|exception|delay|defer|reschedule|extra days?|submit after|after the deadline)\b",
        value,
    ):
        return "exception"
    return "routine"


def extract_variables(text):
    value = str(text or "")
    lowered = value.casefold()
    name = ""
    match = re.search(r"\b(?:i am|i'm|this is|my name is)\s+([A-Z][a-zA-Z'-]{1,30})", value)
    if match:
        name = match.group(1)
    date = ""
    date_match = re.search(
        r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?|"
        r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}|tomorrow|today|next week)\b",
        lowered,
    )
    if date_match:
        date = date_match.group(1)
    time = ""
    time_match = re.search(r"\b(\d{1,2}:\d{2}\s?(?:am|pm)?|\d{1,2}\s?(?:am|pm))\b", lowered)
    if time_match:
        time = time_match.group(1)
    reason = ""
    reason_match = re.search(r"\bbecause\s+([^?.!]{3,80})", lowered)
    if reason_match:
        reason = reason_match.group(1).strip()
    return {"name": name, "date": date, "time": time, "reason": reason}


DEFAULT_SYSTEM_PROMPT = (
    "You are a careful teaching assistant drafting one-to-one replies on behalf "
    "of an instructor. Answer only from the approved knowledge provided with each "
    "message; when the knowledge does not cover the question, decline politely "
    "rather than inventing facts."
)
JSON_CONTRACT = (
    "Return ONLY one JSON object with keys accept_text, reject_text, "
    "neutral_text, variables (keys name, date, time, reason), "
    "recommended_option (accept|reject|neutral) and reason. Each text is a "
    "polished reply using {{name}} style placeholders for variables. "
    "accept_text agrees with the request, reject_text declines politely, "
    "neutral_text neither agrees nor declines."
)


def build_system_prompt(behavior):
    """The owner's system prompt is authoritative.

    When a custom persona is set it replaces the default assistant behavior
    entirely — the owner decides what the AI may answer and how. Only the
    JSON output contract is always appended so the pipeline keeps working.
    """
    persona = (behavior.persona.strip() if behavior and behavior.persona else "")
    return (persona or DEFAULT_SYSTEM_PROMPT) + "\n\n" + JSON_CONTRACT


PROMPT_TEMPLATE = (
    "Draft one-to-one replies for the {channel} channel. "
    "Tone: {tone}. "
    "Reference material (use it when relevant):\n{knowledge}\n\n"
    "Incoming message:\n\"\"\"\n{message}\n\"\"\"\n\n"
    "Produce the three reply options now."
)


class HttpChatAdapter:
    """OpenAI-compatible chat completions (OpenAI, Groq, OpenRouter)."""

    name = "http"
    endpoint = ""
    default_model = "gpt-4o-mini"
    key_env = "AI_API_KEY"

    def _api_key(self):
        return os.getenv(self.key_env, "") or os.getenv("AI_API_KEY", "")

    def _model(self):
        return os.getenv("AI_MODEL", "") or self.default_model

    def _headers(self):
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key()}",
            "User-Agent": "office-hours-ai/1.0",
        }

    def _payload(self, prompt, system=""):
        return json.dumps(
            {
                "model": self._model(),
                "messages": [
                    {"role": "system", "content": system or build_system_prompt(None)},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.4,
            }
        ).encode("utf-8")

    def rephrase(self, *, prompt, system):
        """Return one plain-text rewrite using the configured chat provider."""
        payload = {
            "model": self._model(),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.4,
        }
        return _completion_content(
            self.endpoint, payload, self._headers(), provider=self.name
        )

    def build_prompt(self, *, message, channel, behavior, evidence=None):
        """Compose the drafting prompt from the owner's behavior config."""
        knowledge_parts = []
        if behavior is not None and behavior.knowledge_base_text:
            knowledge_parts.append(behavior.knowledge_base_text.strip())
        knowledge_parts.extend(snippet.strip() for snippet in (evidence or []) if snippet.strip())
        knowledge = "\n".join("- " + part for part in knowledge_parts) or "- (none provided)"
        return PROMPT_TEMPLATE.format(
            channel=channel,
            tone=(behavior.tone if behavior else "") or "clear and friendly",
            knowledge=knowledge,
            message=message,
        )

    def generate(self, *, message, channel, behavior, evidence=None):
        prompt = self.build_prompt(
            message=message, channel=channel, behavior=behavior, evidence=evidence
        )
        payload = self._payload(prompt, system=build_system_prompt(behavior))
        request = urllib.request.Request(
            self.endpoint, data=payload, method="POST", headers=self._headers()
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            raise AIError(f"{self.name} request failed: {error}") from error
        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise AIError(f"{self.name} response shape unexpected") from error
        try:
            return normalize_contract(_extract_json(content), generator=self.name)
        except (AIError, ValueError):
            # One strict retry before the caller falls back to the local engine.
            retry_prompt = (
                prompt
                + "\n\nYour previous answer was not valid JSON. Return ONLY one JSON "
                "object with exactly the keys accept_text, reject_text, neutral_text, "
                "variables, recommended_option and reason."
            )
            retry_request = urllib.request.Request(
                self.endpoint,
                data=self._payload(retry_prompt, system=build_system_prompt(behavior)),
                method="POST",
                headers=self._headers(),
            )
            try:
                with urllib.request.urlopen(retry_request, timeout=30) as response:
                    body = json.loads(response.read().decode("utf-8"))
                content = body["choices"][0]["message"]["content"]
                return normalize_contract(_extract_json(content), generator=self.name)
            except Exception as error:
                raise AIError(f"{self.name} structured output failed: {error}") from error


class OpenAIAdapter(HttpChatAdapter):
    name = "openai"
    endpoint = "https://api.openai.com/v1/chat/completions"
    default_model = "gpt-4o-mini"
    key_env = "OPENAI_API_KEY"


class GroqAdapter(HttpChatAdapter):
    name = "groq"
    endpoint = "https://api.groq.com/openai/v1/chat/completions"
    default_model = "openai/gpt-oss-20b"
    key_env = "GROQ_API_KEY"


class OpenRouterAdapter(HttpChatAdapter):
    name = "openrouter"
    endpoint = "https://openrouter.ai/api/v1/chat/completions"
    default_model = "openai/gpt-oss-20b"
    key_env = "OPENROUTER_API_KEY"


class GeminiAdapter:
    name = "gemini"
    endpoint = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    default_model = "gemini-2.0-flash"
    key_env = "GEMINI_API_KEY"

    def rephrase(self, *, prompt, system):
        key = os.getenv(self.key_env, "") or os.getenv("AI_API_KEY", "")
        model = os.getenv("AI_MODEL", "") or self.default_model
        url = self.endpoint.format(model=model) + "?key=" + key
        payload = {
            "contents": [{"parts": [{"text": system + "\n\n" + prompt}]}]
        }
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.loads(response.read().decode("utf-8"))
            return str(body["candidates"][0]["content"]["parts"][0]["text"]).strip()
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            ValueError,
            TypeError,
            KeyError,
            IndexError,
        ):
            raise AIError("gemini rewrite request failed") from None

    def generate(self, *, message, channel, behavior, evidence=None):
        key = os.getenv(self.key_env, "") or os.getenv("AI_API_KEY", "")
        prompt = HttpChatAdapter.build_prompt(
            self, message=message, channel=channel, behavior=behavior, evidence=evidence
        )
        model = os.getenv("AI_MODEL", "") or self.default_model
        url = self.endpoint.format(model=model) + "?key=" + key
        payload = json.dumps(
            {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": build_system_prompt(behavior)
                                + "\n\n"
                                + prompt
                            }
                        ]
                    }
                ]
            }
        ).encode("utf-8")
        request = urllib.request.Request(url, data=payload, method="POST",
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.loads(response.read().decode("utf-8"))
            content = body["candidates"][0]["content"]["parts"][0]["text"]
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, IndexError) as error:
            raise AIError(f"gemini request failed: {error}") from error
        return normalize_contract(_extract_json(content), generator=self.name)


PROVIDERS = {
    "openai": OpenAIAdapter,
    "groq": GroqAdapter,
    "openrouter": OpenRouterAdapter,
    "gemini": GeminiAdapter,
}
KEY_ENVS = {
    "openai": "OPENAI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


def get_adapter(provider=None):
    """Return the configured provider adapter or the deterministic fallback."""
    name = (provider or os.getenv("AI_PROVIDER", "") or "").strip().lower()
    adapter_cls = PROVIDERS.get(name)
    if adapter_cls is not None and (
        os.getenv(adapter_cls.key_env, "") or os.getenv("AI_API_KEY", "")
    ):
        return adapter_cls()
    return DeterministicAdapter()
