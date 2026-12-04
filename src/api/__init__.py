from src.api.routes_analytics import router as analytics_router
from src.api.routes_audit import router as audit_router
from src.api.routes_evaluations import router as evaluations_router
from src.api.routes_policies import router as policies_router
from src.api.routes_reviews import router as reviews_router

__all__ = [
    "evaluations_router",
    "policies_router",
    "reviews_router",
    "analytics_router",
    "audit_router",
]
