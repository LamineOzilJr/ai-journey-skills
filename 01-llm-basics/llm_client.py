"""Étape 4 : un client LLM unique qui cache le fournisseur.

Le reste du code appelle seulement `ask()` et reçoit toujours la même réponse normalisée
(`LLMResponse`), que le modèle tourne chez Gemini ou chez Groq.
Changer de fournisseur pour tout le projet = changer la ligne DEFAULT_PROVIDER.

Tester depuis la racine du projet, venv activé :
    python 01-llm-basics/llm_client.py                   # même question aux deux fournisseurs
    python 01-llm-basics/llm_client.py --max-tokens 40   # réponse coupée : même raison d'arrêt des deux côtés
"""

import argparse
import os
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from functools import lru_cache

from dotenv import load_dotenv
from google import genai
from google.genai import types
from groq import Groq

# La seule ligne à changer pour passer tout le projet sur un autre fournisseur.
DEFAULT_PROVIDER = "gemini"

# Raisons d'arrêt normalisées : le code appelant ne connaît que ces 4 valeurs,
# jamais les noms propres à chaque fournisseur (`length` chez Groq = `MAX_TOKENS` chez Gemini).
STOP = "stop"  # réponse terminée normalement
LENGTH = "length"  # coupée par la limite de tokens
BLOCKED = "blocked"  # bloquée par un filtre de sécurité
OTHER = "other"  # tout le reste (à regarder au cas par cas)

# Un message au format OpenAI, devenu le standard : {"role": "system" | "user" | "assistant", "content": "..."}
Message = dict[str, str]
ROLES = ("system", "user", "assistant")


class LLMError(Exception):
    """Erreur du client LLM (configuration, appel...). Enrichie à l'étape 5."""


@dataclass(frozen=True)
class LLMResponse:
    """La réponse d'un appel, avec les mêmes champs et le même sens quel que soit le fournisseur.

    frozen=True : une réponse reçue ne se modifie pas, on ne peut pas changer un chiffre par erreur.
    """

    text: str
    provider: str
    model: str
    finish_reason: str  # STOP, LENGTH, BLOCKED ou OTHER
    input_tokens: int
    output_tokens: int  # réponse visible seulement
    thinking_tokens: int  # réflexion, comptée à part même chez Groq
    duration_s: float = 0.0

    @property
    def total_tokens(self) -> int:
        """Ce qui consomme le quota : entrée + réponse + réflexion."""
        return self.input_tokens + self.output_tokens + self.thinking_tokens

    @property
    def is_complete(self) -> bool:
        """Vrai seulement si la réponse s'est terminée normalement : à vérifier avant de l'utiliser."""
        return self.finish_reason == STOP


def validate_messages(messages: list[Message]) -> None:
    """Refuse tout de suite une liste mal formée, avant de payer un appel réseau."""
    if not messages:
        raise ValueError("La liste de messages est vide.")
    for message in messages:
        if message.get("role") not in ROLES:
            raise ValueError(f"Rôle inconnu : {message.get('role')!r} (attendu : {', '.join(ROLES)})")
        if not isinstance(message.get("content"), str):
            raise ValueError(f"Message sans texte : {message!r}")


def read_api_key(variable: str) -> str:
    """Lit une clé API dans le fichier .env ; erreur claire si elle manque."""
    load_dotenv()
    api_key = os.getenv(variable)
    if not api_key:
        raise LLMError(f"{variable} manquante : vérifie ton fichier .env")
    return api_key


class LLMProvider(ABC):
    """Ce que tout fournisseur doit savoir faire.

    `complete()` contient la partie commune (modèle par défaut, chronomètre) et appelle `_call()`,
    la seule méthode propre à chaque fournisseur. À l'étape 5, les nouvelles tentatives
    se placeront ici aussi, une seule fois pour tous les fournisseurs.
    """

    name: str
    default_model: str

    def complete(
        self,
        messages: list[Message],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        validate_messages(messages)
        start = time.perf_counter()
        response = self._call(messages, model or self.default_model, temperature, max_tokens)
        return replace(response, duration_s=time.perf_counter() - start)

    @abstractmethod
    def _call(
        self,
        messages: list[Message],
        model: str,
        temperature: float | None,
        max_tokens: int | None,
    ) -> LLMResponse:
        """Traduit les messages au format du fournisseur, fait l'appel, normalise la réponse."""


class GeminiProvider(LLMProvider):
    name = "gemini"
    default_model = "gemini-3.5-flash-lite"

    # Traduction des raisons d'arrêt de Gemini vers nos 4 valeurs.
    _FINISH_REASONS = {
        types.FinishReason.STOP: STOP,
        types.FinishReason.MAX_TOKENS: LENGTH,
        types.FinishReason.SAFETY: BLOCKED,
        types.FinishReason.RECITATION: BLOCKED,
        types.FinishReason.BLOCKLIST: BLOCKED,
        types.FinishReason.PROHIBITED_CONTENT: BLOCKED,
        types.FinishReason.SPII: BLOCKED,
    }

    def __init__(self) -> None:
        self._client = genai.Client(api_key=read_api_key("GEMINI_API_KEY"))

    def _call(self, messages, model, temperature, max_tokens) -> LLMResponse:
        # Gemini ne met pas le prompt système dans la conversation : il va dans la configuration.
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        # Et il appelle "model" ce que le format OpenAI appelle "assistant".
        contents = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in messages
            if m["role"] != "system"
        ]
        config = types.GenerateContentConfig(
            system_instruction=system or None,
            temperature=temperature,
            max_output_tokens=max_tokens,
        )
        response = self._client.models.generate_content(model=model, contents=contents, config=config)

        # Si c'est la question elle-même qui est bloquée, Gemini ne renvoie aucun candidat.
        if not response.candidates:
            finish_reason = BLOCKED
        else:
            finish_reason = self._FINISH_REASONS.get(response.candidates[0].finish_reason, OTHER)

        usage = response.usage_metadata
        return LLMResponse(
            text=response.text or "",
            provider=self.name,
            model=model,
            finish_reason=finish_reason,
            input_tokens=usage.prompt_token_count or 0,
            output_tokens=usage.candidates_token_count or 0,
            thinking_tokens=usage.thoughts_token_count or 0,
        )


