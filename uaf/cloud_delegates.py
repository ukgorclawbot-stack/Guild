"""
Cloud API Delegates for UAF
Provides delegate functions for cloud-based AI services.
"""

from typing import Optional, Dict, Any
import os
import time

try:
    from openai import OpenAI

    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    OpenAI = None

try:
    import anthropic

    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    anthropic = None

try:
    import google.generativeai as genai
    from google.api_core import exceptions as google_exceptions

    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    genai = None
    google_exceptions = None

from .orchestrator import AgentRequest, AgentResult
from .logging import logger
from .protection import retry_with_exponential_backoff, IncrementalDelay


class OpenAIDelegate:
    """Delegate for OpenAI API (GPT-4, GPT-3.5, etc.)."""

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4"):
        """
        Initialize OpenAI delegate.

        Args:
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env var)
            model: Default model to use (gpt-4, gpt-3.5-turbo, etc.)
        """
        if not OPENAI_AVAILABLE:
            raise ImportError("openai package not installed. Run: pip install openai")

        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "OpenAI API key required (OPENAI_API_KEY env var or api_key param)"
            )

        self.client = OpenAI(api_key=self.api_key)
        self.default_model = model
        self.protection = IncrementalDelay()
        self.cost_per_1k_input = {
            "gpt-4": 0.03,
            "gpt-4-turbo": 0.01,
            "gpt-3.5-turbo": 0.0005,
            "gpt-4o": 0.005,
            "gpt-4o-mini": 0.00015,
        }
        self.cost_per_1k_output = {
            "gpt-4": 0.06,
            "gpt-4-turbo": 0.03,
            "gpt-3.5-turbo": 0.0015,
            "gpt-4o": 0.015,
            "gpt-4o-mini": 0.0006,
        }

    @retry_with_exponential_backoff(
        max_retries=3, base_delay=1.0, retry_on_exceptions=(Exception,)
    )
    def _call_openai_api(self, **kwargs):
        """Invoke OpenAI API with retry logic."""
        return self.client.chat.completions.create(**kwargs)

    def __call__(self, request: AgentRequest) -> AgentResult:
        """Execute request via OpenAI API."""
        start_ms = time.time() * 1000

        try:
            # Apply incremental delay
            obs = getattr(request, "_observability", None)
            self.protection.wait(observability=obs)

            # Get model from constraints
 or use default
            model = request.constraints.get("preferred_model", self.default_model)
            temperature = request.constraints.get("temperature", 0.7)
            max_tokens = request.constraints.get("max_tokens", 2000)

            # Build messages
            messages = []
            # (Logic for system prompts remains unchanged)
            system_prompts = {
                "code": "You are an expert programmer. Provide clean, efficient code with explanations.",
                "chat": "You are a helpful AI assistant.",
                "research": "You are a research assistant. Provide accurate, well-sourced information.",
                "review": "You are a code reviewer. Focus on security, performance, and best practices.",
                "debug": "You are a debugging expert. Help identify and fix issues.",
                "architect": "You are a software architect. Design scalable, maintainable systems.",
            }

            system_prompt = system_prompts.get(
                request.task_type, system_prompts["chat"]
            )
            messages.append({"role": "system", "content": system_prompt})

            # Add context if provided
            if request.context:
                context_str = "\n".join(f"{k}: {v}" for k, v in request.context.items())
                messages.append(
                    {"role": "system", "content": f"Context:\n{context_str}"}
                )

            # Main task
            messages.append({"role": "user", "content": request.description})

            # Make protected API call
            response = self._call_openai_api(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )

            # Record success for cooldown
            self.protection.record_success()

            # Calculate cost
            input_tokens = response.usage.prompt_tokens
            output_tokens = response.usage.completion_tokens
            input_cost = (input_tokens / 1000) * self.cost_per_1k_input.get(model, 0.01)
            output_cost = (output_tokens / 1000) * self.cost_per_1k_output.get(
                model, 0.03
            )
            total_cost = input_cost + output_cost

            # Record token metrics if orchestrator provides observability
            if hasattr(request, "_observability") and request._observability:
                obs = request._observability
                obs.metrics.increment_counter("openai_input_tokens", input_tokens)
                obs.metrics.increment_counter("openai_output_tokens", output_tokens)
                obs.metrics.record_metric("openai_cost_usd", total_cost, MetricType.HISTOGRAM)

            elapsed_ms = time.time() * 1000 - start_ms


            return AgentResult(
                ok=True,
                output=response.choices[0].message.content,
                metadata={
                    "source": "openai",
                    "model": model,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost_usd": round(total_cost, 4),
                    "finish_reason": response.choices[0].finish_reason,
                },
                elapsed_ms=elapsed_ms,
            )

        except Exception as e:
            # Record failure
            self.protection.record_failure()
            logger.error(f"OpenAI delegate failed: {e}")
            return AgentResult(
                ok=False,
                output=str(e),
                metadata={"source": "openai", "error": str(e)},
                elapsed_ms=time.time() * 1000 - start_ms,
            )


