"""Client LLM unique du projet (étapes 4, 5 et 6 du Module 1).

Étape 4 : le reste du code appelle seulement `ask()` et reçoit toujours la même réponse normalisée
(`LLMResponse`), que le modèle tourne chez Gemini ou chez Groq.
Changer de fournisseur pour tout le projet = changer la ligne DEFAULT_PROVIDER.

Étape 5 : les erreurs passagères (429 quota dépassé, 5xx serveur, coupure réseau) sont réessayées
avec un délai qui double à chaque fois ; les erreurs de la requête elle-même (clé invalide,
modèle inconnu...) remontent tout de suite, car réessayer donnerait la même erreur.

Étape 6 : `ask_json()` renvoie un objet Pydantic validé au lieu d'un texte. Le schéma est envoyé
au fournisseur (mode JSON natif), la réponse est validée par Pydantic, et si elle ne respecte pas
le schéma, on renvoie l'erreur au modèle pour qu'il corrige (2 corrections au maximum).

Tester depuis la racine du projet, venv activé :
    python 01-llm-basics/llm_client.py                   # même question aux deux fournisseurs
    python 01-llm-basics/llm_client.py --max-tokens 40   # réponse coupée : même raison d'arrêt des deux côtés
    python 01-llm-basics/05_erreurs.py simulation        # les tests de l'étape 5
    python 01-llm-basics/06_json_structure.py pydantic   # les tests de l'étape 6
"""

import argparse
import json
import logging
import os
import random
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Any, TypeVar

import groq
import httpx
import httpx2
from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

# La seule ligne à changer pour passer tout le projet sur un autre fournisseur.
DEFAULT_PROVIDER = "gemini"

# Raisons d'arrêt normalisées : le code appelant ne connaît que ces 4 valeurs,
# jamais les noms propres à chaque fournisseur (`length` chez Groq = `MAX_TOKENS` chez Gemini).
STOP = "stop"  # réponse terminée normalement
LENGTH = "length"  # coupée par la limite de tokens
BLOCKED = "blocked"  # bloquée par un filtre de sécurité
OTHER = "other"  # tout le reste (à regarder au cas par cas)

# Nouvelles tentatives (étape 5).
MAX_ATTEMPTS = 4  # 1 appel + 3 nouvelles tentatives au maximum
BASE_DELAY_S = 1.0  # attente avant la 2e tentative ; elle double ensuite : 1 s, 2 s, 4 s
MAX_WAIT_S = 60.0  # si le serveur demande d'attendre plus longtemps, on abandonne au lieu de bloquer
REQUEST_TIMEOUT_S = 60.0  # une requête sans réponse au bout de ce délai est coupée, puis réessayée
# 408 délai dépassé, 429 quota dépassé, 5xx problème du serveur : passager, ça peut marcher plus tard.
# Tous les autres codes 4xx disent que la requête est fausse : la renvoyer telle quelle ne sert à rien.
RETRYABLE_STATUSES = {408, 429, 500, 502, 503, 504}

# Sorties JSON (étape 6) : nombre de fois où l'on renvoie l'erreur de validation au modèle pour qu'il corrige.
MAX_REPAIRS = 2

# Un schéma de sortie : n'importe quelle classe Pydantic. `T` dit à l'éditeur que ask_json(..., Demande)
# renvoie une Demande (et donc propose ses champs), sans écrire une fonction par schéma.
T = TypeVar("T", bound=BaseModel)

# Un message au format OpenAI, devenu le standard : {"role": "system" | "user" | "assistant", "content": "..."}
Message = dict[str, str]
ROLES = ("system", "user", "assistant")

# Le journal du module. C'est le script lancé qui décide quoi afficher (logging.basicConfig dans main).
logger = logging.getLogger(__name__)


