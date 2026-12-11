"""Étape 5 : tester les erreurs et les nouvelles tentatives du client unique (llm_client.py).

Quatre expériences, à lancer une par une depuis la racine du projet :
    python 01-llm-basics/05_erreurs.py simulation      # faux fournisseur : 429, 503, 404... sans réseau
    python 01-llm-basics/05_erreurs.py modele_inconnu  # vrai appel, modèle inexistant : aucune nouvelle tentative
    python 01-llm-basics/05_erreurs.py cle_invalide    # vrai appel, mauvaise clé : aucune nouvelle tentative
    python 01-llm-basics/05_erreurs.py rafale          # 20 appels Gemini en même temps : vrais 429 ?
"""

import argparse
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from llm_client import (
    MAX_ATTEMPTS,
    PROVIDERS,
    STOP,
    GeminiProvider,
    GroqProvider,
    LLMError,
    LLMProvider,
    LLMResponse,
    Message,
    ask,
    error_from_status,
    get_provider,
    setup_logging,
)

QUESTION: list[Message] = [{"role": "user", "content": "Réponds seulement : OK"}]
RAFALE = 20  # nombre d'appels envoyés en même temps dans l'expérience "rafale"


class FakeProvider(LLMProvider):
    """Un faux fournisseur qui lève les erreurs qu'on lui donne, dans l'ordre, puis réussit.

    On teste la logique de nouvelle tentative sans réseau ni quota : on décide exactement
    ce qui arrive à chaque appel. C'est le principe d'un « mock » dans les tests.
    """

    name = "simulation"
    default_model = "faux-modele"

    def __init__(self, errors: list[LLMError]) -> None:
        self._errors = list(errors)  # copie, qu'on vide au fil des appels
        self.calls = 0

    def _call(self, messages, model, temperature, max_tokens, json_schema) -> LLMResponse:
        self.calls += 1
        if self._errors:
            raise self._errors.pop(0)
        return LLMResponse(
            text="OK",
            provider=self.name,
            model=model,
            finish_reason=STOP,
            input_tokens=5,
            output_tokens=1,
            thinking_tokens=0,
        )


def run_scenario(title: str, errors: list[LLMError]) -> None:
    """Joue un scénario sur le faux fournisseur et affiche comment il s'est terminé."""
    print(f"\n--- {title}")
    provider = FakeProvider(errors)
    try:
        response = provider.complete(QUESTION)
        print(f"Réussi : {response.text!r} après {response.attempts} tentative(s), en {response.duration_s:.1f} s")
    except LLMError as error:
        print(f"Échec, {type(error).__name__} après {provider.calls} appel(s) : {error}")


def experience_simulation() -> None:
    """Quatre scénarios écrits à l'avance. Les délais sont réels : environ 10 s en tout."""
    run_scenario(
        "429 puis 503, puis succès",
        [error_from_status("simulation", 429, "quota dépassé"), error_from_status("simulation", 503, "surchargé")],
    )
    run_scenario(
        f"429 à chaque appel ({MAX_ATTEMPTS} fois)",
        [error_from_status("simulation", 429, "quota dépassé") for _ in range(MAX_ATTEMPTS)],
    )
    run_scenario("404 modèle inconnu", [error_from_status("simulation", 404, "modèle inconnu")])
    run_scenario(
        "429 avec un délai conseillé de 120 s",
        [error_from_status("simulation", 429, "quota de la minute dépassé", retry_after=120)],
    )


def try_real_call(title: str, call: Callable[[], LLMResponse]) -> None:
    """Fait un vrai appel qui doit échouer, et montre l'erreur et le temps qu'elle a pris."""
    print(f"\n--- {title}")
    start = time.perf_counter()
    try:
        response = call()
        print(f"Pas d'erreur (inattendu) : {response.text!r}")
    except LLMError as error:
        elapsed = time.perf_counter() - start
        print(f"{type(error).__name__} (HTTP {error.status}) en {elapsed:.1f} s : {error}")


def experience_modele_inconnu() -> None:
    """Un nom de modèle faux : erreur 4xx, la renvoyer ne changerait rien."""
    for name in PROVIDERS:
        try_real_call(
            f"{name} : modèle inexistant",
            lambda: ask(QUESTION, provider=name, model="modele-qui-n-existe-pas"),
        )


def experience_cle_invalide() -> None:
    """Une clé fausse (passée en paramètre, le .env n'est pas touché) : erreur 4xx, aucune nouvelle tentative."""
    for provider in (GeminiProvider(api_key="cle-invalide"), GroqProvider(api_key="cle-invalide")):
        try_real_call(f"{provider.name} : clé invalide", lambda: provider.complete(QUESTION))


def one_call(_: int) -> str:
    """Un appel de la rafale ; renvoie un résumé court au lieu de lever l'erreur."""
    try:
        response = ask(QUESTION, provider="gemini")
        return "réussi du 1er coup" if response.attempts == 1 else f"réussi en {response.attempts} tentatives"
    except LLMError as error:
        return f"échec : {type(error).__name__} (HTTP {error.status})"


def experience_rafale() -> None:
    """Envoie RAFALE appels Gemini en même temps pour dépasser le quota par minute de l'offre gratuite."""
    get_provider("gemini")  # crée le client avant les threads, pour qu'ils partagent tous le même
    print(f"\n--- {RAFALE} appels Gemini en parallèle")
    start = time.perf_counter()
    # Chaque thread attend la réponse du réseau : on peut en lancer 20 à la fois sans charger le PC.
    with ThreadPoolExecutor(max_workers=RAFALE) as pool:
        results = list(pool.map(one_call, range(RAFALE)))
    print(f"\nTerminé en {time.perf_counter() - start:.1f} s :")
    for result, count in Counter(results).most_common():
        print(f"  {count:2d} x {result}")


EXPERIENCES: dict[str, Callable[[], None]] = {
    "simulation": experience_simulation,
    "modele_inconnu": experience_modele_inconnu,
    "cle_invalide": experience_cle_invalide,
    "rafale": experience_rafale,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Expériences sur les erreurs et les nouvelles tentatives.")
    parser.add_argument("experience", choices=list(EXPERIENCES), help="l'expérience à lancer")
    args = parser.parse_args()
    setup_logging()
    EXPERIENCES[args.experience]()


if __name__ == "__main__":
    main()
