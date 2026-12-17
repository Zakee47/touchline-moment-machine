import json
import math
import os
from pathlib import Path

import imageio.v2 as imageio
import mujoco as mj
import numpy as np

DT = 0.002
DURATION = 1.20
THRESHOLD = 0.82
CONDITIONS = {"fresh": (1.0, 0.0), "fatigued": (0.58, 1.0)}
BLUE = "#27c7e7"
ORANGE = "#ff795d"


def model_xml(condition):
    kit = "0.12 0.52 0.72 1" if condition == "fresh" else "0.91 0.33 0.16 1"
    field = "".join(
        f'<geom type="box" pos="{x} 0 .002" size=".014 3 .002" rgba=".79 .86 .79 1" contype="0" conaffinity="0"/>'
        for x in (-2.4, -1.2, 0, 1.2, 2.4)
    ) + "".join(
        f'<geom type="box" pos="{x} {y} .003" size=".012 .09 .003" rgba=".79 .86 .79 1" contype="0" conaffinity="0"/>'
        for x in np.arange(-2.4, 2.5, 0.24)
        for y in (-0.9, 0.9)
    )
    legs = ""
    motors = ""
    for side, y in (("r", -.155), ("l", .155)):
        knee_hit = 'contype="4" conaffinity="8"' if side == "r" else ""
        legs += f"""
          <body name="{side}_thigh" pos="0 {y} -.035">
            <joint name="{side}_hip_roll" axis="1 0 0" range="-35 35" damping="3"/>
            <joint name="{side}_hip" axis="0 1 0" range="-75 55" damping="3"/>
            <geom type="capsule" fromto="0 0 -.035 0 0 -.37" size=".082" mass="8" rgba="{kit}"/>
            <body name="{side}_shin" pos="0 0 -.43">
              <joint name="{side}_valgus" axis="1 0 0" range="-25 25" stiffness="65" damping="3"/>
              <joint name="{side}_flex" axis="0 1 0" range="0 130" damping="2.5"/>
              <geom name="{side}_knee_pad" type="sphere" pos="0 0 -.08" size=".071" mass=".32" rgba=".12 .15 .21 1" {knee_hit}/>
              <geom type="capsule" fromto="0 0 -.078 0 0 -.366" size=".055" mass="3.8" rgba=".67 .44 .30 1"/>
              <body name="{side}_shoe" pos="0 0 -.42">
                <joint name="{side}_ankle" axis="0 1 0" range="-50 45" damping="2"/>
                <geom name="{side}_foot" type="box" pos=".061 0 -.035" size=".123 .063 .036"
                    mass="1.3" contype="2" conaffinity="1" rgba=".92 .94 .96 1"/>
              </body>
            </body>
          </body>"""
        for name in ("hip_roll", "hip", "valgus", "flex", "ankle"):
            motors += f'<motor name="{side}_{name}" joint="{side}_{name}"/>'
    return f"""<mujoco model="Red Zone Football">
      <compiler angle="degree"/>
      <option timestep="{DT}" integrator="implicitfast" iterations="60" cone="elliptic"/>
      <visual>
        <global offwidth="640" offheight="464"/>
        <quality shadowsize="2048"/>
        <map znear=".02"/>
      </visual>
      <default>
        <geom contype="0" conaffinity="0" solref=".012 1" friction="1.2 .006 .001"/>
        <joint armature=".08"/>
      </default>
      <worldbody>
        <light pos="-2 -3 5" dir=".4 .5 -1" directional="true" diffuse=".88 .87 .82"/>
        <light pos="2 3 4" dir="-.2 -.5 -1" directional="true" diffuse=".44 .46 .55"/>
        <camera name="showcase" pos="2.9 -3.6 2.03" xyaxes=".779 .627 0 -.177 .220 .959" fovy="32"/>
        <geom name="turf" type="plane" size="6 5 .1" contype="1" conaffinity="2" rgba=".07 .26 .17 1"/>
        {field}
        <body name="pelvis" pos="0 0 .089">
          <joint name="forward" type="slide" axis="1 0 0" armature="0" damping="0"/>
          <joint name="lateral" type="slide" axis="0 1 0" armature="0" damping="0"/>
          <joint name="vertical" type="slide" axis="0 0 1" armature="0" damping="0"/>
          <geom type="box" pos="0 0 .012" size=".107 .213 .102" mass="11" rgba="{kit}"/>
          <geom type="ellipsoid" pos=".031 0 .262" size=".136 .232 .244" mass="24" rgba="{kit}"/>
          <geom type="ellipsoid" pos=".063 0 .573" size=".107 .096 .119" mass="4.4" rgba=".93 .94 .97 1"/>
          <geom type="box" pos=".156 0 .549" size=".046 .078 .029" rgba=".12 .16 .24 1"/>
          <geom type="capsule" fromto="0 -.208 .372 .065 -.306 .226" size=".062" mass="2.2" rgba="{kit}"/>
          <geom type="capsule" fromto=".065 -.306 .226 .198 -.326 .213" size=".044" mass="1.1" rgba=".67 .44 .30 1"/>
          <geom type="capsule" fromto="0 .208 .372 -.067 .305 .215" size=".062" mass="2.2" rgba="{kit}"/>
          <geom type="capsule" fromto="-.067 .305 .215 -.147 .314 .174" size=".044" mass="1.1" rgba=".67 .44 .30 1"/>
          {legs}
        </body>
        <body name="tackle_sled" pos=".22 0 .414">
          <joint name="impact_rail" type="slide" axis="0 1 0" damping="1.5" armature="0"/>
          <geom name="tackle_pad" type="capsule" fromto="0 0 -.057 0 0 .057" size=".144"
                mass="24" contype="8" conaffinity="4" rgba=".96 .71 .18 1" solref=".022 1" friction=".55 .005 .001"/>
          <geom type="cylinder" pos="0 -.112 0" euler="90 0 0" size=".10 .049" rgba=".26 .23 .19 1" mass="0"/>
        </body>
      </worldbody>
      <actuator>{motors}<motor name="r_hamstring" joint="r_flex"/></actuator>
    </mujoco>"""


