# ai-journey

Mon parcours pour maîtriser l'IA appliquée : LLM, RAG, agents et automatisation avec n8n.

## Modules

| #  | Module      | Contenu                                                    |
|----|-------------|------------------------------------------------------------|
| 01 | LLM basics  | Appels API, prompts, sorties JSON validées                 |
| 02 | n8n         | Workflows d'automatisation et agent sans code              |
| 03 | RAG         | Recherche dans des documents : from scratch puis ChromaDB  |
| 04 | Agents      | Tool calling, serveur MCP, agent multi-outils              |

## Installation (Windows / PowerShell)

```powershell
git clone https://github.com/LamineOzilJr/ai-journey-skills.git
cd ai-journey-skills
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # puis remplir les clés API dans .env
```

## Stack

Python 3.12 · Gemini API · Groq · Pydantic · n8n · ChromaDB · FastAPI
