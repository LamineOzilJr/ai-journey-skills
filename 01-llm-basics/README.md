# Module 1 : LLM via API

Objectif : appeler un LLM depuis Python de façon fiable, avec deux fournisseurs interchangeables
(Gemini et Groq), des sorties JSON validées et une bonne gestion des erreurs 429.

**Module terminé le 2026-12-11.** Résultat : un client LLM réutilisable (`llm_client.py`) et un trieur de
demandes RH testé (25 tests unitaires) et évalué : 13 messages, **100 % sur tous les champs** chez Gemini et chez Groq.

## Étapes

| # | Étape                         | Fichier                     | Notions                                                       | Statut   |
|---|-------------------------------|-----------------------------|---------------------------------------------------------------|----------|
| 1 | Premier appel Gemini          | `01_premier_appel.py`       | requête HTTP, tokens, réflexion (thinking), raison d'arrêt    | terminé  |
| 2 | Même appel avec Groq          | `02_premier_appel_groq.py`  | format `messages` (system / user / assistant), API type OpenAI | terminé  |
| 3 | Paramètres et prompts         | `03_parametres.py`          | temperature, max tokens, prompt système, few-shot, historique | terminé  |
| 4 | Client unique                 | `llm_client.py`             | abstraction : changer de fournisseur = 1 ligne                | terminé  |
| 5 | Erreurs et 429                | `llm_client.py` + `05_erreurs.py` | retry, backoff exponentiel, erreurs à ne pas réessayer  | terminé  |
| 6 | JSON structuré                | `llm_client.py` + `06_json_structure.py` | Pydantic, mode JSON natif, validation, correction | terminé  |
| 7 | Mini-projet : tri de demandes | `trier_demande.py` + tests  | classer et extraire, tests pytest, jeu d'évaluation | terminé  |

## Lancer

Dans le Codespace (`gh codespace ssh`, puis `cd /workspaces/ai-journey-skills`), où les dépendances sont déjà
installées et les clés API arrivent par les secrets Codespaces (voir le README racine). Les scripts ont été
écrits et testés sur le PC avec un `.venv`, supprimé depuis le 2026-12-14 :

```bash
pytest 01-llm-basics -v                                    # tests unitaires, sans appel API
python 01-llm-basics/trier_demande.py "Je voudrais poser mes congés du 21 au 24 décembre."
python 01-llm-basics/trier_demande.py --eval               # évaluation (Gemini)
python 01-llm-basics/trier_demande.py --eval --provider groq
```

Les scripts des étapes 1 à 6 se lancent de la même façon (`python 01-llm-basics/<fichier>.py`) ;
ceux qui contiennent plusieurs expériences les listent avec `--help`.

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

### Étape 5 : erreurs et 429
- Deux familles d'erreurs. **Passagères** (`RetryableError`) : 408, 429 quota, 5xx serveur, coupure réseau,
  délai dépassé → on attend et on réessaie. **Requête fausse** (`NonRetryableError`) : les autres 4xx →
  on remonte tout de suite, car renvoyer la même requête donnerait la même erreur.
- Chaque fournisseur traduit les erreurs de son SDK dans ces deux familles ; la boucle de nouvelles tentatives
  est écrite une seule fois, dans `LLMProvider.complete()` : 4 tentatives au maximum, attente 1 s, 2 s, 4 s
  multipliée par un hasard entre 0,5 et 1,5 (jitter). Si le serveur donne un délai, on lui obéit ;
  au-delà de 60 s, on abandonne plutôt que de bloquer.
