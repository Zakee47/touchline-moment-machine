import json
import time

import modal

from load_model import ANATOMY_WEIGHTS, format_score, impact_features, load_features
from simulate_what_if import SCENARIOS


app = modal.App("touchline-moment-machine")
gpu_image = (
    modal.Image.debian_slim(python_version="3.12")
    .uv_pip_install("torch==2.6.0+cu124", index_url="https://download.pytorch.org/whl/cu124")
    .add_local_python_source("load_model", "simulate_what_if")
)
sandbox_image = modal.Image.debian_slim(python_version="3.12").add_local_python_source(
    "load_model", "simulate_what_if", copy=True,
)


@app.function(gpu="L4", image=gpu_image)
def score_window_gpu(player_kinematics: list[dict]) -> dict:
    import torch

    start = time.perf_counter()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    scores = []
    if player_kinematics:
        features = torch.tensor([load_features(row) for row in player_kinematics], dtype=torch.float64, device=device)
        weights = torch.tensor(list(ANATOMY_WEIGHTS.values()), dtype=torch.float64, device=device)
        values = (features @ weights.T).tolist()
        scores = [format_score(row["player_id"], value) for row, value in zip(player_kinematics, values)]
        inputs = [impact_features(row) for row in player_kinematics]
        brake, cut, proximity = torch.tensor([row[:3] for row in inputs], dtype=torch.float64, device=device).T
        motion = torch.maximum(brake, cut)
        impact = motion * (0.60 + 0.40 * proximity)
        joint_stress = 0.68 * motion + 0.32 * torch.minimum(brake, cut)
        for score, row, values in zip(scores, inputs, torch.stack((impact, joint_stress), dim=1).tolist()):
            _, _, _, measured_motion, distance = row
            impact_score, joint_score = [round(value * 100) for value in values]
            score["impact_review"] = {
                "impact_proxy": impact_score if measured_motion else None,
                "joint_stress_proxy": joint_score if measured_motion else None,
                "nearest_opponent_m": distance,
                "red_zone_flag": score["tier"] == 4 and measured_motion and (
                    joint_score >= 58 or (impact_score >= 50 and distance is not None and distance <= 3)
                ),
                "label": "Tracking proxy only; not observed contact, measured torque, or an injury probability.",
            }
    return {
        "gpu_name": torch.cuda.get_device_name() if device == "cuda" else None,
        "device": device,
        "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        "scores": scores,
    }


@app.function(image=sandbox_image, timeout=180)
def run_what_if_sandbox(player: dict, scenario: str) -> dict:
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario}")
    risk_score = float(player["risk_score"])
    if not 0 <= risk_score <= 100:
        raise ValueError("risk_score must be between 0 and 100")
    start = time.perf_counter()
    sandbox = modal.Sandbox.create(
        "python", "-m", "simulate_what_if", json.dumps({"risk_score": risk_score}), scenario,
        app=app, image=sandbox_image, timeout=60, block_network=True,
    )
    try:
        sandbox.wait()
        if sandbox.returncode != 0:
            raise RuntimeError(f"Sandbox simulation exited with code {sandbox.returncode}")
        result = json.loads(sandbox.stdout.read())
        return {
            "sandbox_id": sandbox.object_id,
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
            **result,
        }
    finally:
        sandbox.terminate()
