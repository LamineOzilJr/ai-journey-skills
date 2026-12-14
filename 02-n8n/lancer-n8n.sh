#!/usr/bin/env bash
# Lance n8n 3 (image Docker officielle) dans le Codespace.
# Usage, dans le Codespace, depuis la racine du dépôt : bash 02-n8n/lancer-n8n.sh
# Arrêt : Ctrl+C. Explications : 02-n8n/README.md, section « Lancer n8n ».
set -euo pipefail  # s'arrêter à la première erreur, refuser les variables non définies

N8N_VERSION='3.5.8'  # version figée exprès : même n8n à chaque lancement (voir l'incident du 2026-12-12)

# Données de n8n (compte, workflows, identifiants, exécutions) : dans le dépôt, mais ignorées par Git.
RACINE="$(cd "$(dirname "$0")/.." && pwd)"
DONNEES="$RACINE/.n8n-data"

# On crée le dossier nous-mêmes (utilisateur 1000, le même numéro que l'utilisateur « node » du conteneur n8n).
# Si Docker le créait, il appartiendrait à root et n8n ne pourrait pas y écrire.
mkdir -p "$DONNEES"

# -it : relié au terminal, Ctrl+C arrête n8n proprement.  --rm : le conteneur est jeté à l'arrêt (pas les données).
# -p 5678:5678 : le port 5678 du Codespace mène au port 5678 du conteneur.
# -v : le dossier des données du Codespace devient /home/node/.n8n dans le conteneur.
# N8N_INSECURE_DISABLE_FORM_HTML_SANDBOX : n8n 3 isole les pages de formulaire (CSP « sandbox », origine « null ») ;
#   le navigateur bloque alors leur envoi vers http://localhost (ERR_BLOCKED_BY_CLIENT). Acceptable ici : n8n n'est
#   joignable que par notre tunnel et on écrit nous-mêmes les formulaires. À retirer sur un serveur public.
docker run -it --rm --name n8n \
  -p 5678:5678 \
  -e GENERIC_TIMEZONE=Africa/Dakar \
  -e TZ=Africa/Dakar \
  -e N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS=true \
  -e N8N_INSECURE_DISABLE_FORM_HTML_SANDBOX=true \
  -v "$DONNEES:/home/node/.n8n" \
  "n8nio/n8n:$N8N_VERSION"
