# Cadrage du parcours IA : discussion du 2026-12-08

> Compte rendu de la discussion de départ, avant le Module 1.
> Les décisions utiles pour la suite sont aussi reprises dans `context.claude`.

## 1. La demande

Se lancer dans l'IA (RAG, agents, n8n), maîtriser ces sujets efficacement, passer des certifications reconnues mondialement et réaliser des projets de bout en bout avec Claude.
Matériel : PC Windows i5 peu puissant, avec VS Code. Outils en ligne si besoin.

## 2. Les notions de base

- **Le moteur : un LLM appelé via une API** (Claude, GPT, Gemini…). On envoie du texte, il renvoie du texte ou du JSON. Tout le reste se construit autour.
- **RAG (Retrieval-Augmented Generation)** : le LLM répond à partir de nos documents.
  On découpe les documents en morceaux, on transforme chaque morceau en vecteur (embedding) et on les range dans une base vectorielle. À chaque question, on récupère les morceaux les plus proches et on les donne au LLM avec la question. Il répond en citant ses sources.
  Le plus dur : la qualité de la recherche (découpage, recherche hybride, reranking) et l'évaluation.
- **Agents** : on donne des outils au LLM (chercher en base, envoyer un email, appeler une API) et on le fait tourner en boucle : il réfléchit, agit, regarde le résultat, recommence.
  Le **MCP (Model Context Protocol)** est devenu le standard pour brancher des outils sur un agent.
  Les vrais sujets : contrôle des coûts, boucles infinies, sécurité (prompt injection).
- **n8n** : automatisation visuelle par blocs (déclencheurs, Gmail, WhatsApp, Sheets, bases de données…), avec des blocs « AI Agent » et « Vector Store » prêts à l'emploi.
  Complémentaire de Python : n8n pour relier les outils et prototyper vite, le code pour le contrôle fin.

**À retenir :** une démo qui marche, c'est facile. Ce que les recruteurs et les clients paient, c'est la fiabilité : évaluation, coûts maîtrisés, sécurité.

## 3. Le profil (réponses aux questions de Claude)

| Question       | Réponse |
|----------------|---------|
| Niveau         | Intermédiaire partout (Python, JavaScript, API REST, JSON) |
| Temps          | Tout le temps nécessaire. Pas d'échéance, mais il ne faut pas que ça traîne |
| Objectif       | Décrocher un poste et monter en compétences : « le dev seul ne suffit plus » |
| RAM            | 8 Go. Docker tourne parfois, mais il fait trop ramer le PC |
| Budget         | 100 % gratuit jusqu'à la maîtrise ; ensuite, choisir quel examen payer |

## 4. Décisions prises

- **Cible : l'emploi.** Le portfolio pèse plus que les certifs : des repos GitHub propres, des démos qui tournent, et savoir expliquer ses choix en entretien. La certif sert surtout à passer le filtre des CV.
- **Méthode, pour chaque concept :** Claude explique, on code (seul ou ensemble), puis Claude pose 2 ou 3 questions type entretien pour vérifier que c'est compris.
- **Pas de Docker, pas de modèles en local.** On appelle des API, le i5 suffit.
  - n8n tourne sans Docker avec Node.js (version 20.19 à 24.x) : `npx n8n`, puis http://localhost:5678.
  - Quand Docker Desktop ne sert pas, le quitter complètement et désactiver son démarrage automatique : même au repos, il bloque de la RAM (processus `vmmem` de WSL2).
