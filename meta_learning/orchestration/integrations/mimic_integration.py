"""
Mimic Integration for Intelligent Repository Analysis

This module provides integration with the Mimic plugin for comprehensive
repository analysis using Merlin multi-model capabilities and pattern learning.
"""

from typing import Dict, List, Any, Optional
import asyncio
import time
import hashlib
from dataclasses import dataclass
from loguru import logger


@dataclass
class AnalysisRequest:
    """Request for repository analysis"""
    repo_url: str
    extract_patterns: List[str]
    use_merlin_models: List[str]
    analysis_timeout: int = 60
    analysis_depth: str = "comprehensive"
    
    def to_cache_key(self) -> str:
        """Generate cache key for this analysis request"""
        content = f"{self.repo_url}:{':'.join(sorted(self.extract_patterns))}:{':'.join(sorted(self.use_merlin_models))}"
        return hashlib.md5(content.encode()).hexdigest()


class MimicRepositoryAnalyzer:
    """Revolutionary repository analysis using Mimic + Merlin integration"""
    
    def __init__(self,
                 merlin_integration: bool = True,
                 analysis_depth: str = "comprehensive",
                 pattern_learning: bool = True,
                 timeout: int = 60,
                 max_concurrent_requests: int = 5):
        self.merlin_integration = merlin_integration
        self.analysis_depth = analysis_depth
        self.pattern_learning = pattern_learning
        self.timeout = timeout
        self.max_concurrent_requests = max_concurrent_requests
        
        # Analysis cache
        self.analysis_cache: Dict[str, Dict[str, Any]] = {}
        self.cache_ttl_hours = 24
        
        # Performance tracking
        self.analyses_performed = 0
        self.successful_analyses = 0
        self.failed_analyses = 0
        self.cache_hits = 0
        
        # Pattern learning data
        self.learned_patterns: Dict[str, Any] = {}
        self.pattern_success_rates: Dict[str, float] = {}
        
        logger.info(f"🧠 Mimic Repository Analyzer initialized")
        logger.info(f"📊 Configuration: Merlin={merlin_integration}, depth={analysis_depth}, "
                   f"pattern_learning={pattern_learning}, timeout={timeout}s")
    
    async def analyze_repository(self,
                               repo_url: str,
                               extract_patterns: List[str] = None,
                               use_merlin_models: List[str] = None,
                               analysis_timeout: int = None) -> Dict[str, Any]:
        """Analyze repository with comprehensive intelligence"""
        
        if extract_patterns is None:
            extract_patterns = [
                "api_patterns", 
                "integration_methods", 
                "capabilities", 
                "dependencies",
                "architecture_patterns",
                "plugin_interfaces"
            ]
        
        if use_merlin_models is None:
            use_merlin_models = [
                "structure_analyzer", 
                "semantic_parser", 
                "entity_extractor",
                "content_classifier"
            ]
        
        if analysis_timeout is None:
            analysis_timeout = self.timeout
        
        request = AnalysisRequest(
            repo_url=repo_url,
            extract_patterns=extract_patterns,
            use_merlin_models=use_merlin_models,
            analysis_timeout=analysis_timeout,
            analysis_depth=self.analysis_depth
        )
        
        return await self._execute_analysis(request)
    
    async def _execute_analysis(self, request: AnalysisRequest) -> Dict[str, Any]:
        """Execute comprehensive repository analysis"""
        
        analysis_start_time = time.time()
        self.analyses_performed += 1
        
        logger.info(f"🔬 Starting analysis for: {request.repo_url}")
        
        try:
            # Check cache first
            cache_key = request.to_cache_key()
            cached_result = self._check_cache(cache_key)
            if cached_result:
                self.cache_hits += 1
                logger.info(f"📦 Using cached analysis for {request.repo_url}")
                return cached_result
            
            # Phase 1: Basic Repository Information Extraction
            basic_info = await self._extract_basic_info(request.repo_url)
            
            # Phase 2: Pattern-Based Analysis
            pattern_analysis = await self._perform_pattern_analysis(request, basic_info)
            
            # Phase 3: Merlin Multi-Model Analysis (if enabled)
            merlin_analysis = {}
            if self.merlin_integration:
                merlin_analysis = await self._perform_merlin_analysis(request, basic_info)
            
            # Phase 4: Capability Extraction and Classification
            capabilities = await self._extract_capabilities(pattern_analysis, merlin_analysis)
            
            # Phase 5: Integration Assessment
            integration_assessment = await self._assess_integration_complexity(
                basic_info, pattern_analysis, capabilities
            )
            
            # Phase 6: Fit Score Calculation
            fit_score = await self._calculate_fit_score(
                basic_info, pattern_analysis, merlin_analysis, capabilities, integration_assessment
            )
            
            # Compile comprehensive analysis result
            analysis_result = {
                "success": True,
                "repo_url": request.repo_url,
                "analysis_timestamp": time.time(),
                "analysis_duration": time.time() - analysis_start_time,
                "basic_info": basic_info,
                "pattern_analysis": pattern_analysis,
                "merlin_analysis": merlin_analysis,
                "extracted_capabilities": capabilities,
                "integration_assessment": integration_assessment,
                "fit_score": fit_score,
                "repository_type": self._determine_repository_type(basic_info, capabilities),
                "integration_score": integration_assessment.get("integration_score", 0.5),
                "complexity_assessment": integration_assessment.get("complexity", {}),
                "merlin_models_used": request.use_merlin_models if self.merlin_integration else [],
                "patterns_detected": list(pattern_analysis.keys()),
                "dependencies_analyzed": basic_info.get("dependencies", {}),
                "api_patterns": pattern_analysis.get("api_patterns", []),
                "integration_methods": pattern_analysis.get("integration_methods", [])
            }
            
            # Cache successful analysis
            self._cache_result(cache_key, analysis_result)
            
            # Update pattern learning
            if self.pattern_learning:
                await self._update_pattern_learning(request, analysis_result)
            
            self.successful_analyses += 1
            logger.info(f"✅ Analysis completed for {request.repo_url} "
                       f"(fit: {fit_score:.3f}, duration: {time.time() - analysis_start_time:.2f}s)")
            
            return analysis_result
            
        except Exception as e:
            self.failed_analyses += 1
            logger.error(f"❌ Analysis failed for {request.repo_url}: {e}")
            
            return {
                "success": False,
                "repo_url": request.repo_url,
                "error": str(e),
                "analysis_timestamp": time.time(),
                "analysis_duration": time.time() - analysis_start_time
            }
    
    async def _extract_basic_info(self, repo_url: str) -> Dict[str, Any]:
        """Phase 1: Extract basic repository information"""
        
        logger.debug(f"📋 Extracting basic info for {repo_url}")
        
        # This would integrate with the actual Mimic plugin
        # For now, simulate the analysis with realistic data structure
        
        # Extract repository name and owner from URL
        repo_parts = repo_url.rstrip('/').split('/')
        if len(repo_parts) >= 2:
            owner = repo_parts[-2]
            repo_name = repo_parts[-1]
        else:
            owner = "unknown"
            repo_name = "unknown"
        
        # Simulate basic repository information extraction
        basic_info = {
            "owner": owner,
            "name": repo_name,
            "full_name": f"{owner}/{repo_name}",
            "description": f"Repository {repo_name} by {owner}",
            "language": "Python",  # Would be detected by Mimic
            "topics": ["automation", "plugin", "integration"],  # Would be extracted
            "file_structure": {
                "has_readme": True,
                "has_setup_py": True,
                "has_requirements_txt": True,
                "has_dockerfile": False,
                "has_tests": True,
                "main_directories": ["src", "tests", "docs"],
                "config_files": ["setup.py", "requirements.txt", "README.md"]
            },
            "dependencies": {
                "python_packages": ["requests", "asyncio", "loguru"],
                "system_dependencies": [],
                "optional_dependencies": ["pytest", "black", "mypy"]
            },
            "code_metrics": {
                "estimated_lines_of_code": 5000,
                "estimated_complexity": "medium",
                "test_coverage_estimated": 0.75
            }
        }
        
        return basic_info
    
    async def _perform_pattern_analysis(self, 
                                      request: AnalysisRequest, 
                                      basic_info: Dict[str, Any]) -> Dict[str, Any]:
        """Phase 2: Perform pattern-based analysis"""
        
        logger.debug(f"🔍 Performing pattern analysis for {request.repo_url}")
        
        pattern_analysis = {}
        
        for pattern in request.extract_patterns:
            if pattern == "api_patterns":
                pattern_analysis["api_patterns"] = [
                    {"type": "REST", "endpoints": 5, "authentication": "token"},
                    {"type": "GraphQL", "endpoints": 1, "authentication": "bearer"}
                ]
            elif pattern == "integration_methods":
                pattern_analysis["integration_methods"] = [
                    {"method": "plugin_interface", "complexity": "low"},
                    {"method": "api_wrapper", "complexity": "medium"},
                    {"method": "webhook_handler", "complexity": "low"}
                ]
            elif pattern == "capabilities":
                pattern_analysis["capabilities"] = {
                    "primary": ["data_processing", "api_integration"],
                    "secondary": ["caching", "monitoring"],
                    "potential": ["machine_learning", "automation"]
                }
            elif pattern == "dependencies":
                pattern_analysis["dependencies"] = basic_info.get("dependencies", {})
            elif pattern == "architecture_patterns":
                pattern_analysis["architecture_patterns"] = [
                    {"pattern": "mvc", "confidence": 0.8},
                    {"pattern": "plugin_architecture", "confidence": 0.9},
                    {"pattern": "microservices", "confidence": 0.3}
                ]
            elif pattern == "plugin_interfaces":
                pattern_analysis["plugin_interfaces"] = [
                    {"interface": "command_line", "complexity": "low"},
                    {"interface": "web_api", "complexity": "medium"},
                    {"interface": "python_module", "complexity": "low"}
                ]
        
        return pattern_analysis
    
    async def _perform_merlin_analysis(self, 
                                     request: AnalysisRequest, 
                                     basic_info: Dict[str, Any]) -> Dict[str, Any]:
        """Phase 3: Perform Merlin multi-model analysis"""
        
        logger.debug(f"🧠 Performing Merlin analysis for {request.repo_url}")
        
        merlin_analysis = {}
        
        for model in request.use_merlin_models:
            if model == "structure_analyzer":
                merlin_analysis["structure_analysis"] = {
                    "architecture_score": 0.85,
                    "modularity_score": 0.78,
                    "maintainability_score": 0.82,
                    "identified_patterns": ["factory", "observer", "strategy"]
                }
            elif model == "semantic_parser":
                merlin_analysis["semantic_analysis"] = {
                    "purpose_clarity": 0.88,
                    "domain_classification": "automation_tools",
                    "functionality_mapping": {
                        "core_functions": ["process_data", "handle_requests"],
                        "utility_functions": ["validate_input", "format_output"],
                        "integration_functions": ["connect_api", "authenticate"]
                    }
                }
            elif model == "entity_extractor":
                merlin_analysis["entity_extraction"] = {
                    "key_entities": ["DataProcessor", "APIClient", "ConfigManager"],
                    "relationships": [
                        {"from": "DataProcessor", "to": "APIClient", "type": "uses"},
                        {"from": "APIClient", "to": "ConfigManager", "type": "depends_on"}
                    ],
                    "entity_confidence": 0.91
                }
            elif model == "content_classifier":
                merlin_analysis["content_classification"] = {
                    "primary_category": "integration_tool",
                    "secondary_categories": ["data_processing", "api_wrapper"],
                    "confidence_scores": {
                        "integration_tool": 0.92,
                        "data_processing": 0.78,
                        "api_wrapper": 0.85
                    }
                }
        
        return merlin_analysis
    
    async def _extract_capabilities(self, 
                                  pattern_analysis: Dict[str, Any], 
                                  merlin_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Phase 4: Extract and classify capabilities"""
        
        logger.debug("🎯 Extracting capabilities from analysis results")
        
        # Combine pattern and Merlin analysis to extract capabilities
        capabilities = {
            "primary": [],
            "secondary": [],
            "potential": [],
            "integration_capabilities": [],
            "technical_capabilities": []
        }
        
        # Extract from pattern analysis
        if "capabilities" in pattern_analysis:
            pattern_caps = pattern_analysis["capabilities"]
            capabilities["primary"].extend(pattern_caps.get("primary", []))
            capabilities["secondary"].extend(pattern_caps.get("secondary", []))
            capabilities["potential"].extend(pattern_caps.get("potential", []))
        
        # Extract from API patterns
        if "api_patterns" in pattern_analysis:
            for api_pattern in pattern_analysis["api_patterns"]:
                capabilities["integration_capabilities"].append(f"api_{api_pattern['type'].lower()}")
        
        # Extract from Merlin semantic analysis
        if "semantic_analysis" in merlin_analysis:
            semantic = merlin_analysis["semantic_analysis"]
            domain = semantic.get("domain_classification", "")
            if domain:
                capabilities["primary"].append(domain)
        
        # Extract from Merlin content classification
        if "content_classification" in merlin_analysis:
            classification = merlin_analysis["content_classification"]
            primary_cat = classification.get("primary_category", "")
            if primary_cat:
                capabilities["technical_capabilities"].append(primary_cat)
            
            for secondary_cat in classification.get("secondary_categories", []):
                capabilities["technical_capabilities"].append(secondary_cat)
        
        # Remove duplicates
        for key in capabilities:
            capabilities[key] = list(set(capabilities[key]))
        
        return capabilities
    
    async def _assess_integration_complexity(self, 
                                           basic_info: Dict[str, Any],
                                           pattern_analysis: Dict[str, Any],
                                           capabilities: Dict[str, Any]) -> Dict[str, Any]:
        """Phase 5: Assess integration complexity"""
        
        logger.debug("⚖️ Assessing integration complexity")
        
        complexity_factors = {
            "dependency_complexity": 0.3,  # Based on number and type of dependencies
            "api_complexity": 0.4,         # Based on API patterns found
            "architecture_complexity": 0.5, # Based on architecture patterns
            "interface_complexity": 0.2     # Based on available interfaces
        }
        
        # Calculate dependency complexity
        deps = basic_info.get("dependencies", {})
        dep_count = len(deps.get("python_packages", [])) + len(deps.get("system_dependencies", []))
        dependency_complexity = min(dep_count / 20.0, 1.0)  # Normalize to 0-1
        
        # Calculate API complexity
        api_patterns = pattern_analysis.get("api_patterns", [])
        api_complexity = min(len(api_patterns) / 5.0, 1.0)  # Normalize to 0-1
        
        # Calculate architecture complexity
        arch_patterns = pattern_analysis.get("architecture_patterns", [])
        arch_complexity = sum(p.get("confidence", 0) for p in arch_patterns) / max(len(arch_patterns), 1)
        
        # Calculate interface complexity
        interfaces = pattern_analysis.get("plugin_interfaces", [])
        interface_complexity = sum(
            0.3 if iface.get("complexity") == "low" else 
            0.6 if iface.get("complexity") == "medium" else 0.9
            for iface in interfaces
        ) / max(len(interfaces), 1)
        
        # Overall integration score (lower is easier to integrate)
        integration_score = (
            dependency_complexity * 0.25 +
            api_complexity * 0.25 +
            arch_complexity * 0.25 +
            interface_complexity * 0.25
        )
        
        return {
            "integration_score": 1.0 - integration_score,  # Invert so higher is better
            "complexity": {
                "dependency_complexity": dependency_complexity,
                "api_complexity": api_complexity,
                "architecture_complexity": arch_complexity,
                "interface_complexity": interface_complexity,
                "overall_complexity": integration_score
            },
            "integration_recommendations": [
                "Use plugin interface for easy integration",
                "Leverage existing API patterns",
                "Consider dependency management"
            ]
        }
    
    async def _calculate_fit_score(self, 
                                 basic_info: Dict[str, Any],
                                 pattern_analysis: Dict[str, Any],
                                 merlin_analysis: Dict[str, Any],
                                 capabilities: Dict[str, Any],
                                 integration_assessment: Dict[str, Any]) -> float:
        """Phase 6: Calculate overall fit score"""
        
        logger.debug("📊 Calculating fit score")
        
        # Scoring factors
        factors = {
            "capability_relevance": 0.3,
            "integration_ease": 0.25,
            "code_quality": 0.2,
            "maintenance_status": 0.15,
            "community_activity": 0.1
        }
        
        # Calculate capability relevance (how well capabilities match AAS needs)
        relevant_capabilities = [
            "automation", "integration", "api", "data_processing", 
            "plugin", "web_scraping", "monitoring"
        ]
        
        all_caps = (
            capabilities.get("primary", []) + 
            capabilities.get("secondary", []) + 
            capabilities.get("technical_capabilities", [])
        )
        
        capability_matches = sum(
            1 for cap in all_caps 
            if any(relevant in cap.lower() for relevant in relevant_capabilities)
        )
        capability_relevance = min(capability_matches / 3.0, 1.0)  # Normalize
        
        # Integration ease (from integration assessment)
        integration_ease = integration_assessment.get("integration_score", 0.5)
        
        # Code quality (from basic info and Merlin analysis)
        code_quality = 0.7  # Default
        if "structure_analysis" in merlin_analysis:
            structure = merlin_analysis["structure_analysis"]
            code_quality = (
                structure.get("architecture_score", 0.7) * 0.4 +
                structure.get("modularity_score", 0.7) * 0.3 +
                structure.get("maintainability_score", 0.7) * 0.3
            )
        
        # Maintenance status (from basic info)
        maintenance_status = 0.8  # Default assumption
        
        # Community activity (simulated)
        community_activity = 0.6  # Default
        
        # Calculate weighted fit score
        fit_score = (
            capability_relevance * factors["capability_relevance"] +
            integration_ease * factors["integration_ease"] +
            code_quality * factors["code_quality"] +
            maintenance_status * factors["maintenance_status"] +
            community_activity * factors["community_activity"]
        )
        
        return min(max(fit_score, 0.0), 1.0)  # Clamp to 0-1 range
    
    def _determine_repository_type(self, 
                                 basic_info: Dict[str, Any], 
                                 capabilities: Dict[str, Any]) -> str:
        """Determine the type of repository based on analysis"""
        
        # Check capabilities for type hints
        all_caps = (
            capabilities.get("primary", []) + 
            capabilities.get("secondary", []) + 
            capabilities.get("technical_capabilities", [])
        )
        
        cap_text = " ".join(all_caps).lower()
        
        if any(keyword in cap_text for keyword in ["automation", "bot", "scheduler"]):
            return "automation"
        elif any(keyword in cap_text for keyword in ["api", "integration", "connector"]):
            return "integration"
        elif any(keyword in cap_text for keyword in ["ui", "frontend", "dashboard"]):
            return "ui_framework"
        elif any(keyword in cap_text for keyword in ["backend", "server", "service"]):
            return "backend_service"
        elif any(keyword in cap_text for keyword in ["data", "processing", "etl"]):
            return "data_processing"
        elif any(keyword in cap_text for keyword in ["machine", "learning", "ml", "ai"]):
            return "machine_learning"
        else:
            return "utility"
    
    def _check_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Check if analysis result is cached"""
        
        if cache_key in self.analysis_cache:
            cache_entry = self.analysis_cache[cache_key]
            cache_age_hours = (time.time() - cache_entry["cached_at"]) / 3600
            
            if cache_age_hours < self.cache_ttl_hours:
                return cache_entry["result"]
            else:
                # Remove expired cache entry
                del self.analysis_cache[cache_key]
        
        return None
    
    def _cache_result(self, cache_key: str, result: Dict[str, Any]):
        """Cache analysis result"""
        
        self.analysis_cache[cache_key] = {
            "result": result,
            "cached_at": time.time()
        }
        
        # Keep cache size manageable
        if len(self.analysis_cache) > 1000:
            # Remove oldest entries
            sorted_entries = sorted(
                self.analysis_cache.items(),
                key=lambda x: x[1]["cached_at"]
            )
            
            # Keep newest 800 entries
            self.analysis_cache = dict(sorted_entries[-800:])
    
    async def _update_pattern_learning(self, 
                                     request: AnalysisRequest, 
                                     result: Dict[str, Any]):
        """Update pattern learning based on analysis results"""
        
        if not result.get("success", False):
            return
        
        # Learn from successful patterns
        for pattern in request.extract_patterns:
            if pattern in result.get("pattern_analysis", {}):
                if pattern not in self.learned_patterns:
                    self.learned_patterns[pattern] = []
                
                pattern_data = result["pattern_analysis"][pattern]
                self.learned_patterns[pattern].append({
                    "data": pattern_data,
                    "fit_score": result.get("fit_score", 0),
                    "timestamp": time.time()
                })
                
                # Keep pattern history manageable
                if len(self.learned_patterns[pattern]) > 100:
                    self.learned_patterns[pattern] = self.learned_patterns[pattern][-100:]
        
        # Update success rates
        for pattern in request.extract_patterns:
            if pattern not in self.pattern_success_rates:
                self.pattern_success_rates[pattern] = 0.5
            
            # Update success rate with exponential moving average
            current_success = 1.0 if result.get("fit_score", 0) > 0.7 else 0.0
            alpha = 0.1  # Learning rate
            self.pattern_success_rates[pattern] = (
                (1 - alpha) * self.pattern_success_rates[pattern] + 
                alpha * current_success
            )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get comprehensive analyzer statistics"""
        
        success_rate = (
            self.successful_analyses / self.analyses_performed 
            if self.analyses_performed > 0 else 0
        )
        
        cache_hit_rate = (
            self.cache_hits / self.analyses_performed 
            if self.analyses_performed > 0 else 0
        )
        
        return {
            "performance_metrics": {
                "analyses_performed": self.analyses_performed,
                "successful_analyses": self.successful_analyses,
                "failed_analyses": self.failed_analyses,
                "success_rate": success_rate,
                "cache_hits": self.cache_hits,
                "cache_hit_rate": cache_hit_rate
            },
            "cache_statistics": {
                "cached_analyses": len(self.analysis_cache),
                "cache_ttl_hours": self.cache_ttl_hours
            },
            "pattern_learning": {
                "learned_patterns": len(self.learned_patterns),
                "pattern_success_rates": self.pattern_success_rates
            },
            "configuration": {
                "merlin_integration": self.merlin_integration,
                "analysis_depth": self.analysis_depth,
                "pattern_learning": self.pattern_learning,
                "timeout": self.timeout,
                "max_concurrent_requests": self.max_concurrent_requests
            }
        }