def simulate(condition):
    capacity, fatigue = CONDITIONS[condition]
    m = mj.MjModel.from_xml_string(model_xml(condition))
    d = mj.MjData(m)
    nominal = {
        "r_hip_roll": 0, "r_hip": -22, "r_valgus": 0, "r_flex": 42, "r_ankle": -20,
        "l_hip_roll": -4, "l_hip": -13, "l_valgus": 0, "l_flex": 63, "l_ankle": -34,
    }
    nominal = {name: math.radians(angle) for name, angle in nominal.items()}
    pd = {"hip_roll": (145, 16, 115), "hip": (285, 23, 190), "valgus": (580, 17, 90),
          "flex": (280, 23, 145), "ankle": (155, 11, 105)}
    positions = {name: m.joint(name).qposadr[0] for name in
                 (*nominal, "forward", "lateral", "vertical", "impact_rail")}
    dofs = {name: m.joint(name).dofadr[0] for name in positions}
    knee = m.joint("r_valgus").id
    foot_id = m.geom("r_foot").id
    knee_pad_id = m.geom("r_knee_pad").id
    pad_id = m.geom("tackle_pad").id
    flex_motor = m.actuator("r_flex").id
    hamstring_motor = m.actuator("r_hamstring").id
    ankle_motor = m.actuator("r_ankle").id
    for name, angle in nominal.items():
        d.qpos[positions[name]] = angle
    d.qpos[positions["vertical"]] = .804
    d.qpos[positions["impact_rail"]] = -1.58
    d.qvel[dofs["forward"]] = .22
    d.qvel[dofs["impact_rail"]] = 2.45
    mj.mj_forward(m, d)

    samples, snapshots = [], []
    filtered_torque = np.zeros(m.nu)
    wrench = np.empty(6)
    for step in range(round(DURATION / DT) + 1):
        t = d.time
        blend = float(np.clip((t - .13) / .31, 0, 1))
        cut = blend * blend * (3 - 2 * blend)
        requested_flex = 0.0
        for name, baseline in nominal.items():
            side, motion = name.split("_", 1)
            kp, kd, limit = pd[motion]
            target = baseline
            if side == "r":
                target += cut * {"hip_roll": -.065, "hip": -.07, "valgus": 0,
                                 "flex": -.17, "ankle": .22}[motion]
            motor = m.actuator(name).id
            requested = kp * (target - d.qpos[positions[name]]) - kd * d.qvel[dofs[name]]
            if name == "r_flex":
                requested_flex = requested
                # Separate co-contraction and net knee control; both motors exert real torque.
                hamstring_target = capacity * (11 + cut * 17)
                filtered_torque[hamstring_motor] += (
                    (hamstring_target - filtered_torque[hamstring_motor]) * DT / (.018 + .052 * fatigue)
                )
                requested -= filtered_torque[hamstring_motor]
            bounded = np.clip(requested, -limit * capacity, limit * capacity)
            filtered_torque[motor] += (bounded - filtered_torque[motor]) * DT / (.018 + .052 * fatigue)
        d.ctrl[:] = filtered_torque

        # A harness stabilizes the reduced torso; feet and pad interact via solved contacts.
        braking_v = .22 - cut * .72
        d.qfrc_applied[dofs["forward"]] = np.clip(490 * (braking_v - d.qvel[dofs["forward"]]), -290, 290)
        d.qfrc_applied[dofs["lateral"]] = -400 * d.qpos[positions["lateral"]] - 54 * d.qvel[dofs["lateral"]]
        d.qfrc_applied[dofs["vertical"]] = (
            185 + 1300 * (.804 - .045 * cut - d.qpos[positions["vertical"]]) - 130 * d.qvel[dofs["vertical"]]
        )
        mj.mj_forward(m, d)
        foot_load = np.zeros(3)
        knee_contact_moment = 0.0
        tackle_load = 0.0
        for i in range(d.ncon):
            contact = d.contact[i]
            g1, g2 = contact.geom
            if foot_id not in (g1, g2) and {g1, g2} != {knee_pad_id, pad_id}:
                continue
            mj.mj_contactForce(m, d, i, wrench)
            world_force = contact.frame.reshape(3, 3).T @ wrench[:3]
            if foot_id in (g1, g2):
                force = world_force if g2 == foot_id else -world_force
                foot_load += force
            else:
                force = world_force if g2 == knee_pad_id else -world_force
                tackle_load += max(0.0, wrench[0])
            arm = contact.pos - d.xanchor[knee]
            knee_contact_moment += float(d.xaxis[knee] @ np.cross(arm, force))

        hamstring_torque = float(d.actuator_force[hamstring_motor])
        flex_torque = float(d.actuator_force[flex_motor]) + hamstring_torque
        flex_velocity = float(d.qvel[dofs["r_flex"]])
        eccentric = hamstring_torque if flex_velocity < 0 else 0.0
        utilization = min(1.0, abs(requested_flex) / (pd["flex"][2] * capacity))
        braking_observed = np.clip((.22 - d.qvel[dofs["forward"]]) / .55, 0, 1)
        risk = .40 * fatigue + .35 * utilization + .25 * braking_observed
        samples.append({
            "t_s": round(t, 4),
            "right_knee_valgus_deg": math.degrees(d.qpos[positions["r_valgus"]]),
            "right_knee_external_valgus_moment_Nm": knee_contact_moment,
            "right_knee_net_actuator_torque_Nm": flex_torque,
            "right_knee_flexion_velocity_rad_s": flex_velocity,
            "right_hamstring_actuator_torque_Nm": hamstring_torque,
            "right_hamstring_eccentric_proxy_Nm": eccentric,
            "right_hamstring_absorbed_power_proxy_W": -eccentric * flex_velocity,
            "right_foot_ground_contact_N": float(np.linalg.norm(foot_load)),
            "right_ankle_actuator_torque_Nm": float(d.actuator_force[ankle_motor]),
            "pad_contact_normal_N": tackle_load,
            "right_knee_controller_demand_to_capacity": utilization,
            "braking_observed_normalized": float(braking_observed),
            "alert_score": float(risk),
        })
        snapshots.append(d.qpos.copy())
        mj.mj_step(m, d)
    return m, samples, snapshots


