"""Test de fumée : vérifie que le package applicatif est importable."""

import app


def test_app_package_importable() -> None:
    assert app.__name__ == "app"
