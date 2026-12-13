"""
TimeStamps Backend - Export Router
Router für GoBD-konforme Betriebsprüfungs-Exports
"""
from fastapi import APIRouter
from app.api.v1.endpoints import export as export_endpoints

router = APIRouter()

# Include all export endpoints
router.include_router(export_endpoints.router)