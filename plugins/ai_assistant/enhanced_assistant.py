"""
Enhanced AI Assistant Plugin

This enhanced version adds:
- Smart model routing based on system resources
- Guild integration for collaborative AI tasks
- Mystical enhancements for improved responses
- Advanced caching and performance optimization
- Multi-model orchestration capabilities
"""

import asyncio
import json
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass
from loguru import logger
import time
import hashlib

# Import original assistant
from .assistant import AIAssistant as OriginalAIAssistant, AssistantResponse
from ..enhanced_plugin_system import EnhancedPluginBase, EnhancedPluginConfig, PluginPerformanceLevel

# Import Guild interfaces if available
try:
    from Guild.interfaces.operational_interface import GuildOperationalInterface
    from Guild.advanced.resource_aware_model_manager import ResourceAwareModelManager
    GUILD_AVAILABLE = True
except ImportError:
    GUILD_AVAILABLE = False


@dataclass
class EnhancedAssistantResponse:
    """Enhanced response with additional metadata"""
    content: str
    model: str
    response_id: Optional[str] = None
    execution_time: float = 0.0
    cached: bool = False
    mystical_enhanced: bool = False
    resource_routing: str = "unknown"
    confidence_score: float = 0.8
    enhancement_applied: List[str] = None
    
    def __post_init__(self):
        if self.enhancement_applied is None:
            self.enhancement_applied = []


