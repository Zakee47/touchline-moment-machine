import gzip
import json
from pathlib import Path


def extract(source):
    runs = {}
    longest = {}
    with gzip.open(source, "rt") as records:
        for line in records:
            record = json.loads(line)
            for player in record["player_data"]:
                joints = player.get("joints")
                if not joints or len(joints) != 29 or "midHip" not in joints:
                    continue
                player_id = player["player_id"]
                run = runs.get(player_id)
                if not run or run[-1][0] + 1 != record["frame"]:
                    run = runs[player_id] = []
                run.append((record["frame"], joints))
                if len(run) > len(longest.get(player_id, [])):
                    longest[player_id] = run
    player_id = max(longest, key=lambda key: len(longest[key]))
    run = longest[player_id]
    start = max(0, (len(run) - 125) // 2)
    clip = run[start:start + 125]
    names = list(clip[0][1])
    frames = []
    for _, joints in clip:
        root = joints["midHip"]["xyz"]
        frames.append([
            [round(value - root[axis], 3) for axis, value in enumerate(joints[joint]["xyz"])]
            for joint in names
        ])
    return {
        "source_match_id": 1925299, "source_fixture": "Brisbane Roar vs Perth Glory",
        "source_player_id": player_id, "start_frame": clip[0][0], "fps": 25,
        "joint_names": names, "frames": frames,
    }


if __name__ == "__main__":
    data = Path(__file__).resolve().parent / "data"
    clip = extract(data / "sample_1925299_phase406.jsonl.gz")
    (data / "bodypose_clip.json").write_text(json.dumps(clip, separators=(",", ":"), allow_nan=False))
    print(f"Bodypose: {len(clip['frames'])} frames, {len(clip['joint_names'])} joints, source player {clip['source_player_id']}")
