# AGENT.md — Instructions Techniques Backend (`hms-backend`)

Ce document résume les règles d'architecture et les conventions de développement du backend FastAPI.

## 1. Séparation stricte des données

- **PostgreSQL (`app_db`, SQLAlchemy 2.0 async + Alembic)** : uniquement les données applicatives non-cliniques (`users`, `refresh_tokens`, `alert_rules`, `in_app_notifications`, `audit_logs`). Aucune donnée clinique n'est dupliquée dans PostgreSQL.
- **HAPI FHIR R4** : source de vérité unique pour les ressources cliniques :
  - `Organization` (établissements / tenants)
  - `Location` (services `physicalType=wa`, lits `physicalType=bd`, liés par `partOf`)
  - `Device` (équipements d'oxygène : concentrateurs, bouteilles, respirateurs)
  - `BiologicallyDerivedProduct` (poches/lots de sang)
  - `SupplyRequest` / `SupplyDelivery` (réservations et mouvements)

## 2. Confinement FHIR (`fhir.resources.R4B`)

- Importer exclusivement depuis `fhir.resources.R4B.*` (jamais `fhir.resources.*` qui correspond à R5).
- Confiner tous les modèles et appels FHIR dans `app/fhir/` (`client.py` + `mappers/`).
- L'API REST (`/api/v1/*`) expose uniquement des **DTO métier** (`app/schemas/`) ; aucune ressource FHIR brute n'est retournée au frontend.

## 3. Multi-tenant, RBAC & Anti-boucle

- **Isolation multi-tenant** : chaque utilisateur d'établissement est lié à `organization_fhir_id`. `PLATFORM_ADMIN` cible un établissement via le header HTTP `X-Organization-Id`.
- **Rôles RBAC** : `PLATFORM_ADMIN`, `HOSPITAL_ADMIN`, `STAFF_MANAGER`, `EXTERNAL_READER`.
- **Cloisonnement FHIR** :
  - `Location` : filtré par `organization=Organization/{id}`, puis trié côté backend sur `physicalType` (`wa` vs `bd`, absent en recherche R4).
  - `Device` : champ `Device.owner = Organization/{id}`, recherché en FHIR R4 via `?organization=Organization/{id}`.
  - `BiologicallyDerivedProduct` et `SupplyRequest`/`SupplyDelivery` : tagués via `meta.tag` (`system="urn:hms:tenant"`, `code="Organization/{id}"`) et filtrés via `?_tag=urn:hms:tenant|Organization/{id}`.
- **Anti-boucle** : chaque écriture vers HAPI FHIR injecte `meta.source = "urn:app:clinical-manager"`. Le webhook FHIR ignore les événements portant cette source.

## 4. Conventions de code & Qualité

- **Python 3.13** géré par **`uv`** (`cd backend && uv run ...`).
- **Typage strict** : `uv run mypy .` (`strict = true`).
- **Lint & Format** : `uv run ruff check . && uv run ruff format --check .` (règles `E, F, I, UP, B, SIM, ASYNC, S`).
  - FastAPI : utiliser `Annotated[Type, Depends(...)]` (respect de la règle `B008`).
  - Sécurité : utiliser `hmac.compare_digest` pour les secrets ; éviter les faux positifs `detect-secrets`.
- **Tests** :
  - `uv run pytest` exécute les tests unitaires rapides (SQLite async in-memory + `respx`).
  - `uv run pytest -m integration` exécute les tests d'intégration contre Docker (Postgres + HAPI FHIR).
