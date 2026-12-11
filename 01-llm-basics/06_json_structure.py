"""Étape 6 : obtenir du JSON fiable d'un LLM, avec un schéma Pydantic.

Trois expériences, à lancer une par une depuis la racine du projet :
    python 01-llm-basics/06_json_structure.py pydantic     # Pydantic seul, sans appel API
    python 01-llm-basics/06_json_structure.py comparaison  # consigne seule ou mode JSON natif, chez les deux fournisseurs
    python 01-llm-basics/06_json_structure.py correction   # règle métier non respectée -> le modèle corrige
"""

import argparse
import json
import re
from collections.abc import Callable
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from llm_client import (
    PROVIDERS,
    LLMError,
    Message,
    ask,
    ask_json,
    format_validation_error,
    json_instruction,
    parse_json,
    setup_logging,
)


class Demande(BaseModel):
    """Une demande de salarié, classée et résumée."""

    # Literal = liste fermée : "congé" avec un accent sera refusé (souviens-toi du few-shot de l'étape 3).
    categorie: Literal["conge", "reclamation", "question"] = Field(description="type de la demande, sans accent")
    resume: str = Field(max_length=120, description="la demande résumée en une phrase courte")
    urgence: int = Field(ge=1, le=5, description="1 = peut attendre, 5 = à traiter aujourd'hui")
    dates: list[date] = Field(default_factory=list, description="dates citées dans la demande, format AAAA-MM-JJ")


class DemandeAvecReference(Demande):
    """La même demande, avec une référence interne."""

    reference: str = Field(description="référence interne de la demande")

    @field_validator("reference")
    @classmethod
    def check_reference(cls, value: str) -> str:
        # Règle métier connue du code seulement : un validateur n'apparaît pas dans le schéma JSON,
        # donc le modèle ne peut pas la deviner. Il la découvrira dans le message d'erreur.
        if not re.fullmatch(r"DEM-\d{4}", value):
            raise ValueError("la référence doit être DEM- suivi de 4 chiffres, par exemple DEM-0042")
        return value


DEMANDES = [
    "Bonjour, à quelle heure ouvre la cantine le lundi ?",
    "Je souhaite poser des congés du 21 au 24 décembre 2026.",
    "Mon solde de congés affiche 5 jours au lieu de 12, c'est urgent : je pars le 18 décembre 2026.",
]

VALIDE = '{"categorie": "conge", "resume": "Congés de fin d\'année", "urgence": 2, "dates": ["2026-12-21"]}'


def experience_pydantic() -> None:
    """Ce que Pydantic accepte, convertit ou refuse. Aucun appel API."""
    print("=== Le schéma JSON généré par Pydantic (envoyé au modèle) ===")
    print(json.dumps(Demande.model_json_schema(), indent=2, ensure_ascii=False))

    # (titre, texte reçu, nettoyer les balises Markdown avant de valider ?)
    cas = [
        ("valide", VALIDE, False),
        ("catégorie avec accent", VALIDE.replace('"conge"', '"congé"'), False),
        ("urgence en texte", VALIDE.replace('"urgence": 2', '"urgence": "3"'), False),
        ("urgence hors limites", VALIDE.replace('"urgence": 2', '"urgence": 9'), False),
        ("champ manquant", VALIDE.replace('"resume": "Congés de fin d\'année", ', ""), False),
        ("date au format français", VALIDE.replace("2026-12-21", "21/12/2026"), False),
        ("balises Markdown, sans nettoyage", f"```json\n{VALIDE}\n```", False),
        ("balises Markdown, avec strip_code_fences", f"```json\n{VALIDE}\n```", True),
        ("phrase avant le JSON", f"Voici le JSON demandé : {VALIDE}", True),
    ]
    for titre, texte, nettoyer in cas:
        print(f"\n--- {titre}")
        try:
            demande = parse_json(texte, Demande) if nettoyer else Demande.model_validate_json(texte)
            print(f"OK     -> {demande!r}")
        except ValidationError as error:
            print(f"REFUSÉ -> {format_validation_error(error)}")


def experience_comparaison() -> None:
    """Les 3 demandes, chez les deux fournisseurs : consigne seule, puis mode JSON natif. Aucune correction."""
    system: Message = {"role": "system", "content": json_instruction(Demande)}
    for provider in PROVIDERS:
        for native in (False, True):
            print(f"\n--- {provider}, {'mode JSON natif' if native else 'consigne seule'}")
            valides = 0
            for numero, demande in enumerate(DEMANDES, start=1):
                response = ask(
                    [system, {"role": "user", "content": demande}],
                    provider=provider,
                    temperature=0,
                    json_schema=Demande.model_json_schema() if native else None,
                )
                balises = " (balises Markdown enlevées)" if response.text.strip().startswith("```") else ""
                try:
                    resultat = parse_json(response.text, Demande)
                    valides += 1
                    dates = ", ".join(str(d) for d in resultat.dates) or "aucune"
                    print(f"{numero}. valide{balises} : {resultat.categorie}, urgence {resultat.urgence}, dates {dates}")
                    print(f"   résumé : {resultat.resume}")
                except ValidationError as error:
                    print(f"{numero}. INVALIDE : {format_validation_error(error)}")
                    print(f"   texte reçu : {response.text[:200]!r}")
            print(f"=> {valides}/{len(DEMANDES)} valides du premier coup")


def experience_correction() -> None:
    """Le modèle ne connaît pas la règle de la référence : la validation échoue, ask_json lui renvoie l'erreur."""
    for provider in PROVIDERS:
        print(f"\n--- {provider}")
        try:
            resultat = ask_json(DEMANDES[2], DemandeAvecReference, provider=provider)
            print(resultat.model_dump_json(indent=2))
        except LLMError as error:
            print(f"{type(error).__name__} : {error}")


EXPERIENCES: dict[str, Callable[[], None]] = {
    "pydantic": experience_pydantic,
    "comparaison": experience_comparaison,
    "correction": experience_correction,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Expériences sur les sorties JSON structurées.")
    parser.add_argument("experience", choices=list(EXPERIENCES), help="l'expérience à lancer")
    args = parser.parse_args()
    setup_logging()
    EXPERIENCES[args.experience]()


if __name__ == "__main__":
    main()
