# Module 1 : LLM via API

Objectif : appeler un LLM depuis Python de façon fiable, avec deux fournisseurs interchangeables
(Gemini et Groq), des sorties JSON validées et une bonne gestion des erreurs 429.

## Étapes

| # | Étape                         | Fichier                     | Notions                                                       | Statut   |
|---|-------------------------------|-----------------------------|---------------------------------------------------------------|----------|
| 1 | Premier appel Gemini          | `01_premier_appel.py`       | requête HTTP, tokens, réflexion (thinking), raison d'arrêt    | terminé  |
| 2 | Même appel avec Groq          | `02_premier_appel_groq.py`  | format `messages` (system / user / assistant), API type OpenAI | terminé  |
| 3 | Paramètres et prompts         | `03_parametres.py`          | temperature, max tokens, prompt système, few-shot, historique | terminé  |
| 4 | Client unique                 | `llm_client.py`             | abstraction : changer de fournisseur = 1 ligne                | terminé  |
| 5 | Erreurs et 429                | `llm_client.py`             | retry, backoff exponentiel, erreurs à ne pas réessayer         | à faire  |
| 6 | JSON structuré                | `06_json_structure.py`      | Pydantic, schéma de sortie, validation, nouvelle tentative    | à faire  |
| 7 | Mini-projet : tri de demandes | `trier_demande.py` + tests  | classer et extraire (préparation du Projet 1), tests unitaires | à faire  |

## Lancer

Depuis la racine du projet, venv activé :

```powershell
pip install -r requirements.txt
python 01-llm-basics/01_premier_appel.py
```

## Ce que j'ai appris

### Étape 1 : premier appel
- Un appel à un LLM est une requête HTTP ; le SDK ne fait que l'emballer. Le modèle n'a aucune mémoire entre deux appels.
- Tout se compte en tokens : entrée, réponse et réflexion. Même question, mesuré le 2026-12-09 :

  | Modèle                  | Tokens réponse | Tokens réflexion | Total | Durée  |
  |-------------------------|---------------:|-----------------:|------:|-------:|
  | `gemini-3.5-flash-lite` | 109            | 0                | 131   | 2,7 s  |
  | `gemini-3.5-flash`      | 110            | 636              | 768   | 26 s   |

  Pour une tâche simple, un modèle qui réfléchit coûte environ 6 fois plus de tokens et 10 fois plus de temps : on choisit le modèle selon la tâche.
- On vérifie la raison d'arrêt avant d'utiliser la réponse : `MAX_TOKENS` = réponse coupée, `SAFETY` = réponse bloquée.
- On fixe une version précise du modèle. Un modèle listé n'est pas forcément utilisable (`gemini-2.5-flash` renvoie 404 aux nouveaux comptes).
- Erreur 4xx = la requête est à corriger, réessayer ne sert à rien ; erreur 5xx (503) = problème passager du serveur, on peut réessayer.

### Étape 2 : le même appel avec Groq
- Le format `messages` d'OpenAI est devenu le standard : une liste de messages avec un rôle (`system` = consignes,
  `user` = l'utilisateur, `assistant` = les réponses précédentes du modèle). Le même code marche chez plusieurs
  fournisseurs en changeant l'adresse du serveur, la clé et le nom du modèle.
- Groq est très rapide : 0,7 s contre 2,7 s chez Gemini pour la même question.
- Les fournisseurs ne comptent pas les tokens de la même façon : Groq met la réflexion dans `completion_tokens`,
  Gemini la compte à part. Pour comparer, on calcule la réponse visible : 114 tokens chez Groq, 109 chez Gemini.
  Il faudra normaliser ces chiffres à un seul endroit (`llm_client.py`, étape 4).
- Il y a des tokens d'entrée cachés : `gpt-oss` ajoute environ 70 tokens à chaque appel (son gabarit de conversation),
  et le prompt système en ajoute encore (91 → 117 tokens).

### Étape 3 : paramètres et prompts
- **temperature** (mesuré le 2026-12-11, `gpt-oss-20b`, « un nom pour une app de congés ») :
  à 0, trois fois « CongéMètre » ; à 1.5, « CongéZen », « Vacancia », « Congéscope ».
  Temperature basse = le modèle prend le token le plus probable (presque déterministe, pas garanti à 100 %) ;
  haute = plus de variété, mais plus de risques d'erreur. Basse pour classer, extraire, produire du JSON ;
  plus haute pour trouver des idées ou rédiger.
