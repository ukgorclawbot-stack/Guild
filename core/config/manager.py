from typing import Optional, Any, Literal, List
from pydantic import SecretStr, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from loguru import logger
from dotenv import load_dotenv
from pathlib import Path
import json
import os

from core.paths import repo_root


def find_workspace_env(start: Optional[Path] = None) -> Optional[Path]:
    """
    Locate the topmost .env file in the workspace (root-first search).
    Returns the highest-level .env starting from the provided path (defaults to CWD).
    """
    start_path = (start or Path.cwd()).resolve()
    for candidate in reversed([start_path] + list(start_path.parents)):
        env_file = candidate / ".env"
        if env_file.exists():
            return env_file
    fallback = repo_root() / ".env"
    return fallback if fallback.exists() else None


class AASConfig(BaseSettings):
    """
    Resilient Configuration System (RCS) for Aaroneous Automation Suite.
    Uses Pydantic for type-safe validation and SecretStr for local security.

    All fields support environment variable overrides via their UPPERCASE aliases.
    Required fields will fail validation if not provided, triggering graceful fallback.
    """

    # ==================== AI & External Services ====================
    openai_api_key: SecretStr = Field(
        default=SecretStr("placeholder"),
        alias="OPENAI_API_KEY",
        description="OpenAI API key for AI assistant features (required)",
    )

    openai_model: str = Field(
        default="gpt-4",
        alias="OPENAI_MODEL",
        description="OpenAI model to use for AI assistant",
    )
    batch_auto_monitor: bool = Field(
        default=False,
        alias="BATCH_AUTO_MONITOR",
        description="Enable automatic background batch monitoring and submission",
    )
    linear_api_key: Optional[SecretStr] = Field(
        default=None,
        alias="LINEAR_API_KEY",
        description="Linear API key for bi-directional task sync (optional)",
    )
    linear_team_id: Optional[str] = Field(
        default=None,
        alias="LINEAR_TEAM_ID",
        description="Linear team ID for issue creation",
    )

    # ==================== OpenAI Responses API ====================
    responses_api_enabled: bool = Field(
        default=True,
        alias="RESPONSES_API_ENABLED",
        description="Enable the new OpenAI Responses API",
    )
    enable_web_search: bool = Field(
        default=True,
        alias="ENABLE_WEB_SEARCH",
        description="Enable native web search tool",
    )
    enable_file_search: bool = Field(
        default=True,
        alias="ENABLE_FILE_SEARCH",
        description="Enable native file search tool",
    )
    enable_code_interpreter: bool = Field(
        default=True,
        alias="ENABLE_CODE_INTERPRETER",
        description="Enable native code interpreter tool",
    )

    # ==================== Core Settings ====================
    instance_id: str = Field(
        default="primary",
        alias="AAS_INSTANCE_ID",
        description="Hub instance identifier used for comm dedupe and routing.",
    )
    debug_mode: bool = Field(
        default=False,
        alias="DEBUG_MODE",
        description="Enable debug logging and verbose output",
    )
    plugin_dir: str = Field(
        default="plugins",
        alias="PLUGIN_DIR",
        description="Directory containing plugin modules",
    )
    plugin_repo_registry_path: str = Field(
        default="plugins/repositories.json",
        alias="PLUGIN_REPO_REGISTRY_PATH",
        description="Path to the plugin repository catalog",
    )
    plugin_execution_policy: Literal[
        "runtime_prefer", "runtime_only", "inproc_only"
    ] = Field(
        default="runtime_prefer",
        alias="AAS_PLUGIN_EXECUTION_POLICY",
        description=(
            "Plugin execution policy. runtime_prefer will try out-of-process runtime first "
            "and fall back to in-process. runtime_only enforces out-of-process (no fallback). "
            "inproc_only disables runtime invocation (dev/test only)."
        ),
    )
    plugin_auto_update: bool = Field(
        default=False,
        alias="PLUGIN_AUTO_UPDATE",
        description="Enable automatic git plugin updates",
    )
    plugin_update_interval_sec: int = Field(
        default=3600,
        alias="PLUGIN_UPDATE_INTERVAL_SEC",
        description="Interval (seconds) for plugin auto-update checks",
    )
    agent_gateway_enabled: bool = Field(
        default=True,
        alias="AGENT_GATEWAY_ENABLED",
        description="Enable multi-transport agent gateway.",
    )
    agent_gateway_auto_checkin: bool = Field(
        default=True,
        alias="AGENT_GATEWAY_AUTO_CHECKIN",
        description="Auto check-in agents when gateway receives their first message.",
    )
    agent_gateway_fanout: bool = Field(
        default=False,
        alias="AGENT_GATEWAY_FANOUT",
        description="Fan-out outbound agent messages to all enabled transports.",
    )
    agent_http_enabled: bool = Field(
        default=True,
        alias="AGENT_HTTP_ENABLED",
        description="Enable HTTP agent transport endpoints.",
    )
    agent_ws_enabled: bool = Field(
        default=True,
        alias="AGENT_WS_ENABLED",
        description="Enable WebSocket agent transport.",
    )
    agent_file_enabled: bool = Field(
        default=True,
        alias="AGENT_FILE_ENABLED",
        description="Enable file-based agent mailbox transport.",
    )
    agent_git_enabled: bool = Field(
        default=True,
        alias="AGENT_GIT_ENABLED",
        description="Enable git-synced agent mailbox transport.",
    )
    agent_bus_enabled: bool = Field(
        default=False,
        alias="AGENT_BUS_ENABLED",
        description="Enable message bus agent transport (NATS).",
    )
    agent_plugin_enabled: bool = Field(
        default=True,
        alias="AGENT_PLUGIN_ENABLED",
        description="Enable plugin-runtime agent transport.",
    )
    agent_mailbox_root: str = Field(
        default="artifacts/agents",
        alias="AGENT_MAILBOX_ROOT",
        description="Root directory for agent file mailboxes.",
    )
    agent_git_mailbox_root: str = Field(
        default="artifacts/agents_git",
        alias="AGENT_GIT_MAILBOX_ROOT",
        description="Root directory for git-synced agent mailboxes.",
    )
    agent_bus_url: Optional[str] = Field(
        default=None,
        alias="AGENT_BUS_URL",
        description="Message bus URL for agent transport (e.g., NATS).",
    )
    agent_bus_token: Optional[SecretStr] = Field(
        default=None,
        alias="NATS_AUTH_TOKEN",
        description="Token for agent bus (NATS) authentication.",
    )
    agent_bus_subject: str = Field(
        default="aas.agents",
        alias="AGENT_BUS_SUBJECT",
        description="Bus subject or stream for agent messages.",
    )
    agent_poll_interval: int = Field(
        default=3,
        alias="AGENT_POLL_INTERVAL",
        description="Seconds between mailbox/bus polls.",
    )
    agent_queue_limit: int = Field(
        default=200,
        alias="AGENT_QUEUE_LIMIT",
        description="Max queued outbound messages per agent.",
    )
    artifact_dir: str = Field(
        default="artifacts/guild",
        alias="ARTIFACT_DIR",
        description="Directory for guild artifacts and reports",
    )
    file_access_roots: list[str] = Field(
        default_factory=list,
        alias="FILE_ACCESS_ROOTS",
        description="JSON list of allowed filesystem roots for the file API",
    )
    file_access_allow_hidden: bool = Field(
        default=False,
        alias="FILE_ACCESS_ALLOW_HIDDEN",
        description="Allow hidden files in the file API",
    )
    file_access_max_bytes: int = Field(
        default=25_000_000,
        alias="FILE_ACCESS_MAX_BYTES",
        description="Maximum bytes to read from a file via the file API",
    )
    auth_mode: Literal["disabled", "token", "oidc", "oidc_or_token"] = Field(
        default="token",
        alias="AAS_AUTH_MODE",
        description="Authentication mode for the hub API.",
    )
    aas_api_token: Optional[SecretStr] = Field(
        default=None,
        alias="AAS_API_TOKEN",
        description="Shared API token for service-to-service auth.",
    )
    oidc_issuer_url: Optional[str] = Field(
        default=None,
        alias="AAS_OIDC_ISSUER_URL",
        description="OIDC issuer URL for JWT validation.",
    )
    oidc_audience: Optional[str] = Field(
        default=None,
        alias="AAS_OIDC_AUDIENCE",
        description="OIDC audience for JWT validation.",
    )
    oidc_jwks_url: Optional[str] = Field(
        default=None,
        alias="AAS_OIDC_JWKS_URL",
        description="OIDC JWKS endpoint.",
    )
    oidc_allowed_algs: Optional[str] = Field(
        default="RS256",
        alias="AAS_OIDC_ALLOWED_ALGS",
        description="Comma-separated list of allowed JWT algorithms.",
    )
    github_oauth_client_id: Optional[str] = Field(
        default=None,
        alias="GITHUB_OAUTH_CLIENT_ID",
        description="GitHub OAuth client ID for Mission Control login.",
    )
    github_oauth_client_secret: Optional[SecretStr] = Field(
        default=None,
        alias="GITHUB_OAUTH_CLIENT_SECRET",
        description="GitHub OAuth client secret for Mission Control login.",
    )
    github_oauth_redirect_uri: Optional[str] = Field(
        default=None,
        alias="GITHUB_OAUTH_REDIRECT_URI",
        description="GitHub OAuth redirect URI for Mission Control login.",
    )
    github_oauth_scopes: str = Field(
        default="read:user user:email",
        alias="GITHUB_OAUTH_SCOPES",
        description="GitHub OAuth scopes for Mission Control login.",
    )
    github_oauth_authorize_url: str = Field(
        default="https://github.com/login/oauth/authorize",
        alias="GITHUB_OAUTH_AUTHORIZE_URL",
        description="GitHub OAuth authorization endpoint.",
    )

    # ==================== Distribution & Privacy ====================
    is_private_version: bool = Field(
        default=False,
        alias="IS_PRIVATE_VERSION",
        description="Whether this is the private version with full features",
    )

    # ==================== Project Registry ====================
    projects: list[Any] = Field(
        default_factory=list,
        alias="PROJECTS",
        description="JSON list of registered projects in the workspace",
    )

    # ==================== Policy & Ethics ====================
    policy_mode: Literal["live_advisory", "strict", "permissive"] = Field(
        default="live_advisory",
        alias="POLICY_MODE",
        description="Policy enforcement mode",
    )
    autonomy_level: Literal["advisory", "semi_autonomous", "fully_autonomous"] = Field(
        default="advisory",
        alias="AUTONOMY_LEVEL",
        description="AI agent autonomy level",
    )
    require_consent: bool = Field(
        default=True,
        alias="REQUIRE_CONSENT",
        description="Require user consent for critical operations",
    )
    allow_screenshots: bool = Field(
        default=False,
        alias="ALLOW_SCREENSHOTS",
        description="Allow AI agents to capture screenshots",
    )
    self_review_enabled: bool = Field(
        default=True,
        alias="SELF_REVIEW_ENABLED",
        description="Enable UI self-review capture tooling",
    )

    # ==================== IPC Settings ====================
    ipc_port: int = Field(
        default=50051,
        alias="IPC_PORT",
        ge=1024,
        le=65535,
        description="gRPC port for Project Maelstrom communication",
    )
    ipc_host: str = Field(
        default="localhost", alias="IPC_HOST", description="gRPC host address"
    )

    # ==================== Plugin-Specific Settings ====================
    home_assistant_url: Optional[str] = Field(
        default=None,
        alias="HOME_ASSISTANT_URL",
        description="Home Merlin instance URL",
    )
    home_assistant_token: Optional[SecretStr] = Field(
        default=None,
        alias="HOME_ASSISTANT_TOKEN",
        description="Home Merlin long-lived access token",
    )
    ollama_url: Optional[str] = Field(
        default="http://localhost:11434",
        alias="OLLAMA_URL",
        description="Ollama API endpoint for local LLM",
    )
    lm_studio_url: Optional[str] = Field(
        default="http://localhost:1234",
        alias="LM_STUDIO_URL",
        description="LM Studio API endpoint for local LLM",
    )
    merlin_chat_provider: str = Field(
        default="auto",
        alias="MERLIN_CHAT_PROVIDER",
        description="Preferred provider for Merlin chat (auto, merlin, lm_studio, ollama)",
    )
    merlin_chat_model: Optional[str] = Field(
        default=None,
        alias="MERLIN_CHAT_MODEL",
        description="Preferred model for Merlin chat",
    )
    ollama_model_pool: List[str] = Field(
        default_factory=list,
        alias="OLLAMA_MODEL_POOL",
        description="Ollama models to keep warm",
    )
    lm_studio_model_pool: List[str] = Field(
        default_factory=list,
        alias="LM_STUDIO_MODEL_POOL",
        description="LM Studio models to keep warm",
    )

    # ==================== ngrok Development Tunneling ====================
    ngrok_enabled: bool = Field(
        default=False,
        alias="NGROK_ENABLED",
        description="Enable ngrok tunneling for development",
    )
    ngrok_auth_token: Optional[SecretStr] = Field(
        default=None, alias="NGROK_AUTH_TOKEN", description="ngrok authentication token"
    )
    ngrok_authtoken: Optional[str] = Field(
        default=None,
        alias="NGROK_AUTHTOKEN",
        description="Legacy ngrok token (deprecated, use NGROK_AUTH_TOKEN)",
    )
    ngrok_region: str = Field(
        default="us",
        alias="NGROK_REGION",
        description="ngrok region (us, eu, ap, au, sa, jp, in)",
    )
    ngrok_port: int = Field(
        default=8000,
        alias="NGROK_PORT",
        ge=1024,
        le=65535,
        description="Local port to expose via ngrok",
    )

    # ==================== Penpot Design System ====================
    penpot_enabled: bool = Field(
        default=False,
        alias="PENPOT_ENABLED",
        description="Enable Penpot design system integration",
    )
    penpot_api_key: Optional[SecretStr] = Field(
        default=None,
        alias="PENPOT_API_KEY",
        description="Penpot API authentication key",
    )
    penpot_api_url: str = Field(
        default="https://design.penpot.app/api",
        alias="PENPOT_API_URL",
        description="Penpot API base URL",
    )

    # ==================== DevToys SDK Extensions ====================
    devtoys_enabled: bool = Field(
        default=False,
        alias="DEVTOYS_ENABLED",
        description="Enable DevToys SDK extensions",
    )
    devtoys_sdk_path: Optional[str] = Field(
        default=None,
        alias="DEVTOYS_SDK_PATH",
        description="Path to DevToys SDK installation",
    )

    # ==================== Validators ====================
    @field_validator("projects", mode="before")
    @classmethod
    def parse_projects_json(cls, v):
        """Parse PROJECTS env var from JSON string to list."""
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse PROJECTS JSON: {e}. Using empty list.")
                return []
        return v or []

    @field_validator("ipc_port")
    @classmethod
    def validate_port(cls, v):
        """Ensure IPC port is in valid range."""
        if not (1024 <= v <= 65535):
            logger.warning(f"IPC port {v} out of range. Using default 50051.")
            return 50051
        return v

    @model_validator(mode="after")
    def validate_linear_config(self):
        """If Linear API key is provided, team ID should also be set."""
        if self.linear_api_key and not self.linear_team_id:
            logger.warning(
                "LINEAR_API_KEY provided without LINEAR_TEAM_ID. Sync may fail."
            )
        return self

    @model_validator(mode="after")
    def normalize_ngrok_tokens(self):
        """Backfill NGROK_AUTH_TOKEN from legacy NGROK_AUTHTOKEN if needed."""
        if self.ngrok_auth_token is None and self.ngrok_authtoken:
            self.ngrok_auth_token = SecretStr(self.ngrok_authtoken)
        return self

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    @classmethod
    def from_db(cls, db_manager=None) -> "AASConfig":
        """
        Load configuration from database, with DB values taking precedence over environment variables.
        """
        from core.db_manager import get_db_manager
        from core.db_repositories import ConfigRepository

        db_manager = db_manager or get_db_manager()

        # 1. Start with env-based config
        config = cls()

        # 2. Override with DB values
        try:
            with db_manager.get_session() as session:
                entries = ConfigRepository.get_all(session)
                for entry in entries:
                    key_str = str(entry.key)
                    value = ConfigRepository.get(session, key_str)
                    raw_is_secret = getattr(entry, "is_secret", False)
                    is_secret = raw_is_secret is True
                    raw_desc = getattr(entry, "description", None)
                    desc = raw_desc if isinstance(raw_desc, str) else None
                    raw_value_type = getattr(entry, "value_type", None)
                    value_type = (
                        str(raw_value_type) if raw_value_type is not None else "string"
                    )

                    if value is None and is_secret:
                        existing = getattr(config, key_str, None)
                        if existing is not None and hasattr(
                            existing, "get_secret_value"
                        ):
                            secret_value = existing.get_secret_value()
                            if secret_value:
                                ConfigRepository.set(
                                    session,
                                    key_str,
                                    secret_value,
                                    value_type=value_type,
                                    description=desc,
                                    is_secret=True,
                                )
                                value = secret_value
                                logger.debug(
                                    f"Re-encrypted secret config for {key_str}"
                                )

                    if value is not None and hasattr(config, key_str):
                        setattr(config, key_str, value)
                        logger.debug(f"Overrode {key_str} from database")
        except Exception as e:
            logger.warning(f"Failed to load configs from DB: {e}")

        return config


