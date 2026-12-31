import glob, json, os, shutil, subprocess

os.makedirs("out/frames", exist_ok=True)
os.makedirs("audio", exist_ok=True)

for src in glob.glob("artifacts/ash-audio-bundle/*"):
    if os.path.isfile(src):
        shutil.copy2(src, os.path.join("audio", os.path.basename(src)))

for pattern in ("artifacts/ash-chunk-*/*.jpg", "artifacts/ash-chunk-*/*/*.jpg"):
    for src in glob.glob(pattern):
        shutil.copy2(src, os.path.join("out/frames", os.path.basename(src)))

frames = sorted(glob.glob("out/frames/*.jpg"))
print(f"Collected frames: {len(frames)}")
if not frames:
    raise SystemExit("ERROR: No JPG frames found in artifacts/ash-chunk-*")

quality = os.environ.get("QUALITY", "preview")
fps = "15" if quality == "preview" else "30"
silent_mp4 = f"out/ash_short_{quality}_silent.mp4"
final_mp4 = f"out/ash_short_{quality}_final.mp4"

subprocess.run([
    "ffmpeg", "-y", "-framerate", fps,
    "-pattern_type", "glob", "-i", "out/frames/*.jpg",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-an",
    silent_mp4
], check=True)

cmd = ["ffmpeg", "-y", "-i", silent_mp4]
filters, labels = [], []

def add_manifest(manifest_path, vol, prefix):
    if not os.path.exists(manifest_path):
        return
    with open(manifest_path, "r", encoding="utf-8") as fh:
        items = json.load(fh)
    for idx, item in enumerate(items):
        fp = item["file"]
        if not os.path.exists(fp):
            continue
        in_idx = cmd.count("-i")
        cmd.extend(["-i", fp])
        delay_ms = int(float(item["start_sec"]) * 1000)
        lbl = f"{prefix}{idx}"
        filters.append(f"[{in_idx}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={delay_ms}|{delay_ms},volume={vol}[{lbl}]")
        labels.append(f"[{lbl}]")

add_manifest("audio/vo_manifest.json", 1.15, "v")
add_manifest("audio/sfx_manifest.json", 0.50, "s")

if os.environ.get("INCLUDE_MUSIC", "true").lower() == "true" and os.path.exists("audio/bg_music.mp3"):
    bgm_idx = cmd.count("-i")
    cmd.extend(["-i", "audio/bg_music.mp3"])
    filters.append(f"[{bgm_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.30[bgm]")
    labels.append("[bgm]")

if not labels:
    shutil.copy2(silent_mp4, final_mp4)
else:
    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0[aout]")
    cmd.extend([
        "-filter_complex", ";".join(filters),
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", final_mp4
    ])
    subprocess.run(cmd, check=True)

print("DONE:", silent_mp4, final_mp4)
