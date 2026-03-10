"""
Central router — aggregates all sub-routers.
"""

from fastapi import APIRouter

from auth.views import router as auth_router
from dashboard.views import router as dashboard_router
from sales.views import router as sales_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(dashboard_router)
api_router.include_router(sales_router)
