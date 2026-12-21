"""ASGI factory for the scoped club browser rehearsal.

The single-shop browser test boots ``presentation.http_api:create_app``
directly, which leaves the tenant club opt-in off. This factory enables
it so the scoped page and API are exercised exactly as staging runs them.
Configuration still comes only from the environment the test supplies.
"""

from presentation.http_api import create_app


def create():
    return create_app(enable_tenant_club=True)
