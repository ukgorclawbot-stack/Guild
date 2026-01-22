"""
Phase 5.5: Workflow Versioning & Rollback
Comprehensive workflow version management with history
"""

import json
import logging
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
import hashlib

logger = logging.getLogger(__name__)


class VersionStatus(Enum):
    """Status of a workflow version"""
    DRAFT = "draft"
    PUBLISHED = "published"
    DEPRECATED = "deprecated"
    ARCHIVED = "archived"


@dataclass
class WorkflowVersion:
    """Single version of a workflow"""
    workflow_id: str
    version_number: int
    definition: Dict[str, Any]
    status: VersionStatus
    created_by: str
    created_at: datetime
    description: str = ""
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def get_hash(self) -> str:
        """Get hash of workflow definition"""
        definition_str = json.dumps(self.definition, sort_keys=True)
        return hashlib.sha256(definition_str.encode()).hexdigest()[:12]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict"""
        return {
            "workflow_id": self.workflow_id,
            "version_number": self.version_number,
            "definition": self.definition,
            "status": self.status.value,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
            "description": self.description,
            "tags": self.tags,
            "metadata": self.metadata,
            "hash": self.get_hash()
        }


@dataclass
class VersionChange:
    """Record of change between versions"""
    from_version: int
    to_version: int
    changed_at: datetime
    changed_by: str
    reason: str
    additions: Dict[str, Any] = field(default_factory=dict)
    removals: Dict[str, Any] = field(default_factory=dict)
    modifications: Dict[str, Tuple[Any, Any]] = field(default_factory=dict)


class WorkflowVersionManager:
    """Manage workflow versions and history"""
    
    def __init__(self):
        self.versions: Dict[str, List[WorkflowVersion]] = {}
        self.changes: Dict[str, List[VersionChange]] = {}
        self.current_versions: Dict[str, int] = {}
    
    def create_version(
        self,
        workflow_id: str,
        definition: Dict[str, Any],
        created_by: str,
        description: str = "",
        tags: List[str] = None
    ) -> WorkflowVersion:
        """Create new workflow version"""
        if workflow_id not in self.versions:
            self.versions[workflow_id] = []
            self.changes[workflow_id] = []
            self.current_versions[workflow_id] = 0
        
        version_number = len(self.versions[workflow_id]) + 1
        
        version = WorkflowVersion(
            workflow_id=workflow_id,
            version_number=version_number,
            definition=definition,
            status=VersionStatus.DRAFT,
            created_by=created_by,
            created_at=datetime.now(),
            description=description,
            tags=tags or []
        )
        
        self.versions[workflow_id].append(version)
        logger.info(f"Created version {version_number} of workflow {workflow_id}")
        return version
    
    def publish_version(
        self,
        workflow_id: str,
        version_number: int,
        published_by: str
    ) -> bool:
        """Publish workflow version"""
        version = self.get_version(workflow_id, version_number)
        if not version:
            logger.error(f"Version {version_number} not found for {workflow_id}")
            return False
        
        # Unpublish previous version
        if workflow_id in self.current_versions:
            prev_version = self.get_version(workflow_id, self.current_versions[workflow_id])
            if prev_version:
                prev_version.status = VersionStatus.PUBLISHED
        
        version.status = VersionStatus.PUBLISHED
        self.current_versions[workflow_id] = version_number
        
        logger.info(f"Published version {version_number} of workflow {workflow_id}")
        return True
    
    def deprecate_version(self, workflow_id: str, version_number: int) -> bool:
        """Deprecate workflow version"""
        version = self.get_version(workflow_id, version_number)
        if not version:
            return False
        
        version.status = VersionStatus.DEPRECATED
        logger.info(f"Deprecated version {version_number} of workflow {workflow_id}")
        return True
    
    def get_version(
        self,
        workflow_id: str,
        version_number: int
    ) -> Optional[WorkflowVersion]:
        """Get specific version"""
        if workflow_id not in self.versions:
            return None
        
        for version in self.versions[workflow_id]:
            if version.version_number == version_number:
                return version
        
        return None
    
    def get_current_version(self, workflow_id: str) -> Optional[WorkflowVersion]:
        """Get current published version"""
        if workflow_id not in self.current_versions:
            return None
        
        return self.get_version(workflow_id, self.current_versions[workflow_id])
    
    def get_all_versions(self, workflow_id: str) -> List[WorkflowVersion]:
        """Get all versions of workflow"""
        return self.versions.get(workflow_id, [])
    
    def rollback(
        self,
        workflow_id: str,
        target_version: int,
        rolled_back_by: str,
        reason: str = ""
    ) -> bool:
        """Rollback to previous version"""
        target = self.get_version(workflow_id, target_version)
        if not target:
            logger.error(f"Cannot rollback: version {target_version} not found")
            return False
        
        current_number = self.current_versions.get(workflow_id, 0)
        
        # Record change
        if workflow_id not in self.changes:
            self.changes[workflow_id] = []
        
        change = VersionChange(
            from_version=current_number,
            to_version=target_version,
            changed_at=datetime.now(),
            changed_by=rolled_back_by,
            reason=reason
        )
        self.changes[workflow_id].append(change)
        
        # Publish target version
        target.status = VersionStatus.PUBLISHED
        self.current_versions[workflow_id] = target_version
        
        logger.info(f"Rolled back {workflow_id} from v{current_number} to v{target_version}")
        return True
    
    def get_version_history(self, workflow_id: str) -> List[Dict[str, Any]]:
        """Get complete version history"""
        history = []
        versions = self.get_all_versions(workflow_id)
        
        for version in versions:
            history.append({
                "version": version.version_number,
                "status": version.status.value,
                "created_by": version.created_by,
                "created_at": version.created_at.isoformat(),
                "hash": version.get_hash(),
                "tags": version.tags
            })
        
        return history
    
    def compare_versions(
        self,
        workflow_id: str,
        version1: int,
        version2: int
    ) -> Dict[str, Any]:
        """Compare two versions"""
        v1 = self.get_version(workflow_id, version1)
        v2 = self.get_version(workflow_id, version2)
        
        if not v1 or not v2:
            return {}
        
        return {
            "version1": version1,
            "version2": version2,
            "v1_definition": v1.definition,
            "v2_definition": v2.definition,
            "v1_hash": v1.get_hash(),
            "v2_hash": v2.get_hash(),
            "identical": v1.get_hash() == v2.get_hash()
        }
    
    def export_version(
        self,
        workflow_id: str,
        version_number: int,
        filepath: str
    ) -> bool:
        """Export version to file"""
        version = self.get_version(workflow_id, version_number)
        if not version:
            return False
        
        try:
            with open(filepath, 'w') as f:
                json.dump(version.to_dict(), f, indent=2, default=str)
            logger.info(f"Exported version {version_number} to {filepath}")
            return True
        except Exception as e:
            logger.error(f"Error exporting version: {e}")
            return False
    
    def import_version(
        self,
        workflow_id: str,
        filepath: str,
        imported_by: str
    ) -> Optional[WorkflowVersion]:
        """Import version from file"""
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
            
            version = WorkflowVersion(
                workflow_id=workflow_id,
                version_number=len(self.versions.get(workflow_id, [])) + 1,
                definition=data.get("definition", {}),
                status=VersionStatus.DRAFT,
                created_by=imported_by,
                created_at=datetime.now(),
                description=data.get("description", ""),
                tags=data.get("tags", [])
            )
            
            if workflow_id not in self.versions:
                self.versions[workflow_id] = []
            
            self.versions[workflow_id].append(version)
            logger.info(f"Imported version {version.version_number}")
            return version
        except Exception as e:
            logger.error(f"Error importing version: {e}")
            return None
    
    def get_statistics(self, workflow_id: str) -> Dict[str, Any]:
        """Get version statistics"""
        versions = self.get_all_versions(workflow_id)
        
        if not versions:
            return {}
        
        statuses = {}
        for version in versions:
            status = version.status.value
            statuses[status] = statuses.get(status, 0) + 1
        
        return {
            "workflow_id": workflow_id,
            "total_versions": len(versions),
            "current_version": self.current_versions.get(workflow_id, 0),
            "status_breakdown": statuses,
            "oldest_version": versions[0].created_at.isoformat() if versions else None,
            "latest_version": versions[-1].created_at.isoformat() if versions else None
        }
