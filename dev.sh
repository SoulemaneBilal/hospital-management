#!/usr/bin/env bash
# Script unifié de lancement local : Docker (Postgres/HAPI/OpenHIM) + Backend + Frontend + Simulateur.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
SIMULATOR_PORT="${SIMULATOR_PORT:-8090}"
ADMIN_EMAIL="${ADMIN_EMAIL:-admin@hms.local}"
ADMIN_FULL_NAME="${ADMIN_FULL_NAME:-Platform Admin}"
export DEMO_MODE="${DEMO_MODE:-true}"

USE_DOCKER=1
RUN_MIGRATIONS=1
RUN_SEED=1
RUN_INTEROP=1
RUN_SIMULATOR=1
ACTION="start"

usage() {
  cat <<'EOF'
Usage: ./dev.sh [options]

Lance en une seule commande l'infrastructure Docker, les migrations Alembic,
le seed démo, le provisioning OpenHIM/HAPI, le backend FastAPI (:8000),
le frontend React/Vite (:5173) et le récepteur du simulateur SIH (:8090).
Appuyez sur Ctrl+C pour arrêter proprement tous les serveurs locaux.

Options :
  --no-docker      Ne démarre pas Docker Compose (lance uniquement les apps locales)
  --no-migrate     N'exécute pas `alembic upgrade head` au démarrage
  --no-seed        Ne lance pas le seed idempotent des comptes et données démo
  --no-interop     Ne lance pas le provisioning OpenHIM / Subscriptions HAPI
  --no-simulator   Ne démarre pas le récepteur du simulateur SIH (:8090)
  --stop           Arrête les conteneurs Docker (`docker compose stop`) et quitte
  --down           Arrête et supprime les conteneurs Docker (`docker compose down`) et quitte
  -h, --help       Affiche cette aide

Variables d'environnement optionnelles :
  ADMIN_PASSWORD    Si définie, exécute le bootstrap idempotent du premier PLATFORM_ADMIN
  ADMIN_EMAIL       Email du PLATFORM_ADMIN (défaut : admin@hms.local)
  ADMIN_FULL_NAME   Nom complet du PLATFORM_ADMIN (défaut : Platform Admin)
  BACKEND_PORT      Port Uvicorn (défaut : 8000)
  FRONTEND_PORT     Port Vite (défaut : 5173)
  SIMULATOR_PORT    Port du récepteur simulateur SIH (défaut : 8090)

Exemple (1re installation avec création de l'admin plateforme) :
  ADMIN_PASSWORD="<mot-de-passe>" ./dev.sh
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-docker)
      USE_DOCKER=0
      shift
      ;;
    --no-migrate)
      RUN_MIGRATIONS=0
      shift
      ;;
    --no-seed)
      RUN_SEED=0
      shift
      ;;
    --no-interop)
      RUN_INTEROP=0
      shift
      ;;
    --no-simulator)
      RUN_SIMULATOR=0
      shift
      ;;
    --stop)
      ACTION="stop"
      shift
      ;;
    --down)
      ACTION="down"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Option inconnue : $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

cd "$ROOT_DIR"

if [[ "$ACTION" == "stop" ]]; then
  echo "Arrêt des conteneurs Docker..."
  docker compose stop
  exit 0
fi

if [[ "$ACTION" == "down" ]]; then
  echo "Arrêt et suppression des conteneurs Docker..."
  docker compose down
  exit 0
fi

# Résolution défensive de uv et npm (cas d'un shell non interactif avec nvm)
if ! command -v uv >/dev/null 2>&1; then
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi
if ! command -v npm >/dev/null 2>&1 && [[ -s "$HOME/.nvm/nvm.sh" ]]; then
  # shellcheck source=/dev/null
  source "$HOME/.nvm/nvm.sh"
fi

for cmd in uv npm; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Erreur : la commande '$cmd' est introuvable dans le PATH." >&2
    exit 1
  fi
done

if [[ "$USE_DOCKER" -eq 1 ]] && ! command -v docker >/dev/null 2>&1; then
  echo "Erreur : 'docker' est introuvable (ou relancez avec --no-docker)." >&2
  exit 1
fi

# Vérification des fichiers .env
if [[ ! -f "$ROOT_DIR/.env" ]]; then
  cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
  echo "Attention : '.env' créé depuis '.env.example' pensez à remplacer les valeurs 'change-me'."
fi

if [[ ! -f "$ROOT_DIR/frontend/.env" ]]; then
  cp "$ROOT_DIR/frontend/.env.example" "$ROOT_DIR/frontend/.env"
  echo "Fichier 'frontend/.env' initialisé depuis 'frontend/.env.example'."
fi

# 1. Infrastructure Docker
if [[ "$USE_DOCKER" -eq 1 ]]; then
  echo "==> Démarrage de la stack Docker (Postgres, HAPI FHIR, OpenHIM)..."
  docker compose up -d

  echo "==> Attente de PostgreSQL (healthy)..."
  pg_container="$(docker compose ps -q postgres)"
  if [[ -z "$pg_container" ]]; then
    echo "Erreur : conteneur 'postgres' introuvable." >&2
    exit 1
  fi
  for _ in $(seq 1 45); do
    health="$(docker inspect --format='{{.State.Health.Status}}' "$pg_container" 2>/dev/null || echo "starting")"
    if [[ "$health" == "healthy" ]]; then
      break
    fi
    sleep 1
  done
  if [[ "${health:-}" != "healthy" ]]; then
    echo "Erreur : PostgreSQL n'est pas devenu 'healthy' dans le délai imparti." >&2
    exit 1
  fi
