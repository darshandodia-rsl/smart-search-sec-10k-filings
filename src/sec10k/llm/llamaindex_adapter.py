"""Lets LlamaIndex components use our own LLM backends.

What it does: `ProviderLLM` is a LlamaIndex LLM (a `CustomLLM`) whose every call goes through
our provider layer (`llm/providers.py`) and the disk cache (`call_cached`). LlamaIndex parts
such as the `TextToCypherRetriever` can then be given this object as their LLM.

Why it is needed: our providers carry the project's hard rules: rate limits, daily token
budgets, retries, and a cache so no answer is ever paid for twice. LlamaIndex's own LLM
classes know nothing of these, so using them directly would bypass the budgets. The adapter
keeps one road to every model.

The last call's details (tokens, cache hit) are kept on the object (`last`), so callers can
report what a step cost.
"""

from __future__ import annotations

from typing import Any

from llama_index.core.llms import CompletionResponse, CompletionResponseGen, CustomLLM, LLMMetadata
from llama_index.core.llms.callbacks import llm_completion_callback
from pydantic import PrivateAttr

from sec10k.llm.providers import LLMResponse, get_llm


class ProviderLLM(CustomLLM):
    """A LlamaIndex LLM backed by one of our providers (groq, claude_cli, antigravity_cli).

    `backend`: provider name (None = LLM_BACKEND from .env). `max_tokens`: answer limit per
    call (for gpt-oss this includes its thinking tokens).
    """
    backend: str | None = None
    max_tokens: int = 1500
    _last: tuple[LLMResponse, bool] | None = PrivateAttr(default=None)
    _last_prompt: str | None = PrivateAttr(default=None)

    @property
    def metadata(self) -> LLMMetadata:
        """Tells LlamaIndex this is a plain completion model (not chat) and its answer size."""
        return LLMMetadata(model_name=f"sec10k:{self.backend or 'default'}",
                           num_output=self.max_tokens, is_chat_model=False)

    @property
    def last(self) -> tuple[LLMResponse, bool] | None:
        """(response, came from cache) of the most recent call, or None before the first call."""
        return self._last

    @llm_completion_callback()
    def complete(self, prompt: str, formatted: bool = False, **kwargs: Any) -> CompletionResponse:
        """Answer `prompt` through our provider and cache, and return it in LlamaIndex's format."""
        from sec10k.extract.llm_extract import call_cached
        res = call_cached(get_llm(self.backend), None, prompt, self.max_tokens)
        self._last, self._last_prompt = (res.response, res.cached), prompt
        return CompletionResponse(text=res.response.text)

    def drop_last(self) -> None:
        """Remove the most recent answer from the disk cache, so asking again really calls the LLM.

        For callers that find the answer unusable (a refused or failing query, a cut-off reply):
        kept, it would be replayed every time the same prompt is sent.
        """
        from sec10k.extract.llm_extract import drop_cached
        if self._last_prompt is not None:
            drop_cached(get_llm(self.backend), None, self._last_prompt)

    @llm_completion_callback()
    def stream_complete(self, prompt: str, formatted: bool = False, **kwargs: Any) -> CompletionResponseGen:
        """LlamaIndex requires streaming; our providers answer in one piece, so it yields once."""
        yield self.complete(prompt, formatted, **kwargs)
