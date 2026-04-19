"""
JARVIS AI Chat Module
Supports Gemini (free), Groq (free), OpenAI, Ollama (local), Wikipedia fallback.
First available backend in AI_BACKEND_PRIORITY is used automatically.
"""

import logging
import os
import re
from typing import Optional

from config import (
    OPENAI_API_KEY, GEMINI_API_KEY, GROQ_API_KEY,
    AI_MODEL, AI_MAX_TOKENS, AI_TEMPERATURE, AI_SYSTEM_PROMPT,
    GEMINI_MODEL, GROQ_MODEL, OLLAMA_URL, OLLAMA_MODEL,
    AI_BACKEND_PRIORITY,
)

logger = logging.getLogger(__name__)


# ─── Conversation memory ──────────────────────────────────────────────────────


class ConversationMemory:
    def __init__(self, max_turns: int = 10):
        self._max     = max_turns
        self._history: list[dict] = []

    def add(self, role: str, content: str):
        self._history.append({"role": role, "content": content})
        if len(self._history) > self._max * 2:
            self._history = self._history[-(self._max * 2):]

    def get_messages(self, system_prompt: str) -> list[dict]:
        return [{"role": "system", "content": system_prompt}] + self._history

    def clear(self):
        self._history.clear()


# ─── Gemini backend (FREE) ────────────────────────────────────────────────────


class GeminiBackend:
    """Google Gemini — free at aistudio.google.com (15 req/min, 1M tok/day)."""

    def __init__(self):
        self._available = False
        self._client    = None
        key = os.getenv("GEMINI_API_KEY", "") or GEMINI_API_KEY
        if not key:
            return
        try:
            from google import genai
            self._client    = genai.Client(api_key=key)
            self._available = True
            logger.info("Gemini backend ready (model: %s)", GEMINI_MODEL)
        except ImportError:
            logger.warning("google-genai not installed. Run: pip install google-genai")
        except Exception as exc:
            logger.error("Gemini init error: %s", exc)

    @property
    def available(self) -> bool:
        return self._available

    def chat(self, messages: list[dict]) -> Optional[str]:
        try:
            from google.genai import types
            # build contents list (skip system — passed via config)
            contents = []
            for m in messages:
                if m["role"] == "system":
                    continue
                role = "user" if m["role"] == "user" else "model"
                contents.append(types.Content(role=role, parts=[types.Part(text=m["content"])]))

            if not contents:
                return None

            resp = self._client.models.generate_content(
                model    = GEMINI_MODEL,
                contents = contents,
                config   = types.GenerateContentConfig(
                    system_instruction = AI_SYSTEM_PROMPT,
                    max_output_tokens  = AI_MAX_TOKENS,
                    temperature        = AI_TEMPERATURE,
                ),
            )
            return resp.text.strip()
        except Exception as exc:
            logger.error("Gemini chat error: %s", exc)
            return None


# ─── Groq backend (FREE) ─────────────────────────────────────────────────────


class GroqBackend:
    """Groq — free at console.groq.com (14,400 req/day, very fast)."""

    def __init__(self):
        self._available = False
        key = os.getenv("GROQ_API_KEY", "") or GROQ_API_KEY
        if not key:
            return
        try:
            from groq import Groq
            self._client    = Groq(api_key=key)
            self._available = True
            logger.info("Groq backend ready (model: %s)", GROQ_MODEL)
        except ImportError:
            logger.warning("groq not installed. Run: pip install groq")
        except Exception as exc:
            logger.error("Groq init error: %s", exc)

    @property
    def available(self) -> bool:
        return self._available

    def chat(self, messages: list[dict]) -> Optional[str]:
        try:
            resp = self._client.chat.completions.create(
                model       = GROQ_MODEL,
                messages    = messages,
                max_tokens  = AI_MAX_TOKENS,
                temperature = AI_TEMPERATURE,
            )
            return resp.choices[0].message.content.strip()
        except Exception as exc:
            logger.error("Groq chat error: %s", exc)
            return None


# ─── OpenAI backend ───────────────────────────────────────────────────────────


