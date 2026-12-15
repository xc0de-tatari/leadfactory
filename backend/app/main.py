from fastapi.encoders import jsonable_encoder
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.database_shop import router as database_shop_router
from app.api.purchase_workspace import router as purchase_workspace_router
from app.api.email_permissions import router as email_permissions_router
from app.api.billing import router as billing_router
from app.api.cancellations import router as cancellations_router
from app.api.audit import router as audit_router
from app.api.auth import router as auth_router
from app.api.team import router as team_router
from app.api.email import router as email_router
from app.api.settings import router as settings_router
from app.api.webhooks import router as webhooks_router
from app.api.lead_groups import router as lead_groups_router
from app.api.routes import jobs_router, router as leads_router
from app.api.home import router as home_router
from app.api.sales import router as sales_router
from app.core.config import settings
from app.core.database import init_db
from app.core.exceptions import AppError, error_payload
from app.middleware.enterprise import EnterpriseMiddleware


async def _background_startup() -> None:
    """Nach Port-Bind: DB, Recovery, Dispatcher — blockiert Render-Healthcheck nicht."""
    import logging

    log = logging.getLogger("leadfactory")
    app.state.startup_status = "starting"
    try:
        await init_db()
    except Exception:
        app.state.startup_status = "failed"
        log.exception("init_db failed – prüfe DATABASE_URL auf Render (Pooler aws-1)")
        return

    try:
        from app.services.job_recovery import recover_orphaned_jobs_on_startup

        recovered = await recover_orphaned_jobs_on_startup()
        if recovered:
            log.warning(
                "Startup recovery touched %s job(s) (RUNNING interrupted / PENDING skipped in production)",
                recovered,
            )
    except Exception:
        app.state.startup_status = "failed"
        log.exception("job recovery on startup failed")

    try:
        from app.services.email_dispatcher import start_email_dispatcher

        start_email_dispatcher()
    except Exception:
        app.state.startup_status = "failed"
        log.exception("email dispatcher failed to start")
    if app.state.startup_status != "failed":
        app.state.startup_status = "ready"


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    import logging

    log = logging.getLogger("leadfactory")
    startup_task = asyncio.create_task(_background_startup())
    log.info("Listening — background startup scheduled")
    yield
    app.state.startup_status = "stopping"

    if not startup_task.done():
        startup_task.cancel()
        try:
            await startup_task
        except asyncio.CancelledError:
            pass

    try:
        from app.services.email_dispatcher import stop_email_dispatcher

        stop_email_dispatcher()
    except Exception:
        pass

    if settings.playwright_enabled:
        try:
            from app.scrapers.playwright_fetch import shutdown_browser
            await shutdown_browser()
        except Exception:
            pass


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Enterprise B2B Lead Intelligence & Outreach — Deutschland",
    lifespan=lifespan,
)
app.state.startup_status = "starting"
app.include_router(purchase_workspace_router)
app.include_router(email_permissions_router)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    rid = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=exc.status_code,
        content=error_payload(
            code=exc.code,
            message=exc.message,
            request_id=rid,
            details=exc.details or None,
        ),
    )


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    rid = getattr(request.state, "request_id", None)
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content=error_payload(code="http_error", message=detail, request_id=rid),
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    rid = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=422,
        content=error_payload(
            code="validation_error",
            message="Ungültige Anfrage",
            request_id=rid,
            details={"errors": jsonable_encoder(exc.errors(), custom_encoder={ValueError: str})},
        ),
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-Id"],
)
app.add_middleware(EnterpriseMiddleware)

app.include_router(billing_router)
app.include_router(cancellations_router)
app.include_router(database_shop_router)
app.include_router(auth_router)
app.include_router(team_router)
app.include_router(audit_router)
app.include_router(leads_router)
app.include_router(lead_groups_router)
app.include_router(jobs_router)
app.include_router(sales_router)
app.include_router(home_router)
app.include_router(email_router)
app.include_router(settings_router)
app.include_router(webhooks_router)

_uploads = Path(__file__).resolve().parent.parent / "uploads"
_uploads.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=_uploads), name="uploads")


@app.api_route("/", methods=["GET", "HEAD"])
async def root():
    """Render/Load-Balancer: kurzer Ping ohne DB (HEAD für Render-Health)."""
    return {"status": "ok", "api": "/api/health"}


@app.api_route("/api/health", methods=["GET", "HEAD"])
async def health():
    from sqlalchemy import text

    from app.core.database import engine

    db = "sqlite" if settings.is_sqlite else "postgres"
    import os

    git_commit = (
        os.environ.get("RENDER_GIT_COMMIT")
        or os.environ.get("GIT_COMMIT")
        or "unknown"
    )[:12]
    payload = {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "git_commit": git_commit,
        "database": db,
        "supabase_project": settings.supabase_url.rstrip("/").split("//")[-1].split(".")[0],
        "multi_tenant": True,
        "default_tenant_slug": settings.default_tenant_slug,
        "tenant_auth_mode": settings.effective_tenant_auth_mode,
        "deploy_env": settings.deploy_env,
        "enterprise_tier": True,
        "supabase_anon_configured": bool(settings.supabase_anon_key.strip()) if settings.is_jwt_auth else None,
    }
    import asyncio

    startup_status = getattr(app.state, "startup_status", "starting")
    payload["startup_status"] = startup_status
    if startup_status != "ready":
        payload["status"] = "degraded"

    async def _ping_db() -> None:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))

    try:
        await asyncio.wait_for(_ping_db(), timeout=3.0)
        payload["database_connected"] = True
    except asyncio.TimeoutError:
        payload["status"] = "degraded"
        payload["database_connected"] = False
        payload["database_error"] = "TimeoutError"
    except Exception as exc:
        payload["status"] = "degraded"
        payload["database_connected"] = False
        payload["database_error"] = type(exc).__name__
    return JSONResponse(payload, status_code=200 if payload["status"] == "ok" else 503)



