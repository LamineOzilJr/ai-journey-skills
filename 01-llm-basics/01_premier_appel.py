"""Étape 1 : premier appel à un LLM (Gemini) avec son SDK officiel.

Lancer depuis la racine du projet, venv activé :
    python 01-llm-basics/01_premier_appel.py
"""

import os
import time

from dotenv import load_dotenv
from google import genai

# On fixe une version précise du modèle : un alias comme "gemini-flash-latest"
# peut changer de modèle du jour au lendemain, et les réponses avec.
# (gemini-2.5-flash est fermé aux nouveaux comptes depuis fin 2026 : erreur 404.)
MODEL = "gemini-3.5-flash-lite"


def main() -> None:
    # Lit le fichier .env et place ses valeurs dans les variables d'environnement.
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("GEMINI_API_KEY manquante : vérifie ton fichier .env")

    # Le client garde la clé et l'adresse du serveur ; chaque appel = une requête HTTP.
    client = genai.Client(api_key=api_key)

    prompt = "Explique en 3 phrases simples ce qu'est un LLM, pour un développeur web."

    start = time.perf_counter()
    response = client.models.generate_content(model=MODEL, contents=prompt)
    elapsed = time.perf_counter() - start

    print("=== Réponse ===")
    print(response.text)

    # Les métadonnées : ce qu'on paie (ou ce qui consomme le quota gratuit).
    usage = response.usage_metadata
    print("\n=== Métadonnées ===")
    print(f"Modèle             : {MODEL}")
    print(f"Durée              : {elapsed:.2f} s")
    print(f"Tokens d'entrée    : {usage.prompt_token_count}")
    print(f"Tokens de réponse  : {usage.candidates_token_count}")
    print(f"Tokens de réflexion: {usage.thoughts_token_count or 0}")
    print(f"Tokens au total    : {usage.total_token_count}")
    print(f"Raison d'arrêt     : {response.candidates[0].finish_reason}")


if __name__ == "__main__":
    main()
