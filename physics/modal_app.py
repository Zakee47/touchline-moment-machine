from pathlib import Path

import modal

app = modal.App("redzone-biomechanics")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libegl1", "libgl1", "libosmesa6", "libgl1-mesa-dri")
    .pip_install("mujoco==3.3.7", "imageio[ffmpeg]", "numpy", "matplotlib")
    .env({"MUJOCO_GL": "egl", "MPLBACKEND": "Agg"})
)
source = Path(__file__).parent


@app.function(
    gpu="L4",
    image=image.add_local_file(source / "physics.py", "/root/physics.py", copy=False),
    timeout=300,
)
def run_gpu():
    import subprocess
    import tempfile

    from physics import generate

    with tempfile.TemporaryDirectory() as tmp:
        run_info = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
            text=True,
        ).strip()
        output = Path(tmp)
        generate(output, run_info)
        return {p.name: p.read_bytes() for p in output.iterdir()}


@app.local_entrypoint()
def main():
    output = source / "out"
    output.mkdir(exist_ok=True)
    for name, content in run_gpu.remote().items():
        (output / name).write_bytes(content)
        print(f"{name} ({len(content):,} bytes)")