- **Premier RAG sans base vectorielle**, avec quelques lignes de numpy. ChromaDB (léger) ensuite.
- **LLM gratuits :**
  - **Gemini (Google AI Studio)** : offre gratuite sans date de fin, mais limitée à 5 à 15 requêtes par minute selon le modèle. Google peut utiliser ce qui est envoyé en gratuit pour améliorer ses produits, donc **jamais de données confidentielles**. Tontuma Bot utilisera des documents administratifs publics.
  - **Groq** en secours : pas de carte bancaire à l'inscription ; un dépassement de quota donne une erreur 429, pas une facture.
  - Un `llm_client.py` permet de changer de fournisseur en modifiant une seule ligne (bon sujet d'entretien).

## 5. Certifications

État vérifié le 2026-12-08. Ce domaine bouge vite : **revérifier avant de s'inscrire.**

Il n'existe pas de « certif IA mondiale » unique. Les employeurs reconnaissent surtout les certifs des clouds.

| Éditeur | Certification | Ce qu'il faut savoir |
|---------|---------------|----------------------|
| Microsoft | **AI-103** : Azure AI App and Agent Developer Associate | Succède à l'AI-102, retirée le 30 juin 2026. Colle exactement à « apps + agents » |
| Microsoft | **AI-901** | Bases ; remplace l'AI-900 |
| AWS | **AIF-C01** : AI Practitioner | Bases de l'IA et des outils IA d'AWS |
| AWS | **AIP-C01** : Generative AI Developer – Professional | Bêta en novembre 2025, version standard en mars 2026. Exigeante : AWS conseille d'avoir déjà l'AIF-C01 ou une certif associate |
| Google | **Generative AI Leader** | Orientée business, non technique. 90 minutes, 99 $ |
| Databricks | **GenAI Engineer Associate** | Solide, mais liée à l'écosystème Databricks |
| n8n | Pas d'examen officiel | Repoussé à fin 2026. Les cours de la n8n Academy sont gratuits, avec un certificat de complétion à partir de 70 % (preuve de suivi, pas une certification) |
| Anthropic | Certifs Claude | Réservées pour l'instant aux salariés des entreprises du Claude Partner Network |

**Certificats gratuits en chemin** (à montrer sur LinkedIn avant l'examen payant) :
- certificats de complétion de la n8n Academy ;
- cours Agents de Hugging Face : certification gratuite, il faut au moins 30 % au benchmark pour le certificat final.

**Recommandation :**
- Idéalement, une certif de base rapide (AI-901 ou AIF-C01) pour une première victoire, puis une certif sérieuse sur un seul cloud.
- Pour l'examen payant, Claude penche pour l'**AI-103**.
- Pour trancher le moment venu : regarder une dizaine d'offres « AI Engineer » ou « LLM Engineer » sur le marché visé et compter combien demandent Azure et combien demandent AWS.

## 6. Les projets de bout en bout

1. **Agent n8n de traitement des demandes** : il reçoit des messages (email, Telegram ou WhatsApp), les classe, extrait les infos, met à jour une base et prévient la bonne personne. Peut se brancher sur Leave Workflow.
2. **Moteur RAG de Tontuma Bot** : assistant sur les démarches administratives. En Python, avec réponses sourcées, évaluation de la qualité et petite API déployée.
3. **Agent multi-outils avec un serveur MCP** : on expose une API (la sienne, ou SunuOps si c'est pertinent) et on construit l'agent qui s'en sert, avec garde-fous et logs.

Chaque projet suit le même chemin : specs → code expliqué → tests → déploiement → README pour le portfolio.
Au démarrage de chaque projet, on crée son propre fichier `context.claude`.

## 7. Feuille de route

Environ 12 semaines à 25-30 h par semaine. Plan validé par l'utilisateur le 2026-12-08.

| Quand          | Module               | Livrables |
|----------------|----------------------|-----------|
| Jours 1-2      | 0. Setup             | Environnement prêt, repo GitHub, `context.claude` |
| Semaine 1      | 1. LLM via API       | `llm_client.py` (Gemini et Groq interchangeables), sorties JSON validées, gestion des erreurs 429 |
| Semaines 2-3   | 2. n8n               | Projet 1 (agent de traitement des demandes) + certificats n8n Academy |
| Semaines 4-6   | 3. RAG               | Projet 2 : moteur RAG de Tontuma Bot (sans framework, puis ChromaDB, puis API FastAPI déployée, avec évaluation) |
| Semaines 7-9   | 4. Agents + MCP      | Projet 3 : agent multi-outils avec serveur MCP + certificat Hugging Face |
| Semaines 10-12 | 5. Certification     | Parcours gratuit Microsoft Learn pour l'AI-103 et examens blancs, puis choix de l'examen à payer |

## 8. Module 0 : où on en est

Fait le 2026-12-08 :
- [x] Outils déjà installés et aux bonnes versions : Python 3.12.2, Node 22.20.0, npm 10.9.3, Git 2.45.2, VS Code 1.111, winget.
  Le lanceur `py` n'est pas installé : utiliser `python`.
- [x] Dossier du projet, les 4 dossiers de modules, `git init`, environnement virtuel `.venv`.
- [x] Extensions VS Code : Python (avec Pylance) et Jupyter.
- [x] Fichiers de base : `.gitignore`, `.env.example`, `requirements.txt`, `README.md`, `context.claude`.

Reste à faire :
- [x] Recréer le `.venv` dans `C:\xampp\htdocs\MesProjets\ai-journey`, l'emplacement définitif du projet.
- [x] Activer le venv et vérifier que `sys.prefix` pointe vers `ai-journey\.venv`.
  Si Windows affiche « running scripts is disabled on this system », s'arrêter et en parler avant de changer quoi que ce soit.
- [x] Créer les comptes : Google AI Studio (clé Gemini), Groq (clé API), Hugging Face (compte seul ; token au Module 4), n8n Academy.
  C'est l'utilisateur qui se connecte : Claude ne tape ni mot de passe ni code de vérification.
- [x] `copy .env.example .env`, puis coller les clés dans `.env` depuis VS Code. Jamais de clé dans le chat.
- [x] Tester n8n : `npx n8n`, puis ouvrir http://localhost:5678.
- [x] Premier push sur le repo GitHub : https://github.com/LamineOzilJr/ai-journey-skills

## 9. Questions ouvertes

- Que fait SunuOps ? À préciser pour savoir s'il peut servir d'API au Projet 3.
- Comment le Projet 1 se branche sur Leave Workflow : à voir au Module 2.
