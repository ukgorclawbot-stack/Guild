from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
from datetime import datetime, timezone

class AchievementCategory(str, Enum):
    BEHAVIORAL = "behavioral"
    PLATFORM = "platform"
    AUTONOMY = "autonomy"
    META = "meta"

class Achievement(BaseModel):
    """Definition of an unlockable achievement."""
    id: str = Field(..., description="Unique identifier for the achievement")
    title: str = Field(..., description="User-facing title")
    description: str = Field(..., description="Criteria to unlock")
    category: AchievementCategory = Field(..., description="Classification grouping")
    gamerscore: int = Field(..., description="Point value for unlocking")
    is_secret: bool = Field(default=False, description="Hidden until unlocked")
    icon_id: Optional[str] = Field(default=None, description="Identifier for GUI icon")

class AchievementState(BaseModel):
    """State of an achievement for a specific system instance or user."""
    id: str = Field(..., description="The ID of the corresponding Achievement")
    unlocked: bool = Field(default=False, description="Whether it has been achieved")
    unlocked_at: Optional[str] = Field(default=None, description="ISO timestamp of unlock")
    progress: int = Field(default=0, description="Current progress (if progressive)")
    max_progress: int = Field(default=1, description="Progress required to unlock")
    
    def unlock(self) -> bool:
        """Unlocks the achievement if not already unlocked. Returns True if state changed."""
        if not self.unlocked:
            self.unlocked = True
            self.unlocked_at = datetime.now(timezone.utc).isoformat()
            self.progress = self.max_progress
            return True
        return False
