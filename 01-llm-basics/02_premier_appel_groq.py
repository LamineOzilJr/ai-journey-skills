"""Appelle l'API Groq (modèle openai/gpt-oss-20b) pour expliquer ce qu'est un LLM.

Ce script mesure le temps de réponse et détaille la consommation de tokens
(entrée, réflexion interne et réponse visible).

Prérequis :
    - Un fichier .env contenant la variable GROQ_API_KEY
    - Les dépendances : pip install groq python-dotenv

Lancement :
    python nom_du_script.py
"""

import os
import time
from dotenv import load_dotenv
from groq import Groq

MODEL = "openai/gpt-oss-20b"


def main() -> None:
    # Lit le fichier .env et place ses valeurs dans les variables d'environnement.
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise SystemExit("GROQ_API_KEY manquante : vérifie ton fichier .env")

    # Initialisation du client Groq
    client = Groq(api_key=api_key)

    system_prompt = (
        "Tu es un formateur pédagogique expert en développement web. "
        "Tu vulgarises les concepts techniques de manière claire et concise."
    )
    prompt = "Explique en 3 phrases simples ce qu'est un LLM, pour un développeur web."

    start = time.perf_counter()
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
    )
    elapsed = time.perf_counter() - start

    print("=== Réponse ===")
    print(response.choices[0].message.content)

    # Les métadonnées de consommation (format Groq / OpenAI)
    usage = response.usage

    # Récupération sécurisée des tokens de réflexion (évite AttributeError si details est None)
    details = usage.completion_tokens_details
    reasoning_tokens = (details.reasoning_tokens or 0) if details else 0
    visible_tokens = usage.completion_tokens - reasoning_tokens

    print("\n=== Métadonnées ===")
    print(f"Modèle : {MODEL}")
    print(f"Durée : {elapsed:.2f} s")
    print(f"Tokens d'entrée : {usage.prompt_tokens}")
    print(f"Tokens de sortie (réflexion comprise) : {usage.completion_tokens}")
    print(f"  dont réflexion : {reasoning_tokens}")
    print(f"  dont réponse visible : {visible_tokens}")
    print(f"Tokens au total : {usage.total_tokens}")
    print(f"Raison d'arrêt : {response.choices[0].finish_reason}")


if __name__ == "__main__":
    main()
