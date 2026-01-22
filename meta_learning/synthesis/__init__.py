"""Strategy synthesis and novel approach creation components."""

from .strategy_synthesizer import StrategySynthesizer
from .element_analyzer import ElementAnalyzer, StrategyElement
from .synthesis_engine import SynthesisEngine
from .validation import SynthesisValidator
from .documentation import StrategyDocumentationGenerator

__all__ = [
    "StrategySynthesizer",
    "ElementAnalyzer",
    "StrategyElement",
    "SynthesisEngine",
    "SynthesisValidator",
    "StrategyDocumentationGenerator",
]