class AnthropicDelegate:
    """Delegate for Anthropic API (Claude)."""

    def __init__(
        self, api_key: Optional[str] = None, model: str = "claude-3-5-sonnet-20241022"
    ):
        """
        Initialize Anthropic delegate.

        Args:
            api_key: Anthropic API key (defaults to ANTHROPIC_API_KEY env var)
            model: Default model to use
        """
        if not ANTHROPIC_AVAILABLE:
            raise ImportError(
                "anthropic package not installed. Run: pip install anthropic"
            )

        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Anthropic API key required (ANTHROPIC_API_KEY env var or api_key param)"
            )

        self.client = anthropic.Anthropic(api_key=self.api_key)
        self.default_model = model
        self.protection = IncrementalDelay()
        self.cost_per_1k_input = {
            "claude-3-5-sonnet-20241022": 0.003,
            "claude-3-opus-20240229": 0.015,
            "claude-3-sonnet-20240229": 0.003,
            "claude-3-haiku-20240307": 0.00025,
        }
        self.cost_per_1k_output = {
            "claude-3-5-sonnet-20241022": 0.015,
            "claude-3-opus-20240229": 0.075,
            "claude-3-sonnet-20240229": 0.015,
            "claude-3-haiku-20240307": 0.00125,
        }

    @retry_with_exponential_backoff(
        max_retries=3, base_delay=1.0, retry_on_exceptions=(Exception,)
    )
    def _call_anthropic_api(self, **kwargs):
        """Invoke Anthropic API with retry logic."""
        return self.client.messages.create(**kwargs)

    def __call__(self, request: AgentRequest) -> AgentResult:
        """Execute request via Anthropic API."""
        start_ms = time.time() * 1000

        try:
            # Apply incremental delay
            obs = getattr(request, "_observability", None)
            self.protection.wait(observability=obs)

            model = request.constraints.get("preferred_model", self.default_model)
            temperature = request.constraints.get("temperature", 0.7)
            max_tokens = request.constraints.get("max_tokens", 2000)

            # Build system prompt
            system_prompts = {
                "code": "You are an expert programmer. Provide clean, efficient code with explanations.",
                "chat": "You are a helpful AI assistant.",
                "research": "You are a research assistant. Provide accurate, well-sourced information.",
                "review": "You are a code reviewer. Focus on security, performance, and best practices.",
                "debug": "You are a debugging expert. Help identify and fix issues.",
                "architect": "You are a software architect. Design scalable, maintainable systems.",
            }

            system_prompt = system_prompts.get(
                request.task_type, system_prompts["chat"]
            )

            # Add context to system prompt
            if request.context:
                context_str = "\n".join(f"{k}: {v}" for k, v in request.context.items())
                system_prompt += f"\n\nContext:\n{context_str}"

            # Make protected API call
            response = self._call_anthropic_api(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt,
                messages=[{"role": "user", "content": request.description}],
            )

            # Record success
            self.protection.record_success()

            # Calculate cost
            input_tokens = response.usage.input_tokens
            output_tokens = response.usage.output_tokens
            input_cost = (input_tokens / 1000) * self.cost_per_1k_input.get(
                model, 0.003
            )
            output_cost = (output_tokens / 1000) * self.cost_per_1k_output.get(
                model, 0.015
            )
            total_cost = input_cost + output_cost

            # Record token metrics if orchestrator provides observability
            if hasattr(request, "_observability") and request._observability:
                obs = request._observability
                source = "gemini" if "gemini" in self.__class__.__name__.lower() else "anthropic"
                obs.metrics.increment_counter(f"{source}_input_tokens", input_tokens)
                obs.metrics.increment_counter(f"{source}_output_tokens", output_tokens)
                obs.metrics.record_metric(f"{source}_cost_usd", total_cost, MetricType.HISTOGRAM)

            elapsed_ms = time.time() * 1000 - start_ms

            return AgentResult(
                ok=True,
                output=response.content[0].text,
                metadata={
                    "source": "anthropic",
                    "model": model,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost_usd": round(total_cost, 4),
                    "stop_reason": response.stop_reason,
                },
                elapsed_ms=elapsed_ms,
            )

        except Exception as e:
            # Record failure
            self.protection.record_failure()
            logger.error(f"Anthropic delegate failed: {e}")
            return AgentResult(
                ok=False,
                output=str(e),
                metadata={"source": "anthropic", "error": str(e)},
                elapsed_ms=time.time() * 1000 - start_ms,
            )