class LLMError(Exception):
    """Erreur du client LLM : configuration (clé absente, fournisseur inconnu) ou erreur d'appel."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status  # code HTTP quand l'erreur vient de l'API, None sinon


class RetryableError(LLMError):
    """Erreur passagère (quota, serveur surchargé, réseau) : une nouvelle tentative peut réussir."""

    def __init__(self, message: str, status: int | None = None, retry_after: float | None = None) -> None:
        super().__init__(message, status)
        self.retry_after = retry_after  # délai demandé par le serveur (en secondes), s'il en donne un


class NonRetryableError(LLMError):
    """Erreur de la requête elle-même (400, 401, 403, 404...) : il faut corriger, pas réessayer."""


class InvalidOutputError(LLMError):
    """Le modèle a répondu, mais sa réponse reste inutilisable (JSON invalide ou coupé) malgré les corrections."""


def error_from_status(provider: str, status: int, message: str, retry_after: float | None = None) -> LLMError:
    """Range une erreur HTTP dans la bonne catégorie : à réessayer ou non."""
    text = f"{provider} : HTTP {status} : {message}"
    if status in RETRYABLE_STATUSES:
        return RetryableError(text, status, retry_after)
    return NonRetryableError(text, status)


def retry_delay(attempt: int, retry_after: float | None) -> float:
    """Combien attendre avant la tentative suivante, en secondes.

    Si le serveur dit combien attendre, on lui obéit. Sinon, backoff exponentiel : 1 s, 2 s, 4 s...
    multiplié par un hasard entre 0,5 et 1,5 (jitter) : si 20 appels tombent en 429 en même temps,
    ils ne reviennent pas tous à la même seconde provoquer une nouvelle vague de 429.
    """
    if retry_after is not None:
        return retry_after
    return BASE_DELAY_S * 2 ** (attempt - 1) * random.uniform(0.5, 1.5)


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
    duration_s: float = 0.0  # temps total vu par l'utilisateur, attentes entre tentatives comprises
    attempts: int = 1  # nombre d'appels qu'il a fallu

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

    `complete()` contient la partie commune (validation, modèle par défaut, nouvelles tentatives,
    chronomètre) et appelle `_call()`, la seule méthode propre à chaque fournisseur.
    `_call()` doit transformer les erreurs de son SDK en RetryableError ou NonRetryableError :
    c'est ce qui permet d'écrire la logique de nouvelle tentative une seule fois, ici.
    """

    name: str
    default_model: str

    def complete(
        self,
        messages: list[Message],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResponse:
        validate_messages(messages)
        model = model or self.default_model
        start = time.perf_counter()
        attempt = 1
        while True:
            try:
                response = self._call(messages, model, temperature, max_tokens, json_schema)
                return replace(response, duration_s=time.perf_counter() - start, attempts=attempt)
            except RetryableError as error:
                delay = retry_delay(attempt, error.retry_after)
                if attempt >= MAX_ATTEMPTS or delay > MAX_WAIT_S:
                    logger.error("%s -> abandon après %d tentative(s)", error, attempt)
                    raise
                # Le message de l'erreur commence déjà par le nom du fournisseur.
                logger.warning("%s -> tentative %d/%d dans %.1f s", error, attempt + 1, MAX_ATTEMPTS, delay)
                time.sleep(delay)
                attempt += 1
            # NonRetryableError n'est pas attrapée : elle remonte tout de suite à l'appelant.

    @abstractmethod
    def _call(
        self,
        messages: list[Message],
        model: str,
        temperature: float | None,
        max_tokens: int | None,
        json_schema: dict[str, Any] | None,
    ) -> LLMResponse:
        """Traduit les messages au format du fournisseur, fait UN appel, normalise la réponse ou l'erreur.

        Si `json_schema` est fourni, demande au fournisseur son mode JSON natif avec ce schéma.
        """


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

    def __init__(self, api_key: str | None = None) -> None:
        # api_key en paramètre seulement pour les tests (clé invalide) ; sinon elle vient du .env.
        # Le SDK Gemini compte le délai maximal en millisecondes. Il ne réessaie rien par défaut.
        self._client = genai.Client(
            api_key=api_key or read_api_key("GEMINI_API_KEY"),
            http_options=types.HttpOptions(timeout=int(REQUEST_TIMEOUT_S * 1000)),
        )

    def _call(self, messages, model, temperature, max_tokens, json_schema) -> LLMResponse:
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
            # Mode JSON natif : la réponse est forcément du JSON, guidé par le schéma.
            # Gemini n'applique qu'une partie de JSON Schema (pas de longueur max, pas de motif) : on valide quand même.
            response_mime_type="application/json" if json_schema else None,
            response_json_schema=json_schema,
        )
        try:
            response = self._client.models.generate_content(model=model, contents=contents, config=config)
        except genai_errors.APIError as error:
            # `from error` garde l'erreur d'origine du SDK dans la trace, pour déboguer.
            message = error.message or str(error)
            raise error_from_status(self.name, error.code, message, _gemini_retry_after(error)) from error
        except (httpx.TransportError, httpx2.TransportError) as error:
            # Coupure réseau ou délai dépassé. Le SDK passe par httpx2 (ou httpx selon sa version).
            raise RetryableError(f"{self.name} : problème réseau ({type(error).__name__})") from error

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


