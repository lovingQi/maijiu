"""API 路由聚合。后续各模块路由在此挂载。"""
from fastapi import APIRouter

from app.admin_config.router import router as admin_config_router
from app.agent.router import router as qa_router
from app.api.routes import health
from app.auth.router import router as auth_router
from app.capability.router import router as capability_router
from app.course.router import router as course_router
from app.knowledge.router import router as knowledge_router
from app.metering.router import router as metering_router
from app.model_gateway.router import router as models_router
from app.observability.router import router as observability_router
from app.overview.router import router as overview_router
from app.persona.router import router as persona_router
from app.practice.router import router as practice_router
from app.retrieval.router import router as retrieval_router
from app.safety.router import router as safety_router
from app.scoring.router import router as scoring_router
from app.voice.router import router as voice_router

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth_router)
api_router.include_router(knowledge_router)
api_router.include_router(retrieval_router)
api_router.include_router(practice_router)
api_router.include_router(qa_router)
api_router.include_router(scoring_router)
api_router.include_router(metering_router)
api_router.include_router(voice_router)
api_router.include_router(safety_router)
api_router.include_router(models_router)
api_router.include_router(admin_config_router)
api_router.include_router(capability_router)
api_router.include_router(observability_router)
api_router.include_router(persona_router)
api_router.include_router(course_router)
api_router.include_router(overview_router)
