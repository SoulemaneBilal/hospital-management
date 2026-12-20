"""Script CLI exportant le schéma OpenAPI v1 du backend vers `docs/openapi.json`."""

import argparse
import json
import os
from pathlib import Path


def export_openapi(output_path: Path) -> None:
    """Génère le fichier `openapi.json` depuis l'application FastAPI sans démarrer Uvicorn."""
    placeholder_db = (
        "postgresql+psycopg://app:app@localhost:5432/app_db"  # pragma: allowlist secret
    )
    os.environ.setdefault("DATABASE_URL", placeholder_db)
    os.environ.setdefault(
        "JWT_SECRET_KEY",
        "openapi-export-placeholder-key",  # pragma: allowlist secret
    )

    from app.main import create_app

    app = create_app()
    schema = app.openapi()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(schema, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    """Point d'entrée CLI."""
    default_output = Path(__file__).resolve().parents[3] / "docs" / "openapi.json"
    parser = argparse.ArgumentParser(
        description="Exporte le contrat OpenAPI JSON du backend FastAPI.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=default_output,
        help="Chemin de sortie du fichier openapi.json",
    )
    args = parser.parse_args()
    export_openapi(args.output)
    print(f"Contrat OpenAPI exporté : {args.output}")


if __name__ == "__main__":
    main()
