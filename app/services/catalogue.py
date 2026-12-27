"""Catalogue access for the app. The implementation lives in `core.catalogue`
so the CLI tools keep working without the app's dependencies."""

from core.catalogue import (  # noqa: F401
    BODYWEIGHT_ALIASES,
    Catalogue,
    load_base,
    load_catalogue,
    search,
    slugify,
)