def summarize(samples):
    impact = next((x["t_s"] for x in samples if x["pad_contact_normal_N"] > 10), None)
    alert = next((x["t_s"] for x in samples if x["alert_score"] >= THRESHOLD), None)
    lead = round(impact - alert, 4) if impact is not None and alert is not None else None
    impact_window = [x for x in samples if impact is not None and impact <= x["t_s"] <= impact + .19]
    peaks = {}
    for key in ("right_knee_valgus_deg", "right_knee_external_valgus_moment_Nm",
                "right_hamstring_eccentric_proxy_Nm", "right_foot_ground_contact_N", "pad_contact_normal_N"):
        peaks[f"impact_window_peak_abs_{key}"] = round(max((abs(x[key]) for x in impact_window), default=0.0), 3)
    return {"impact_s": impact, "alert_s": alert, "warning_lead_s": lead, **peaks}


def save_plot(output, runs):
    import matplotlib.pyplot as plt

    axes_keys = [
        ("alert_score", "Pre-contact alert score", "0–1"),
        ("right_knee_external_valgus_moment_Nm", "External knee valgus moment", "N·m"),
        ("right_hamstring_eccentric_proxy_Nm", "Eccentric flexor torque proxy", "N·m"),
        ("right_foot_ground_contact_N", "Stance-foot ground reaction", "N"),
    ]
    with plt.style.context("dark_background"):
        fig, axes = plt.subplots(2, 2, figsize=(12, 6.7), sharex=True, layout="constrained")
        fig.patch.set_facecolor("#100f1b")
        fig.suptitle("RED ZONE  /  Braking into lateral tackle contact", size=19, fontweight="bold")
        for ax, (key, title, unit) in zip(axes.flat, axes_keys):
            ax.set_facecolor("#191828")
            ax.set_title(title, loc="left", size=12, fontweight="bold")
            ax.set_ylabel(unit)
            ax.grid(alpha=.16)
            for (name, (_, samples, _)), color in zip(runs.items(), (BLUE, ORANGE)):
                summary = summarize(samples)
                t0 = summary["impact_s"]
                ax.plot([x["t_s"] - t0 for x in samples], [x[key] for x in samples],
                        color=color, lw=2, label=name.capitalize())
            ax.axvline(0, color="white", ls=":", alpha=.6, label="Pad contact (>10 N)")
            if key == "alert_score":
                ax.axhline(THRESHOLD, color="#f6ca69", ls="--", alpha=.9, label="Illustrative threshold")
                ax.set_ylim(-.03, 1.08)
            ax.set_xlim(-.49, .43)
        for ax in axes[-1]:
            ax.set_xlabel("Seconds relative to each run's contact")
        axes.flat[0].legend(loc="upper left", fontsize=8)
        fig.savefig(output / "forces.png", dpi=140)
        plt.close(fig)


