"""Agrégateur des routeurs API v1."""

from fastapi import APIRouter

from app.api.v1 import (
    alerts,
    audit,
    auth,
    beds,
    blood,
    dashboard,
    notifications,
    organizations,
    oxygen,
    reservations,
    users,
    wards,
    webhooks,
)

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(audit.router)
api_v1_router.include_router(organizations.router)
api_v1_router.include_router(wards.router)
api_v1_router.include_router(beds.router)
api_v1_router.include_router(oxygen.router)
api_v1_router.include_router(blood.router)
api_v1_router.include_router(reservations.router)
api_v1_router.include_router(alerts.router)
api_v1_router.include_router(notifications.router)
api_v1_router.include_router(webhooks.router)
api_v1_router.include_router(dashboard.router)
