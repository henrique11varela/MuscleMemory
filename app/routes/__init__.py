"""Route registration."""

from __future__ import annotations

from flask import Flask


def register_blueprints(app: Flask) -> None:
    from .api import api
    from .auth import auth
    from .api_features import api_features
    from .api_training import api_training
    from .features import features
    from .media import media
    from .pages import pages
    from .plans import plans
    from .pwa import pwa

    app.register_blueprint(auth)
    app.register_blueprint(pages)
    app.register_blueprint(plans)
    app.register_blueprint(features)
    app.register_blueprint(api, url_prefix="/api")
    app.register_blueprint(api_training, url_prefix="/api")
    app.register_blueprint(api_features, url_prefix="/api")
    app.register_blueprint(media, url_prefix="/media")
    app.register_blueprint(pwa)