class OpenAIBackend:
    def __init__(self):
        self._available = False
        key = os.getenv("OPENAI_API_KEY", "") or OPENAI_API_KEY
        if not key:
            return
        try:
            from openai import OpenAI
            self._client    = OpenAI(api_key=key)
            self._available = True
            logger.info("OpenAI backend ready (model: %s)", AI_MODEL)
        except ImportError:
            logger.warning("openai not installed.")
        except Exception as exc:
            logger.error("OpenAI init error: %s", exc)

    @property
    def available(self) -> bool:
        return self._available

    def chat(self, messages: list[dict]) -> Optional[str]:
        try:
            resp = self._client.chat.completions.create(
                model=AI_MODEL, messages=messages,
                max_tokens=AI_MAX_TOKENS, temperature=AI_TEMPERATURE,
            )
            return resp.choices[0].message.content.strip()
        except Exception as exc:
            logger.error("OpenAI chat error: %s", exc)
            return None


# ─── Ollama backend (local, FREE, no internet) ────────────────────────────────


class OllamaBackend:
    """Ollama — run LLMs locally. Install from ollama.com, then: ollama pull llama3"""

    def __init__(self):
        self._available = False
        try:
            import requests
            r = requests.get("http://localhost:11434/api/tags", timeout=2)
            if r.status_code == 200:
                self._available = True
                logger.info("Ollama backend ready (model: %s)", OLLAMA_MODEL)
        except Exception:
            logger.info("Ollama not running — skipping.")

    @property
    def available(self) -> bool:
        return self._available

    def chat(self, messages: list[dict]) -> Optional[str]:
        try:
            import requests, json
            resp = requests.post(
                OLLAMA_URL,
                json={"model": OLLAMA_MODEL, "messages": messages, "stream": False},
                timeout=30,
            )
            return resp.json()["message"]["content"].strip()
        except Exception as exc:
            logger.error("Ollama chat error: %s", exc)
            return None


# ─── Wikipedia fallback ───────────────────────────────────────────────────────


class WikipediaFallback:
    @property
    def available(self) -> bool:
        return True

    def chat(self, query: str) -> str:
        # simple math
        if re.fullmatch(r"[\d\s\.\+\-\*\/\(\)\^%]+", query.strip()):
            try:
                return f"The answer is {eval(query.strip(), {'__builtins__': {}})}."  # noqa: S307
            except Exception:
                pass
        try:
            import wikipedia
            return wikipedia.summary(query, sentences=3, auto_suggest=True)
        except Exception:
            pass
        return (
            "I'm running without an AI backend. "
            "Add a free GEMINI_API_KEY or GROQ_API_KEY to your .env file for full AI answers."
        )


# ─── Unified module ───────────────────────────────────────────────────────────


class AIChatModule:
    """
    Picks the first available backend from AI_BACKEND_PRIORITY.
    Priority order in config.py: gemini → groq → openai → ollama → wikipedia
    """

    _BACKEND_MAP = {
        "gemini":    GeminiBackend,
        "groq":      GroqBackend,
        "openai":    OpenAIBackend,
        "ollama":    OllamaBackend,
        "wikipedia": WikipediaFallback,
    }

    def __init__(self):
        self._backend      = None
        self._backend_name = "none"
        self._memory       = ConversationMemory()
        self._is_fallback  = False
        self._init_backend()

    def _init_backend(self):
        for name in AI_BACKEND_PRIORITY:
            cls = self._BACKEND_MAP.get(name)
            if not cls:
                continue
            b = cls()
            if b.available:
                self._backend      = b
                self._backend_name = name
                self._is_fallback  = (name == "wikipedia")
                logger.info("AI backend selected: %s", name)
                return
        self._backend      = WikipediaFallback()
        self._backend_name = "wikipedia"
        self._is_fallback  = True
        logger.warning("No AI backend available — using Wikipedia fallback.")

    def ask(self, query: str) -> str:
        logger.info("AI [%s] query: %s", self._backend_name, query)

        if self._is_fallback:
            return self._backend.chat(query)

        self._memory.add("user", query)
        messages = self._memory.get_messages(AI_SYSTEM_PROMPT)
        reply    = self._backend.chat(messages)

        if reply:
            self._memory.add("assistant", reply)
            return reply

        # backend failed — try wikipedia
        logger.warning("Primary backend failed, falling back to Wikipedia.")
        return WikipediaFallback().chat(query)

    def clear_memory(self) -> str:
        self._memory.clear()
        return "Conversation history cleared."

    @property
    def backend_name(self) -> str:
        return self._backend_name