def render(output, runs):
    from OpenGL.GL import GL_RENDERER, glGetString
    from PIL import Image, ImageDraw, ImageFont

    def font(size, bold=False):
        face = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        try:
            return ImageFont.truetype(face, size)
        except OSError:
            return ImageFont.load_default(size=size)

    big, normal, small = font(27, True), font(19, True), font(15)
    renderers = []
    for name, (model, samples, poses) in runs.items():
        options = mj.MjvOption()
        renderer = mj.Renderer(model, width=640, height=464)
        renderers.append((name, model, mj.MjData(model), renderer, options, samples, poses, summarize(samples)))
    renderer_name = None

    def composite(step):
        nonlocal renderer_name
        canvas = Image.new("RGB", (1280, 608), "#10111c")
        draw = ImageDraw.Draw(canvas)
        draw.text((22, 11), "RED ZONE  /  CONTACT LAB", font=big, fill="white")
        draw.text((1255, 20), f"{step * DT:.3f} s   |   MUJOCO REPLAY", font=small, fill="#b6bdcd", anchor="ra")
        for i, (name, model, data, renderer, options, samples, poses, summary) in enumerate(renderers):
            x = i * 640
            row = samples[step]
            data.qpos[:] = poses[step]
            mj.mj_forward(model, data)
            renderer.update_scene(data, camera="showcase", scene_option=options)
            canvas.paste(Image.fromarray(renderer.render()), (x, 50))
            if renderer_name is None:
                renderer_name = glGetString(GL_RENDERER).decode()
            label = "FRESH   /   BASELINE" if name == "fresh" else "FATIGUED   /   58% TORQUE CAPACITY"
            color = BLUE if name == "fresh" else ORANGE
            draw.rectangle((x + 13, 62, x + 448, 100), fill="#10111c")
            draw.text((x + 23, 70), label, font=normal, fill=color)
            if summary["alert_s"] is not None and row["t_s"] >= summary["alert_s"]:
                tag = "RED-ZONE ALERT" if row["t_s"] < summary["impact_s"] else "ALERT BEFORE CONTACT"
                draw.rectangle((x + 13, 454, x + 288, 490), fill="#9f372a")
                draw.text((x + 23, 462), tag, font=normal, fill="white")
            elif row["pad_contact_normal_N"] > 10:
                draw.rectangle((x + 13, 454, x + 219, 490), fill="#10111c")
                draw.text((x + 23, 462), "PAD CONTACT", font=normal, fill="#f6ca69")
            draw.text((x + 20, 529), f"Alert {row['alert_score']:.2f}   |   Pad {row['pad_contact_normal_N']:.0f} N"
                      f"   |   Foot {row['right_foot_ground_contact_N']:.0f} N", font=normal, fill="white")
            draw.text((x + 20, 564), f"Knee moment {row['right_knee_external_valgus_moment_Nm']:+.0f} Nm"
                      f"   |   Eccentric proxy {row['right_hamstring_eccentric_proxy_Nm']:.0f} Nm",
                      font=small, fill="#bbc2d1")
        draw.line((639, 50, 639, 608), fill="#414354", width=2)
        return canvas

    try:
        _, fatigued, _ = runs["fatigued"]
        summary = summarize(fatigued)
        peak_index = max(range(len(fatigued)), key=lambda i: fatigued[i]["pad_contact_normal_N"])
        keyframes = {
            20: "01-approach.png",
            round(summary["alert_s"] / DT): "02-precontact-alert.png",
            peak_index: "03-peak-contact.png",
            440: "04-recovery.png",
        }
        replay_steps = sorted(set(range(0, 560, 5)) | keyframes.keys())
        with imageio.get_writer(output / "redzone.mp4", fps=30, codec="libx264", quality=8) as writer:
            for step in replay_steps:
                picture = composite(step)
                if step in keyframes:
                    picture.save(output / keyframes[step])
                for _ in range(9 if step == peak_index else 1):
                    writer.append_data(np.asarray(picture))
        return renderer_name
    finally:
        for _, _, _, renderer, _, _, _, _ in renderers:
            renderer.close()


