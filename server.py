import logging
import os
from pathlib import Path
from typing import Annotated, Literal

import modal
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from load_model import impact_features, load_features


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
MODAL_APP = "touchline-moment-machine"
TRUSTED_PROXY_IP = os.getenv("TOUCHLINE_TRUSTED_PROXY_IP")
app = FastAPI(title="Touchline Moment Machine")
logger = logging.getLogger(__name__)


class ScoreRequest(BaseModel):
    player_kinematics: Annotated[list[dict], Field(max_length=100)]


class PlayerState(BaseModel):
    player_id: int
    risk_score: Annotated[float, Field(ge=0, le=100)]


class MatchdayContext(BaseModel):
    pitch_condition: Literal["normal", "wet_cold", "hard_dry", "artificial"] = "normal"
    opponent_ppda: Literal["low", "standard", "high_press"] = "standard"
    days_since_match: Literal["6+", "4-5", "<=3"] = "6+"
    clinical_profile: Literal["healthy", "prior_hamstring_bamic2", "elevated_ck_asymmetry"] = "healthy"


class WhatIfRequest(BaseModel):
    player: PlayerState
    scenario: Literal["keep_on_10m", "sub_now", "manage_load", "tough_tackle_risk"]
    context: MatchdayContext = Field(default_factory=MatchdayContext)


def require_billable_access(request: Request):
    peer = request.client.host if request.client else None
    if request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        raise HTTPException(403, "Cross-site workload requests are disabled.")

    # With --no-proxy-headers this is the connection peer, never a forwarded IP.
    if TRUSTED_PROXY_IP:
        if peer != TRUSTED_PROXY_IP:
            raise HTTPException(403, "Use the authenticated demo proxy.")
        return

    local = (
        peer in {"127.0.0.1", "::1"}
        and request.url.hostname in {"localhost", "127.0.0.1", "::1"}
        and not any(h == "forwarded" or h.startswith("x-forwarded-") for h in request.headers)
    )
    origin = request.headers.get("origin")
    if not local or (origin is not None and origin != f"{request.url.scheme}://{request.url.netloc}"):
        raise HTTPException(403, "Modal workloads are local-only by default.")


def remote(name, *args):
    try:
        return modal.Function.from_name(MODAL_APP, name).remote(*args)
    except Exception:
        logger.exception("Modal call failed: %s", name)
        raise HTTPException(502, "Modal workload unavailable; try again.") from None


def apply_context(result, context):
    factors = {
        "pitch_condition": {"normal": 0, "wet_cold": 0.03, "hard_dry": 0.04, "artificial": 0.02}[context.pitch_condition],
        "opponent_ppda": {"low": -0.02, "standard": 0, "high_press": 0.06}[context.opponent_ppda],
        "days_since_match": {"6+": 0, "4-5": 0.03, "<=3": 0.07}[context.days_since_match],
    }
    recommendation = result["clinical_recommendation"]
    clinical_flags = {
        "prior_hamstring_bamic2": "Synthetic prior hamstring injury: review the report, symptoms and current function.",
        "elevated_ck_asymmetry": "Synthetic CK/asymmetry flag: review trends and collection timing; it is not diagnostic.",
    }
    if context.clinical_profile in clinical_flags:
        recommendation += " " + clinical_flags[context.clinical_profile]
    if any(factors.values()):
        recommendation += " Context shifts are illustrative assumptions, not estimated effects."
    horizon = max(1, len(result["baseline_curve"]) - 1)

    def adjust(curve):
        return [round(max(0, min(100, value * (1 + sum(factors.values()) * minute / horizon))), 1)
                for minute, value in enumerate(curve)]

    baseline = adjust(result["baseline_curve"])
    counterfactual = adjust(result["counterfactual_curve"])
    return {
        **result, "baseline_curve": baseline, "counterfactual_curve": counterfactual,
        "peak_risk_delta": (
            round(max(baseline[1:]) - max(counterfactual[1:]), 1)
            if any(factors.values()) else result["peak_risk_delta"]
        ),
        "modifiers_applied": {**context.model_dump(), "scenario_factors": factors,
                              "clinical_values_affect_score": False},
        "clinical_recommendation": recommendation,
    }


@app.get("/api/match")
def match():
    return FileResponse(DATA / "match_summary.json", media_type="application/json")


@app.get("/api/playback")
def playback():
    return FileResponse(DATA / "playback_frames.json", media_type="application/json")


@app.get("/api/bodypose")
def bodypose():
    return FileResponse(DATA / "bodypose_clip.json", media_type="application/json")


@app.post("/api/score-gpu", dependencies=[Depends(require_billable_access)])
def score_gpu(body: ScoreRequest):
    try:
        for row in body.player_kinematics:
            if type(row.get("player_id")) is not int:
                raise ValueError("Each row requires an integer player_id.")
            load_features(row)
            impact_features(row)
    except (ValueError, TypeError, OverflowError):
        raise HTTPException(422, "Each row needs an integer player_id and finite numeric inputs.") from None
    return remote("score_window_gpu", body.player_kinematics)


@app.post("/api/what-if", dependencies=[Depends(require_billable_access)])
def what_if(body: WhatIfRequest):
    result = remote("run_what_if_sandbox", body.player.model_dump(), body.scenario)
    return apply_context(result, body.context)


app.mount("/", StaticFiles(directory=ROOT / "web" / "dist", html=True, check_dir=False), name="web")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000, proxy_headers=False)