class GroqProvider(LLMProvider):
    name = "groq"
    default_model = "openai/gpt-oss-20b"

    _FINISH_REASONS = {"stop": STOP, "length": LENGTH, "content_filter": BLOCKED}

    def __init__(self) -> None:
        self._client = Groq(api_key=read_api_key("GROQ_API_KEY"))

    def _call(self, messages, model, temperature, max_tokens) -> LLMResponse:
        # Groq parle déjà le format OpenAI : les messages partent tels quels.
        # On n'envoie que les paramètres fournis, pour garder les valeurs par défaut du modèle sinon.
        params = {}
        if temperature is not None:
            params["temperature"] = temperature
        if max_tokens is not None:
            params["max_completion_tokens"] = max_tokens

        response = self._client.chat.completions.create(model=model, messages=messages, **params)
        choice = response.choices[0]
        usage = response.usage

        # Groq compte la réflexion DANS completion_tokens : on la sort pour avoir les mêmes chiffres que Gemini.
        details = usage.completion_tokens_details
        thinking = (details.reasoning_tokens or 0) if details else 0
        return LLMResponse(
            text=choice.message.content or "",
            provider=self.name,
            model=model,
            finish_reason=self._FINISH_REASONS.get(choice.finish_reason, OTHER),
            input_tokens=usage.prompt_tokens,
            output_tokens=usage.completion_tokens - thinking,
            thinking_tokens=thinking,
        )


PROVIDERS: dict[str, type[LLMProvider]] = {
    GeminiProvider.name: GeminiProvider,
    GroqProvider.name: GroqProvider,
}


@lru_cache
def get_provider(name: str) -> LLMProvider:
    """Crée le fournisseur une seule fois, puis renvoie toujours le même (lru_cache).

    Le client SDK garde sa connexion HTTP ouverte : le réutiliser évite de la rouvrir à chaque appel.
    """
    if name not in PROVIDERS:
        raise LLMError(f"Fournisseur inconnu : {name!r} (disponibles : {', '.join(PROVIDERS)})")
    return PROVIDERS[name]()


def ask(
    prompt: str | list[Message],
    *,
    provider: str = DEFAULT_PROVIDER,
    model: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> LLMResponse:
    """Le point d'entrée du projet : une question (ou une conversation) -> une réponse normalisée.

    `prompt` peut être un simple texte (un seul message "user") ou une liste de messages.
    Les paramètres après * doivent être nommés : ask("...", provider="groq"), jamais ask("...", "groq").
    """
    messages = [{"role": "user", "content": prompt}] if isinstance(prompt, str) else prompt
    return get_provider(provider).complete(messages, model, temperature, max_tokens)


def print_response(response: LLMResponse) -> None:
    """Affiche une réponse et ses chiffres, dans le même format pour tous les fournisseurs."""
    print(f"\n=== {response.provider} / {response.model} ===")
    print(response.text if response.text else "(réponse vide)")
    print(
        f"\n[arrêt : {response.finish_reason} | complète : {response.is_complete} | "
        f"{response.duration_s:.2f} s | tokens : entrée {response.input_tokens}, "
        f"réponse {response.output_tokens}, réflexion {response.thinking_tokens}, "
        f"total {response.total_tokens}]"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Teste le client unique sur les deux fournisseurs.")
    parser.add_argument("--max-tokens", type=int, default=None, help="limite de tokens de sortie")
    args = parser.parse_args()

    messages: list[Message] = [
        {"role": "system", "content": "Tu réponds en français, en 2 phrases maximum."},
        {"role": "user", "content": "Pourquoi cacher le fournisseur de LLM derrière un client unique ?"},
    ]
    # Exactement le même appel : seul le nom du fournisseur change.
    for name in PROVIDERS:
        print_response(ask(messages, provider=name, temperature=0, max_tokens=args.max_tokens))


if __name__ == "__main__":
    main()
