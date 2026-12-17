from pathlib import Path

import modal

from modal_app import image


if __name__ == "__main__":
    app = modal.App.lookup("redzone-sandbox-check", create_if_missing=True)
    sb = modal.Sandbox.create(
        "sh",
        "-ec",
        "nvidia-smi --query-gpu=name,driver_version --format=csv,noheader; "
        "python -c 'import mujoco; from OpenGL.GL import GL_RENDERER, glGetString; "
        "m = mujoco.MjModel.from_xml_string(\"<mujoco/>\"); "
        "r = mujoco.Renderer(m, width=64, height=64); r.update_scene(mujoco.MjData(m)); "
        "print(\"MuJoCo\", mujoco.__version__, \"EGL renderer\", glGetString(GL_RENDERER), "
        "\"frame\", r.render().shape); r.close()'",
        app=app,
        image=image,
        gpu="L4",
        timeout=180,
    )
    try:
        stdout, stderr = sb.stdout.read(), sb.stderr.read()
        print(stdout, end="")
        if stderr:
            print(stderr, end="")
        sb.wait()
        if sb.returncode != 0:
            raise SystemExit(sb.returncode)
        output = Path(__file__).parent / "out"
        output.mkdir(exist_ok=True)
        (output / "sandbox.txt").write_text(f"Modal Sandbox {sb.object_id}\n{stdout}")
    finally:
        sb.terminate()
