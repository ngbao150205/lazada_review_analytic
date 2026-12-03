"""Register application API routers in one place; existing URLs have no new prefix."""

from fastapi import APIRouter

from app.api import (
    admin_reports,
    admin_users,
    auth,
    collections,
    comparisons,
    label_reports,
    products,
)


router = APIRouter()
router.include_router(products.router)
router.include_router(collections.router)
router.include_router(auth.router)
router.include_router(comparisons.router)
router.include_router(label_reports.router)
router.include_router(admin_reports.router)
router.include_router(admin_users.router)
