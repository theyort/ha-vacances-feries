"""Éléments communs aux tests."""

import json
from pathlib import Path

import pytest


@pytest.fixture
def reponse_api() -> dict:
    """Extrait de la réponse de l'API, relevé le 30/12/2026."""
    return json.loads((Path(__file__).parent / "reponse_api.json").read_text("utf-8"))


@pytest.fixture(autouse=True)
def _integration_locale(enable_custom_integrations: None) -> None:
    """Autorise custom_components."""


@pytest.fixture(name="mock_bluetooth_adapters")
def _sans_bluetooth() -> None:
    """Évite de dépendre des bibliothèques Bluetooth, inutiles ici."""
