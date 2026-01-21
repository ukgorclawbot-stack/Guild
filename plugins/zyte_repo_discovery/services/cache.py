"""Caching and database layer for repository discovery results."""

import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from loguru import logger

try:
    from sqlalchemy import create_engine, Column, String, Float, DateTime, JSON, Boolean, Integer, ForeignKey
    from sqlalchemy.ext.declarative import declarative_base
    from sqlalchemy.orm import sessionmaker, relationship
except ImportError:
    logger.warning("SQLAlchemy not installed; cache layer will use file-based storage")
    create_engine = None
    declarative_base = None

from models.repo import Repository, AnalysisResult, DiscoveryFilter


Base = declarative_base() if declarative_base else None


class RepositoryRecord(Base if Base else object):
    """Database record for cached repository metadata."""
    
    __tablename__ = "repositories"
    
    if Base:
        id = Column(Integer, primary_key=True)
        full_name = Column(String, unique=True, index=True)
        owner = Column(String)
        name = Column(String)
        url = Column(String)
        metadata = Column(JSON)
        created_at = Column(DateTime, default=datetime.utcnow)
        updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
        
        # Relationships
        analysis_results = relationship("AnalysisResultRecord", back_populates="repository", cascade="all, delete-orphan")


class AnalysisResultRecord(Base if Base else object):
    """Database record for cached analysis results."""
    
    __tablename__ = "analysis_results"
    
    if Base:
        id = Column(Integer, primary_key=True)
        repository_id = Column(Integer, ForeignKey("repositories.id"), index=True)
        full_name = Column(String)
        url = Column(String)
        
        category = Column(String)
        fit_score = Column(Float)
        code_quality_score = Column(Float)
        maturity_score = Column(Float)
        synergy_score = Column(Float)
        repurpose_cost_score = Column(Float)
        dependency_score = Column(Float)
        confidence = Column(Float)
        
        suggested_use_case = Column(String)
        integration_recommendation = Column(String)
        risk_factors = Column(JSON)
        opportunities = Column(JSON)
        
        analysis_timestamp = Column(DateTime, default=datetime.utcnow)
        plugin_version = Column(String)
        notes = Column(String)
        
        is_valid = Column(Boolean, default=True)  # Mark as invalid if cache expires
        
        # Relationships
        repository = relationship("RepositoryRecord", back_populates="analysis_results")