class GeminiDelegate:
    """Delegate for Google Gemini API."""

    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-pro"):
        """
        Initialize Gemini delegate.

        Args:
            api_key: Google API key (defaults to GOOGLE_API_KEY env var)
            model: Default model to use
        """
        if not GEMINI_AVAILABLE:
            raise ImportError(
                "google-generativeai package not installed. Run: pip install google-generativeai"
            )

        self.api_key = api_key or os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Google API key required (GOOGLE_API_KEY env var or api_key param)"
            )

        genai.configure(api_key=self.api_key)
        self.default_model = model
        self.protection = IncrementalDelay()
        self.cost_per_1k_input = {
            "gemini-pro": 0.0005,
            "gemini-1.5-pro": 0.00125,
            "gemini-1.5-flash": 0.000075,
        }
        self.cost_per_1k_output = {
            "gemini-pro": 0.0015,
            "gemini-1.5-pro": 0.005,
            "gemini-1.5-flash": 0.0003,
        }

    @retry_with_exponential_backoff(
        max_retries=3,
        base_delay=2.0,
        retry_on_exceptions=(google_exceptions.ResourceExhausted,) if google_exceptions else (Exception,)
    )
    def _call_gemini_api(self, model, prompt, generation_config):
        """Invoke Gemini API with retry logic."""
        return model.generate_content(prompt, generation_config=generation_config)

    def __call__(self, request: AgentRequest) -> AgentResult:
        """Execute request via Gemini API."""
        start_ms = time.time() * 1000

        try:
            # Apply incremental delay
            obs = getattr(request, "_observability", None)
            self.protection.wait(observability=obs)

            model_name = request.constraints.get("preferred_model", self.default_model)
            temperature = request.constraints.get("temperature", 0.7)
            max_tokens = request.constraints.get("max_tokens", 2000)

            model = genai.GenerativeModel(model_name)
            
            # Build prompt with system context
            system_prompts = {
                "code": "You are an expert programmer. Provide clean, efficient code with explanations.",
                "chat": "You are a helpful AI assistant.",
                "research": "You are a research assistant. Provide accurate, well-sourced information.",
                "review": "You are a code reviewer. Focus on security, performance, and best practices.",
                "debug": "You are a debugging expert. Help identify and fix issues.",
                "architect": "You are a software architect. Design scalable, maintainable systems.",
            }

            system_prompt = system_prompts.get(
                request.task_type, system_prompts["chat"]
            )

            # Build full prompt
            prompt = f"{system_prompt}\n\n"

            if request.context:
                context_str = "\n".join(f"{k}: {v}" for k, v in request.context.items())
                prompt += f"Context:\n{context_str}\n\n"

            prompt += f"Task: {request.description}"

            # Generate response
            response = self._call_gemini_api(
                model,
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=temperature, max_output_tokens=max_tokens
                ),
            )

            # Record success
            self.protection.record_success()

            # Estimate tokens (Gemini doesn't always provide this)
            input_tokens = len(prompt.split()) * 1.3  # Rough estimate
            output_tokens = len(response.text.split()) * 1.3

            input_cost = (input_tokens / 1000) * self.cost_per_1k_input.get(
                model_name, 0.0005
            )
            output_cost = (output_tokens / 1000) * self.cost_per_1k_output.get(
                model_name, 0.0015
            )
            total_cost = input_cost + output_cost

            # Record token metrics if orchestrator provides observability
            if hasattr(request, "_observability") and request._observability:
                obs = request._observability
                source = "gemini" if "gemini" in self.__class__.__name__.lower() else "anthropic"
                obs.metrics.increment_counter(f"{source}_input_tokens", input_tokens)
                obs.metrics.increment_counter(f"{source}_output_tokens", output_tokens)
                obs.metrics.record_metric(f"{source}_cost_usd", total_cost, MetricType.HISTOGRAM)

            elapsed_ms = time.time() * 1000 - start_ms

            return AgentResult(
                ok=True,
                output=response.text,
                metadata={
                    "source": "gemini",
                    "model": model_name,
                    "input_tokens": int(input_tokens),
                    "output_tokens": int(output_tokens),
                    "cost_usd": round(total_cost, 4),
                    "finish_reason": getattr(response, "finish_reason", "STOP"),
                },
                elapsed_ms=elapsed_ms,
            )

        except Exception as e:
            # Record failure for throttling
            self.protection.record_failure()
            logger.error(f"Gemini delegate failed: {e}")
            return AgentResult(
                ok=False,
                output=str(e),
                metadata={"source": "gemini", "error": str(e)},
                elapsed_ms=time.time() * 1000 - start_ms,
            )


