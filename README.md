# Chatbot Platform 🏗️

Plateforme de chatbot RAG multi-tenant avec agents humains.

## Stack

| Composant | Technologie |
|-----------|------------|
| Backend | Python 3.12 + FastAPI |
| DB | PostgreSQL 16 |
| Cache/Queue | Redis 7 |
| Vector DB | Qdrant |
| LLM | OpenAI (GPT-4o-mini + text-embedding-3-small) |
| Frontend | Vanilla JS (widget + admin dashboard) |
| Workers | Celery |
| Reverse Proxy | Nginx |

## Architecture

```
Visiteur → Widget JS → /api/v1/chat/send
                          ↓
                    [FastAPI Backend]
                          ↓
              ┌───────────┼───────────┐
              ↓           ↓           ↓
         PostgreSQL    Qdrant      Redis/Celery
         (tenants,     (vectors,    (async doc
          users,       RAG search)  processing)
          convs)
                          ↓
                      OpenAI API
                   (embeddings + LLM)
```

```
Agent Dashboard → /api/v1/chat/conversations → Handoff bot→humain
```

## Déploiement rapide

```bash
# 1. Configurer les variables d'environnement
cp .env.example .env
# Éditer .env → mettre OPENAI_API_KEY et SECRET_KEY

# 2. Lancer avec Docker
cd docker
docker compose up -d

# 3. Initialiser les données
docker compose exec backend python scripts/setup.py

# 4. Accéder
# Admin  → http://localhost/admin
# API    → http://localhost:8000/api/health
```

## Widget Integration

Ajouter cette ligne sur n'importe quel site :

```html
<script src="http://localhost/widget/chat-widget.js"
        data-widget-key="VOTRE_CLE_WIDGET"
        data-language="fr">
</script>
```

## API Endpoints

### Auth
- `POST /api/v1/auth/login` — Login
- `POST /api/v1/auth/users` — Créer utilisateur
- `GET /api/v1/auth/users/me` — Profil courant

### Organisations
- `POST /api/v1/organizations` — Créer org
- `GET /api/v1/organizations` — Lister orgs
- `POST /api/v1/departments` — Créer département

### Knowledge Base
- `POST /api/v1/kb` — Créer KB
- `POST /api/v1/kb/{id}/documents` — Upload document
- `GET /api/v1/kb` — Lister KBs

### Chat
- `POST /api/v1/chat/send` — Message visiteur (RAG)
- `GET /api/v1/chat/conversations` — Liste conversations (agent)
- `POST /api/v1/chat/agent/reply` — Répondre (agent)
- `POST /api/v1/chat/agent/resolve` — Résoudre (agent)

### Widgets
- `POST /api/v1/widgets` — Créer widget
- `GET /api/v1/widgets` — Lister widgets
- `PATCH /api/v1/widgets/{id}` — Mettre à jour

## RBAC

| Rôle | Permissions |
|------|------------|
| super_admin | Tout |
| org_admin | Gérer son org, users, KBs, widgets |
| department_head | Gérer son département |
| agent | Répondre aux conversations |
| viewer | Lecture seule |

## Formats supportés (KB)

PDF, DOCX, XLSX, TXT, MD, CSV, JSON, HTML

## Licence

Propriétaire — Doucoure Oumar
