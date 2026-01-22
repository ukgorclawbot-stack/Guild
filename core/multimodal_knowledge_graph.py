"""
Multi-Modal Knowledge Graph (MMKG) for AAS-208

Provides knowledge graph storage and cross-modal search for error recovery patterns,
code documentation, and system insights.
"""

from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enum import Enum
from loguru import logger


class EntityType(Enum):
    """Types of entities in the knowledge graph."""
    ERROR = "error"
    SOLUTION = "solution"
    CODE_FUNCTION = "code_function"
    CODE_CLASS = "code_class"
    CODE_MODULE = "code_module"
    DOCUMENTATION = "documentation"
    CONFIG = "config"
    PATTERN = "pattern"
    INSIGHT = "insight"


class RelationType(Enum):
    """Types of relationships in the knowledge graph."""
    RESOLVES = "resolves"
    CAUSES = "causes"
    DEPENDS_ON = "depends_on"
    SIMILAR_TO = "similar_to"
    DOCUMENTED_IN = "documented_in"
    CONFIGURED_BY = "configured_by"
    LEARNED_FROM = "learned_from"


@dataclass
class Entity:
    """Represents an entity in the knowledge graph."""
    name: str
    entity_type: EntityType
    description: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    embedding: Optional[List[float]] = None
    
    def __hash__(self):
        return hash((self.name, self.entity_type.value))
    
    def __eq__(self, other):
        if not isinstance(other, Entity):
            return False
        return self.name == other.name and self.entity_type == other.entity_type


@dataclass
class Relationship:
    """Represents a relationship between entities."""
    source: Entity
    target: Entity
    relation_type: RelationType
    confidence: float = 1.0
    metadata: Optional[Dict[str, Any]] = None


class MultiModalKnowledgeGraph:
    """
    Multi-Modal Knowledge Graph for storing and retrieving error recovery patterns,
    code documentation, and system insights across multiple modalities.
    """
    
    def __init__(self, config: Optional[Any] = None, db: Optional[Any] = None):
        """
        Initialize the Multi-Modal Knowledge Graph.
        
        Args:
            config: AAS configuration object
            db: Database manager instance
        """
        self.config = config
        self.db = db
        
        # In-memory graph representation (can be persisted via db)
        self.entities: Dict[str, Entity] = {}
        self.relationships: List[Relationship] = []
        
        logger.debug("📊 Multi-Modal Knowledge Graph initialized")
    
    def add_entity(
        self,
        name: str,
        entity_type: EntityType,
        description: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Entity:
        """Add an entity to the knowledge graph."""
        entity = Entity(
            name=name,
            entity_type=entity_type,
            description=description,
            metadata=metadata or {}
        )
        self.entities[f"{entity_type.value}:{name}"] = entity
        logger.debug(f"Added entity: {entity_type.value}:{name}")
        return entity
    
    def add_relationship(
        self,
        source: Entity,
        target: Entity,
        relation_type: RelationType,
        confidence: float = 1.0,
    ) -> Relationship:
        """Add a relationship between entities."""
        rel = Relationship(
            source=source,
            target=target,
            relation_type=relation_type,
            confidence=confidence
        )
        self.relationships.append(rel)
        logger.debug(f"Added relationship: {source.name} -> {target.name} ({relation_type.value})")
        return rel
    
    def search_by_modality(
        self,
        query: str,
        modalities: Optional[List[str]] = None,
        limit: int = 5,
    ) -> List[Entity]:
        """
        Search entities across modalities.
        
        Args:
            query: Search query string
            modalities: List of modalities to search (e.g., ["code", "config", "docs"])
            limit: Maximum number of results to return
            
        Returns:
            List of matching entities ranked by relevance
        """
        modalities = modalities or ["code", "config", "docs"]
        results = []
        
        # Simple string matching for now (can be enhanced with semantic search)
        query_lower = query.lower()
        for entity_key, entity in self.entities.items():
            if (query_lower in entity.name.lower() or
                    (entity.description and
                     query_lower in entity.description.lower())):
                results.append(entity)
        
        return results[:limit]
    
    def find_solutions(
        self,
        error_signature: str,
        category: Optional[str] = None,
        limit: int = 5,
    ) -> List[Entity]:
        """
        Find solution entities related to an error.
        
        Args:
            error_signature: Error signature or hash
            category: Error category filter
            limit: Maximum results to return
            
        Returns:
            List of relevant solution entities
        """
        solutions = []
        
        # Search for entities that resolve the error
        for rel in self.relationships:
            if (rel.relation_type == RelationType.RESOLVES and
                    error_signature.lower() in rel.source.name.lower()):
                solutions.append(rel.target)
        
        return solutions[:limit]
    
    def cross_modal_search(
        self,
        query: str,
        modalities: Optional[List[str]] = None,
        source_modality: Optional[str] = None,
        target_modalities: Optional[List[str]] = None,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Search across multiple modalities and return grouped results.
        
        Args:
            query: Search query
            modalities: List of modalities to search (used if target_modalities not set)
            source_modality: Source modality (optional, for compatibility)
            target_modalities: Target modalities to search
            limit: Max results per modality
            
        Returns:
            List of result dicts with target/content structure for protocol compatibility
        """
        search_modalities = target_modalities or modalities or ["code", "config", "docs"]
        results = []
        
        for modality in search_modalities:
            entities = self.search_by_modality(
                query=query,
                modalities=[modality],
                limit=limit
            )
            for entity in entities:
                results.append({
                    "target": {
                        "name": entity.name,
                        "node_type": entity.entity_type.value,
                        "content": entity.description or entity.name,
                        "metadata": entity.metadata or {}
                    },
                    "confidence": 0.75,
                    "modality": modality
                })
        
        return results
    
    def get_entity(self, name: str, entity_type: EntityType) -> Optional[Entity]:
        """Retrieve an entity by name and type."""
        key = f"{entity_type.value}:{name}"
        return self.entities.get(key)
    
    def get_related_entities(
        self,
        entity: Entity,
        relation_type: Optional[RelationType] = None,
    ) -> List[Entity]:
        """Get entities related to the given entity."""
        related = []
        
        for rel in self.relationships:
            if rel.source == entity:
                if relation_type is None or rel.relation_type == relation_type:
                    related.append(rel.target)
            elif rel.target == entity:
                if relation_type is None or rel.relation_type == relation_type:
                    related.append(rel.source)
        
        return related
    
    def get_insights(self) -> Dict[str, Any]:
        """Get aggregate insights from the knowledge graph."""
        return {
            "total_entities": len(self.entities),
            "total_relationships": len(self.relationships),
            "entity_types": {
                et.value: sum(1 for e in self.entities.values() if e.entity_type == et)
                for et in EntityType
            },
            "relation_types": {
                rt.value: sum(1 for r in self.relationships if r.relation_type == rt)
                for rt in RelationType
            }
        }
    
    def get_graph_stats(self) -> Dict[str, Any]:
        """Get graph statistics (alias for get_insights with compatible field names)."""
        insights = self.get_insights()
        return {
            "total_nodes": insights["total_entities"],
            "total_edges": insights["total_relationships"],
            "entity_types": insights["entity_types"],
            "relation_types": insights["relation_types"]
        }