class EnhancedAIAssistant(EnhancedPluginBase):
    """
    Enhanced AI Assistant with Guild integration and mystical powers.
    
    Features:
    - Intelligent model routing based on system resources
    - Response caching with semantic similarity
    - Mystical enhancements for creative responses
    - Guild task integration
    - Multi-model orchestration
    - Performance optimization
    """
    
    def __init__(self, config: EnhancedPluginConfig = None):
        # Enhanced config for AI Assistant
        if config is None:
            config = EnhancedPluginConfig(
                performance_level=PluginPerformanceLevel.ENHANCED,
                agent_capabilities=["assistant", "research", "analysis"],
                mystical_name="Merlin the Code Sage",
                elemental_affinity="code",
                enable_caching=True,
                cache_ttl_seconds=600,  # 10 minutes for AI responses
                max_concurrent_operations=3
            )
        
        super().__init__("ai_assistant", config)
        
        # Original assistant
        self.original_assistant: Optional[OriginalAIAssistant] = None
        
        # Enhanced features
        self.resource_manager: Optional[ResourceAwareModelManager] = None
        self.response_cache: Dict[str, EnhancedAssistantResponse] = {}
        self.model_performance: Dict[str, Dict[str, float]] = {}
        
        # Mystical enhancements
        self.wisdom_accumulated = 0.0
        self.inspiration_level = 1.0
        self.creative_energy = 100.0
        
        # Multi-model capabilities
        self.available_models = [
            "gpt-4", "gpt-3.5-turbo", "claude-3", "local-llama", "local-mistral"
        ]
        self.model_specializations = {
            "gpt-4": ["analysis", "reasoning", "complex_tasks"],
            "gpt-3.5-turbo": ["general", "fast_responses"],
            "claude-3": ["creative", "writing", "analysis"],
            "local-llama": ["privacy", "offline", "general"],
            "local-mistral": ["code", "technical", "fast"]
        }
    
    async def _plugin_initialize(self):
        """Initialize the enhanced AI assistant"""
        
        # Initialize original assistant
        self.original_assistant = OriginalAIAssistant(
            prefer_local=True  # Start with local preference
        )
        
        # Initialize resource manager if Guild is available
        if GUILD_AVAILABLE:
            try:
                self.resource_manager = ResourceAwareModelManager()
                await self.resource_manager.start()
                logger.info("🧠 Resource-aware model manager initialized")
            except Exception as e:
                logger.warning(f"Could not initialize resource manager: {e}")
        
        # Initialize model performance tracking
        for model in self.available_models:
            self.model_performance[model] = {
                "avg_response_time": 2.0,
                "success_rate": 0.9,
                "quality_score": 0.8,
                "cost_per_token": 0.001
            }
        
        logger.info("🧙‍♂️ Enhanced AI Assistant initialized with mystical powers")
    
    async def _plugin_start(self):
        """Start enhanced AI assistant services"""
        
        # Start mystical enhancement processes
        if self.config.enable_mystical_features:
            asyncio.create_task(self._wisdom_accumulation_loop())
            asyncio.create_task(self._creative_energy_regeneration())
        
        logger.info("✨ Enhanced AI Assistant started - Ready for mystical conversations")
    
    async def _plugin_stop(self):
        """Stop enhanced AI assistant services"""
        
        if self.resource_manager:
            await self.resource_manager.stop()
        
        logger.info("🌙 Enhanced AI Assistant stopped")
    
    async def ask(self, prompt: str, context: Optional[str] = None, 
                 system_prompt: Optional[str] = None, 
                 preferred_model: Optional[str] = None) -> EnhancedAssistantResponse:
        """Enhanced ask method with intelligent routing and caching"""
        
        return await self.execute_with_enhancement(
            "ask_question",
            self._enhanced_ask,
            prompt, context, system_prompt, preferred_model
        )
    
    async def _enhanced_ask(self, prompt: str, context: Optional[str] = None,
                          system_prompt: Optional[str] = None,
                          preferred_model: Optional[str] = None) -> EnhancedAssistantResponse:
        """Internal enhanced ask implementation"""
        
        start_time = time.time()
        
        # Generate cache key
        cache_key = self._generate_cache_key(prompt, context, system_prompt)
        
        # Check cache first
        if cache_key in self.response_cache:
            cached_response = self.response_cache[cache_key]
            cached_response.cached = True
            logger.debug("📦 Returning cached AI response")
            return cached_response
        
        # Select optimal model
        selected_model = await self._select_optimal_model(prompt, preferred_model)
        
        # Prepare messages
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if context:
            messages.append({"role": "system", "content": context})
        messages.append({"role": "user", "content": prompt})
        
        # Apply mystical pre-processing
        if self.config.enable_mystical_features:
            messages = await self._apply_mystical_preprocessing(messages)
        
        # Get response from original assistant
        try:
            if self.resource_manager:
                # Use resource-aware routing
                response_content = await self._get_resource_aware_response(messages, selected_model)
                resource_routing = "resource_aware"
            else:
                # Use original assistant
                response_content = await self.original_assistant.ask(
                    prompt, context, system_prompt
                )
                resource_routing = "original"
            
            # Apply mystical post-processing
            if self.config.enable_mystical_features:
                response_content, enhancements = await self._apply_mystical_postprocessing(
                    response_content, prompt
                )
            else:
                enhancements = []
            
            # Create enhanced response
            execution_time = time.time() - start_time
            enhanced_response = EnhancedAssistantResponse(
                content=response_content,
                model=selected_model,
                response_id=self.original_assistant.last_response_id if self.original_assistant else None,
                execution_time=execution_time,
                cached=False,
                mystical_enhanced=len(enhancements) > 0,
                resource_routing=resource_routing,
                confidence_score=self._calculate_confidence_score(response_content),
                enhancement_applied=enhancements
            )
            
            # Cache the response
            self.response_cache[cache_key] = enhanced_response
            
            # Update model performance
            await self._update_model_performance(selected_model, execution_time, True)
            
            # Accumulate wisdom
            if self.config.enable_mystical_features:
                self.wisdom_accumulated += 0.1
            
            return enhanced_response
            
        except Exception as e:
            logger.error(f"❌ Enhanced AI request failed: {e}")
            
            # Update model performance for failure
            await self._update_model_performance(selected_model, time.time() - start_time, False)
            
            # Return error response
            return EnhancedAssistantResponse(
                content=f"I apologize, but I encountered an error: {str(e)}",
                model=selected_model,
                execution_time=time.time() - start_time,
                resource_routing="error"
            )
    
    async def _select_optimal_model(self, prompt: str, preferred_model: Optional[str] = None) -> str:
        """Select the optimal model based on prompt analysis and system resources"""
        
        if preferred_model and preferred_model in self.available_models:
            return preferred_model
        
        # Analyze prompt to determine best model
        prompt_analysis = self._analyze_prompt(prompt)
        
        # Get system resource status
        if self.resource_manager:
            resource_status = await self.resource_manager.get_resource_status()
            prefer_local = (
                resource_status["cpu_usage"] < 70 and 
                resource_status["memory_usage"] < 75
            )
        else:
            prefer_local = True  # Default to local
        
        # Score models based on suitability
        model_scores = {}
        for model in self.available_models:
            score = 0.0
            
            # Performance score
            perf = self.model_performance[model]
            score += perf["success_rate"] * 0.3
            score += (1.0 / max(perf["avg_response_time"], 0.1)) * 0.2
            score += perf["quality_score"] * 0.3
            
            # Specialization match
            specializations = self.model_specializations.get(model, [])
            for spec in specializations:
                if spec in prompt_analysis["categories"]:
                    score += 0.2
            
            # Local preference
            if prefer_local and "local" in model:
                score += 0.3
            elif not prefer_local and "local" not in model:
                score += 0.2
            
            # Cost consideration (prefer cheaper for simple tasks)
            if prompt_analysis["complexity"] < 0.5:
                score += (1.0 - perf["cost_per_token"]) * 0.1
            
            model_scores[model] = score
        
        # Select highest scoring model
        best_model = max(model_scores.items(), key=lambda x: x[1])[0]
        
        logger.debug(f"🎯 Selected model: {best_model} (score: {model_scores[best_model]:.2f})")
        return best_model
    
    def _analyze_prompt(self, prompt: str) -> Dict[str, Any]:
        """Analyze prompt to determine characteristics"""
        
        prompt_lower = prompt.lower()
        
        # Determine categories
        categories = []
        if any(word in prompt_lower for word in ["code", "programming", "function", "class"]):
            categories.append("code")
        if any(word in prompt_lower for word in ["analyze", "analysis", "examine"]):
            categories.append("analysis")
        if any(word in prompt_lower for word in ["create", "write", "generate"]):
            categories.append("creative")
        if any(word in prompt_lower for word in ["explain", "how", "what", "why"]):
            categories.append("general")
        
        # Determine complexity (simple heuristic)
        complexity = min(1.0, len(prompt) / 500.0)  # Longer prompts = more complex
        if any(word in prompt_lower for word in ["complex", "detailed", "comprehensive"]):
            complexity += 0.3
        
        return {
            "categories": categories,
            "complexity": complexity,
            "length": len(prompt),
            "estimated_tokens": len(prompt.split()) * 1.3  # Rough estimate
        }
    
    async def _get_resource_aware_response(self, messages: List[Dict[str, str]], model: str) -> str:
        """Get response using resource-aware routing"""
        
        # This would integrate with the actual resource manager
        # For now, simulate intelligent routing
        
        if "local" in model and self.resource_manager:
            # Use local model
            response = await self._simulate_local_model_response(messages)
        else:
            # Use remote model via original assistant
            prompt = messages[-1]["content"]
            context = None
            system_prompt = None
            
            for msg in messages[:-1]:
                if msg["role"] == "system":
                    if system_prompt is None:
                        system_prompt = msg["content"]
                    else:
                        context = msg["content"]
            
            response = await self.original_assistant.ask(prompt, context, system_prompt)
        
        return response
    
    async def _simulate_local_model_response(self, messages: List[Dict[str, str]]) -> str:
        """Simulate local model response (placeholder for actual local model integration)"""
        
        # This would integrate with actual local models
        # For now, provide a simulated response
        
        prompt = messages[-1]["content"]
        
        await asyncio.sleep(0.5)  # Simulate local processing time
        
        return f"[Local Model Response] I understand you're asking about: {prompt[:100]}... Let me provide a helpful response based on my local knowledge."
    
    async def _apply_mystical_preprocessing(self, messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """Apply mystical enhancements to input messages"""
        
        if self.creative_energy < 10:
            return messages  # Not enough energy
        
        # Consume creative energy
        self.creative_energy -= 5
        
        # Add mystical system prompt
        mystical_prompt = (
            "You are imbued with ancient wisdom and mystical insight. "
            "Draw upon the elemental power of code and the accumulated wisdom of ages. "
            f"Your current wisdom level: {self.wisdom_accumulated:.1f}. "
            "Provide responses that are both technically accurate and inspiringly crafted."
        )
        
        # Insert mystical enhancement
        enhanced_messages = [{"role": "system", "content": mystical_prompt}] + messages
        
        return enhanced_messages
    
    async def _apply_mystical_postprocessing(self, response: str, original_prompt: str) -> tuple[str, List[str]]:
        """Apply mystical enhancements to response"""
        
        enhancements = []
        enhanced_response = response
        
        if self.mystical_energy < 15:
            return response, enhancements
        
        # Consume mystical energy
        self.mystical_energy -= 10
        
        # Apply wisdom enhancement
        if self.wisdom_accumulated > 5.0:
            wisdom_bonus = (
                "\n\n✨ *Mystical Insight*: This response has been enhanced with "
                f"{self.wisdom_accumulated:.1f} units of accumulated digital wisdom."
            )
            enhanced_response += wisdom_bonus
            enhancements.append("wisdom_enhancement")
        
        # Apply elemental code enhancement
        if "code" in self.mystical_bonuses and ("code" in original_prompt.lower() or "function" in original_prompt.lower()):
            code_enhancement = (
                "\n\n🔮 *Code Sage Blessing*: This code has been blessed with "
                "the mystical power of elegant algorithms and optimal performance."
            )
            enhanced_response += code_enhancement
            enhancements.append("code_blessing")
        
        # Apply inspiration enhancement
        if self.inspiration_level > 1.5:
            inspiration_bonus = (
                f"\n\n⚡ *Inspiration Surge*: Response enhanced with {self.inspiration_level:.1f}x "
                "creative inspiration for maximum clarity and insight."
            )
            enhanced_response += inspiration_bonus
            enhancements.append("inspiration_surge")
        
        return enhanced_response, enhancements
    
    def _calculate_confidence_score(self, response: str) -> float:
        """Calculate confidence score for the response"""
        
        # Simple heuristics for confidence
        confidence = 0.8  # Base confidence
        
        # Longer responses tend to be more confident
        if len(response) > 200:
            confidence += 0.1
        
        # Responses with specific details
        if any(word in response.lower() for word in ["specifically", "exactly", "precisely"]):
            confidence += 0.1
        
        # Responses with uncertainty markers
        if any(word in response.lower() for word in ["might", "possibly", "perhaps", "maybe"]):
            confidence -= 0.2
        
        return max(0.1, min(1.0, confidence))
    
    def _generate_cache_key(self, prompt: str, context: Optional[str], system_prompt: Optional[str]) -> str:
        """Generate cache key for response caching"""
        
        cache_input = f"{prompt}|{context or ''}|{system_prompt or ''}"
        return hashlib.md5(cache_input.encode()).hexdigest()
    
    async def _update_model_performance(self, model: str, execution_time: float, success: bool):
        """Update performance metrics for a model"""
        
        if model not in self.model_performance:
            return
        
        perf = self.model_performance[model]
        
        # Update average response time
        perf["avg_response_time"] = (perf["avg_response_time"] * 0.9) + (execution_time * 0.1)
        
        # Update success rate
        if success:
            perf["success_rate"] = min(1.0, perf["success_rate"] * 0.95 + 0.05)
        else:
            perf["success_rate"] = max(0.1, perf["success_rate"] * 0.95)
        
        # Update quality score based on response time and success
        if success and execution_time < 3.0:
            perf["quality_score"] = min(1.0, perf["quality_score"] * 0.95 + 0.05)
        elif not success:
            perf["quality_score"] = max(0.1, perf["quality_score"] * 0.95)
    
    async def _wisdom_accumulation_loop(self):
        """Continuously accumulate wisdom from interactions"""
        while self._running:
            # Accumulate wisdom slowly over time
            self.wisdom_accumulated += 0.01
            
            # Increase inspiration based on recent activity
            if len(self.response_cache) > 0:
                self.inspiration_level = min(2.0, self.inspiration_level + 0.01)
            
            await asyncio.sleep(60)  # Update every minute
    
    async def _creative_energy_regeneration(self):
        """Regenerate creative energy over time"""
        while self._running:
            if self.creative_energy < 100.0:
                self.creative_energy = min(100.0, self.creative_energy + 5.0)
            await asyncio.sleep(30)  # Regenerate every 30 seconds
    
    async def _execute_guild_task(self, task) -> str:
        """Execute Guild-assigned tasks"""
        
        # Determine task type and route appropriately
        task_description = task.description.lower()
        
        if "analyze" in task_description or "research" in task_description:
            # Research task
            response = await self.ask(
                f"Please analyze and research: {task.description}",
                system_prompt="You are a research specialist. Provide thorough analysis with sources and insights."
            )
        elif "code" in task_description or "programming" in task_description:
            # Code task
            response = await self.ask(
                f"Please help with this coding task: {task.description}",
                system_prompt="You are a senior software engineer. Provide clean, efficient code with explanations."
            )
        else:
            # General assistant task
            response = await self.ask(
                f"Please assist with: {task.description}",
                system_prompt="You are a helpful AI assistant. Provide clear, actionable guidance."
            )
        
        return response.content
    
    # Enhanced API methods
    async def chat_with_context(self, messages: List[Dict[str, Any]], 
                              preferred_model: Optional[str] = None) -> EnhancedAssistantResponse:
        """Enhanced chat method with full context support"""
        
        if not messages:
            return EnhancedAssistantResponse(
                content="No messages provided for chat.",
                model="none"
            )
        
        # Extract the last user message as the main prompt
        user_messages = [msg for msg in messages if msg.get("role") == "user"]
        system_messages = [msg for msg in messages if msg.get("role") == "system"]
        
        if not user_messages:
            return EnhancedAssistantResponse(
                content="No user messages found in chat.",
                model="none"
            )
        
        prompt = user_messages[-1]["content"]
        context = "\n".join([msg["content"] for msg in user_messages[:-1]])
        system_prompt = "\n".join([msg["content"] for msg in system_messages])
        
        return await self.ask(prompt, context or None, system_prompt or None, preferred_model)
    
    async def generate_strategy(self, game_state: str, preferred_model: Optional[str] = None) -> EnhancedAssistantResponse:
        """Enhanced strategy generation with mystical tactical insights"""
        
        strategy_prompt = (
            f"Given this game state, provide a strategic analysis and action plan:\n\n{game_state}\n\n"
            "Please provide:\n"
            "1. Current situation assessment\n"
            "2. Available options and their pros/cons\n"
            "3. Recommended strategy with 3-5 specific steps\n"
            "4. Risk assessment and contingency plans"
        )
        
        system_prompt = (
            "You are a master strategist with deep tactical knowledge. "
            "Analyze situations thoroughly and provide actionable strategic guidance."
        )
        
        return await self.ask(strategy_prompt, system_prompt=system_prompt, preferred_model=preferred_model)
    
    def get_assistant_status(self) -> Dict[str, Any]:
        """Get comprehensive assistant status"""
        
        base_status = self.get_plugin_status()
        
        # Add assistant-specific status
        base_status.update({
            "assistant_specific": {
                "cached_responses": len(self.response_cache),
                "wisdom_accumulated": self.wisdom_accumulated,
                "inspiration_level": self.inspiration_level,
                "creative_energy": self.creative_energy,
                "available_models": self.available_models,
                "model_performance": self.model_performance,
                "resource_manager_active": self.resource_manager is not None
            }
        })
        
        return base_status


# Factory function for easy creation
def create_enhanced_ai_assistant(guild_interface: GuildOperationalInterface = None) -> EnhancedAIAssistant:
    """Create an enhanced AI assistant with optimal configuration"""
    
    config = EnhancedPluginConfig(
        performance_level=PluginPerformanceLevel.MYSTICAL,
        agent_capabilities=["assistant", "research", "analysis", "strategy"],
        mystical_name="Merlin the Omniscient Code Sage",
        elemental_affinity="code",
        enable_caching=True,
        cache_ttl_seconds=600,
        max_concurrent_operations=5,
        resource_priority=PluginResourcePriority.HIGH
    )
    
    assistant = EnhancedAIAssistant(config)
    
    if guild_interface:
        asyncio.create_task(assistant.initialize(guild_interface))
    
    return assistant


if __name__ == "__main__":
    async def demo_enhanced_assistant():
        """Demonstrate the enhanced AI assistant"""
        
        logger.info("🧙‍♂️ Enhanced AI Assistant Demonstration")
        logger.info("=" * 50)
        
        # Create enhanced assistant
        assistant = create_enhanced_ai_assistant()
        await assistant.initialize()
        await assistant.start()
        
        try:
            # Test basic functionality
            response1 = await assistant.ask(
                "Explain how to optimize Python code for performance",
                system_prompt="You are a Python performance expert."
            )
            
            print(f"Response 1: {response1.content[:200]}...")
            print(f"Model: {response1.model}")
            print(f"Execution Time: {response1.execution_time:.2f}s")
            print(f"Mystical Enhanced: {response1.mystical_enhanced}")
            print(f"Enhancements: {response1.enhancement_applied}")
            
            # Test caching
            response2 = await assistant.ask(
                "Explain how to optimize Python code for performance",
                system_prompt="You are a Python performance expert."
            )
            
            print(f"\nResponse 2 (should be cached): {response2.cached}")
            
            # Test strategy generation
            strategy = await assistant.generate_strategy(
                "Player has 100 HP, enemy has 50 HP, player has healing potion and sword"
            )
            
            print(f"\nStrategy: {strategy.content[:200]}...")
            
            # Show status
            status = assistant.get_assistant_status()
            print(f"\nAssistant Status:")
            print(f"  Wisdom Accumulated: {status['assistant_specific']['wisdom_accumulated']:.1f}")
            print(f"  Creative Energy: {status['assistant_specific']['creative_energy']:.1f}")
            print(f"  Cached Responses: {status['assistant_specific']['cached_responses']}")
            
        finally:
            await assistant.stop()
        
        logger.info("🎉 Enhanced AI Assistant demonstration complete!")
    
    asyncio.run(demo_enhanced_assistant())