def create_openai_delegate(
    api_key: Optional[str] = None, model: str = "gpt-4o-mini"
) -> Optional[callable]:
    """
    Create an OpenAI delegate if credentials are available.

    Args:
        api_key: OpenAI API key (optional, uses OPENAI_API_KEY env var)
        model: Model to use (default: gpt-4o-mini for cost efficiency)

    Returns:
        Callable delegate or None if unavailable
    """
    try:
        delegate = OpenAIDelegate(api_key=api_key, model=model)
        logger.info(f"✅ OpenAI delegate initialized with model {model}")
        return delegate
    except Exception as e:
        logger.debug(f"OpenAI delegate unavailable: {e}")
        return None


def create_anthropic_delegate(
    api_key: Optional[str] = None, model: str = "claude-3-5-sonnet-20241022"
) -> Optional[callable]:
    """
    Create an Anthropic delegate if credentials are available.

    Args:
        api_key: Anthropic API key (optional, uses ANTHROPIC_API_KEY env var)
        model: Model to use

    Returns:
        Callable delegate or None if unavailable
    """
    try:
        delegate = AnthropicDelegate(api_key=api_key, model=model)
        logger.info(f"✅ Anthropic delegate initialized with model {model}")
        return delegate
    except Exception as e:
        logger.debug(f"Anthropic delegate unavailable: {e}")
        return None


def create_gemini_delegate(
    api_key: Optional[str] = None, model: str = "gemini-1.5-flash"
) -> Optional[callable]:
    """
    Create a Gemini delegate if credentials are available.

    Args:
        api_key: Google API key (optional, uses GOOGLE_API_KEY env var)
        model: Model to use (default: gemini-1.5-flash for cost efficiency)

    Returns:
        Callable delegate or None if unavailable
    """
    try:
        delegate = GeminiDelegate(api_key=api_key, model=model)
        logger.info(f"✅ Gemini delegate initialized with model {model}")
        return delegate
    except Exception as e:
        logger.debug(f"Gemini delegate unavailable: {e}")
        return None


__all__ = [
    "OpenAIDelegate",
    "AnthropicDelegate",
    "GeminiDelegate",
    "create_openai_delegate",
    "create_anthropic_delegate",
    "create_gemini_delegate",
]
