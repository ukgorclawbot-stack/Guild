from typing import Dict, Any, List
from fastapi import APIRouter
from pydantic import BaseModel

from core.achievements.manager import AchievementManager

class AchievementResponse(BaseModel):
    id: str
    title: str
    description: str
    category: str
    gamerscore: int
    is_secret: bool
    icon_id: str | None
    unlocked: bool
    unlocked_at: str | None
    progress: int
    max_progress: int

class AchievementSummaryResponse(BaseModel):
    gamerscore: int
    total_unlocked: int
    total_available: int
    achievements: List[AchievementResponse]

def register_achievements_routes(app: Any, hub: Any) -> None:
    router = APIRouter(prefix="/achievements", tags=["achievements"])
    
    @router.get("/", response_model=AchievementSummaryResponse)
    async def get_achievements():
        """Retrieve all achievements, gamerscore, and unlock progress."""
        manager = AchievementManager.get_instance()
        achievements_list = manager.get_all_achievements()
        
        unlocked_count = sum(1 for a in achievements_list if a["unlocked"])
        
        return {
            "gamerscore": manager.get_gamerscore(),
            "total_unlocked": unlocked_count,
            "total_available": len(achievements_list),
            "achievements": achievements_list
        }
        
    @router.post("/{achievement_id}/unlock")
    async def unlock_achievement(achievement_id: str):
        """Manually trigger an achievement unlock (for testing/admin)."""
        manager = AchievementManager.get_instance()
        success = manager.unlock(achievement_id)
        return {"success": success, "achievement_id": achievement_id}

    app.include_router(router)
