from typing import Optional

from loguru import logger

from core.config import AASConfig
from core.presets import research_bundle as bundle


class VisionClient:
    """
    Client for multi-modal vision analysis using the research preset bundle.
    """

    def __init__(self, config: Optional[AASConfig] = None):
        self.context = bundle.create_context(config=config, vision_model="gpt-4o")

    async def describe_screenshot(
        self, image_path: str, prompt: Optional[str] = None
    ) -> str:
        logger.info(f"VisionClient: Analyzing {image_path}...")
        resolved_prompt = prompt or "Describe the screenshot in detail."
        return await bundle.analyze_image(self.context, image_path, resolved_prompt)
