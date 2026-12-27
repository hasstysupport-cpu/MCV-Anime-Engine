"""CPU-only review/checkpoint utility for numbered MCV storyboard packs.

Works with local files only; generation and upload are intentionally separate.
"""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def positive_int(value, field):
    if type(value) is not int or value <= 0:
        raise ValueError(f"{field} must be a positive integer")
    return value


def load_pack(root):
    root = root.resolve()
    path = root / "shot_manifest.json"
    pack = json.loads(path.read_text(encoding="utf-8"))
    fps = positive_int(pack["fps"], "fps")
    if fps > 60:
        raise ValueError("fps must not exceed 60")
    total = positive_int(pack["frames"], "frames")
    shots = pack["shots"]
    if not isinstance(shots, list) or not shots:
        raise ValueError("shots must be a nonempty list")
    previous = 0
    ids = set()
    for shot in shots:
        key = shot["id"]
        if not isinstance(key, str) or not ID.fullmatch(key) or key in ids:
            raise ValueError(f"Invalid or duplicate shot ID: {key!r}")
        ids.add(key)
        count = positive_int(shot["frames"], f"{key}.frames")
        if type(shot["start_frame"]) is not int or type(shot["end_frame"]) is not int or shot["start_frame"] != previous or shot["end_frame"] != previous + count:
            raise ValueError(f"Missing, overlapping or inconsistent frames at {key}")
        previous += count
        rel = Path(shot["image"])
        asset = (root / rel).resolve()
        if rel.is_absolute() or root not in asset.parents or not asset.is_file():
            raise ValueError(f"Missing or unsafe image path at {key}")
        expected = shot["sha256"]
        if not isinstance(expected, str) or not SHA.fullmatch(expected) or digest(asset) != expected:
            raise ValueError(f"Image checksum mismatch: {key}")
        if not isinstance(shot.get("motion_prompt"), str) or not shot["motion_prompt"].strip():
            raise ValueError(f"Motion prompt missing: {key}")
    if previous != total:
        raise ValueError("Manifest total does not match shot boundaries")
    return pack, digest(path)


def ff(args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *map(str, args)], check=True)


def probe(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                                   "stream=width,height,avg_frame_rate,nb_read_frames", "-of", "json", str(path)])
    stream = json.loads(out)["streams"][0]
    return int(stream["nb_read_frames"]), Fraction(stream["avg_frame_rate"]), int(stream["width"]), int(stream["height"])


def atomic_json(path, obj):
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".json.part", mode="w", encoding="utf-8", delete=False) as f:
        tmp = Path(f.name)
        json.dump(obj, f, indent=2, ensure_ascii=False)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def approved(out, shot, manifest_sha, fps):
    key = shot["id"]
    clip = out / f"{key}.mp4"
    meta = out / f"{key}.json"
    try:
        m = json.loads(meta.read_text())
        if m != {"manifest_sha256": manifest_sha, "image_sha256": shot["sha256"], "video_sha256": digest(clip), "frames": shot["frames"], "fps": fps}:
            return False
        return probe(clip) == (shot["frames"], Fraction(fps), 1280, 720)
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.CalledProcessError):
        return False


def accept(root, out, key, source):
    pack, sha = load_pack(root)
    shot = next((s for s in pack["shots"] if s["id"] == key), None)
    if shot is None:
        raise ValueError(f"Unknown shot: {key}")
    frames, rate, _, _ = probe(source)
    fps = pack["fps"]
    if rate <= 0 or frames / rate < Fraction(shot["frames"], fps) - 1 / rate:
        raise ValueError("Clip is shorter than its planned duration; regenerate rather than freezing frames.")
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as staging:
        temp = Path(staging) / "normalized.mp4"
        # Up to one native frame of rounding tolerance; no synthetic long holds.
        vf = f"scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,setsar=1,fps={fps},tpad=stop_mode=clone:stop_duration={float(1/rate):.8f}"
        ff(["-i", source, "-an", "-vf", vf, "-frames:v", shot["frames"], "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", temp])
        if probe(temp) != (shot["frames"], Fraction(fps), 1280, 720):
            raise ValueError("Normalized output has an incorrect frame count or dimensions.")
        checksum = digest(temp)
        temp.replace(out / f"{key}.mp4")
    atomic_json(out / f"{key}.json", {"manifest_sha256": sha, "image_sha256": shot["sha256"], "video_sha256": checksum, "frames": shot["frames"], "fps": fps})


def status(root, out):
    pack, sha = load_pack(root)
    ready = [s["id"] for s in pack["shots"] if approved(out, s, sha, pack["fps"])]
    pending = [s["id"] for s in pack["shots"] if s["id"] not in ready]
    print(json.dumps({"ready": ready, "pending": pending, "total": len(pack["shots"]), "next": pending[0] if pending else None}, ensure_ascii=False, indent=2))
    return pending


def assemble(root, out, target):
    pack, sha = load_pack(root)
    fps = pack["fps"]
    missing = [s["id"] for s in pack["shots"] if not approved(out, s, sha, fps)]
    if missing:
        raise ValueError("Cannot assemble: missing/invalid approved clips: " + ", ".join(missing))
    target = target.resolve()
    if target.suffix.lower() != ".mp4":
        raise ValueError("Output must have an .mp4 extension.")
    if target in {(out / f"{s['id']}.mp4").resolve() for s in pack["shots"]}:
        raise ValueError("Output must not overwrite a checkpoint.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as staging:
        stage = Path(staging)
        playlist = stage / "concat.txt"
        # Relative file names are trusted, restricted IDs; symlinks avoid quoting arbitrary paths.
        lines = []
        for index, shot in enumerate(pack["shots"]):
            name = f"{index:06d}.mp4"
            (stage / name).symlink_to((out / f"{shot['id']}.mp4").resolve())
            lines.append(f"file '{name}'\n")
        playlist.write_text("".join(lines))
        output = stage / "sequence.mp4"
        ff(["-f", "concat", "-safe", "1", "-i", playlist, "-an", "-vf", f"setpts=N/({fps}*TB)", "-r", fps, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", output])
        if probe(output) != (pack["frames"], Fraction(fps), 1280, 720):
            raise ValueError("Final sequence failed frame-count verification.")
        output.replace(target)
    print(f"Verified silent sequence: {target} ({pack['frames']} frames / {fps} fps)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, required=True, help="Extracted folder containing shot_manifest.json and boards")
    parser.add_argument("--clips", type=Path, default=Path("outputs/approved"), help="Persistent approved checkpoints")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check")
    sub.add_parser("status")
    a = sub.add_parser("accept", help="Run only after visually approving a generated clip")
    a.add_argument("id")
    a.add_argument("video", type=Path)
    a = sub.add_parser("assemble")
    a.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "check":
            pack, sha = load_pack(args.pack)
            print(f"Verified {len(pack['shots'])} boards, {pack['frames']} frames at {pack['fps']} fps; manifest SHA256 {sha}")
        elif args.action == "status":
            status(args.pack, args.clips)
        elif args.action == "accept":
            accept(args.pack, args.clips, args.id, args.video)
            print(f"Saved verified checkpoint {args.id}")
        else:
            assemble(args.pack, args.clips, args.output)
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.CalledProcessError) as e:
        parser.exit(1, f"MCV: {e}\n")


if __name__ == "__main__":
    main()
