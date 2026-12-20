"""Shared fixtures for the Tapo Local tests."""

import pytest

# pytest-homeassistant-custom-component ships its own `custom_components` package; import
# ours first so it isn't shadowed.
import custom_components.tapo_local  # noqa: F401

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load integrations from custom_components/."""
    yield