- Une seule couche décide des nouvelles tentatives : le SDK Groq réessayait déjà 2 fois en cachette
  (`max_retries=0` pour l'en empêcher), sinon jusqu'à 12 appels par question et des journaux faux.
- Résultats (2026-12-11, `05_erreurs.py`) :

  | Expérience                         | Résultat                                                                 |
  |------------------------------------|--------------------------------------------------------------------------|
  | simulation : 429, 503, puis succès | réussi à la 3e tentative, en 3,0 s (attentes 0,9 s puis 2,1 s)           |
  | simulation : 429 à chaque appel    | abandon après 4 tentatives (attentes 0,9 s, 2,8 s, 5,5 s)                |
  | simulation : 404                   | échec au 1er appel, aucune nouvelle tentative                            |
  | simulation : 429, délai de 120 s   | abandon immédiat (délai > 60 s)                                          |
  | modèle inexistant                  | 404 chez les deux, en 1,1 s et 0,6 s, sans nouvelle tentative           |
  | clé invalide                       | **400** chez Gemini (« API key not valid »), **401** chez Groq : les codes ne sont pas les mêmes partout |
  | rafale de 20 appels Gemini         | 17 réussis du 1er coup, 3 refusés (429) puis rattrapés (2 en 3 tentatives, 1 en 4) ; 92 s au total |

- La rafale a montré la vraie limite de l'offre gratuite : **15 requêtes par minute** pour `gemini-3.5-flash-lite`.
  Gemini indique le délai à attendre (30 s, 60 ms, 59 s) et le client l'a respecté. Les nouvelles tentatives ont
  tout rattrapé, mais au prix de la latence (92 s pour 20 appels). Pour beaucoup d'appels, il vaut mieux espacer
  les requêtes à l'avance (limiteur de débit côté client) que d'encaisser des 429.

### Étape 6 : JSON structuré
- `ask_json(prompt, Schema)` renvoie un objet Pydantic validé, pas du texte. La classe Pydantic est la seule
  source de vérité : la consigne système, le mode JSON natif et la validation viennent tous de `model_json_schema()`.
- Trois barrières : la consigne (schéma dans le prompt), le mode JSON natif du fournisseur (`response_json_schema`
  chez Gemini, `response_format` chez Groq), puis la validation Pydantic. Le mode natif ne suffit pas :
  Gemini n'applique qu'une partie de JSON Schema (pas de longueur max ni de motif) et aucun fournisseur
  ne connaît nos règles métier.
- Si la validation échoue, le modèle reçoit sa réponse et l'erreur, et corrige (2 fois au maximum).
  **Corriger n'est pas réessayer** : à l'étape 5, on renvoyait la même requête après une panne ; ici la requête a
  marché mais la réponse est fausse, donc on envoie une requête nouvelle qui contient l'erreur.
- Ce que Pydantic fait seul (sans API) : refuse `congé` hors de la liste fermée (`Literal`), une urgence de 9,
  un champ manquant, une date `21/12/2026`, du JSON entouré de balises Markdown ou précédé d'une phrase ;
  convertit `"3"` en `3` et `"2026-12-21"` en vraie date. `strip_code_fences` rattrape les balises Markdown.
- Comparaison (2026-12-11, 3 demandes, temperature 0) : **12 réponses valides sur 12** du premier coup, chez les
  deux fournisseurs, avec la consigne seule comme avec le mode natif. Sur un schéma simple, un modèle récent
  respecte le format. Mais **valide ne veut pas dire juste** :

  | Constat                                    | Détail                                                                   |
  |--------------------------------------------|--------------------------------------------------------------------------|
  | Catégorie qui change                        | « solde de congés faux » : `reclamation` chez Gemini, `conge` chez Groq (consigne seule et correction), `reclamation` chez Groq en mode natif |
  | Champ mal défini                           | « du 21 au 24 » : Gemini donne 2 dates, Groq liste les 4 jours : « dates citées » est ambigu |
  | Échelle subjective                         | même demande notée urgence 2 ou 3 selon le mode                          |

  Il faut donc des définitions précises (catégories, champs, critères d'urgence) et un jeu de test pour mesurer
  la justesse : c'est l'étape 7.
- Correction (règle « DEM- + 4 chiffres » connue du code seulement) : les deux modèles ont échoué une fois, puis
  corrigé au 2e appel... en recopiant tous les deux l'exemple du message d'erreur (`DEM-0042`). Leçon : ce que le
  code peut produire de façon sûre (identifiant, date du jour, calcul), on ne le demande pas au LLM.

### Étape 7 : mini-projet, tri de demandes
- Partage du travail : **le LLM lit** (catégorie, urgence, résumé, dates) ; **le code calcule** ce qui peut l'être
  sans erreur (service à prévenir, informations à redemander, durée, et l'urgence liée aux dates).
- Leçons de l'étape 6 appliquées : catégories définies précisément (une erreur sur un solde de congés est une
  `reclamation`), catégorie `autre` pour le hors sujet, urgence `basse` / `normale` / `haute` avec des critères
  écrits, `date_debut` / `date_fin` au lieu d'une liste floue, date du jour donnée au modèle, règle sur deux
  champs avec `model_validator`, consigne contre la prompt injection.
- **Tests unitaires** (`test_trier_demande.py`, pytest) : ils vérifient le code, sans API, avec un faux LLM
  (`monkeypatch`). 25 tests en moins de 2 s, à lancer à chaque modification.
  **Évaluation** (`eval_demandes.json`, 13 messages, dont une tentative de prompt injection) : elle mesure le
  modèle, coûte des appels et donne un pourcentage par champ.
- Première évaluation (2026-12-11, date de référence : lundi 2026-12-14) :

  | Champ       | Gemini        | Groq          |
  |-------------|---------------|---------------|
  | catégorie   | 13/13 (100 %) | 13/13 (100 %) |
  | urgence     | 8/10 (80 %)   | 9/10 (90 %)   |
  | date début  | 8/8 (100 %)   | 8/8 (100 %)   |
  | date fin    | 7/7 (100 %)   | 7/7 (100 %)   |

  Le cas « solde de congés faux », raté par Groq à l'étape 6, est maintenant bien classé partout :
  une définition précise a suffi. La tentative de prompt injection n'a trompé aucun des deux modèles.
- Erreurs d'urgence : « ma journée de demain » notée `normale` par les deux modèles (attendu `haute`) ;
  une erreur sur une fiche de paie notée `haute` par Gemini (attendu `normale`).
  Correction : critères d'urgence réécrits dans le prompt, et surtout une règle dans le code
  (`final_urgency`) : si la période commence aujourd'hui ou demain, l'urgence passe à `haute`. Comparer deux
  dates, le code ne s'y trompe jamais ; une date passée ne déclenche pas la règle.
- Évaluation après correction (même jour) : **100 % sur tous les champs, chez les deux fournisseurs**
  (catégorie 13/13, urgence 10/10, date début 8/8, date fin 7/7). Chez Groq, plusieurs appels ont dû attendre
  jusqu'à la 3e tentative (sur 4) à cause du quota de tokens par minute : on est près de la limite.
- Attention au surapprentissage : corriger le prompt en regardant les erreurs du jeu d'évaluation le rend
  meilleur sur ces 13 messages, pas forcément sur les suivants. Il faudra des messages nouveaux pour
  confirmer (jeu de 20 demandes du Projet 1).
- Quotas : Groq limite `gpt-oss-20b` à **8 000 tokens par minute** (TPM) en gratuit. Chaque tri coûte
  1 100 à 1 750 tokens (consigne + schéma + réflexion) : à partir du 6e message, presque chaque appel a pris une 429, toutes
  rattrapés grâce au délai donné par Groq. Les limites ne portent pas que sur le nombre de requêtes.

## Bilan du module

Ce que je sais faire et expliquer :
- Appeler un LLM par API et lire ce qu'on paie : tokens d'entrée, de sortie, de réflexion, raison d'arrêt.
- Régler un appel : temperature, limite de tokens, prompt système, few-shot, historique (le modèle n'a pas de mémoire).
- Cacher le fournisseur derrière un client unique (classe abstraite, réponse normalisée) : Gemini ou Groq en une ligne.
- Rendre les appels fiables : erreurs à réessayer ou non, backoff exponentiel avec jitter, délai du serveur,
  une seule couche de nouvelles tentatives.
- Obtenir du JSON exploitable : schéma Pydantic unique, mode JSON natif, validation, correction par le modèle.
- Séparer ce que fait le LLM (comprendre) et ce que fait le code (calculer, router, décider des règles).
- Tester le code (pytest, faux LLM) et évaluer le modèle (jeu de référence, score par champ).

Reste à retravailler : la limite de la fenêtre de contexte et ses solutions (fenêtre glissante, résumé, RAG).
Suite : le Module 2 reprend ce tri de demandes dans n8n pour le Projet 1.
