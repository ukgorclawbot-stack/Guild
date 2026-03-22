import json
import logging
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import ValidationError

from core.paths import artifacts_dir, repo_root
from .models import Achievement, AchievementState

logger = logging.getLogger(__name__)

class AchievementManager:
    """Manages the registry of achievements and their unlocked states."""
    
    _instance = None
    
    @classmethod
    def get_instance(cls) -> "AchievementManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, state_path: Optional[Path] = None, registry_path: Optional[Path] = None):
        self.state_path = state_path or (artifacts_dir() / "achievements_state.json")
        self.registry_path = registry_path or (repo_root() / "core" / "achievements" / "registry.json")
        
        self.registry: Dict[str, Achievement] = {}
        self.states: Dict[str, AchievementState] = {}
        
        self._load_registry()
        self._load_state()

    def _load_registry(self):
        if not self.registry_path.exists():
            logger.error(f"Achievement registry not found at {self.registry_path}")
            return
            
        try:
            with open(self.registry_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                
            for ach_data in data.get("achievements", []):
                try:
                    ach = Achievement(**ach_data)
                    self.registry[ach.id] = ach
                except ValidationError as e:
                    logger.warning(f"Failed to validate achievement {ach_data.get('id')}: {e}")
                    
        except Exception as e:
            logger.error(f"Failed to load achievement registry: {e}")

    def _load_state(self):
        if not self.state_path.exists():
            self._initialize_empty_state()
            return
            
        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                
            for state_data in data.get("states", []):
                try:
                    state = AchievementState(**state_data)
                    self.states[state.id] = state
                except ValidationError as e:
                    logger.warning(f"Failed to validate achievement state {state_data.get('id')}: {e}")
                    
            # Ensure all registry items have a state object
            self._ensure_complete_state()
            
        except Exception as e:
            logger.error(f"Failed to load achievement state: {e}")
            self._initialize_empty_state()

    def _initialize_empty_state(self):
        self.states = {
            ach_id: AchievementState(id=ach_id)
            for ach_id in self.registry.keys()
        }
        self.save_state()
        
    def _ensure_complete_state(self):
        changed = False
        for ach_id in self.registry.keys():
            if ach_id not in self.states:
                self.states[ach_id] = AchievementState(id=ach_id)
                changed = True
        if changed:
            self.save_state()

    def save_state(self):
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "states": [state.model_dump() for state in self.states.values()]
            }
            with open(self.state_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save achievement state: {e}")

    def get_all_achievements(self) -> List[dict]:
        """Returns a combined view of registry definitions and current states."""
        result = []
        for ach_id, ach in self.registry.items():
            state = self.states.get(ach_id, AchievementState(id=ach_id))
            
            # Hide details if secret and not unlocked
            if ach.is_secret and not state.unlocked:
                result.append({
                    "id": ach.id,
                    "title": "Secret Achievement",
                    "description": "Keep exploring the AAS ecosystem to unlock this achievement.",
                    "category": ach.category.value,
                    "gamerscore": ach.gamerscore,
                    "is_secret": True,
                    "icon_id": "lock",
                    "unlocked": False,
                    "progress": state.progress,
                    "max_progress": state.max_progress
                })
            else:
                result.append({
                    "id": ach.id,
                    "title": ach.title,
                    "description": ach.description,
                    "category": ach.category.value,
                    "gamerscore": ach.gamerscore,
                    "is_secret": ach.is_secret,
                    "icon_id": ach.icon_id,
                    "unlocked": state.unlocked,
                    "unlocked_at": state.unlocked_at,
                    "progress": state.progress,
                    "max_progress": state.max_progress
                })
        return result

    def get_gamerscore(self) -> int:
        """Calculate total gamerscore from unlocked achievements."""
        score = 0
        for ach_id, state in self.states.items():
            if state.unlocked and ach_id in self.registry:
                score += self.registry[ach_id].gamerscore
        return score

    def unlock(self, achievement_id: str) -> bool:
        """Unlock an achievement. Returns True if newly unlocked, False otherwise."""
        if achievement_id not in self.registry:
            logger.warning(f"Attempted to unlock unknown achievement: {achievement_id}")
            return False
            
        if achievement_id not in self.states:
            self.states[achievement_id] = AchievementState(id=achievement_id)
            
        state = self.states[achievement_id]
        if state.unlock():
            self.save_state()
            ach = self.registry[achievement_id]
            logger.info(f"🏆 ACHIEVEMENT UNLOCKED: {ach.title} ({ach.gamerscore}G) - {ach.description}")
            
            # Try to emit an event
            try:
                from uaf.work_packet_event_emitter import WorkPacketEventEmitter
                emitter = WorkPacketEventEmitter.get_instance()
                emitter.emit(
                    event_type="ACHIEVEMENT_UNLOCKED", # type: ignore - not in enum but okay for telemetry
                    work_packet_id="system",
                    source="achievement_manager",
                    metadata={
                        "achievement_id": ach.id,
                        "title": ach.title,
                        "gamerscore": ach.gamerscore
                    }
                )
            except Exception:
                pass # Optional telemetry
                
            return True
        return False
        
    def progress(self, achievement_id: str, amount: int = 1) -> bool:
        """Increment progress towards an achievement."""
        if achievement_id not in self.registry:
            return False
            
        state = self.states.get(achievement_id)
        if not state or state.unlocked:
            return False
            
        state.progress += amount
        if state.progress >= state.max_progress:
            return self.unlock(achievement_id)
            
        self.save_state()
        return False
