# Red Zone Contact Lab

This proof of concept compares one fresh and one fatigued synthetic footballer in a
planted braking maneuver with lateral padded contact. A 73 kg articulated surrogate
has a sliding, orientation-stabilized torso, bilateral hips, knees and ankles, and
a 24 kg moving pad. Both footballers get the same maneuver and hardware. The
fatigued case has 58% of baseline torque capacity and a slower controller response.

## Run on Modal

```sh
python -m pip install modal
modal run modal_app.py
python sandbox_check.py
```

Authenticate Modal before running. The first command that uses Modal downloads
telemetry, the 4-second replay, four keyframes, and a comparison plot to `out/`.
The second launches a separate L4 Sandbox and verifies MuJoCo rendering and CUDA
driver visibility; it writes `out/sandbox.txt`. MuJoCo's rigid-body solver is CPU-based.
The L4 is used for EGL rendering; this is not Isaac Sim or a GPU physics benchmark.

```sh
python -m pip install mujoco==3.3.7 numpy 'imageio[ffmpeg]'
python -m unittest -v test_physics
```

## How to read the results

- `02-precontact-alert.png` shows the warning with zero pad force; `03-peak-contact.png`
  shows the impact. `redzone.mp4` plays both conditions on one synchronized clock.
- `forces.png` aligns both runs to their respective first solved pad force above 10 N.
- `telemetry.json` contains every 2 ms sample, scoring and measurement definitions,
  hardware provenance and contact-window peaks. Foot ground reaction is an ankle
  loading proxy; external knee valgus moment is a contact-derived moment, not a
  ligament load. The eccentric series is a separate flexor actuator torque measured
  during knee extension, not a musculoskeletal estimate of hamstring force.

The alert uses only assumed fatigue, knee-controller demand relative to capacity,
and observed braking, not the pad or future measurements. With one assumed subject
and a demonstrative threshold, lead time is a scenario result, not validated
injury prediction, an estimate of clinical risk, or evidence of live-game performance.
Real use would require reliable player-tracking/force and fatigue proxies, validation
against an independent cohort and injury outcomes, and measured false-alert rates.
