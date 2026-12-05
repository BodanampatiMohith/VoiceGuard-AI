from fastapi import APIRouter
from app.api.v1.endpoints import auth, calls, audits, policies, alerts, analytics, users

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(calls.router)
api_router.include_router(audits.router)
api_router.include_router(policies.router)
api_router.include_router(alerts.router)
api_router.include_router(analytics.router)
api_router.include_router(users.router)