@app.get("/api/meta/bundeslaender")
async def bundeslaender():
    return [
        "Baden-Württemberg", "Bayern", "Berlin", "Brandenburg", "Bremen",
        "Hamburg", "Hessen", "Mecklenburg-Vorpommern", "Niedersachsen",
        "Nordrhein-Westfalen", "Rheinland-Pfalz", "Saarland", "Sachsen",
        "Sachsen-Anhalt", "Schleswig-Holstein", "Thüringen",
    ]


@app.get("/api/meta/industries")
async def industries():
    return [
        "Software & IT", "Maschinenbau", "Automotive", "Finanzdienstleistungen",
        "Versicherungen", "Immobilien", "Gesundheitswesen", "Pharma & Chemie",
        "Einzelhandel", "E-Commerce", "Logistik & Transport", "Produktion & Fertigung",
        "Bau & Handwerk", "Marketing & Werbung", "Unternehmensberatung",
        "Steuerberatung & Buchhaltung", "Rechtsberatung", "Gastronomie & Hotellerie",
        "Energie & Umwelt", "Telekommunikation", "Medien & Publishing",
        "Bildung & Forschung", "Personalwesen & Recruiting",
    ]


@app.get("/api/meta/legal-forms")
async def legal_forms():
    return [
        "GmbH", "UG", "AG", "SE", "GbR", "OHG", "KG", "GmbH & Co. KG",
        "e.K.", "PartG", "eG", "Stiftung",
    ]


@app.get("/api/meta/scraper-fields")
async def scraper_fields():
    """Felder, die der Impressum-Scraper extrahieren kann – für UI-Checkliste."""
    return {
        "google_places_always": [
            {"key": "google_company", "label": "Firmenname", "description": "Aus Google Places", "source": "google"},
            {"key": "google_phone", "label": "Telefon", "description": "Aus Google Places (falls vorhanden)", "source": "google"},
            {"key": "google_website", "label": "Website", "description": "Aus Google Places", "source": "google"},
            {"key": "google_address", "label": "Adresse", "description": "Straße, PLZ, Ort aus Google", "source": "google"},
            {"key": "google_rating", "label": "Bewertung & Reviews", "description": "Google-Sterne & Anzahl", "source": "google"},
        ],
        "impressum_fields": [
            {"key": "email", "label": "E-Mail-Adresse", "description": "Impressum & Kontaktseiten", "category": "kontakt", "recommended": True},
            {"key": "phone", "label": "Telefonnummer", "description": "Impressum & Kontaktseiten", "category": "kontakt"},
            {"key": "company_name", "label": "Offizieller Firmenname", "description": "Rechtlich korrekter Name", "category": "unternehmen"},
            {"key": "legal_form", "label": "Rechtsform", "description": "GmbH, AG, UG, e.K. …", "category": "unternehmen"},
            {"key": "geschaeftsfuehrer", "label": "Geschäftsführer", "description": "Vertretungsberechtigte Personen", "category": "unternehmen", "recommended": True},
            {"key": "street", "label": "Straße & Hausnummer", "description": "Aus Impressum", "category": "adresse"},
            {"key": "postal_code", "label": "Postleitzahl", "description": "Aus Impressum", "category": "adresse"},
            {"key": "city", "label": "Ort / Stadt", "description": "Aus Impressum", "category": "adresse"},
            {"key": "bundesland", "label": "Bundesland", "description": "Aus Impressum oder PLZ", "category": "adresse"},
            {"key": "handelsregister_number", "label": "Handelsregister", "description": "HRB, HRA, GnR …", "category": "rechtlich"},
            {"key": "ust_id", "label": "USt-IdNr.", "description": "Umsatzsteuer-Identifikationsnummer", "category": "rechtlich"},
            {"key": "impressum_url", "label": "Impressum-URL", "description": "Link zur Quelle (Nachweis)", "category": "meta"},
        ],
        "enrichment_methods": [
            {"key": "httpx", "label": "Schnell-Scan (HTTP)", "description": "Impressum, /de-de, Kontaktseiten – Standard"},
        ],
        "presets": {
            "email_marketing": {
                "label": "E-Mail Marketing",
                "description": "Optimal für Outbound-Kampagnen",
                "fields": ["email", "company_name", "geschaeftsfuehrer", "phone", "impressum_url"],
            },
            "vollstaendig": {
                "label": "Vollständiges Profil",
                "description": "Alle verfügbaren Impressum-Daten",
                "fields": [
                    "email", "phone", "company_name", "legal_form", "geschaeftsfuehrer",
                    "street", "postal_code", "city", "bundesland",
                    "handelsregister_number", "ust_id", "impressum_url",
                ],
            },
            "kontakt_only": {
                "label": "Nur Kontaktdaten",
                "description": "E-Mail & Telefon – schnellste Anreicherung",
                "fields": ["email", "phone", "impressum_url"],
            },
        },
    }
