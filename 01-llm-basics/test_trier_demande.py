"""Tests unitaires de trier_demande.py : ils vérifient le CODE, sans aucun appel API.

Rapides, gratuits et toujours le même résultat : on peut les lancer à chaque modification.
La qualité du MODÈLE, elle, se mesure avec l'évaluation (python 01-llm-basics/trier_demande.py --eval).

Lancer depuis la racine du projet, venv activé :
    pytest 01-llm-basics -v
"""

import json
from datetime import date
from typing import get_args

import pytest
from pydantic import ValidationError

import trier_demande
from trier_demande import (
    EVAL_FILE,
    SERVICES,
    Categorie,
    Extraction,
    Tri,
    build_system_prompt,
    compare,
    final_urgency,
    find_missing_info,
)

LUNDI = date(2026, 12, 14)  # « aujourd'hui » dans les tests : toujours le même jour, résultats reproductibles


def make_extraction(**fields) -> Extraction:
    """Une extraction valide par défaut ; chaque test ne change que ce qui l'intéresse."""
    values = {"categorie": "conge", "urgence": "normale", "resume": "Congés de fin d'année"}
    values.update(fields)
    return Extraction(**values)


# --- Le schéma refuse ce qui est faux ---------------------------------------------------------------


def test_extraction_valide_convertit_les_dates():
    extraction = Extraction.model_validate_json(
        '{"categorie": "conge", "urgence": "normale", "resume": "Congés",'
        ' "date_debut": "2026-12-21", "date_fin": "2026-12-24"}'
    )
    assert extraction.date_debut == date(2026, 12, 21)


@pytest.mark.parametrize("categorie", ["congé", "urgent", "CONGE", ""])
def test_categorie_hors_liste_refusee(categorie):
    with pytest.raises(ValidationError):
        make_extraction(categorie=categorie)


def test_urgence_hors_liste_refusee():
    with pytest.raises(ValidationError):
        make_extraction(urgence="très haute")


def test_date_fin_avant_date_debut_refusee():
    with pytest.raises(ValidationError, match="date_fin est avant date_debut"):
        make_extraction(date_debut=date(2026, 12, 24), date_fin=date(2026, 12, 21))


def test_resume_trop_long_refuse():
    with pytest.raises(ValidationError):
        make_extraction(resume="x" * 151)


# --- Les règles du code -----------------------------------------------------------------------------


def test_chaque_categorie_a_un_service():
    # Si on ajoute une catégorie au schéma sans lui donner de service, ce test échoue tout de suite.
    assert set(get_args(Categorie)) == set(SERVICES)


def test_conge_sans_dates_demande_les_dates():
    assert find_missing_info(make_extraction()) == ("date de début", "date de fin")


def test_conge_complet_ne_manque_de_rien():
    extraction = make_extraction(date_debut=date(2026, 12, 21), date_fin=date(2026, 12, 24))
    assert find_missing_info(extraction) == ()


def test_question_sans_dates_ne_manque_de_rien():
    assert find_missing_info(make_extraction(categorie="question", urgence="basse")) == ()


def test_duree_bornes_comprises():
    extraction = make_extraction(date_debut=date(2026, 12, 21), date_fin=date(2026, 12, 24))
    tri = Tri(extraction=extraction, urgence="normale", service="RH", infos_manquantes=())
    assert tri.duree_jours == 4


def test_duree_inconnue_sans_dates():
    tri = Tri(extraction=make_extraction(), urgence="normale", service="RH", infos_manquantes=())
    assert tri.duree_jours is None


def test_prompt_contient_la_date_et_le_jour():
    assert "lundi 2026-12-14" in build_system_prompt(LUNDI)


@pytest.mark.parametrize(
    ("debut", "attendue"),
    [
        (date(2026, 12, 14), "haute"),  # aujourd'hui
        (date(2026, 12, 15), "haute"),  # demain
        (date(2026, 12, 16), "normale"),  # après-demain : on garde l'avis du LLM
        (date(2026, 12, 3), "normale"),  # date passée (erreur sur un jour écoulé) : pas urgent pour autant
        (None, "normale"),  # pas de date
    ],
)
def test_urgence_relevee_si_la_periode_commence_aujourd_hui_ou_demain(debut, attendue):
    assert final_urgency(make_extraction(urgence="normale", date_debut=debut), LUNDI) == attendue


def test_urgence_jamais_baissee_par_le_code():
    assert final_urgency(make_extraction(urgence="haute"), LUNDI) == "haute"


# --- trier_demande, avec un faux LLM ----------------------------------------------------------------


def test_trier_demande_sans_appel_api(monkeypatch):
    """On remplace ask_json par une fausse fonction : on teste l'assemblage, pas le modèle."""
    received = {}

    def fake_ask_json(messages, schema, *, provider):
        received["messages"] = messages
        return make_extraction(categorie="reclamation", urgence="haute", resume="Salaire non versé")

    # trier_demande a importé ask_json dans son propre espace de noms : c'est là qu'on le remplace.
    monkeypatch.setattr(trier_demande, "ask_json", fake_ask_json)
    tri = trier_demande.trier_demande("Mon salaire n'est pas arrivé.", today=LUNDI)

    assert tri.service == SERVICES["reclamation"]
    assert tri.urgence == "haute"
    assert tri.infos_manquantes == ()
    assert received["messages"][-1] == {"role": "user", "content": "Mon salaire n'est pas arrivé."}
    assert "2026-12-14" in received["messages"][0]["content"]


# --- L'évaluation elle-même -------------------------------------------------------------------------


def test_compare_ne_note_que_les_champs_attendus():
    values = make_extraction(date_debut=date(2026, 12, 21)).model_dump()
    results = compare({"categorie": "conge", "date_debut": "2026-12-21", "date_fin": "2026-12-24"}, values)
    assert results == {"categorie": True, "date_debut": True, "date_fin": False}


def test_l_evaluation_note_l_urgence_finale():
    # Le LLM dit "normale" pour demain, le code relève à "haute" : c'est l'urgence finale qui est notée.
    extraction = make_extraction(urgence="normale", date_debut=date(2026, 12, 15))
    tri = Tri(extraction=extraction, urgence=final_urgency(extraction, LUNDI), service="RH", infos_manquantes=())
    assert compare({"urgence": "haute"}, tri.values()) == {"urgence": True}


def test_jeu_evaluation_bien_forme():
    # Un attendu impossible (catégorie inconnue, faute de frappe dans un champ) fausserait tous les scores.
    data = json.loads(EVAL_FILE.read_text(encoding="utf-8"))
    date.fromisoformat(data["aujourd_hui"])
    for case in data["cas"]:
        assert set(case["attendu"]) <= set(Extraction.model_fields)
        assert case["attendu"]["categorie"] in SERVICES
