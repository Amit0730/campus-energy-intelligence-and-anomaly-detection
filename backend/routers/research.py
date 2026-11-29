"""Isolated Research Lab Endpoints (/api/v1/research)."""

from fastapi import APIRouter, Depends

from backend.db_models import User
from backend.security import require_roles
from research.experiments import (
    run_federated_learning_experiment,
    run_gnn_experiment,
    run_rl_microgrid_experiment,
    run_tft_experiment,
)
from research.lora_finetune import prepare_energy_lora_dataset

router = APIRouter(prefix="/research", tags=["Isolated Research Lab"])


@router.get("/suite")
def run_research_suite(_user: User = Depends(require_roles(["Administrator", "Researcher", "Energy Operator"]))):
    return {
        "isolation_policy": "All modules below are isolated research benchmarks and are not promoted to operational control without independent validation.",
        "tft": run_tft_experiment(max_rows=3000),
        "gnn": run_gnn_experiment(),
        "rl_microgrid": run_rl_microgrid_experiment(episodes=20),
        "federated_learning": run_federated_learning_experiment(rounds=4),
        "lora_dataset": prepare_energy_lora_dataset(),
    }