def _gemini_retry_after(error: genai_errors.APIError) -> float | None:
    """Lit le délai conseillé dans une erreur 429 de Gemini.

    Il est dans le corps de la réponse : {"error": {"details": [{"@type": "...RetryInfo", "retryDelay": "13s"}]}}.
    Lecture prudente : si la forme change, on renvoie None et le backoff exponentiel prend le relais.
    """
    if not isinstance(error.details, dict):
        return None
    for detail in error.details.get("error", {}).get("details", []):
        delay = detail.get("retryDelay") if isinstance(detail, dict) else None
        if isinstance(delay, str) and delay.endswith("s"):
            try:
                return float(delay[:-1])
            except ValueError:
                return None
    return None


class GroqProvider(LLMProvider):
    name = "groq"
    default_model = "openai/gpt-oss-20b"

    _FINISH_REASONS = {"stop": STOP, "length": LENGTH, "content_filter": BLOCKED}

    def __init__(self, api_key: str | None = None) -> None:
        # max_retries=0 : le SDK Groq réessaie 2 fois en cachette par défaut. Avec nos 4 tentatives,
        # ça ferait jusqu'à 12 appels et des journaux faux : une seule couche décide des nouvelles tentatives.
        self._client = groq.Groq(
            api_key=api_key or read_api_key("GROQ_API_KEY"),
            max_retries=0,
            timeout=REQUEST_TIMEOUT_S,
        )

    def _call(self, messages, model, temperature, max_tokens, json_schema) -> LLMResponse:
        # Groq parle déjà le format OpenAI : les messages partent tels quels.
        # On n'envoie que les paramètres fournis, pour garder les valeurs par défaut du modèle sinon.
        params: dict[str, Any] = {}
        if temperature is not None:
            params["temperature"] = temperature
        if max_tokens is not None:
            params["max_completion_tokens"] = max_tokens
        if json_schema is not None:
            # Mode JSON natif au format OpenAI ("structured outputs"), sans le mode strict.
            params["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "reponse", "schema": json_schema},
            }

        try:
            response = self._client.chat.completions.create(model=model, messages=messages, **params)
        except groq.APIStatusError as error:
            # Groq donne le délai conseillé dans l'en-tête HTTP standard Retry-After (en secondes).
            retry_after = error.response.headers.get("retry-after")
            raise error_from_status(
                self.name,
                error.status_code,
                _groq_message(error),
                float(retry_after) if retry_after else None,
            ) from error
        except groq.APIConnectionError as error:
            # Coupure réseau ou délai dépassé (APITimeoutError en hérite).
            raise RetryableError(f"{self.name} : problème réseau ({type(error).__name__})") from error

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


def _groq_message(error: groq.APIStatusError) -> str:
    """Le message lisible d'une erreur Groq, sans tout le JSON autour."""
    body = error.body
    if isinstance(body, dict):
        inner = body.get("error", body)
        if isinstance(inner, dict) and inner.get("message"):
            return str(inner["message"])
    return error.message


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


def to_messages(prompt: str | list[Message]) -> list[Message]:
    """Un simple texte devient un seul message "user" ; une liste de messages reste telle quelle."""
    return [{"role": "user", "content": prompt}] if isinstance(prompt, str) else prompt


def ask(
    prompt: str | list[Message],
    *,
    provider: str = DEFAULT_PROVIDER,
    model: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    json_schema: dict[str, Any] | None = None,
) -> LLMResponse:
    """Le point d'entrée du projet : une question (ou une conversation) -> une réponse normalisée.

    `prompt` peut être un simple texte (un seul message "user") ou une liste de messages.
    Les paramètres après * doivent être nommés : ask("...", provider="groq"), jamais ask("...", "groq").
    Lève NonRetryableError (requête à corriger) ou RetryableError (toujours en échec après les tentatives).
    """
    return get_provider(provider).complete(to_messages(prompt), model, temperature, max_tokens, json_schema)


# --- Sorties JSON validées (étape 6) ---------------------------------------------------------------


def json_instruction(schema: type[BaseModel]) -> str:
    """La consigne système qui décrit la sortie attendue, avec le schéma JSON généré par Pydantic.

    Le schéma vient de la classe Python : une seule source de vérité pour le prompt, le mode JSON et la validation.
    """
    json_schema = json.dumps(schema.model_json_schema(), ensure_ascii=False)
    return (
        "Réponds uniquement avec un objet JSON valide, sans texte autour ni balises Markdown, "
        f"conforme à ce schéma JSON :\n{json_schema}"
    )


def strip_code_fences(text: str) -> str:
    """Enlève les balises ```json ... ``` que certains modèles mettent autour du JSON malgré la consigne."""
    text = text.strip()
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL)
    return match.group(1) if match else text


def parse_json(text: str, schema: type[T]) -> T:
    """Transforme le texte du modèle en objet Pydantic ; lève ValidationError s'il ne respecte pas le schéma.

    model_validate_json fait tout en une fois : lire le JSON, vérifier les champs et leurs types,
    convertir ("2026-12-21" devient une vraie date), appliquer les règles métier (validateurs).
    """
    return schema.model_validate_json(strip_code_fences(text))


