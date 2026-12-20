"""Agrégateur des routeurs API v1."""

from fastapi import APIRouter

from app.api.v1 import (
    audit,
    auth,
    beds,
    blood,
    organizations,
    oxygen,
    reservations,
    users,
    wards,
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
