## **Phase 1 : Initialisation du Monorepo et Socle Docker** ✅ Terminée

*Objectif : Avoir HAPI FHIR et OpenHIM fonctionnels avant d'écrire la moindre ligne de code métier.*

> **Réalisé :** Python 3.13 fixé via `uv` ; `pre-commit` et `detect-secrets` installés via `uv tool install` ; mypy exécuté en hook *local* (accès aux dépendances du backend) ; ports : HAPI `8080`, API OpenHIM `8081` (HTTPS auto-signé), Console `9000`, Router `5000`/`5001`, Postgres `5432`. Voir le README pour le démarrage.

1. **Créer l'arborescence Git** : Initialise le dépôt avec les dossiers `/backend`, `/frontend`, `/simulator`, `/infra`, un `.gitignore` strict (excluant `.env`, `__pycache__`, `node_modules`) et un `.env.example`.  
2. **Initialiser Python avec `uv` et `pre-commit`** :  
   * Dans `/backend`, lance `uv init`, ajoute les dépendances de base (`fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `psycopg`, `httpx`, `pydantic-settings`, `pyjwt`, `pwdlib[argon2]`) et les outils de dev (`ruff`, `mypy`, `pytest`).  
   * Configure `.pre-commit-config.yaml` à la racine avec `ruff`, `mypy` et `detect-secrets`, puis active-le (`pre-commit install`).  
3. **Monter l'infrastructure de base (`docker-compose.yml`)** :  
   * Configure les conteneurs : `postgres` (2 bases : une pour l'app, une pour HAPI), `hapi-fhir` (R4 avec `hapi.fhir.subscription.resthook_enabled=true`), `mongodb`, `openhim-core`, `openhim-console`.  
   * Démarre la stack et vérifie que l'interface HAPI (`http://localhost:8080/fhir/metadata`) et la console OpenHIM (`http://localhost:9000`, après acceptation du certificat de `https://localhost:8081`) répondent.

## **Phase 2 : Développement du Backend**

1. **Préparer le contexte pour Antigravity** : Crée un fichier d'instructions (ex. `AGENT.md` ou `ARCHITECTURE.md`) à la racine de `/backend` résumant la fiche technique : séparation stricte Postgres (auth/alertes) vs HAPI FHIR (ressources cliniques), typage strict, `uv`, isolation multi-tenant via `organization_fhir_id`, `fhir.resources.R4B` confiné au client FHIR et DTO métier exposés par l'API.  
2. **Itération 1  Socle API, Base Postgres & Auth** : Demande à Antigravity de générer :  
   * La configuration SQLAlchemy 2.0 async \+ Alembic.  
   * Les modèles `User`, `AlertRule`, `InAppNotification`, `AuditLog`.  
   * Les routes `/auth/login`, `/auth/refresh`, `/auth/me` (JWT) et la dépendance FastAPI de contrôle des rôles (`RBAC`) et du tenant (`organization_fhir_id`).  
   * *Validation :* Lancer `pytest` et tester le login via `/docs`.  
3. **Itération 2  Client HAPI FHIR & CRUD Ressources** : Demande à Antigravity d'ajouter la dépendance `fhir.resources`, de créer un service `fhir_client.py` (basé sur `httpx.AsyncClient`, manipulant des modèles `fhir.resources.R4B`), une couche **mappers** FHIR ↔ DTO métier (`BedOut`, `OxygenDeviceOut`, `BloodProductOut`…) et les endpoints métier :  
   * `/api/v1/beds` (mappe vers `Location` avec `physicalType=bd` ; filtrage **côté backend**, R4 n'ayant pas de paramètre de recherche `physical-type`).  
   * `/api/v1/oxygen` (mappe vers `Device`).  
   * `/api/v1/blood` (mappe vers `BiologicallyDerivedProduct`).  
   * Chaque requête vers HAPI doit injecter automatiquement le filtre de l'établissement (`organization_fhir_id`) et le tag `meta.source = "urn:app:clinical-manager"`.  
4. **Itération 3  Temps réel (WebSockets), Webhooks & Alertes** : Demande à Antigravity d'ajouter :  
   * Un gestionnaire WebSocket (`/ws/{organization_id}`) authentifié par JWT.  
   * Un endpoint webhook interne (`POST /api/v1/webhooks/fhir`) que HAPI FHIR appellera lors d'une modification.  
   * La logique anti-boucle (ignorer ou traiter différemment selon `meta.source`), la vérification des seuils critiques (`AlertRule` → création d'`InAppNotification`) et la diffusion immédiate via WebSocket.  
5. **Exporter le contrat API** : Une fois le backend stable, télécharge le fichier `http://localhost:8000/openapi.json` et note le format JSON exact des événements WebSocket (ex. `{"type": "BED_UPDATED", "payload": {...}}`).

## **Phase 3 : Développement du Frontend avec Google AI Studio**

*Objectif : Générer une interface React propre, directement branchée sur ton API sans inventer de fausses routes.*

1. **Initialiser le projet localement** : Crée le squelette dans `/frontend` avec Vite (`npm create vite@latest frontend -- --template react-ts`) et installe Tailwind CSS.  
2. **Fournir le contrat à Google AI Studio** : Dans ton prompt Google AI Studio, donne :  
   * Le fichier `openapi.json` (ou la liste exacte des endpoints et schémas Pydantic) : l'API expose des **DTO métier**, pas de FHIR brut.  
   * Le format des messages WebSocket.  
   * La contrainte technique : *React \+ TypeScript \+ Tailwind CSS, appels API centralisés utilisant `import.meta.env.VITE_API_URL`, gestion du JWT en header `Authorization: Bearer`*.  
3. **Générer l'interface par modules** :  
   * **Module 1** : Page de connexion \+ gestion du contexte d'authentification et du rôle utilisateur.  
   * **Module 2** : Dashboard principal (cartes de synthèse Lits / Oxygène / Sang \+ filtres par service).  
   * **Module 3** : Actions rapides (changement de statut en 1 clic, modal de réservation) \+ panneau de notifications in-app (alertes de seuils).  
   * **Module 4** : Hook `useResourceWebSocket` qui met à jour l'état React instantanément à chaque message reçu.  
4. **Intégration et test local** : Copie les composants générés dans `/frontend/src`, configure le CORS dans FastAPI pour autoriser le port Vite (`http://localhost:5173`), et vérifie que chaque clic met bien à jour HAPI FHIR.

## **Phase 4 : Interopérabilité OpenHIM & Test Bidirectionnel**

*Objectif : Prouver que le système communique avec l'extérieur sans couplage.*

1. **Configurer OpenHIM Console** :  
   * Crée un **Client** : `external-ehr` (avec un mot de passe ou certificat).  
   * Crée un **Channel** : `FHIR-Passthrough` sur l'URL `^/fhir/.*`, autorisé pour `external-ehr`, routé vers `http://hapi-fhir:8080`.  
2. **Enregistrer les `Subscription` sur HAPI FHIR** :  
   * Crée une `Subscription` FHIR (`criteria: "Location"`, éventuellement restreinte par `organization`) pointant vers le webhook de FastAPI (`http://backend:8000/api/v1/webhooks/fhir`) ; le webhook filtre les lits (`physicalType=bd`). *Alternative :* déclarer un `SearchParameter` personnalisé `physical-type` dans HAPI. (`Location?physical-type=bd` est rejeté par HAPI R4.)  
   * Crée une seconde `Subscription` pointant vers un *Channel* OpenHIM pour notifier les systèmes tiers quand ton app modifie une ressource.  
3. **Valider avec le simulateur (`/simulator`)** : Demande à Antigravity un petit script Python qui joue le rôle d'OpenMRS :  
   * *Test Entrant :* Le script envoie un `PUT /fhir/Location/{id}` (lit libéré) vers **OpenHIM**. Vérifie que la requête apparaît en vert dans OpenHIM Console et que ton écran React se met à jour tout seul via WebSocket.  
   * *Test Sortant :* Tu occupes le lit dans **React**. Vérifie que HAPI FHIR notifie OpenHIM et que le simulateur reçoit l'événement.

## **Phase 5 : Mise en Production sur VPS**

*Objectif : Sécuriser les accès et optimiser la mémoire.*

1. **Ajouter les Dockerfiles** pour `/backend` (multi-stage avec `uv`) et `/frontend` (build statique servi par Nginx ou Caddy).  
2. **Ajouter Caddy dans `docker-compose.yml`** : Configure un `Caddyfile` pour gérer le HTTPS automatique et router :  
   * `app.ton-domaine.com` → Frontend React \+ `/api/*` et `/ws/*` vers FastAPI.  
   * `him.ton-domaine.com` → OpenHIM Core (exposé aux partenaires) et Console (accès restreint).  
3. **Verrouiller le réseau et la RAM** : Supprime les ports exposés (`ports:`) sur `hapi-fhir`, `postgres` et `mongodb` pour qu'ils ne soient accessibles que dans le réseau Docker interne, et ajoute les limites `mem_limit` (notamment `JAVA_OPTS="-Xmx512m"` ou `1g` sur HAPI FHIR selon ton VPS).
