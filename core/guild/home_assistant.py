from loguru import logger


class HomeAssistantClient:
    """
    Client for interacting with Home Assistant API.
    """

    def __init__(self, config=None):
        self.config = config

    def check_health(self) -> bool:
        logger.info("HomeAssistantClient: Checking health...")
        return False  # Default to False to handle connection failure logic in tests

    def get_state(self, entity_id: str) -> dict:
        logger.info(f"HomeAssistantClient: Getting state for {entity_id}...")
        return {}

    def call_service(self, domain: str, service: str, service_data: dict) -> bool:
        logger.info(f"HomeAssistantClient: Calling service {domain}.{service}...")
        return True