def load_config(use_db: bool = True) -> AASConfig:
    """
    Loads and validates the AAS configuration from environment variables and .env file.
    Optionally merges with configuration from the database.

    Minimal mode: set AAS_MINIMAL_CONFIG=1 to bypass DB overrides and load only
    environment/.env values. Useful for lightweight CLI tools and troubleshooting.

    Implements graceful fallback for non-critical errors:
    - Missing optional fields: Uses defaults
    - Invalid values: Logs warning and uses safe defaults
    - Missing required fields: Raises exception after logging

    Returns:
        AASConfig: Validated configuration instance

    Raises:
        SystemExit: If critical configuration (OPENAI_API_KEY) is missing
    """
    try:
        # Keep tests hermetic: don't implicitly load developer-local `.env` or
        # DB-backed overrides when running under pytest.
        if os.getenv("PYTEST_CURRENT_TEST"):
            if not os.getenv("AAS_TEST_ALLOW_DOTENV"):
                os.environ.setdefault("AAS_SKIP_DOTENV", "1")
            if not os.getenv("AAS_TEST_ALLOW_DB"):
                use_db = False

        env_path = find_workspace_env()
        if env_path and not os.getenv("AAS_SKIP_DOTENV"):
            load_dotenv(dotenv_path=env_path, override=False)
            try:
                # Keep Pydantic aware of the env file we loaded for consistency
                AASConfig.model_config["env_file"] = str(env_path)
            except Exception:
                logger.debug(
                    f"Could not set env_file on AASConfig model_config (path={env_path})"
                )
            logger.debug(f"Loaded environment variables from {env_path}")
        else:
            load_dotenv(override=False)
        if os.getenv("AAS_MINIMAL_CONFIG"):
            use_db = False
        if use_db:
            config = AASConfig.from_db()
        else:
            config = AASConfig()  # type: ignore
        logger.info("✓ Resilient Configuration System loaded successfully")

        try:
            from core.integrations.honeybadger import configure_honeybadger_logging

            configure_honeybadger_logging(tags=["aas"])
        except Exception as exc:
            logger.debug(f"Honeybadger logging not configured: {exc}")

        # Allow AAS_* IPC env vars to override config for runtime alignment.
        env_ipc_port = os.getenv("AAS_IPC_PORT")
        if env_ipc_port:
            try:
                config.ipc_port = int(env_ipc_port)
            except ValueError:
                logger.warning(f"Ignoring invalid AAS_IPC_PORT: {env_ipc_port}")

        # Log configuration summary (without secrets)
        logger.debug(
            f"Config: Model={config.openai_model}, "
            f"Debug={config.debug_mode}, "
            f"IPC={config.ipc_host}:{config.ipc_port}, "
            f"Linear={'Enabled' if config.linear_api_key else 'Disabled'}"
        )

        return config

    except Exception as e:
        logger.critical(f"Configuration validation failed: {e}")

        # Check if this is a missing API key error
        if "OPENAI_API_KEY" in str(e):
            logger.error("Missing required OPENAI_API_KEY in .env file")
            logger.info("Please add OPENAI_API_KEY=<your-key> to .env file")
            logger.info("See .env.example for configuration template")
            raise SystemExit(1)

        # For other validation errors, attempt partial recovery
        logger.warning("Attempting to load configuration with safe defaults...")
        try:
            # Try to load with minimal required fields
            if not os.getenv("OPENAI_API_KEY"):
                logger.critical("Cannot proceed without OPENAI_API_KEY")
                raise SystemExit(1)
            raise  # Re-raise if we have the key but other validation failed
        except SystemExit:
            raise
        except Exception:
            logger.critical("Could not recover from configuration errors")
            raise SystemExit(1)
