"""Authenticated on-demand photo lookup for attractions in saved plans."""
import asyncio
from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from backend.auth import CurrentUser, get_current_user
from backend.cache import build_cache
from backend.config import Settings, get_settings
from backend.conversation import ConversationRepository, get_conversation_repository
from backend.models.retrieval import HybridSearchResult
from backend.planner.attraction_photos import build_attraction_photo_service
from backend.travel_plans import TravelPlanRepository, get_travel_plan_repository

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])


class PhotoRequest(BaseModel):
    poi_ids: list[Annotated[str, Field(min_length=1, max_length=128)]] = Field(min_length=1, max_length=12)
    refresh: bool = False


@router.post("/{conversation_id}/plans/photos")
async def resolve_plan_photos(
    conversation_id: str, payload: PhotoRequest, request: Request,
    repository: ConversationRepository = Depends(get_conversation_repository),
    plan_repository: TravelPlanRepository = Depends(get_travel_plan_repository),
    settings: Settings = Depends(get_settings),
    user: CurrentUser | None = Depends(get_current_user),
):
    if user is not None:
        repository = repository.scoped(user.id)
    if repository.get(conversation_id) is None:
        raise HTTPException(404, "当前会话不存在或无权访问")
    if settings.rate_limit_enabled:
        limiter = request.app.state.request_limiter
        limiter.hit("photo-global-minute", 60, 60, settings)
        limiter.hit(f"photo-user-minute:{user.id if user else conversation_id}", 20, 60, settings)
    requested = set(payload.poi_ids)
    found = {}
    # Saved versions are newest-first; old versions remain viewable too.
    for saved in plan_repository.list_for_session(conversation_id):
        for day in saved.plan.itinerary:
            for stop in day.attractions:
                if stop.poi_id in requested and stop.poi_id not in found:
                    found[stop.poi_id] = HybridSearchResult(poi_id=stop.poi_id, name=stop.name,
                        city=stop.city, description="", final_rank=1)
    if requested - found.keys():
        raise HTTPException(404, "景点不属于当前会话的已保存方案")
    cache = build_cache(settings)
    service = build_attraction_photo_service(settings, cache=cache)
    photos = {}
    try:
        if service is not None:
            groups = defaultdict(list)
            for candidate in found.values():
                groups[candidate.city].append(candidate)
            async with asyncio.timeout(20):
                for city, candidates in groups.items():
                    photos.update(await service.resolve_photos(city=city, candidates=candidates,
                                                               refresh=payload.refresh))
    except TimeoutError:
        pass  # Return available photos; the page has a bundled illustration.
    finally:
        client = getattr(cache, "client", None)
        if client is not None:
            await client.aclose()
    return {"photos": photos}
