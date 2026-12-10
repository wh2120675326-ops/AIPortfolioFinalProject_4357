"""Prepare committed display assets locally; never run AI generators or edit sources.

Run with Python, ffmpeg and ffprobe available. Render only serves the prepared
static files; it does not need these media-processing tools.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

BASE = Path(__file__).resolve().parent.parent
SOURCE = BASE / "AIStudio"
IMAGES = BASE / "static/images/projects/aistudio"
VIDEO = BASE / "static/videos/aistudio/the-fifth-signal.mp4"
ARCHIVE = BASE / "static/downloads/aistudio-originals.zip"
MANIFEST = BASE / "portfolio/aistudio_manifest.json"
DOCUMENTS = {
    "artwork": "$100 Million Movie Challenge.docx",
    "prompts": "Example 1.docx",
    "assignment": "🎬 The.docx",
}
IMAGE_MAP = {
    "hero-poster.png": ("artwork", "word/media/image7.png"),
    "world-poster.png": ("artwork", "word/media/image5.png"),
    "mystery-poster.png": ("artwork", "word/media/image4.png"),
    "alex.jpg": ("artwork", "word/media/image3.jpg"),
    "ryan.jpg": ("artwork", "word/media/image2.jpg"),
    "maya.jpg": ("artwork", "word/media/image1.jpg"),
    "ethan.jpg": ("artwork", "word/media/image6.jpg"),
    "poster-before.png": ("prompts", "word/media/image1.png"),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    for directory in (IMAGES, VIDEO.parent, ARCHIVE.parent):
        directory.mkdir(parents=True, exist_ok=True)
    originals = {p.name: digest(p) for p in sorted(SOURCE.iterdir()) if p.is_file()}
    images = {}
    for name, (document, member) in IMAGE_MAP.items():
        with zipfile.ZipFile(SOURCE / DOCUMENTS[document]) as doc:
            content = doc.read(member)
        target = IMAGES / name
        target.write_bytes(content)
        images[name] = {"document": DOCUMENTS[document], "member": member, "sha256": digest(target)}
    # The revised prompt result is exactly the hero poster, not a ninth image.
    with zipfile.ZipFile(SOURCE / DOCUMENTS["prompts"]) as doc:
        assert doc.read("word/media/image2.png") == (IMAGES / "hero-poster.png").read_bytes()
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(SOURCE / "成片.MOV"),
        "-map", "0:v:0", "-map", "0:a:0", "-c:v", "libx264", "-preset", "medium",
        "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(VIDEO),
    ], check=True)
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", "2", "-i", str(SOURCE / "成片.MOV"),
        "-frames:v", "1", "-q:v", "2", str(IMAGES / "trailer-poster.jpg"),
    ], check=True)
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(VIDEO),
    ]))
    manifest = {
        "description": "Unmodified source documents and MOV; exact embedded images; separate browser playback MP4.",
        "original_files": originals, "images": images,
        "playback": {"path": "videos/aistudio/the-fifth-signal.mp4", "sha256": digest(VIDEO),
                     "duration_seconds": float(info["format"]["duration"]),
                     "codecs": [stream["codec_name"] for stream in info["streams"]]},
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    with zipfile.ZipFile(ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in originals:
            archive.write(SOURCE / name, "AIStudio/" + name)
        archive.writestr("AIStudio/manifest.json", MANIFEST.read_bytes())
    assert originals == {p.name: digest(p) for p in SOURCE.iterdir() if p.is_file()}
    print(f"Prepared {len(images)} exact images, full-length MP4 with original audio, and original-materials archive.")


if __name__ == "__main__":
    main()