def format_validation_error(error: ValidationError) -> str:
    """Résume les erreurs de Pydantic en une ligne lisible, par le modèle comme par un humain."""
    problems = []
    for detail in error.errors():
        field = ".".join(str(part) for part in detail["loc"]) or "JSON"
        problems.append(f"{field} : {detail['msg']}")
    return " ; ".join(problems)


def ask_json(
    prompt: str | list[Message],
    schema: type[T],
    *,
    provider: str = DEFAULT_PROVIDER,
    model: str | None = None,
    temperature: float = 0.0,
    max_tokens: int | None = None,
    native_json: bool = True,
    max_repairs: int = MAX_REPAIRS,
) -> T:
    """Pose la question et renvoie un objet du type `schema`, validé.

    1. La consigne système décrit le schéma ; avec `native_json`, le fournisseur reçoit aussi le schéma
       et ne peut produire que du JSON (mode JSON natif).
    2. Pydantic valide la réponse : types, valeurs permises, règles métier.
    3. Si elle n'est pas valide, on renvoie au modèle sa réponse et l'erreur, et il corrige.
       C'est différent des nouvelles tentatives de l'étape 5 : là, on renvoyait la même requête après
       une panne ; ici, la requête a marché mais la réponse est fausse, donc on envoie une requête nouvelle.

    temperature à 0 par défaut : pour extraire ou classer, on veut la réponse la plus probable (étape 3).
    Lève InvalidOutputError si la réponse est coupée ou reste invalide après `max_repairs` corrections.
    """
    messages = [{"role": "system", "content": json_instruction(schema)}, *to_messages(prompt)]
    json_schema = schema.model_json_schema() if native_json else None

    for repair in range(max_repairs + 1):
        response = ask(
            messages,
            provider=provider,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            json_schema=json_schema,
        )
        # Un JSON coupé est forcément invalide, et redemander avec la même limite ne servirait à rien.
        if not response.is_complete:
            raise InvalidOutputError(
                f"{response.provider} : réponse incomplète ({response.finish_reason}), JSON inutilisable"
            )
        try:
            return parse_json(response.text, schema)
        except ValidationError as error:
            problems = format_validation_error(error)
            if repair == max_repairs:
                raise InvalidOutputError(
                    f"{response.provider} : JSON toujours invalide après {max_repairs} correction(s) : {problems}"
                ) from error
            logger.warning(
                "%s : JSON invalide (%s) -> demande de correction %d/%d",
                response.provider,
                problems,
                repair + 1,
                max_repairs,
            )
            # On garde toute la conversation : le modèle voit sa réponse fautive et ce qu'il faut corriger.
            messages = [
                *messages,
                {"role": "assistant", "content": response.text},
                {
                    "role": "user",
                    "content": f"Ta réponse ne respecte pas le schéma : {problems}. "
                    "Renvoie uniquement l'objet JSON corrigé.",
                },
            ]
    raise AssertionError("inatteignable : la boucle renvoie un objet ou lève une erreur")


def print_response(response: LLMResponse) -> None:
    """Affiche une réponse et ses chiffres, dans le même format pour tous les fournisseurs."""
    print(f"\n=== {response.provider} / {response.model} ===")
    print(response.text if response.text else "(réponse vide)")
    print(
        f"\n[arrêt : {response.finish_reason} | complète : {response.is_complete} | "
        f"{response.duration_s:.2f} s | tentatives : {response.attempts} | tokens : entrée {response.input_tokens}, "
        f"réponse {response.output_tokens}, réflexion {response.thinking_tokens}, "
        f"total {response.total_tokens}]"
    )


def setup_logging() -> None:
    """Affiche les avertissements du client (nouvelles tentatives, abandons) dans le terminal.

    Niveau WARNING : on cache les messages INFO des SDK (une ligne par requête HTTP).
    """
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")


def main() -> None:
    parser = argparse.ArgumentParser(description="Teste le client unique sur les deux fournisseurs.")
    parser.add_argument("--max-tokens", type=int, default=None, help="limite de tokens de sortie")
    args = parser.parse_args()
    setup_logging()

    messages: list[Message] = [
        {"role": "system", "content": "Tu réponds en français, en 2 phrases maximum."},
        {"role": "user", "content": "Pourquoi cacher le fournisseur de LLM derrière un client unique ?"},
    ]
    # Exactement le même appel : seul le nom du fournisseur change.
    for name in PROVIDERS:
        print_response(ask(messages, provider=name, temperature=0, max_tokens=args.max_tokens))


if __name__ == "__main__":
    main()
