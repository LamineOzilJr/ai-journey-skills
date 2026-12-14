# Module 2 : n8n + Projet 1

Objectif : automatiser sans code avec n8n, puis construire le Projet 1, un agent qui reçoit des demandes,
les classe, extrait les informations, les enregistre et prévient la bonne personne.
Le tri des demandes vient du Module 1 (`01-llm-basics/trier_demande.py`) : mêmes catégories, mêmes règles.

## Étapes

**Partie A : apprendre n8n**

| #  | Étape                       | Livrable               | Notions                                                            | Statut   |
|----|-----------------------------|------------------------|--------------------------------------------------------------------|----------|
| 1  | Premiers pas                | `01_premiers_pas.json` | interface, nœuds, items, données JSON entre nœuds, expressions `{{ }}` | fait     |
| 2  | Déclencheurs et HTTP        | `02_declencheurs.json` | déclencheur manuel, planifié, Webhook, Form ; nœud HTTP Request    | en cours |
| 3  | Logique et transformation   | `03_logique.json`      | IF, Switch, Edit Fields, Merge, boucles, nœud Code (JavaScript)    | à faire  |
| 4  | Un LLM dans n8n             | `04_llm.json`          | identifiants Gemini, chaîne LLM, sortie structurée (JSON) validée  | à faire  |
| 5  | AI Agent                    | `05_agent.json`        | nœud AI Agent, outils, mémoire de conversation, limites            | à faire  |
| 6  | Erreurs et bonnes pratiques | `06_erreurs.json`      | workflow d'erreur, réessais, identifiants, sous-workflows          | à faire  |
| 7  | n8n Academy                 | certificats            | cours gratuits de la n8n Academy jusqu'aux certificats de complétion | à faire  |

**Partie B : Projet 1, agent de traitement des demandes** (étapes 8 à 14, détail dans le README racine)

## Où tourne n8n : dans un GitHub Codespace (depuis le 2026-12-14)

Le PC n'a plus de place : rien du cours ne s'installe dessus. n8n tourne sur une machine Linux louée
gratuitement par GitHub (un **Codespace** : 2 cœurs, 8 Go de RAM, créé à partir de notre dépôt).
Le PC ne sert qu'à ouvrir le navigateur et un terminal.

```
PC (navigateur + terminal)                      Codespace (Linux, dans le cloud)
http://localhost:5678  ──── tunnel « gh » ────>  port 5678 ──> conteneur Docker n8n 3.5.8
                                                                └─ données : .n8n-data/ (ignoré par Git)
```

- **Pourquoi Codespaces.** Gratuit sans carte bancaire : 120 heures-cœur par mois (= 60 heures sur une machine
  à 2 cœurs) et 15 Go-mois de stockage. Sans moyen de paiement enregistré, GitHub **bloque** quand le quota est
  épuisé, il ne facture pas. On garde la même machine pour Python aux Modules 3 et 4.
- **Pourquoi pas ailleurs** (vérifié le 2026-12-14) : n8n Cloud n'est gratuit que 14 jours ; Hugging Face
  demande maintenant un abonnement payant (PRO) pour créer un Space Docker ; Render et consorts n'ont que
  512 Mo de RAM gratuits, trop peu pour n8n.
- **Pourquoi Docker.** Depuis la version 3, n8n n'est plus distribué sur npm : uniquement en image Docker.
  Le Codespace a son propre Docker (fichier [`.devcontainer/devcontainer.json`](../.devcontainer/devcontainer.json)).
- **Le tunnel.** `gh codespace ports forward 5678:5678` relie le port 5678 du PC à celui du Codespace :
  pour le navigateur, n8n est sur `http://localhost:5678`, comme s'il tournait sur le PC. Les URL de test
  des Webhooks marchent donc aussi depuis le terminal du PC.

### Mise en place (une seule fois)

