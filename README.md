# hospital-management
application web légère, FHIR-native et multi-établissements, permettant de suivre en temps réel la disponibilité des ressources critiques d'un hôpital, tout en restant nativement interopérable avec tout SIH tiers (OpenMRS, Bahmni, Odoo, etc.) sans couplage direct.

Documentation : [guide d'utilisation](docs/Guide%20d'Utilisation.md) · [comprendre l'interopérabilité](docs/Comprendre%20l'Interoperabilite%20en%20Sante.md) · [interopérabilité FHIR & OpenHIM](docs/Interoperabilite%20FHIR%20et%20OpenHIM.md) · [fiche d'architecture](docs/Architecture%20et%20d'Exigences%20Techniques.md) · [phases du projet](docs/Phases.md)

## Structure du dépôt

| Dossier | Contenu |
|---|---|
| `backend/` | API FastAPI (Python 3.13, géré avec `uv`) |
| `frontend/` | Interface React + Vite + TypeScript (Phase 3) |
| `simulator/` | Simulateur de SIH tiers (Phase 4) |
| `infra/` | Configuration des services Docker (Postgres, OpenHIM) |

## Démarrage rapide

**Prérequis** : Docker + Docker Compose, [`uv`](https://docs.astral.sh/uv/), Node.js (npm).

```bash
cp .env.example .env          # puis remplacer les valeurs « change-me »
./dev.sh                      # démarre Docker, migrations Alembic, FastAPI (:8000) et Vite (:5173)
```

Options utiles :

```bash
ADMIN_PASSWORD="<mot-de-passe>" ./dev.sh # 1er démarrage avec création du PLATFORM_ADMIN
./dev.sh --no-docker                     # relance uniquement FastAPI + Vite
./dev.sh --stop                          # arrête les conteneurs Docker
```

| Service | URL | Notes |
|---|---|---|
| Frontend React (Vite) | http://localhost:5173 | Point d'entrée utilisateur |
| Backend FastAPI (Swagger) | http://localhost:8000/docs | API REST `/api/v1/*` + WebSocket `/ws/{org_id}` |
| HAPI FHIR (R4) | http://localhost:8080/fhir/metadata | Interface web : http://localhost:8080/ |
| OpenHIM Console | http://localhost:9000 | `root@openhim.org` / `openhim-password` (à changer à la 1re connexion) |
| OpenHIM API | https://localhost:8081 | Certificat auto-signé : ouvrir https://localhost:8081/heartbeat et l'accepter **avant** d'utiliser la console |
| OpenHIM Router | http://localhost:5001 · https://localhost:5000 | Point d'entrée des systèmes tiers (Phase 4) |
| PostgreSQL | localhost:5432 | Bases `app_db` (application) et `hapi_db` (HAPI FHIR) |

> Le script `infra/postgres/init/01-create-databases.sh` ne s'exécute qu'à la création du volume.
> Pour repartir de zéro : `docker compose down -v`.

## Développement backend

```bash
cd backend
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy .
```

## Développement frontend

```bash
cd frontend
cp .env.example .env
npm install
npm run dev          # http://localhost:5173
npm run lint && npm run build
```

## Interopérabilité OpenHIM & Simulateur (Phase 4)

```bash
# Provisionner OpenHIM (Clients + Channels) et les Subscriptions HAPI FHIR
# (renseigner OPENHIM_ROOT_PASSWORD dans .env si le mot de passe console a été changé)
cd backend && uv run python -m app.cli.setup_interop

# Alternative : exporter un JSON importable dans OpenHIM Console (Export/Import)
cd backend && uv run python -m app.cli.setup_interop --export-openhim /tmp/openhim-import.json

# Tester le flux entrant (SIH tiers -> OpenHIM -> HAPI -> Webhook -> React WebSocket)
cd simulator
uv run python -m sim.cli orgs
uv run python -m sim.cli beds --org-id 1001
uv run python -m sim.cli set-bed --bed-id <bed_id> --status FREE

# Consulter les événements sortants reçus par le simulateur (React -> HAPI -> OpenHIM -> Simulateur)
uv run python -m sim.cli events
```

## Qualité (pre-commit)

```bash
uv tool install pre-commit && uv tool install detect-secrets
pre-commit install
pre-commit run --all-files
```

Hooks : `ruff` (lint + format), `mypy` (strict, backend), `detect-secrets` (baseline `.secrets.baseline`), hygiène des fichiers.