- **max_completion_tokens** (même jour, même modèle) :

  | Limite | Raison d'arrêt | Tokens de sortie | dont réflexion | Réponse        |
  |-------:|----------------|-----------------:|---------------:|----------------|
  | 40     | `length`       | 40               | 38             | vide (`''`)    |
  | 400    | `stop`         | 363              | 263            | complète       |

  La réflexion passe en premier et consomme le budget : avec une limite trop basse, on paie des tokens pour une
  réponse vide. Aucune exception n'est levée, donc il faut toujours vérifier la raison d'arrêt
  (`length` chez Groq = `MAX_TOKENS` chez Gemini). Avec un modèle qui réfléchit : limite large,
  ou réflexion réduite (`reasoning_effort` chez Groq).
- **prompt système** : même question (« C'est quoi une API ? »), deux consignes.
  « Enfant de 8 ans » → comparaison avec un restaurant, 2 phrases, tutoiement.
  « Uniquement un objet JSON » → JSON brut, sans balises ni phrase autour, et un ton technique de dictionnaire.
  Le prompt système change le format mais aussi le registre. Un format demandé dans le prompt n'est pas garanti :
  en production, on valide (Pydantic), on réessaie, et on utilise le mode JSON du fournisseur quand il existe (étape 6).
- **few-shot** : consigne « congé, réclamation, question » (avec accents), exemples qui répondent `conge`
  et `reclamation` (sans accents) :

  | Demande                                    | Zero-shot     | Few-shot      |
  |--------------------------------------------|---------------|---------------|
  | « À quelle heure ouvre la cantine ? »       | `question`    | `question`    |
  | « Je souhaite prendre mon vendredi 20 »     | `congé`       | `conge`       |
  | « Mon solde affiche 5 jours au lieu de 12 » | `réclamation` | `réclamation` |

  Les exemples (de faux messages `assistant`) pèsent plus que la consigne : le modèle a copié `conge`.
  Mais il n'a pas copié `reclamation` : le few-shot oriente la sortie, il ne la garantit pas. Pour que le code
  puisse comparer la catégorie, il faut une liste fermée de valeurs validée par le code (étape 6), et des
  exemples cohérents avec la consigne. Sur un cas simple, un modèle récent n'a pas besoin d'exemples.
- **historique** : sans l'historique, le modèle a oublié le nom du projet ; avec, il le retrouve.
  Au 1er appel, il affirmait pourtant « je garderai cette information en mémoire » : un LLM peut décrire avec
  assurance des capacités qu'il n'a pas. La mémoire d'un chatbot, c'est l'application qui renvoie tout
  l'historique à chaque appel : les tokens d'entrée grossissent à chaque tour (coût, limite de la fenêtre de contexte).

### Étape 4 : client unique
- `llm_client.py` cache les différences entre fournisseurs : place du prompt système, nom du rôle `assistant`
  (`model` chez Gemini), nom de la limite de tokens, comptage de la réflexion, noms des raisons d'arrêt.
  Le reste du projet appelle seulement `ask()` et reçoit toujours une `LLMResponse` avec les mêmes champs.
- Structure : une classe abstraite `LLMProvider` (le contrat) ; `complete()` contient la partie commune
  (validation, chronomètre), `_call()` la partie propre à chaque fournisseur. Ajouter un fournisseur =
  une classe + une ligne dans `PROVIDERS` ; changer celui de tout le projet = la ligne `DEFAULT_PROVIDER`.
- Même appel aux deux fournisseurs (mesuré le 2026-12-11, temperature 0, 2 phrases demandées) :

  | Fournisseur / modèle            | Limite | Arrêt    | Complète | Entrée | Réponse | Réflexion | Total | Durée  |
  |---------------------------------|-------:|----------|----------|-------:|--------:|----------:|------:|-------:|
  | gemini / gemini-3.5-flash-lite  | aucune | `stop`   | oui      | 27     | 51      | 0         | 78    | 4,5 s  |
  | groq / openai/gpt-oss-20b       | aucune | `stop`   | oui      | 98     | 50      | 180       | 328   | 0,9 s  |
  | gemini / gemini-3.5-flash-lite  | 40     | `length` | non      | 27     | 36      | 0         | 63    | 7,0 s  |
  | groq / openai/gpt-oss-20b       | 40     | `length` | non      | 98     | 2       | 38        | 138   | 0,7 s  |

- Grâce à la normalisation, les chiffres se comparent enfin : réponse visible presque identique (51 / 50),
  mais Groq paie environ 70 tokens d'entrée cachés (gabarit de `gpt-oss`) et 180 de réflexion.
- Avec 40 tokens, les deux sont détectés de la même façon (`length`, `is_complete` faux), avec le même code.
  Gemini renvoie un texte coupé en pleine phrase, Groq une réponse vide (la réflexion a mangé le budget).
  Les compteurs ne tombent pas pile sur la limite (36 chez Gemini, 2 tokens « visibles » mais aucun texte
  chez Groq) : pour savoir si une réponse est utilisable, on se fie à la raison d'arrêt, pas aux compteurs.