1. Le dépôt doit être à jour sur GitHub (commit + push) : le Codespace est créé à partir de GitHub.
2. Donner à `gh` (GitHub CLI, déjà sur le PC) le droit de gérer les Codespaces (le navigateur s'ouvre pour confirmer) :
   ```powershell
   gh auth refresh -h github.com -s codespace
   ```
3. Créer le Codespace (2 cœurs). La première fois, compter quelques minutes : Linux, Python, Docker, puis
   `pip install -r requirements.txt` :
   ```powershell
   gh codespace create -R LamineOzilJr/ai-journey-skills -b main -m basicLinux32gb
   ```

### À chaque séance

Terminal 1 (n8n) : se connecter au Codespace, récupérer les dernières modifications, lancer n8n.

```powershell
gh codespace ssh
```

Puis, dans le Codespace (Linux) :

```bash
cd /workspaces/ai-journey-skills && git pull && bash 02-n8n/lancer-n8n.sh
```

Le script [lancer-n8n.sh](lancer-n8n.sh) lance l'image officielle `n8nio/n8n:3.5.8` (version figée, voir
l'historique plus bas), fuseau `Africa/Dakar`, données dans `.n8n-data/`. Le premier lancement télécharge
l'image (environ 1 minute).

Terminal 2 (tunnel) : relier le port 5678 du PC à celui du Codespace, puis ouvrir http://localhost:5678.

```powershell
gh codespace ports forward 5678:5678
```

**Fin de séance** : Ctrl+C dans les deux terminaux (`exit` pour quitter le Codespace), puis **arrêter le
Codespace**, sinon il consomme des heures jusqu'à sa mise en veille automatique (30 minutes sans activité) :

```powershell
gh codespace stop
```

### Budget et limites

- **60 heures par mois** sur 2 cœurs. Suivi : github.com → Settings → Billing and licensing (ligne Codespaces).
- **Veille automatique** après 30 minutes sans activité, durée maximale 12 heures d'affilée.
- **Pas de webhook public** pendant la Partie A : n8n n'est joignable que par le tunnel. Pour le Projet 1
  (Telegram, email), on rendra le port public au besoin (`gh codespace ports visibility 5678:public`).
- **Un Codespace inutilisé 30 jours est supprimé**, avec `.n8n-data/` (compte n8n, identifiants, exécutions).
  Les workflows exportés en `.json` dans le dépôt restent : ce sont eux qui font foi. Les clés API se
  ressaisissent dans les identifiants de n8n.

### Importer et exporter un workflow

- **Importer** : *Create workflow*, puis le menu `...` en haut à droite → *Import from File...* → choisir le
  `.json` sur le PC (dossier `02-n8n/`). Autre façon : copier tout le contenu du fichier et le coller avec
  Ctrl+V sur un canevas vide.
- **Exporter** après une modification : menu `...` → *Download*, puis remplacer le fichier dans `02-n8n/`.
  Un export ne contient jamais les secrets des identifiants (clés API) : seulement leur nom.

## Ce qui change avec n8n 3 (et ce qui reste de n8n 2)

| Changement | Conséquence pour le programme |
|------------|-------------------------------|
| Installation par Docker uniquement (plus de `npx n8n`) | n8n tourne dans un conteneur, lancé par `lancer-n8n.sh` |
| Nœuds supprimés : Function, Function Item, Item Lists, Cron, Interval, Read/Write Binary File, Read PDF, ancien OpenAI, AI Agent v1… | On utilise leurs remplaçants : Code, Schedule Trigger, Read/Write Files, Extract from File, AI Agent actuel |
| Les tâches du nœud Code s'arrêtent après 60 s (300 s avant) | Un code long doit être découpé ; on ne fait pas d'attente dans un nœud Code |
| Onglet *Ask AI* du nœud Code retiré, *Import from URL* retiré de l'éditeur | On écrit le code nous-mêmes ; on importe par fichier ou copier-coller |
| Bouton **Publish / Unpublish** (depuis n8n 2) | Étape 2 : un Webhook ou un déclencheur planifié ne tourne « pour de vrai » qu'une fois le workflow publié |
| Nœud Code dans un processus séparé (*task runner*), sans accès aux variables d'environnement (depuis n8n 2) | Les clés API vont dans les **identifiants** (credentials) de n8n, jamais dans le code ; JavaScript seulement |
| Read/Write Files limité à `~/.n8n-files`, Execute Command désactivé (depuis n8n 2) | On ne lit pas de fichiers du système depuis n8n sans le décider |

Les workflows de l'étape 1 n'utilisent aucun nœud supprimé : ils s'importent tels quels dans n8n 3.

## Incident du 2026-12-14 : le Codespace démarre sous Alpine

Symptôme : `gh codespace ssh` affiche `Welcome to Alpine!` au lieu de notre Linux Python. Quand la construction
de `.devcontainer` échoue, GitHub démarre un **conteneur de secours** (Alpine) pour qu'on puisse réparer.
La cause est dans `/workspaces/.codespaces/.persistedshare/creation.log` :
`The 'moby' option is not supported on debian 'trixie'`. L'image `python:3.12` est passée à Debian 13
(« trixie »), où le module Docker ne peut plus installer Moby, son choix par défaut.
Correctif : `"moby": false` dans `devcontainer.json` (Docker officiel à la place), puis recréer le Codespace.
À retenir : une image sans version précise (`python:3.12`) peut changer de système sous nos pieds, comme
`npx n8n` sans version le 2026-12-12.

## Incident du 2026-12-14 : « Problem submitting response » sur le formulaire

Deux causes, l'une après l'autre :

1. **Adresse de test qui n'écoute plus.** `/form-test/demande` n'accepte qu'un envoi, peu après le clic sur ▶
   (environ 2 minutes). Après, n8n répond `The requested webhook "demande" is not registered`. Une page déjà
   ouverte renvoie toujours à l'adresse d'où elle vient : un vieil onglet de test échoue même après Publish.
2. **Envoi bloqué par le navigateur, même en production.** n8n 3 sert la page du formulaire avec l'en-tête
   `Content-Security-Policy: sandbox` (sans `allow-same-origin`) : la page perd son origine et devient « null ».
   Son envoi (`fetch` POST vers `http://localhost:5678/form/demande`) part donc d'une origine inconnue vers
   l'ordinateur local, et le navigateur le bloque avant qu'il n'atteigne n8n : console
   `POST ... net::ERR_BLOCKED_BY_CLIENT`, puis `TypeError: Failed to fetch`. Rien dans les logs de n8n.
   Diagnostic : le même envoi fait avec `curl` (sans navigateur) répond `{"status":200}` et l'exécution est
   conforme ; seul le navigateur bloque.
   Correctif : `N8N_INSECURE_DISABLE_FORM_HTML_SANDBOX=true` dans `lancer-n8n.sh` (réglage prévu par n8n).
   La page garde l'origine `http://localhost:5678` et l'envoi redevient une requête vers sa propre origine.

Le compromis de sécurité : l'isolation protège n8n contre un formulaire piégé (du HTML qui lirait la session
de l'éditeur, servie par la même origine). Ici, n8n n'est joignable que par notre tunnel et on écrit nous-mêmes
nos formulaires : on peut s'en passer. Sur un n8n public (Projet 1 en ligne), on garde l'isolation : servi sur
une adresse publique en HTTPS, le formulaire n'envoie plus vers `localhost` (à vérifier à ce moment-là).

## Historique : n8n sur le PC (du 2026-12-09 au 2026-12-12)

n8n tournait sur le PC par `npx n8n` sous Node, puis tout a été supprimé pour libérer le disque.
Ce qu'on en garde :

- **Figer les versions.** Le 2026-12-12, `npx n8n` sans version a cassé du jour au lendemain : npm a pris
  la plus récente version compatible avec notre Node (1.123.107), qui dépendait d'un paquet jamais publié
  (`ETARGET`). Une dépendance non figée peut casser sans qu'on ait rien changé. D'où `N8N_VERSION='3.5.8'`
  dans le script : on change de version volontairement, en modifiant ce numéro.
- **Une contrainte `engines` ne garantit pas tout.** n8n 2 acceptait Node 26, mais sous Windows le module
  compilé du nœud Kafka n'avait pas de binaire pour Node 26 (ABI 147) : l'installation demandait les outils de
  compilation C++. Il fallait Node 24. Avec Docker, ce problème disparaît : l'image contient déjà le bon Node.
- **Ne pas interrompre une installation.** Un Ctrl+C pendant `npx` laissait un cache à moitié extrait et n8n
  plantait au lancement suivant (`Cannot find module './toFinite'`).
- **Migration de base à sens unique.** n8n 2 migrait la base SQLite de n8n 1 sans retour possible : avant
  une montée de version majeure, on sauvegarde les données.

## Ce que j'ai appris

### Étape 1 : premiers pas

Testé le 2026-12-12 sur n8n 2.49.9 : exécution réussie, toutes les valeurs conformes à l'attendu.

| Nœud                | Items (entrée → sortie) | Résultat |
|---------------------|-------------------------|----------|
| Demandes d'exemple  | 1 → 3                   | 3 demandes fictives (Awa, Moussa, Fatou) |
| Ajouter des champs  | 3 → 3                   | 7 champs calculés par item, ex. Awa : 59 caractères, 11 mots, `parle_de_conge: true`, « lundi 14 décembre » |
| Résumé du lot       | 3 → 1                   | `nb_demandes: 3`, `nb_parlent_de_conge: 1`, `plus_longue: "Demande n°1 de Awa"` |

Ce que j'ai appris :
- **Un workflow est une chaîne de montage.** Chaque nœud reçoit une liste d'items (des objets JSON), fait son
  travail et renvoie une liste. Le chiffre sur la flèche = le nombre d'items qui passent.
- **Deux sortes de nœuds** : ceux qui travaillent item par item (« Ajouter des champs » : 3 → 3, chaque demande
  est enrichie) et ceux qui regroupent (« Résumé du lot » : 3 → 1, un bilan du lot).
- **Les expressions `{{ }}`** sont du JavaScript calculé pour chaque item ; `$json` = l'item en cours.
- **Les règles écrites à la main sont fragiles** : Fatou a 9 « mots » parce que `split(' ')` compte le « ? »
  (espace avant le point d'interrogation en français). Pour comprendre un texte, le Projet 1 utilisera le LLM ;
  les règles en code restent bien pour compter, formater, router.
- **Le fuseau horaire compte** : `traite_le` est sorti en `-05:00` (New York, valeur par défaut de n8n).
  Corrigé au lancement avec `GENERIC_TIMEZONE=Africa/Dakar` ; sinon un envoi prévu à 8 h partirait à 13 h.
- **Déboguer = ouvrir l'exécution** : l'onglet *Executions* garde, pour chaque nœud, ce qu'il a reçu et renvoyé.

### Étape 2 : déclencheurs et HTTP (à tester)

Workflow [`02_declencheurs.json`](02_declencheurs.json) : quatre déclencheurs, un format commun, un appel d'API.

```
Test manuel        → Depuis le test        ┐
Formulaire         → Depuis le formulaire  ├→ Format commun → Jours fériés (API) → Réponse
Webhook            → Depuis le webhook     │   (+ recu_le,      (GET date.nager.at,   (1 item : la demande
Chaque lundi à 8 h → Depuis le planning    ┘    annee)           1 item par férié)     + prochains fériés)
```

Notions :
- **Un déclencheur = une porte d'entrée.** Un workflow peut en avoir plusieurs ; chaque exécution part d'un
  seul. Manuel pour tester, Form pour un humain, Webhook pour un autre programme, Schedule pour l'heure fixe.
- **Webhook = une URL qui attend des requêtes HTTP.** Un autre programme envoie du JSON en POST ; n8n le range
  dans `$json.body` (avec aussi `headers`, `query`, `params`). En mode *When Last Node Finishes*, l'appelant
  reçoit en réponse la sortie du dernier nœud.
- **Format commun** : chaque canal a sa forme de données ; on la traduit tout de suite en
  `{ source, auteur, texte }`. La suite du workflow ne dépend plus du canal : ajouter un canal (email,
  Telegram) = ajouter un déclencheur et un nœud « Depuis ... ». C'est l'étape 9 du Projet 1.
- **HTTP Request** tourne une fois par item reçu ; une réponse en tableau JSON devient N items.
- **`$('Nom du nœud')`** lit la sortie d'un nœud précédent, pas seulement celle du nœud juste avant.
- **Test ou production** : en test, l'URL contient `-test` et n'écoute qu'une fois par clic ; en production
  (après **Publish**), elle écoute en permanence et le planning se déclenche tout seul.

Tests à faire (n8n lancé, tunnel ouvert, workflow importé) :

1. **Test manuel** : bouton ▶ de « Test manuel ».
2. **Webhook** : bouton ▶ de « Webhook » (n8n attend une requête), puis dans un terminal du PC :
   ```powershell
   Invoke-RestMethod -Method Post -Uri http://localhost:5678/webhook-test/demandes -ContentType 'application/json; charset=utf-8' -Body (@{ auteur = 'Moussa'; texte = "Mon salaire de novembre n'a toujours pas été versé." } | ConvertTo-Json)
   ```
3. **Formulaire** : bouton ▶ de « Formulaire », puis remplir la page qui s'ouvre (`/form-test/demande`).
4. **Planning** : bouton ▶ de « Chaque lundi à 8 h » (on n'attend pas lundi).
5. **Production** : **Publish**, puis relancer la commande du point 2 avec `/webhook/` au lieu de
   `/webhook-test/`, sans cliquer sur ▶. Puis **Unpublish** (sinon le planning tourne chaque lundi).

Attendu (exécutions du 2026-12-14 au 2026-12-24) :

| Nœud               | Items (entrée → sortie) | Résultat attendu |
|--------------------|-------------------------|------------------|
| Depuis ...         | 1 → 1                   | `source` = `test manuel`, `formulaire`, `webhook` ou `planning` selon le déclencheur |
| Format commun      | 1 → 1                   | + `recu_le` (heure de Dakar, `+00:00`), `annee: 2026` |
| Jours fériés (API) | 1 → 9                   | 9 jours fériés 2026 du Sénégal selon l'API (1er janvier … 25 décembre) |
| Réponse            | 9 → 1                   | `nb_jours_feries_api: 9`, `prochains_jours_feries: ["2026-12-25 : Christmas Day"]` |

Au point 2, le terminal affiche directement cette réponse (`source: webhook`, `auteur: Moussa`, ...).

À observer : l'API ne connaît que 9 jours fériés et **aucune fête musulmane** (Korité, Tabaski, Tamkharit,
Maouloud) ni le Magal, alors qu'ils sont fériés au Sénégal. Une API externe peut être incomplète : on vérifie
ses données avant de s'y fier (pour le Projet 1, il faudra notre propre liste).
