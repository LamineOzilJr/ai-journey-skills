# Module 2 : n8n + Projet 1

Objectif : automatiser sans code avec n8n, puis construire le Projet 1, un agent qui reçoit des demandes,
les classe, extrait les informations, les enregistre et prévient la bonne personne.
Le tri des demandes vient du Module 1 (`01-llm-basics/trier_demande.py`) : mêmes catégories, mêmes règles.

## Étapes

**Partie A : apprendre n8n**

| #  | Étape                       | Livrable               | Notions                                                            | Statut   |
|----|-----------------------------|------------------------|--------------------------------------------------------------------|----------|
| 1  | Premiers pas                | `01_premiers_pas.json` | interface, nœuds, items, données JSON entre nœuds, expressions `{{ }}` | en cours |
| 2  | Déclencheurs et HTTP        | `02_declencheurs.json` | déclencheur manuel, planifié, Webhook, Form ; nœud HTTP Request    | à faire  |
| 3  | Logique et transformation   | `03_logique.json`      | IF, Switch, Edit Fields, Merge, boucles, nœud Code (JavaScript)    | à faire  |
| 4  | Un LLM dans n8n             | `04_llm.json`          | identifiants Gemini, chaîne LLM, sortie structurée (JSON) validée  | à faire  |
| 5  | AI Agent                    | `05_agent.json`        | nœud AI Agent, outils, mémoire de conversation, limites            | à faire  |
| 6  | Erreurs et bonnes pratiques | `06_erreurs.json`      | workflow d'erreur, réessais, identifiants, sous-workflows          | à faire  |
| 7  | n8n Academy                 | certificats            | cours gratuits de la n8n Academy jusqu'aux certificats de complétion | à faire  |

**Partie B : Projet 1, agent de traitement des demandes** (étapes 8 à 14, détail dans le README racine)

## Lancer n8n et importer un workflow

Dans un terminal (pas besoin du venv Python) :

```powershell
npx n8n
```

Puis ouvrir http://localhost:5678. Les données de n8n (workflows, identifiants, exécutions) sont stockées
dans `C:\Users\Lamzo\.n8n`, hors du dépôt. **Le dépôt garde les workflows exportés en `.json`** : c'est eux
qui font foi et qui se versionnent.

- **Importer** : *Create workflow*, puis le menu `...` en haut à droite → *Import from File...* → choisir le `.json`.
  (Autre façon : copier tout le contenu du fichier et le coller avec Ctrl+V sur un canevas vide.)
- **Exporter** après une modification : menu `...` → *Download*, puis remplacer le fichier dans `02-n8n/`.
  Un export ne contient jamais les secrets des identifiants (clés API) : seulement leur nom.
- **Arrêter n8n** : Ctrl+C dans son terminal.

## Ce que j'ai appris

### Étape 1 : premiers pas
*(à compléter après le test)*
