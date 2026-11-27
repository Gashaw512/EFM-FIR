"""Deployment-derived, read-only operating policy for EFM Intelligence."""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.services.ai_runtime_control import read_requested


@dataclass(frozen=True)
class RuntimePolicy:
    deployment_environment: str
    operating_profile: str
    enabled: bool
    data_source: str
    ai_provider: str | None
    coordination_mode: str
    conversation_mode: str


def runtime_policy(settings: Settings | None = None) -> RuntimePolicy:
    """Derive capabilities from trusted deployment settings; there is no UI override."""
    config = settings or get_settings()
    environment = config.app_env.strip().casefold()
    if environment == "production":
        return RuntimePolicy(
            deployment_environment=environment,
            operating_profile="production",
            enabled=False,
            data_source="disabled",
            ai_provider=None,
            coordination_mode="disabled",
            conversation_mode="disabled",
        )
    if config.efm_demo_mode:
        ai_requested, state_error = read_requested(config)
        return RuntimePolicy(
            deployment_environment=environment,
            operating_profile="isolated_demonstration",
            enabled=True,
            data_source="synthetic_v1",
            ai_provider=config.ai_provider.casefold() if ai_requested and not state_error else None,
            coordination_mode="process_local_synthetic",
            conversation_mode="process_local_user_scoped",
        )
    profile = ("development_synthetic" if environment in {"development", "dev", "test"}
               else "controlled_uat" if environment in {"uat", "staging", "pilot"}
               else "production" if environment == "production" else "unclassified")
    return RuntimePolicy(
        deployment_environment=environment,
        operating_profile=profile,
        enabled=False,
        data_source="disabled",
        ai_provider=None,
        coordination_mode="disabled",
        conversation_mode="disabled",
    )


def public_policy(policy: RuntimePolicy) -> dict[str, str | bool | None]:
    return {
        "deployment_environment": policy.deployment_environment,
        "operating_profile": policy.operating_profile,
        "enabled": policy.enabled,
        "data_source": policy.data_source,
        "ai_provider": policy.ai_provider,
        "coordination_mode": policy.coordination_mode,
        "conversation_mode": policy.conversation_mode,
    }
