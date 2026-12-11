"""Étape 3 : les paramètres d'un appel et les techniques de prompt.

Cinq petites expériences, à lancer une par une depuis la racine du projet :
    python 01-llm-basics/03_parametres.py temperature
    python 01-llm-basics/03_parametres.py max_tokens
    python 01-llm-basics/03_parametres.py system
    python 01-llm-basics/03_parametres.py few_shot
    python 01-llm-basics/03_parametres.py historique

On utilise Groq (rapide, quotas confortables) avec le format messages de l'étape 2.
"""

import argparse
import os
from collections.abc import Callable
from typing import Any

from dotenv import load_dotenv
from groq import Groq

MODEL = "openai/gpt-oss-20b"

# Un message au format OpenAI : {"role": "...", "content": "..."}
Message = dict[str, str]


def make_client() -> Groq:
    """Crée le client Groq à partir de la clé du fichier .env."""
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise SystemExit("GROQ_API_KEY manquante : vérifie ton fichier .env")
    return Groq(api_key=api_key)


def ask(client: Groq, messages: list[Message], **params: Any) -> str:
    """Envoie les messages et renvoie le texte de la réponse.

    Les paramètres en plus (temperature, max_completion_tokens...) sont transmis tels quels.
    Si la réponse ne s'est pas terminée normalement, on l'affiche : c'est le réflexe de l'étape 1.
    """
    response = client.chat.completions.create(model=MODEL, messages=messages, **params)
    choice = response.choices[0]
    if choice.finish_reason != "stop":
        print(f"   [raison d'arrêt : {choice.finish_reason}]")
    return choice.message.content or ""


def experience_temperature(client: Groq) -> None:
    """Même question 3 fois à temperature 0, puis 3 fois à 1.5 : la variété des réponses change."""
    messages = [
        {
            "role": "user",
            "content": "Propose un nom original pour une application de gestion des congés. "
            "Réponds avec le nom seul.",
        }
    ]
    for temperature in (0.0, 1.5):
        print(f"\n--- temperature = {temperature}")
        for i in range(1, 4):
            print(f"{i}. {ask(client, messages, temperature=temperature)}")


def experience_max_tokens(client: Groq) -> None:
    """Une limite trop basse coupe la réponse. Avec un modèle qui réfléchit, la réflexion passe en premier."""
    messages = [
        {"role": "user", "content": "Explique en 3 phrases simples ce qu'est un LLM, pour un développeur web."}
    ]
    for limit in (40, 400):
        response = client.chat.completions.create(
            model=MODEL, messages=messages, max_completion_tokens=limit
        )
        choice = response.choices[0]
        details = response.usage.completion_tokens_details
        reasoning = (details.reasoning_tokens or 0) if details else 0
        print(f"\n--- max_completion_tokens = {limit}")
        print(f"Raison d'arrêt   : {choice.finish_reason}")
        print(f"Tokens de sortie : {response.usage.completion_tokens} (dont réflexion : {reasoning})")
        print(f"Réponse          : {choice.message.content!r}")


def experience_system(client: Groq) -> None:
    """Même question avec deux prompts système différents : le comportement change complètement."""
    question: Message = {"role": "user", "content": "C'est quoi une API ?"}
    systems = [
        "Tu expliques à un enfant de 8 ans, avec une comparaison de la vie courante, en 2 phrases.",
        'Tu réponds uniquement avec un objet JSON de la forme {"terme": "...", "definition": "..."}, '
        "sans aucun autre texte.",
    ]
    for system in systems:
        print(f"\n--- system : {system}")
        print(ask(client, [{"role": "system", "content": system}, question]))


def experience_few_shot(client: Groq) -> None:
    """Avec la consigne seule, le modèle répond à sa façon ; avec 2 exemples, il copie leur format.

    La consigne écrit « congé » avec un accent, les exemples écrivent « conge » sans accent :
    on regarde lequel des deux le modèle suit.
    """
    instruction: Message = {
        "role": "system",
        "content": "Classe la demande d'un salarié parmi : congé, réclamation, question.",
    }
    # Les exemples sont de faux échanges : on écrit nous-mêmes les réponses "assistant" attendues.
    exemples: list[Message] = [
        {"role": "user", "content": "Je voudrais poser 3 jours la semaine prochaine."},
        {"role": "assistant", "content": "conge"},
        {"role": "user", "content": "Ma fiche de paie de novembre contient une erreur."},
        {"role": "assistant", "content": "reclamation"},
    ]
    # Une question simple, une demande de congé (le mot qui a un accent) et un cas ambigu.
    demandes = [
        "Bonjour, à quelle heure ouvre la cantine le lundi ?",
        "Je souhaite prendre mon vendredi 20 décembre.",
        "Mon solde de congés affiche 5 jours au lieu de 12.",
    ]
    for demande in demandes:
        nouvelle: Message = {"role": "user", "content": demande}
        print(f"\n--- {demande}")
        print(f"zero-shot (consigne seule)       : {ask(client, [instruction, nouvelle])}")
        print(f"few-shot  (consigne + 2 exemples) : {ask(client, [instruction, *exemples, nouvelle])}")


def experience_historique(client: Groq) -> None:
    """Le modèle n'a pas de mémoire : sans l'historique, il a tout oublié."""
    premier: Message = {"role": "user", "content": "Retiens bien : mon projet s'appelle Tontuma Bot."}
    reponse = ask(client, [premier])
    print(f"\n--- 1er appel\n{reponse}")

    question: Message = {"role": "user", "content": "Comment s'appelle mon projet ?"}
    print("\n--- 2e appel SANS l'historique")
    print(ask(client, [question]))
    print("\n--- 2e appel AVEC l'historique")
    print(ask(client, [premier, {"role": "assistant", "content": reponse}, question]))


EXPERIENCES: dict[str, Callable[[Groq], None]] = {
    "temperature": experience_temperature,
    "max_tokens": experience_max_tokens,
    "system": experience_system,
    "few_shot": experience_few_shot,
    "historique": experience_historique,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Expériences sur les paramètres d'un appel LLM.")
    parser.add_argument("experience", choices=list(EXPERIENCES), help="l'expérience à lancer")
    args = parser.parse_args()

    client = make_client()
    EXPERIENCES[args.experience](client)


if __name__ == "__main__":
    main()
