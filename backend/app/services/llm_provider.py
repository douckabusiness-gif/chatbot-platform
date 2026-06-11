"""Multi-LLM Provider: OpenAI, Anthropic Claude, Google Gemini, Ollama (local)"""
from abc import ABC, abstractmethod
from app.core.config import get_settings

settings = get_settings()


class LLMProvider(ABC):
    """Abstract LLM provider interface."""

    @abstractmethod
    async def generate(self, system_prompt: str, user_message: str, max_tokens: int = 1024, temperature: float = 0.3) -> str:
        ...

    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        ...

    @property
    @abstractmethod
    def vector_size(self) -> int:
        ...


# ── OpenAI Provider ──
class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "gpt-4o-mini", embedding_model: str = "text-embedding-3-small"):
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model
        self.embedding_model = embedding_model

    async def generate(self, system_prompt: str, user_message: str, max_tokens: int = 1024, temperature: float = 0.3) -> str:
        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return resp.choices[0].message.content.strip()

    async def embed(self, texts: list[str]) -> list[list[float]]:
        resp = await self.client.embeddings.create(model=self.embedding_model, input=texts)
        return [d.embedding for d in resp.data]

    @property
    def vector_size(self) -> int:
        return 1536


# ── Anthropic Claude Provider ──
class ClaudeProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "claude-3-haiku-20240307"):
        from anthropic import AsyncAnthropic
        self.client = AsyncAnthropic(api_key=api_key)
        self.model = model
        self._api_key = api_key

    async def generate(self, system_prompt: str, user_message: str, max_tokens: int = 1024, temperature: float = 0.3) -> str:
        resp = await self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
        )
        return resp.content[0].text.strip()

    async def embed(self, texts: list[str]) -> list[list[float]]:
        # Use Voyage AI for Claude embeddings (or fallback to OpenAI)
        import httpx
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.voyageai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": "voyage-2", "input": texts},
            )
            data = resp.json()
            return [d["embedding"] for d in data["data"]]

    @property
    def vector_size(self) -> int:
        return 1024  # voyage-2 dim


# ── Google Gemini Provider ──
class GeminiProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "gemini-1.5-flash"):
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        self.client = genai
        self.model = model
        self._api_key = api_key

    async def generate(self, system_prompt: str, user_message: str, max_tokens: int = 1024, temperature: float = 0.3) -> str:
        m = self.client.GenerativeModel(
            model_name=self.model,
            system_instruction=system_prompt,
            generation_config={"max_output_tokens": max_tokens, "temperature": temperature},
        )
        resp = await m.generate_content_async(user_message)
        return resp.text.strip()

    async def embed(self, texts: list[str]) -> list[list[float]]:
        result = []
        for text in texts:
            resp = self.client.embed_content(
                model="models/embedding-001",
                content=text,
                task_type="RETRIEVAL_DOCUMENT",
            )
            result.append(resp["embedding"])
        return result

    @property
    def vector_size(self) -> int:
        return 768


# ── Ollama (local) Provider ──
class OllamaProvider(LLMProvider):
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3", embedding_model: str = "nomic-embed-text"):
        self.base_url = base_url
        self.model = model
        self.embedding_model = embedding_model

    async def generate(self, system_prompt: str, user_message: str, max_tokens: int = 1024, temperature: float = 0.3) -> str:
        import httpx
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": f"{system_prompt}\n\nUser: {user_message}\nAssistant:",
                    "stream": False,
                    "options": {"temperature": temperature, "num_predict": max_tokens},
                },
            )
            return resp.json()["response"].strip()

    async def embed(self, texts: list[str]) -> list[list[float]]:
        import httpx
        async with httpx.AsyncClient() as client:
            result = []
            for text in texts:
                resp = await client.post(
                    f"{self.base_url}/api/embeddings",
                    json={"model": self.embedding_model, "prompt": text},
                )
                result.append(resp.json()["embedding"])
            return result

    @property
    def vector_size(self) -> int:
        return 768  # nomic-embed-text


# ── Provider Factory ──
_provider: LLMProvider | None = None


def get_llm_provider() -> LLMProvider:
    """Get configured LLM provider based on env vars."""
    global _provider
    if _provider:
        return _provider

    provider_type = getattr(settings, "LLM_PROVIDER", "openai").lower()

    if provider_type == "anthropic":
        _provider = ClaudeProvider(
            api_key=settings.OPENAI_API_KEY,  # reuse OPENAI_API_KEY or use ANTHROPIC_API_KEY
            model=getattr(settings, "ANTHROPIC_MODEL", "claude-3-haiku-20240307"),
        )
    elif provider_type == "gemini":
        _provider = GeminiProvider(
            api_key=settings.OPENAI_API_KEY,
            model=getattr(settings, "GEMINI_MODEL", "gemini-1.5-flash"),
        )
    elif provider_type == "ollama":
        _provider = OllamaProvider(
            base_url=getattr(settings, "OLLAMA_URL", "http://localhost:11434"),
            model=getattr(settings, "OLLAMA_MODEL", "llama3"),
        )
    else:
        _provider = OpenAIProvider(
            api_key=settings.OPENAI_API_KEY,
            model=settings.DEFAULT_LLM,
            embedding_model=settings.EMBEDDING_MODEL,
        )
    return _provider


def reset_provider():
    """Reset cached provider (for config changes)."""
    global _provider
    _provider = None
