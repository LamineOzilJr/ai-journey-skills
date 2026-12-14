# ai-journey

Mon parcours pour maîtriser l'IA appliquée : LLM, RAG, agents et automatisation avec n8n.
Objectif : un poste d'AI / LLM Engineer, avec 3 projets portfolio de bout en bout et une certification cloud.

## Environnement : tout dans le cloud, rien sur le PC

Depuis le 2026-12-14, rien du cours ne s'installe sur le PC (disque presque plein). Le code s'exécute dans un
**GitHub Codespace** : une machine Linux gratuite (2 cœurs, 8 Go de RAM) créée à partir de ce dépôt, avec
Python 3.12, Docker et les dépendances de `requirements.txt` (configuration : [`.devcontainer/`](.devcontainer/)).
Le PC garde seulement le dépôt (des fichiers texte), le navigateur et `gh` (GitHub CLI).

```powershell
gh auth refresh -h github.com -s codespace                                         # une fois : droit de gérer les Codespaces
gh codespace create -R LamineOzilJr/ai-journey-skills -b main -m basicLinux32gb    # une fois : créer la machine
gh codespace ssh                                                                   # à chaque séance : s'y connecter
gh codespace stop                                                                  # en fin de séance : l'arrêter
```

- Quota gratuit : 60 heures par mois sur 2 cœurs, 15 Go-mois de stockage ; sans moyen de paiement, GitHub
  bloque au lieu de facturer. Toujours arrêter le Codespace en fin de séance.
- n8n : lancement et tunnel vers `http://localhost:5678` dans [02-n8n/README.md](02-n8n/README.md).
- Clés API pour Python (Modules 3 et 4) : en **secrets Codespaces** (github.com → Settings → Codespaces →
  Secrets, accès limité à ce dépôt : `GEMINI_API_KEY`, `GROQ_API_KEY`). Le Codespace les reçoit en variables
  d'environnement, que `llm_client.py` lit déjà (`os.getenv`). Le fichier `.env` n'est jamais envoyé sur GitHub.

## Stack

Python 3.12 · Gemini API · Groq · Pydantic · n8n 3 (Docker) · numpy · ChromaDB · FastAPI · MCP

Contraintes du parcours : PC Windows i5 avec 8 Go de RAM et peu d'espace disque, donc **aucune installation
locale** (tout tourne dans un Codespace) et aucun modèle exécuté en local ; 100 % gratuit (offres gratuites de
Gemini, Groq et GitHub Codespaces) ; aucune donnée personnelle envoyée aux API gratuites.

## Méthode

Pour chaque étape : je reçois l'étape complète (code et explications), je la lance et je teste,
on corrige ce qui ne va pas, puis on passe à la suivante. Ce que j'ai appris va dans le README du module.

Chaque projet suit le même chemin : specs → code → tests → déploiement → README portfolio,
avec son propre fichier `context.claude`.

## Programme

Environ 12 semaines à 25-30 h par semaine.

| #  | Module                                   | Quand          | Livrables                                                       | Statut   |
|----|------------------------------------------|----------------|-----------------------------------------------------------------|----------|
| 00 | Setup                                    | Jours 1-2      | Environnement, comptes et clés API, repo GitHub                 | terminé  |
| 01 | LLM via API                              | Semaine 1      | `llm_client.py` (Gemini et Groq), JSON validé, gestion des 429  | terminé  |
| 02 | n8n + Projet 1                           | Semaines 2-3   | Agent de traitement des demandes + certificats n8n Academy      | en cours |
| 03 | RAG + Projet 2 (Tontuma Bot)             | Semaines 4-6   | RAG from scratch → ChromaDB → API FastAPI déployée et évaluée   | à faire  |
| 04 | Agents + MCP + Projet 3                  | Semaines 7-9   | Agent multi-outils avec serveur MCP + certificat Hugging Face   | à faire  |
| 05 | Certification                            | Semaines 10-12 | Préparation AI-103 (ou AWS), examens blancs, passage de l'examen | à faire  |

### Module 0 : Setup

| # | Étape                 | Contenu                                                                        |
|---|-----------------------|--------------------------------------------------------------------------------|
| 1 | Outils                | Git, VS Code, GitHub CLI sur le PC ; Python 3.12 et Docker dans un GitHub Codespace (`.devcontainer/`) |
| 2 | Projet                | Dossiers des modules, `git init`, environnement virtuel `.venv`, fichiers de base |
| 3 | Comptes et clés       | Google AI Studio, Groq, Hugging Face, n8n Academy ; clés dans `.env`, testées   |
| 4 | n8n                   | n8n 3.5.8 (image Docker figée) dans le Codespace, `bash 02-n8n/lancer-n8n.sh`, sur http://localhost:5678 par le tunnel `gh` |
| 5 | GitHub                | Premier commit et push sur le dépôt                                             |

### Module 1 : LLM via API

Dossier [`01-llm-basics/`](01-llm-basics/) : appeler un LLM depuis Python de façon fiable, avec deux fournisseurs
interchangeables, des sorties JSON validées et une bonne gestion des erreurs.