fi

# 2. Migrations Alembic, seed démo & provisioning interopérabilité
if [[ "$RUN_MIGRATIONS" -eq 1 ]]; then
  echo "==> Application des migrations PostgreSQL (Alembic)..."
  (cd "$ROOT_DIR/backend" && uv run alembic upgrade head)
fi

if [[ "$DEMO_MODE" == "true" && "$RUN_SEED" -eq 1 ]]; then
  echo "==> Vérification / seed idempotent des comptes et données démo..."
  (cd "$ROOT_DIR/backend" && uv run python -m app.cli.seed_demo)
fi

if [[ "$USE_DOCKER" -eq 1 && "$RUN_INTEROP" -eq 1 ]]; then
  echo "==> Provisioning OpenHIM & Subscriptions HAPI FHIR..."
  (cd "$ROOT_DIR/backend" && uv run python -m app.cli.setup_interop --wait-timeout 30)
fi

if [[ -n "${ADMIN_PASSWORD:-}" ]]; then
  echo "==> Bootstrap idempotent du PLATFORM_ADMIN ($ADMIN_EMAIL)..."
  (
    cd "$ROOT_DIR/backend"
    uv run python -m app.cli.bootstrap \
      --email "$ADMIN_EMAIL" \
      --password "$ADMIN_PASSWORD" \
      --full-name "$ADMIN_FULL_NAME"
  )
fi

# 3. Dépendances Frontend si absentes
if [[ ! -d "$ROOT_DIR/frontend/node_modules" ]]; then
  echo "==> Installation des dépendances npm du frontend..."
  (cd "$ROOT_DIR/frontend" && npm install)
fi

# 4. Lancement parallèle Backend + Frontend (+ Simulateur SIH) avec arrêt propre
BACKEND_PID=""
FRONTEND_PID=""
SIMULATOR_PID=""
CLEANED_UP=0

stop_tree() {
  local pid=$1
  if [[ -n "${pid:-}" ]] && kill -0 "$pid" 2>/dev/null; then
    pkill -TERM -P "$pid" 2>/dev/null || true
    kill -TERM "$pid" 2>/dev/null || true
  fi
}

cleanup() {
  if [[ "$CLEANED_UP" -eq 1 ]]; then
    return
  fi
  CLEANED_UP=1
  echo ""
  echo "==> Arrêt des serveurs locaux..."
  stop_tree "$BACKEND_PID"
  stop_tree "$FRONTEND_PID"
  stop_tree "$SIMULATOR_PID"
  [[ -n "$BACKEND_PID" ]] && wait "$BACKEND_PID" 2>/dev/null || true
  [[ -n "$FRONTEND_PID" ]] && wait "$FRONTEND_PID" 2>/dev/null || true
  [[ -n "$SIMULATOR_PID" ]] && wait "$SIMULATOR_PID" 2>/dev/null || true
}

trap cleanup EXIT INT TERM

echo ""
echo "================================================================="
echo "  HMS Clinical Resource Manager Environnement local démarré"
echo "-----------------------------------------------------------------"
echo "  Frontend React   : http://localhost:${FRONTEND_PORT}"
echo "  Backend Swagger  : http://localhost:${BACKEND_PORT}/docs"
if [[ "$RUN_SIMULATOR" -eq 1 ]]; then
  echo "  Simulateur SIH   : http://localhost:${SIMULATOR_PORT}/events"
fi
echo "  HAPI FHIR (R4)   : http://localhost:8080/fhir/metadata"
echo "  OpenHIM Console  : http://localhost:9000"
echo "-----------------------------------------------------------------"
echo "  Appuyez sur Ctrl+C pour arrêter les serveurs locaux."
echo "================================================================="
echo ""

(
  cd "$ROOT_DIR/backend"
  exec uv run uvicorn app.main:app --reload --host 0.0.0.0 --port "$BACKEND_PORT"
) > >(sed -u $'s/^/\033[36m[backend]\033[0m   /') 2>&1 &
BACKEND_PID=$!

(
  cd "$ROOT_DIR/frontend"
  exec npm run dev -- --port "$FRONTEND_PORT" --host 0.0.0.0
) > >(sed -u $'s/^/\033[32m[frontend]\033[0m  /') 2>&1 &
FRONTEND_PID=$!

PIDS=("$BACKEND_PID" "$FRONTEND_PID")

if [[ "$RUN_SIMULATOR" -eq 1 ]]; then
  (
    cd "$ROOT_DIR/simulator"
    exec uv run uvicorn sim.receiver:app --host 0.0.0.0 --port "$SIMULATOR_PORT"
  ) > >(sed -u $'s/^/\033[35m[simulator]\033[0m /') 2>&1 &
  SIMULATOR_PID=$!
  PIDS+=("$SIMULATOR_PID")
fi

wait -n "${PIDS[@]}"
