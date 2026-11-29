"""Policy Enforcement Engine & Safety Constraints for NEXUS AI."""

from dataclasses import dataclass
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.security import is_emergency_stop_active

AUTONOMOUS_SAFE_ACTIONS = {
    "analyze_telemetry",
    "generate_forecast",
    "detect_anomalies",
    "diagnose_incident",
    "create_inspection_ticket",
    "run_isolated_simulation",
    "compute_optimization_schedule",
    "generate_report",
}

APPROVAL_REQUIRED_ACTIONS = {
    "apply_schedule_recommendation",
    "promote_candidate_model",
    "dispatch_work_order_field",
}

PHYSICAL_ACTUATION_ACTIONS = {
    "set_hvac_setpoint",
    "toggle_lighting_relay",
    "command_battery_inverter",
}


@dataclass
class PolicyDecision:
    allowed: bool
    requires_approval: bool
    reason: str
    violated_constraints: List[str]


class PolicyEnforcementEngine:
    """Deterministic safety & operational policy guard; LLMs cannot override these checks."""

    def evaluate_action(
        self,
        db: Session,
        action_name: str,
        parameters: Dict[str, Any] | None = None,
        human_approved: bool = False,
    ) -> PolicyDecision:
        params = parameters or {}
        violations: List[str] = []

        if is_emergency_stop_active(db):
            return PolicyDecision(
                allowed=False,
                requires_approval=False,
                reason="Blocked: Emergency Stop is active across NEXUS AI.",
                violated_constraints=["emergency_stop_active"],
            )

        if action_name in PHYSICAL_ACTUATION_ACTIONS:
            if not get_settings().physical_control_enabled:
                return PolicyDecision(
                    allowed=False,
                    requires_approval=True,
                    reason="Blocked: Physical equipment control is disabled by default safety policy.",
                    violated_constraints=["physical_control_disabled"],
                )

        # Validate numerical operational bounds
        if "battery_soc_pct" in params:
            soc = float(params["battery_soc_pct"])
            if soc < 10.0 or soc > 95.0:
                violations.append(f"Battery SoC {soc}% violates safe [10%, 95%] envelope.")
        if "temp_setpoint_c" in params:
            sp = float(params["temp_setpoint_c"])
            if sp < 19.0 or sp > 28.0:
                violations.append(f"Thermal comfort setpoint {sp} C violates [19 C, 28 C] policy.")
        if "load_kw" in params and "cmd_limit_kva" in params:
            if float(params["load_kw"]) > float(params["cmd_limit_kva"]) * 1.05:
                violations.append("Proposed load exceeds building CMD limit + 5% safety tolerance.")

        if violations:
            return PolicyDecision(
                allowed=False,
                requires_approval=True,
                reason="Operational safety constraints violated.",
                violated_constraints=violations,
            )

        if action_name in AUTONOMOUS_SAFE_ACTIONS:
            return PolicyDecision(
                allowed=True,
                requires_approval=False,
                reason="Permitted autonomous analytical/simulation/inspection workflow.",
                violated_constraints=[],
            )

        if action_name in APPROVAL_REQUIRED_ACTIONS:
            if human_approved:
                return PolicyDecision(
                    allowed=True,
                    requires_approval=False,
                    reason="Approved by authorized human operator.",
                    violated_constraints=[],
                )
            return PolicyDecision(
                allowed=False,
                requires_approval=True,
                reason="Action requires explicit human approval before execution.",
                violated_constraints=["awaiting_human_approval"],
            )

        return PolicyDecision(
            allowed=False,
            requires_approval=True,
            reason=f"Action '{action_name}' is not in the allowlisted NEXUS AI policy registry.",
            violated_constraints=["not_allowlisted"],
        )