| # | Étape                         | Fichier                     | Notions                                                        |
|---|-------------------------------|-----------------------------|----------------------------------------------------------------|
| 1 | Premier appel Gemini          | `01_premier_appel.py`       | requête HTTP, tokens, réflexion (thinking), raison d'arrêt     |
| 2 | Même appel avec Groq          | `02_premier_appel_groq.py`  | format `messages` (system / user / assistant), API type OpenAI |
| 3 | Paramètres et prompts         | `03_parametres.py`          | temperature, max tokens, prompt système, few-shot, historique  |
| 4 | Client unique                 | `llm_client.py`             | abstraction : changer de fournisseur = 1 ligne, chiffres normalisés |
| 5 | Erreurs et 429                | `llm_client.py` + `05_erreurs.py` | retry, backoff exponentiel, erreurs à ne pas réessayer   |
| 6 | JSON structuré                | `llm_client.py` + `06_json_structure.py` | Pydantic, mode JSON natif, validation, correction par le modèle |
| 7 | Mini-projet : tri de demandes | `trier_demande.py` + tests  | classer et extraire (préparation du Projet 1), tests pytest, jeu d'évaluation |

### Module 2 : n8n + Projet 1

Dossier `02-n8n/` : automatiser sans code, puis construire un agent qui traite des demandes de bout en bout.
Les workflows sont exportés en `.json` dans le dépôt.

**Partie A : apprendre n8n**

| #  | Étape                       | Livrable                     | Notions                                                            |
|----|-----------------------------|------------------------------|--------------------------------------------------------------------|
| 1  | Premiers pas                | `01_premiers_pas.json`       | interface, nœuds, items, données JSON entre nœuds, expressions `{{ }}` |
| 2  | Déclencheurs et HTTP        | `02_declencheurs.json`       | déclencheur manuel, planifié, Webhook, Form ; nœud HTTP Request vers une API |
| 3  | Logique et transformation   | `03_logique.json`            | IF, Switch, Edit Fields, Merge, boucles, nœud Code (JavaScript)    |
| 4  | Un LLM dans n8n             | `04_llm.json`                | identifiants Gemini, chaîne LLM, sortie structurée (JSON) validée  |
| 5  | AI Agent                    | `05_agent.json`              | nœud AI Agent, outils, mémoire de conversation, limites            |
| 6  | Erreurs et bonnes pratiques | `06_erreurs.json`            | workflow d'erreur, réessais, identifiants, sous-workflows          |
| 7  | n8n Academy                 | certificats                  | cours gratuits de la n8n Academy jusqu'aux certificats de complétion |

**Partie B : Projet 1, agent de traitement des demandes**

L'agent reçoit des messages, les classe, extrait les informations, met à jour une base et prévient la bonne personne.

| #  | Étape                       | Livrable                          | Notions                                                       |
|----|-----------------------------|-----------------------------------|---------------------------------------------------------------|
| 8  | Specs                       | `projet-1/context.claude`, specs  | canaux, catégories, champs à extraire, qui prévenir, branchement possible sur Leave Workflow |
| 9  | Réception des demandes      | workflow de réception             | formulaire n8n puis email (Gmail ou IMAP), format commun d'une demande |
| 10 | Classer et extraire         | nœuds LLM                         | réutilise le tri du Module 1, liste fermée de catégories, JSON validé |
| 11 | Stockage                    | table de suivi                    | Google Sheets ou table n8n, statut de chaque demande          |
| 12 | Notification                | envoi au bon destinataire         | email ou Telegram selon la catégorie, message généré          |
| 13 | Fiabilité et tests          | jeu de 20 demandes de test        | erreurs, cas ambigus, journal, mesure du taux de bon classement |
| 14 | Livraison                   | export `.json`, README portfolio  | captures, courte démo vidéo, choix techniques expliqués        |

### Module 3 : RAG + Projet 2 (Tontuma Bot)

Dossier `03-rag/` : faire répondre un LLM à partir de nos documents, en citant ses sources.
On code tout à la main une fois avant d'utiliser une base vectorielle.

**Partie A : RAG from scratch**

| # | Étape                    | Fichier                    | Notions                                                          |
|---|--------------------------|----------------------------|------------------------------------------------------------------|
| 1 | Embeddings               | `01_embeddings.py`         | texte → vecteur (`gemini-embedding-001`), similarité cosinus avec numpy |
| 2 | Recherche sémantique     | `02_recherche.py`          | indexer des textes, chercher les k plus proches, limites du mot-clé |
| 3 | Découpage des documents  | `03_decoupage.py`          | lire un PDF, découper par taille avec chevauchement ou par paragraphe |
| 4 | Premier RAG complet      | `04_rag_from_scratch.py`   | question → morceaux pertinents → prompt avec contexte → réponse sourcée |

**Partie B : base vectorielle et qualité**