class RepositoryCache:
    """File and database caching layer for repository discovery."""
    
    def __init__(self, db_path: str = "artifacts/zyte_discovery.db", cache_ttl_days: int = 30):
        """Initialize cache with optional SQLite backend.
        
        Args:
            db_path: Path to SQLite database file
            cache_ttl_days: Cache time-to-live in days
        """
        self.db_path = Path(db_path)
        self.cache_ttl_days = cache_ttl_days
        self.cache_ttl = timedelta(days=cache_ttl_days)
        
        self._session = None
        self._engine = None
        
        if create_engine and Base:
            self._init_db()
    
    def _init_db(self):
        """Initialize SQLite database."""
        try:
            db_url = f"sqlite:///{self.db_path}"
            self._engine = create_engine(db_url, echo=False)
            Base.metadata.create_all(self._engine)
            Session = sessionmaker(bind=self._engine)
            self._session = Session()
            logger.info(f"Repository cache initialized at {self.db_path}")
        except Exception as e:
            logger.error(f"Failed to initialize cache database: {e}")
            self._session = None
            self._engine = None
    
    def save_repository(self, repo: Repository) -> bool:
        """Save repository metadata to cache.
        
        Args:
            repo: Repository object to cache
            
        Returns:
            True if saved successfully, False otherwise
        """
        if not self._session:
            logger.warning("Cache database not available; skipping repository save")
            return False
        
        try:
            record = RepositoryRecord(
                full_name=repo.full_name,
                owner=repo.owner,
                name=repo.name,
                url=repo.url,
                metadata=repo.dict()
            )
            self._session.merge(record)
            self._session.commit()
            logger.debug(f"Cached repository: {repo.full_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to save repository to cache: {e}")
            self._session.rollback()
            return False
    
    def save_analysis_result(self, result: AnalysisResult) -> bool:
        """Save analysis result to cache.
        
        Args:
            result: AnalysisResult object to cache
            
        Returns:
            True if saved successfully, False otherwise
        """
        if not self._session:
            logger.warning("Cache database not available; skipping analysis save")
            return False
        
        try:
            record = AnalysisResultRecord(
                full_name=result.full_name,
                url=result.repository_url,
                category=result.category.value,
                fit_score=result.fit_score,
                code_quality_score=result.code_quality_score,
                maturity_score=result.maturity_score,
                synergy_score=result.synergy_score,
                repurpose_cost_score=result.repurpose_cost_score,
                dependency_score=result.dependency_score,
                confidence=result.confidence,
                suggested_use_case=result.suggested_use_case,
                integration_recommendation=result.integration_recommendation,
                risk_factors=result.risk_factors,
                opportunities=result.opportunities,
                analysis_timestamp=result.analysis_timestamp,
                plugin_version=result.plugin_version,
                notes=result.notes
            )
            self._session.merge(record)
            self._session.commit()
            logger.debug(f"Cached analysis result: {result.full_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to save analysis result to cache: {e}")
            self._session.rollback()
            return False
    
    def get_cached_repositories(self, filter_: Optional[DiscoveryFilter] = None) -> List[Repository]:
        """Retrieve cached repositories with optional filtering.
        
        Args:
            filter_: Optional DiscoveryFilter for querying
            
        Returns:
            List of cached Repository objects
        """
        if not self._session:
            logger.warning("Cache database not available; returning empty list")
            return []
        
        try:
            query = self._session.query(RepositoryRecord)
            
            # Apply filters if provided
            if filter_:
                # Note: Real filtering logic would go here based on filter_ fields
                pass
            
            records = query.all()
            repos = [Repository(**json.loads(record.metadata)) for record in records]
            logger.debug(f"Retrieved {len(repos)} cached repositories")
            return repos
        except Exception as e:
            logger.error(f"Failed to retrieve cached repositories: {e}")
            return []
    
    def get_cached_analysis_results(self, fit_score_min: float = 0.0) -> List[AnalysisResult]:
        """Retrieve cached analysis results, filtering expired entries.
        
        Args:
            fit_score_min: Minimum fit score filter (0-1)
            
        Returns:
            List of valid AnalysisResult objects
        """
        if not self._session:
            logger.warning("Cache database not available; returning empty list")
            return []
        
        try:
            now = datetime.utcnow()
            query = self._session.query(AnalysisResultRecord).filter(
                AnalysisResultRecord.is_valid == True,
                AnalysisResultRecord.fit_score >= fit_score_min,
                AnalysisResultRecord.analysis_timestamp > (now - self.cache_ttl)
            )
            
            records = query.all()
            results = []
            
            for record in records:
                result = AnalysisResult(
                    full_name=record.full_name,
                    repository_url=record.url,
                    category=record.category,
                    fit_score=record.fit_score,
                    code_quality_score=record.code_quality_score,
                    maturity_score=record.maturity_score,
                    synergy_score=record.synergy_score,
                    repurpose_cost_score=record.repurpose_cost_score,
                    dependency_score=record.dependency_score,
                    confidence=record.confidence,
                    suggested_use_case=record.suggested_use_case,
                    integration_recommendation=record.integration_recommendation,
                    risk_factors=record.risk_factors or [],
                    opportunities=record.opportunities or [],
                    analysis_timestamp=record.analysis_timestamp,
                    plugin_version=record.plugin_version,
                    notes=record.notes
                )
                results.append(result)
            
            logger.debug(f"Retrieved {len(results)} valid analysis results")
            return results
        except Exception as e:
            logger.error(f"Failed to retrieve cached analysis results: {e}")
            return []
    
    def invalidate_old_entries(self) -> int:
        """Mark expired cache entries as invalid and optionally delete them.
        
        Returns:
            Number of entries invalidated
        """
        if not self._session:
            return 0
        
        try:
            cutoff_date = datetime.utcnow() - self.cache_ttl
            
            # Mark analysis results as invalid if older than TTL
            count = self._session.query(AnalysisResultRecord).filter(
                AnalysisResultRecord.analysis_timestamp < cutoff_date
            ).update({"is_valid": False})
            
            self._session.commit()
            logger.info(f"Invalidated {count} expired cache entries")
            return count
        except Exception as e:
            logger.error(f"Failed to invalidate old cache entries: {e}")
            self._session.rollback()
            return 0
    
    def clear_cache(self) -> bool:
        """Clear all cache data.
        
        Returns:
            True if cleared successfully, False otherwise
        """
        if not self._session:
            return False
        
        try:
            self._session.query(AnalysisResultRecord).delete()
            self._session.query(RepositoryRecord).delete()
            self._session.commit()
            logger.info("Cache cleared")
            return True
        except Exception as e:
            logger.error(f"Failed to clear cache: {e}")
            self._session.rollback()
            return False
    
    def close(self):
        """Close database connection."""
        if self._session:
            self._session.close()
            logger.debug("Cache connection closed")
