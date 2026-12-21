from pathlib import Path

from fastapi.responses import FileResponse


_ASSETS = Path(__file__).with_name("customer_club_assets")
_PAGE_PATH = "/customer-club"
_PAGE_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def register_customer_club_ui(app):
    @app.get(_PAGE_PATH, include_in_schema=False)
    def customer_club_page():
        return FileResponse(_ASSETS / "index.html", headers=_PAGE_HEADERS)

    @app.get(_PAGE_PATH + "/assets/style.css", include_in_schema=False)
    def customer_club_styles():
        return FileResponse(_ASSETS / "style.css", media_type="text/css")

    @app.get(_PAGE_PATH + "/assets/club.js", include_in_schema=False)
    def customer_club_script():
        return FileResponse(_ASSETS / "club.js", media_type="text/javascript")


_TENANT_ASSETS = Path(__file__).with_name("tenant_club_assets")
_TENANT_PAGE_PATH = "/tenant-club"


def register_tenant_club_ui(app):
    # Scoped (per-shop) counterpart of the single-shop page above. It is
    # registered only together with the tenant-club API routes, uses the
    # same headers and stylesheet, and its script talks only to
    # /v1/sandbox/tenant-club/ with the seller/owner sandbox keys. The
    # page itself carries no data and needs no credential to load, exactly
    # like the single-shop page; every API call is authorized server-side.
    @app.get(_TENANT_PAGE_PATH, include_in_schema=False)
    def tenant_club_page():
        return FileResponse(_TENANT_ASSETS / "index.html", headers=_PAGE_HEADERS)

    @app.get(_TENANT_PAGE_PATH + "/assets/style.css", include_in_schema=False)
    def tenant_club_styles():
        return FileResponse(_ASSETS / "style.css", media_type="text/css")

    @app.get(_TENANT_PAGE_PATH + "/assets/club.js", include_in_schema=False)
    def tenant_club_script():
        return FileResponse(_TENANT_ASSETS / "club.js", media_type="text/javascript")
