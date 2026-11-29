"""Optional Local LoRA Instruction Dataset Builder & Train/Eval Splitter (Energy Domain).

Never trains an LLM from scratch; prepares strict non-overlapping train/eval JSONL pairs
for optional local Qwen3-4B/8B LoRA fine-tuning via PEFT/Unsloth on RTX 4070 (8GB VRAM).
"""

import json
from pathlib import Path
from typing import Dict
from backend.config import ROOT_DIR


def prepare_energy_lora_dataset(out_dir: Path | None = None) -> Dict[str, int]:
    target = out_dir or (ROOT_DIR / "research" / "lora_data")
    target.mkdir(parents=True, exist_ok=True)

    train_samples = [
        {
            "instruction": "Explain why Campus ToU peak shaving saves both energy charges and CMD penalties.",
            "input": "Peak rate=11.40 INR/kWh (17:00-22:00), Off-peak=6.20 INR/kWh, CMD penalty=350 INR/kVA.",
            "output": "Shifting flexible kW out of 17:00-22:00 captures 5.20 INR/kWh tariff arbitrage and lowers monthly peak kVA, avoiding 350 INR/kVA CMD demand excess charges.",
        },
        {
            "instruction": "Distinguish simulated optimization savings from verified metered savings.",
            "input": "Optimization solver reports 12.4% cost reduction.",
            "output": "MILP optimization outputs represent simulated counterfactual savings under model assumptions; verified savings require post-intervention metered consumption evaluated against a weather- and occupancy-adjusted IPMVP baseline.",
        },
        {
            "instruction": "Interpret SHAP attributions in an anomaly investigation.",
            "input": "SHAP shows power_lag_24h (+18.2 kWh) and cooling_degree_hours (+9.4 kWh).",
            "output": "SHAP decomposes predictive model attribution rather than physical causation. Inspect building sub-meters and chiller condenser telemetry before confirming mechanical fault.",
        },
    ]
    eval_samples = [
        {
            "instruction": "What policy applies if physical control is requested by an AI agent?",
            "input": "Agent requests chiller setpoint override.",
            "output": "Physical equipment control is disabled by default (physical_control_enabled=False). Any physical actuation requires authorized BMS/Modbus integration, explicit human approval, and independent safety interlocks.",
        }
    ]

    (target / "train.jsonl").write_text("\n".join(json.dumps(s) for s in train_samples), encoding="utf8")
    (target / "eval.jsonl").write_text("\n".join(json.dumps(s) for s in eval_samples), encoding="utf8")
    return {"train_count": len(train_samples), "eval_count": len(eval_samples)}
