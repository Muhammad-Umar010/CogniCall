"""Call intelligence analysis API."""

from fastapi import APIRouter, Depends

from app.api.deps import verify_internal_token
from app.intelligence.schemas import AnalyzeCallRequest, AnalyzeCallResponse
from app.intelligence.service import CallIntelligenceAnalyzer

router = APIRouter(dependencies=[Depends(verify_internal_token)])


@router.post("/intelligence/analyze", response_model=AnalyzeCallResponse)
async def analyze_call_intelligence(request: AnalyzeCallRequest) -> AnalyzeCallResponse:
    analyzer = CallIntelligenceAnalyzer()
    return await analyzer.analyze(request)