def generate(output, hardware):
    output.mkdir(parents=True, exist_ok=True)
    runs = {name: simulate(name) for name in CONDITIONS}
    summaries = {name: summarize(samples) for name, (_, samples, _) in runs.items()}
    for name, stats in summaries.items():
        if stats["impact_s"] is None:
            raise RuntimeError(f"No simulated tackle contact in {name}: {stats}")
    fatigued = summaries["fatigued"]
    if fatigued["warning_lead_s"] is None or fatigued["warning_lead_s"] <= 0:
        raise RuntimeError(f"No fatigued pre-contact warning: {summaries}")
    if summaries["fresh"]["warning_lead_s"] is not None and summaries["fresh"]["warning_lead_s"] > 0:
        raise RuntimeError(f"Fresh run also warned before contact: {summaries}")
    save_plot(output, runs)
    renderer = render(output, runs)
    doc = {
        "engine": f"MuJoCo {mj.__version__} (CPU rigid-body solver)",
        "hardware": hardware,
        "opengl_renderer": renderer,
        "gl_backend": os.getenv("MUJOCO_GL"),
        "timestep_s": DT,
        "alert_threshold": THRESHOLD,
        "methods": {
            "fatigue": "58% actuator torque limits and 70 ms response vs fresh 18 ms; not measured athlete fatigue.",
            "tackle": "24 kg lateral padded sled with initial velocity interacting through MuJoCo contact.",
            "knee_external_moment": "World foot/ground and pad contact forces crossed with the knee moment arm, projected onto right knee valgus axis; not ligament torque.",
            "hamstring": "Separate muscle-surrogate flexion motor, counted only while the knee extends (negative mechanical work). Neither anatomical muscle force nor ACL force.",
            "ankle_impact": "Norm of stance-foot ground reaction from summed solved contacts; not internal ankle-joint load.",
            "alert_score": "0.40 × assumed fatigue + 0.35 × clipped knee-controller demand/capacity + 0.25 × observed braking. No pad state or future samples enter this score.",
            "warning_lead": "First illustrative alert crossing to first solved pad contact above 10 N, in the same run.",
            "impact_window": "From first pad contact above 10 N through the next 190 ms.",
            "limitations": "One synthetic harness-stabilized subject; illustrative, unvalidated threshold; no real player, injury prediction or live feed.",
        },
        "summary": summaries,
        "runs": {name: samples for name, (_, samples, _) in runs.items()},
    }
    (output / "telemetry.json").write_text(json.dumps(doc, indent=2, allow_nan=False))
    print(json.dumps({"hardware": hardware, "opengl": renderer, "summary": summaries}, indent=2), flush=True)
