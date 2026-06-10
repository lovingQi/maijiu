"""可选模型菜单 API：供陪练/物料问答主动选择本次模型。"""
from fastapi import APIRouter, Depends

from app.auth.deps import get_current_user
from app.model_gateway.gateway import get_model_gateway

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", dependencies=[Depends(get_current_user)])
def list_models():
    gw = get_model_gateway()
    return {"default": gw.default_model(), "items": gw.catalog_items()}