| # | Étape                    | Fichier                    | Notions                                                          |
|---|--------------------------|----------------------------|------------------------------------------------------------------|
| 5 | ChromaDB                 | `05_chromadb.py`           | collection persistante, métadonnées (source, page), filtres      |
| 6 | Meilleure recherche      | `06_recherche_avancee.py`  | recherche hybride (BM25 + vecteurs), reranking, réécriture de la question |
| 7 | Évaluation               | `07_evaluation.py`         | jeu de questions de référence, taux de bons morceaux trouvés, fidélité de la réponse, LLM juge |

**Partie C : Projet 2, Tontuma Bot**

Assistant sur les démarches administratives, construit uniquement sur des documents publics.

| #  | Étape                       | Livrable                          | Notions                                                       |
|----|-----------------------------|-----------------------------------|---------------------------------------------------------------|
| 8  | Specs et documents          | `context.claude` du projet, corpus | choix des démarches, collecte de documents administratifs publics |
| 9  | Ingestion                   | `ingestion.py`                    | PDF/HTML → morceaux → ChromaDB, relancer sans doublons        |
| 10 | Réponses                    | `rag.py`                          | citations, « je ne sais pas » sans source, prompt injection cachée dans un document |
| 11 | API                         | `api.py` + tests                  | FastAPI, endpoint `/ask`, schémas Pydantic, tests avec pytest |
| 12 | Évaluation du bot           | rapport d'évaluation              | 30 questions de référence, résultats chiffrés dans le README  |
| 13 | Déploiement                 | URL publique                      | hébergement gratuit (Render ou Hugging Face Spaces), secrets, quotas |
| 14 | Livraison                   | README portfolio                  | schéma d'architecture, démo, limites et améliorations         |

### Module 4 : Agents + MCP + Projet 3

Dossier `04-agents/` : donner des outils à un LLM et le faire travailler en boucle, sans perdre le contrôle
(coût, boucles infinies, sécurité).

**Partie A : agents from scratch**

| # | Étape                    | Fichier                    | Notions                                                          |
|---|--------------------------|----------------------------|------------------------------------------------------------------|
| 1 | Tool calling             | `01_tool_calling.py`       | décrire un outil (schéma JSON), le modèle demande l'appel, on exécute, on renvoie le résultat |
| 2 | Boucle d'agent           | `02_boucle_agent.py`       | réfléchir → agir → observer, condition d'arrêt, nombre maximal de tours |
| 3 | Plusieurs outils         | `03_agent_outils.py`       | choix entre outils, mémoire, journal de chaque appel, coût par tâche |
| 4 | Garde-fous               | `04_garde_fous.py`         | validation des arguments, actions qui demandent confirmation, prompt injection |

**Partie B : MCP et frameworks**

| # | Étape                    | Fichier                    | Notions                                                          |
|---|--------------------------|----------------------------|------------------------------------------------------------------|
| 5 | Serveur MCP              | `05_serveur_mcp.py`        | protocole MCP (outils, ressources, prompts), SDK Python, test avec MCP Inspector |
| 6 | Client MCP               | `06_client_mcp.py`         | notre agent utilise les outils d'un serveur MCP ; branchement sur Claude |
| 7 | Un framework             | `07_framework.py`          | la même boucle avec un framework (smolagents ou LangGraph), comparaison |
| 8 | Cours Agents Hugging Face | certificat                | cours gratuit, unité finale évaluée sur un benchmark (au moins 30 %) |

**Partie C : Projet 3, agent multi-outils avec un serveur MCP**

| #  | Étape                       | Livrable                          | Notions                                                       |
|----|-----------------------------|-----------------------------------|---------------------------------------------------------------|
| 9  | Specs                       | `context.claude` du projet        | quelle API exposer (la mienne ou SunuOps), tâches visées      |
| 10 | Serveur MCP de l'API        | `serveur_mcp/`                    | outils, validation des entrées, authentification, erreurs     |
| 11 | Agent                       | `agent/`                          | boucle, mémoire, limites de coût et de tours, logs            |
| 12 | Tests et évaluation         | scénarios de test                 | taux de tâches réussies, cas d'erreur, tentatives d'injection |
| 13 | Livraison                   | démo + README portfolio           | schéma, choix techniques, coûts mesurés                       |

### Module 5 : Certification

| # | Étape                    | Contenu                                                                          |
|---|--------------------------|----------------------------------------------------------------------------------|
| 1 | Choisir le cloud         | compter dans une dizaine d'offres AI / LLM Engineer celles qui demandent Azure ou AWS |
| 2 | Vérifier l'examen        | état à jour de l'AI-103 (ou de l'AIP-C01 chez AWS), domaines évalués, prix       |
| 3 | Parcours de formation    | parcours gratuit Microsoft Learn (ou AWS Skill Builder), domaine par domaine     |
| 4 | Pratique                 | exercices guidés sur le cloud choisi, reliés aux projets déjà faits              |
| 5 | Examens blancs           | évaluations d'entraînement gratuites, fiches de révision sur les points faibles  |
| 6 | Option : certif de base  | AI-901 ou AIF-C01 pour une première victoire rapide                              |
| 7 | Examen                   | inscription et passage                                                           |
| 8 | Portfolio final          | README des 3 projets, certificats sur LinkedIn, CV mis à jour                    |
