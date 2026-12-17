# Touchline Moment Machine

**Modal Challenge 2 · Cottage Clásico ’26**

A football replay that helps touchline staff decide which moments to review. Follow a player in 3D, compare their movement with footage, and ask how changing their workload after a demanding passage would affect the modeled next 15 minutes.

## Judge demo

1. Jump to **32:54**, G. May’s red-zone key moment, and follow him in the **Three.js** close-up. The pitch shows four workload tiers; the inspector shows hamstring, calf and knee/ACL workload proxies alongside a 29-joint reference skeleton.
2. Click **Score Live on Modal L4**. PyTorch on an **NVIDIA L4 GPU** scores the selected replay window and shows braking/cutting and nearest-opponent context. “Live” refers to the scoring call, not a live match feed.
3. Run **Tough tackle in next 10 min** in the what-if tab. An isolated **Modal Sandbox** runs a seeded Monte Carlo simulation and compares the modeled workload with baseline. Other scenarios include keeping the player on, managing load and substituting.

The left pane defaults to a synchronized, tracking-based broadcast reconstruction. For real side-by-side footage, load an authorized MP4/WebM, direct video URL, or embeddable YouTube link. Pause at a recognizable event in the same match and align the clip with the replay. Edited highlights have discontinuities: align each continuous segment separately.

## Demo data and footage

| Source | What it drives |
| --- | --- |
| [SkillCorner Open Data, match 2017461](https://github.com/SkillCorner/opendata/tree/4340d274572876239c154c90bc507a9b3250a656/data/matches/2017461) | Melbourne Victory 0–1 Auckland FC, 17 May 2025, AAMI Park. Recorded 10 Hz player and ball tracking drives the replay, key moments and workload inputs. The replay pitch is 105 × 68 m, not a model of Craven Cottage. |
| [SkillCorner 2024/25 AUS 1 physical aggregates](https://github.com/SkillCorner/opendata/tree/4340d274572876239c154c90bc507a9b3250a656/data/aggregates) | Season speed and workload references, including PSV99, sprint counts, hard decelerations and distance. |
| [SkillCorner 29-joint body-pose sample](https://github.com/SkillCorner/opendata/tree/4340d274572876239c154c90bc507a9b3250a656/data/bodypose) | A 125-frame, 25 fps reference clip from Brisbane Roar vs Perth Glory (match 1925299), not the selected replay player. |

Data credit: **SkillCorner and PySport**. See [upstream license notice](data/LICENSE.SkillCorner). The repo includes processed playback, match summary and pose data, but no broadcast footage. The [official A-Leagues highlights](https://aleagues.com.au/videos/id/melbourne-victory-v-auckland-fc-shark-highlights-isuzu-ute-a-league-2024-25-semi-final-leg-one/6372968315112/) are from the same fixture; the publisher’s page is a viewing link, not a direct video URL or permission to redistribute. For Premier League context, [Fulham’s official extended Arsenal highlights](https://www.fulhamfc.com/news/2025/october/18/extended-highlights--arsenal/) show a different match at Craven Cottage. Do not sync them to the Melbourne–Auckland data.

## Quick start

Requires Python 3.12 and Node.js 22. Authenticate with Modal using `modal setup` or export your Modal token credentials in the shell. From the repo root:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix web ci
npm --prefix web run build
modal deploy modal_app.py
uvicorn server:app --port 8000
```

Open <http://127.0.0.1:8000>. The replay works without a Modal deployment; the score and what-if buttons require one.

To regenerate the replay instead of using the bundled outputs, fetch the raw 89.5 MB tracking file first:

```sh
curl -fL 'https://media.githubusercontent.com/media/SkillCorner/opendata/4340d274572876239c154c90bc507a9b3250a656/data/matches/2017461/2017461_tracking_extrapolated.jsonl' \
  -o data/2017461_tracking_extrapolated.jsonl
python preprocess_match.py
python extract_bodypose.py
```

## What’s next

The prototype does not ingest training sessions, live video tracking, or medical records. [Research notes](RESEARCH.md) outline how to join authorized training and match exposure, normalize pitch-zone comparisons by minutes and movement type, and link clinician-owned context without turning it into unsupported score modifiers.

Isaac Sim is a possible offline rendering experiment, not a dependency or a feature of this demo. NVIDIA’s [requirements](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html) call for an RTX-capable setup and a compatible driver. An [L40S on Modal](https://modal.com/docs/guide/gpu) is a candidate for the headless compatibility checker; a successful CUDA scoring call alone does not establish that the graphics stack works. More realistic rendering would not make the workload model clinically validated.

**Clinical limitation:** This workload exposure index supports human review. It does not predict injury probability, confirm contact, measure joint torque or tissue strain, diagnose injury, or determine clearance. The matchday and clinical examples are illustrative, not patient records.
