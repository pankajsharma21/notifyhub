from dataclasses import dataclass, field


@dataclass
class ProviderResult:
    ok: bool
    status: str  # SENT | SIMULATED | FAILED
    message_id: str = ""
    response: dict = field(default_factory=dict)
    error: str = ""


@dataclass
class TemplateSyncResult:
    ok: bool
    approval_status: str = ""
    provider_template_id: str = ""
    response: dict = field(default_factory=dict)
    error: str = ""
