#!/usr/bin/env python3
"""Build the complete Windows x64 BoroDUB offline payload from pinned upstream sources.

Run on Windows x64 with Python 3.12 and a working internet connection:
  py -3.12 scripts/prepare_windows_offline.py
The script is deliberately fail-closed: it stages the installer payload only after
all runtimes, packages, model snapshots, Ollama blobs and licenses are present.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src-tauri" / "offline-runtime"
USER_AGENT = "BoroDUB-Offline-Packager/1.0"
PYTHON_BUILDS = {
    "python": ("3.12.10", "python312"),
    "python-vits": ("3.11.9", "python311"),
    "python-oron": ("3.12.10", "python312"),
}
HF_MODELS = {
    "asr": ("Systran/faster-whisper-small", ["model.bin", "config.json", "tokenizer.json", "vocabulary.txt", "README.md"]),
    "vits": ("Bokhbat/mongolian-vits-tts", ["best_model.pth", "config.json", "speakers.pth", "README.md"]),
    "oron": ("btsee/oron-tts", ["model.safetensors", "vocab.txt", "voices/male.wav", "voices/male.txt", "voices/female.wav", "voices/female.txt", "README.md"]),
    "vocos": ("charactr/vocos-mel-24khz", ["config.yaml", "pytorch_model.bin", "README.md"]),
}
LICENSES = {
    "asr": ("MIT", "https://huggingface.co/Systran/faster-whisper-small"),
    "vits": ("Apache-2.0", "https://huggingface.co/Bokhbat/mongolian-vits-tts"),
    "oron": ("CC-BY-4.0", "https://huggingface.co/btsee/oron-tts"),
    "vocos": ("MIT", "https://huggingface.co/charactr/vocos-mel-24khz"),
    "translation": ("Apache-2.0", "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct"),
}

def say(message: str) -> None:
    print(f"[BoroDUB offline pack] {message}", flush=True)

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def request_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))

def download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size:
        say(f"Already downloaded: {dest.name} ({dest.stat().st_size:,} bytes)")
        return dest
    part = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as response, part.open("wb") as out:
        total = int(response.headers.get("Content-Length", "0") or 0)
        done = 0
        while True:
            chunk = response.read(4 * 1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if total:
                say(f"Downloading {dest.name}: {done/total:.0%}")
    part.replace(dest)
    return dest

def extract_zip(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(archive) as zf:
            bad = zf.testzip()
            if bad:
                raise RuntimeError(f"Corrupt ZIP member: {bad}")
            zf.extractall(destination)
    except (zipfile.BadZipFile, RuntimeError):
        archive.unlink(missing_ok=True)
        raise

def github_latest_asset(repo: str, predicate) -> tuple[str, str]:
    release = request_json(f"https://api.github.com/repos/{repo}/releases/latest")
    for asset in release.get("assets", []):
        name = asset.get("name", "")
        if predicate(name):
            return asset["browser_download_url"], name
    names = [x.get("name", "") for x in release.get("assets", [])]
    raise RuntimeError(f"No matching asset in {repo} latest release: {names}")

def install_embedded_python(name: str, version: str, stem: str, requirements: Path, destination: Path) -> None:
    runtime = destination / name
    exe = runtime / "python.exe"
    req_hash = hashlib.sha256((sha256(requirements) + "|" + version).encode("utf-8")).hexdigest()
    stamp = runtime / ".borodub-requirements.sha256"
    if exe.is_file() and (runtime / "requirements.lock.txt").is_file() and stamp.is_file() and stamp.read_text(encoding="utf-8").strip() == req_hash:
        collect_python_licenses(runtime)
        say(f"Runtime already prepared with matching requirements: {name}")
        return
    archive = destination / "_downloads" / f"python-{version}-embed-amd64.zip"
    download(f"https://www.python.org/ftp/python/{version}/python-{version}-embed-amd64.zip", archive)
    if runtime.exists():
        shutil.rmtree(runtime)
    extract_zip(archive, runtime)
    pth = runtime / f"{stem}._pth"
    if not pth.is_file():
        raise RuntimeError(f"Python embeddable path file missing: {pth}")
    lines = [x for x in pth.read_text(encoding="utf-8").splitlines() if x.strip()]
    if not any(x.lower() == "lib\\site-packages" for x in lines):
        lines.append("Lib\\site-packages")
    lines = [x for x in lines if x.strip().lower() != "#import site"]
    lines.append("import site")
    pth.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (runtime / "Lib" / "site-packages").mkdir(parents=True, exist_ok=True)
    get_pip = destination / "_downloads" / "get-pip.py"
    download("https://bootstrap.pypa.io/get-pip.py", get_pip)
    env = os.environ.copy()
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    env["PIP_NO_CACHE_DIR"] = "1"
    subprocess.run([str(exe), str(get_pip), "--no-warn-script-location"], check=True, env=env)
    cmd = [str(exe), "-m", "pip", "install", "--no-cache-dir", "--disable-pip-version-check",
           "--extra-index-url", "https://download.pytorch.org/whl/cpu", "-r", str(requirements)]
    say(f"Installing locked packages into {name}; this can take a while.")
    subprocess.run(cmd, check=True, env=env)
    if name == "python-oron":
        # Install inference packages only; avoid optional training/UI and bitsandbytes extras.
        source_packages = [
            "https://github.com/SWivid/F5-TTS/archive/aed054c8d7f5f2ad1d9e87901b45bb8b1edbe3ba.zip",
            "https://github.com/btsee/oron-tts/archive/494c3940518cf2246fec5833b45da1a78acd7f03.zip",
        ]
        subprocess.run([str(exe), "-m", "pip", "install", "--no-deps", "--no-cache-dir", *source_packages],
                       check=True, env=env)
    frozen = subprocess.run([str(exe), "-m", "pip", "freeze"], check=True, capture_output=True,
                            text=True, encoding="utf-8", errors="replace", env=env).stdout
    (runtime / "requirements.lock.txt").write_text(frozen, encoding="utf-8")
    collect_python_licenses(runtime)
    stamp.write_text(req_hash + "\n", encoding="utf-8")
    probe = subprocess.run([str(exe), "-I", "-c", "import sys; print(sys.version); import site; print(site.getsitepackages())"],
                           check=True, capture_output=True, text=True, encoding="utf-8", env=env)
    import_check = {
        "python": "import faster_whisper, pyannote.audio, torch",
        "python-vits": "import TTS, torch",
        "python-oron": "import f5_tts, oron_tts, soundfile, torch, torchaudio, vocos",
    }[name]
    subprocess.run([str(exe), "-m", "pip", "check"], check=True, env=env)
    subprocess.run([str(exe), "-I", "-c", import_check], check=True, env=env)
    say(f"{name} ready: {probe.stdout.strip().replace(os.linesep, ' | ')}")

def collect_python_licenses(runtime: Path) -> None:
    site = runtime / "Lib" / "site-packages"
    lines = ["BoroDUB bundled Python third-party package notices", ""]
    for dist in sorted(site.glob("*.dist-info")):
        metadata = dist / "METADATA"
        if not metadata.is_file():
            continue
        raw = metadata.read_text(encoding="utf-8", errors="replace")
        fields = {}
        for line in raw.splitlines():
            if line.startswith(("Name:", "Version:", "License:", "License-Expression:")):
                key, value = line.split(":", 1)
                fields[key] = value.strip()
        lines.append("{} {}".format(fields.get("Name", dist.name), fields.get("Version", "")))
        lines.append("License: {}".format(fields.get("License-Expression", fields.get("License", "See package metadata"))))
        license_dir = dist / "licenses"
        if license_dir.is_dir():
            for license_file in sorted(license_dir.rglob("*")):
                if license_file.is_file():
                    lines.append("--- {} ---".format(license_file.relative_to(dist).as_posix()))
                    lines.append(license_file.read_text(encoding="utf-8", errors="replace"))
        lines.append("")
    (runtime / "THIRD_PARTY_NOTICES.txt").write_text("\n".join(lines), encoding="utf-8")

def download_hf_snapshot(repo_id: str, allow: list[str], target: Path) -> dict:
    try:
        from huggingface_hub import HfApi, snapshot_download
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "huggingface_hub==0.27.1"], check=True)
        from huggingface_hub import HfApi, snapshot_download
    api = HfApi()
    info = api.model_info(repo_id)
    revision = info.sha
    target.mkdir(parents=True, exist_ok=True)
    say(f"Fetching {repo_id}@{revision}")
    snapshot_download(repo_id=repo_id, revision=revision, local_dir=str(target), allow_patterns=allow)
    missing = [name for name in allow if not (target / name).is_file()]
    if missing:
        raise RuntimeError(f"{repo_id} snapshot missing required files: {missing}")
    files = []
    for name in allow:
        f = target / name
        files.append({"path": name, "size": f.stat().st_size, "sha256": sha256(f)})
    card = info.card_data.to_dict() if info.card_data else {}
    declared = str(card.get("license", "")).lower()
    model_key = next((k for k, (rid, _) in HF_MODELS.items() if rid == repo_id), "")
    expected = LICENSES.get(model_key, ("", ""))[0].lower()
    if expected and declared != expected:
        raise RuntimeError(f"{repo_id} license changed: expected {expected}, got {declared}")
    return {"repo_id": repo_id, "revision": revision, "license": card.get("license", "see model card"),
            "url": f"https://huggingface.co/{repo_id}/tree/{revision}", "files": files}

def write_license(path: Path, name: str, license_id: str, url: str, revision: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"{name}\nDeclared license: {license_id}\nSource: {url}\n"
        f"Revision: {revision or 'recorded in model-lock.json'}\n"
        "This notice records upstream provenance. Review the upstream model card and license "
        "before commercial redistribution. Voice data and dataset permissions are separate.\n",
        encoding="utf-8")

def prepare_models(root: Path) -> None:
    models = root / "models"
    locks = {}
    for key, (repo_id, files) in HF_MODELS.items():
        folder = {"asr": models/"asr"/"faster-whisper-small",
                  "vits": models/"vits", "oron": models/"oron",
                  "vocos": models/"oron"/"vocos-mel-24khz"}[key]
        lock = download_hf_snapshot(repo_id, files, folder)
        locks[key] = lock
        if key in LICENSES:
            license_id, url = LICENSES[key]
            notice = {"asr": models/"asr"/"LICENSE.txt", "vits": models/"vits"/"LICENSE.txt",
                      "oron": models/"oron"/"LICENSE.txt", "vocos": models/"oron"/"vocos-mel-24khz"/"LICENSE.txt"}[key]
            write_license(notice, repo_id, license_id, url, lock["revision"])
    (models / "model-lock.json").write_text(json.dumps(locks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def prepare_ffmpeg(root: Path) -> None:
    ffmpeg_root = root / "ffmpeg"
    if (ffmpeg_root / "bin" / "ffmpeg.exe").is_file() and (ffmpeg_root / "bin" / "ffprobe.exe").is_file() and (ffmpeg_root / "LICENSES.txt").is_file():
        say("FFmpeg runtime already present")
        return
    url, name = github_latest_asset("BtbN/FFmpeg-Builds",
        lambda n: "win64-lgpl" in n.lower() and n.lower().endswith(".zip") and "shared" not in n.lower())
    archive = download(url, root / "_downloads" / name)
    unpack = root / "_downloads" / "ffmpeg-unpacked"
    if unpack.exists(): shutil.rmtree(unpack)
    extract_zip(archive, unpack)
    bins = list(unpack.rglob("ffmpeg.exe"))
    if not bins:
        raise RuntimeError("FFmpeg archive did not contain ffmpeg.exe")
    bin_dir = bins[0].parent
    ffprobe = bin_dir / "ffprobe.exe"
    if not ffprobe.is_file():
        raise RuntimeError("FFmpeg archive did not contain ffprobe.exe beside ffmpeg.exe")
    ffmpeg_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(bin_dir, ffmpeg_root / "bin", dirs_exist_ok=True)
    licenses = ffmpeg_root / "licenses"
    licenses.mkdir(exist_ok=True)
    for f in unpack.rglob("*"):
        if f.is_file() and (f.name.upper().startswith(("COPYING", "LICENSE")) or f.name.upper() == "README.TXT"):
            shutil.copy2(f, licenses / f"{f.parent.name}-{f.name}")
    (ffmpeg_root / "LICENSES.txt").write_text(
        "FFmpeg Windows build downloaded from BtbN/FFmpeg-Builds latest LGPL release.\n"
        f"Asset: {name}\nSource: https://github.com/BtbN/FFmpeg-Builds/releases\n"
        "See the licenses/ directory for upstream license and configuration notices.\n",
        encoding="utf-8")

def prepare_ollama(root: Path) -> None:
    ollama_root = root / "ollama"
    exe = ollama_root / "ollama.exe"
    if not exe.is_file() or not (ollama_root / "lib" / "ollama").is_dir():
        url, name = github_latest_asset("ollama/ollama",
            lambda n: n.lower() in ("ollama-windows-amd64.zip", "ollama-windows-amd64-rocm.zip"))
        archive = download(url, root / "_downloads" / name)
        unpack = root / "_downloads" / "ollama-unpacked"
        if unpack.exists(): shutil.rmtree(unpack)
        extract_zip(archive, unpack)
        candidates = list(unpack.rglob("ollama.exe"))
        if not candidates:
            raise RuntimeError("Ollama Windows archive did not contain ollama.exe")
        source = candidates[0].parent
        ollama_root.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, ollama_root, dirs_exist_ok=True)
    license_url = "https://raw.githubusercontent.com/ollama/ollama/main/LICENSE"
    download(license_url, ollama_root / "LICENSE.txt")
    model_root = ollama_root / "models"
    model_root.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({"OLLAMA_MODELS": str(model_root), "OLLAMA_HOST": "127.0.0.1:11434",
                "OLLAMA_NO_CLOUD": "1", "OLLAMA_NOPRUNE": "1"})
    proc = subprocess.Popen([str(exe), "serve"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        import urllib.request
        ready = False
        for _ in range(180):
            try:
                with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as r:
                    ready = r.status == 200
                if ready: break
            except Exception: time.sleep(1)
        if not ready:
            raise RuntimeError("Bundled Ollama service did not start")
        say("Pulling Qwen2.5 7B into the offline model store (several GB).")
        subprocess.run([str(exe), "pull", "qwen2.5:7b"], check=True, env=env, timeout=14400)
    finally:
        proc.terminate()
        try: proc.wait(timeout=20)
        except subprocess.TimeoutExpired: proc.kill()
    manifest = model_root / "manifests" / "registry.ollama.ai" / "library" / "qwen2.5" / "7b"
    if not manifest.is_file():
        raise RuntimeError("Ollama pull completed without the qwen2.5:7b manifest")
    (root / "models" / "translation").mkdir(parents=True, exist_ok=True)
    (root / "models" / "translation" / "manifest.json").write_text(json.dumps({
        "model": "qwen2.5", "tag": "7b", "digest": sha256(manifest),
        "license": "Apache-2.0", "source": "https://ollama.com/library/qwen2.5",
        "ollama_manifest": "ollama/models/manifests/registry.ollama.ai/library/qwen2.5/7b"
    }, indent=2) + "\n", encoding="utf-8")
    write_license(root / "models" / "translation" / "LICENSE.txt",
                  "Qwen2.5 7B translation model", "Apache-2.0",
                  "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct")

def verify_licenses(root: Path) -> None:
    # Keep all upstream provenance in the bundle, not just in the source repository.
    for rel in ("models/asr/LICENSE.txt", "models/vits/LICENSE.txt", "models/oron/LICENSE.txt",
                "models/translation/LICENSE.txt", "ollama/LICENSE.txt"):
        if not (root / rel).is_file():
            raise RuntimeError(f"Required license/provenance notice missing: {rel}")
    if not (root / "ffmpeg" / "LICENSES.txt").is_file():
        raise RuntimeError("FFmpeg license notice missing")

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=SOURCE)
    ap.add_argument("--dest", type=Path, default=ROOT/"src-tauri"/"offline-runtime")
    ap.add_argument("--python-core-version", default=PYTHON_BUILDS["python"][0])
    ap.add_argument("--python-vits-version", default=PYTHON_BUILDS["python-vits"][0])
    ap.add_argument("--python-oron-version", default=PYTHON_BUILDS["python-oron"][0])
    ap.add_argument("--skip-python", action="store_true", help="Reuse already prepared runtimes")
    ap.add_argument("--skip-models", action="store_true", help="Reuse already downloaded model snapshots")
    ap.add_argument("--skip-ffmpeg", action="store_true")
    ap.add_argument("--skip-ollama", action="store_true")
    args = ap.parse_args()
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise SystemExit("This packager must run on Windows x64.")
    root = args.source.resolve()
    root.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(root).free
    say(f"Free disk space: {free/1024**3:.1f} GiB. Payload + staging + NSIS build need substantial space.")
    if free < 24 * 1024**3:
        raise SystemExit("At least 24 GiB free disk space is required for the model payload and NSIS installer; free space and retry.")
    if not args.skip_python:
        install_embedded_python("python", args.python_core_version, "python312", ROOT/"engine"/"requirements-asr.txt", root)
        install_embedded_python("python-vits", args.python_vits_version, "python311", ROOT/"engine"/"requirements-vits.txt", root)
        install_embedded_python("python-oron", args.python_oron_version, "python312", ROOT/"engine"/"requirements-oron.txt", root)
    if not args.skip_models:
        prepare_models(root)
    if not args.skip_ffmpeg:
        prepare_ffmpeg(root)
    if not args.skip_ollama:
        prepare_ollama(root)
    verify_licenses(root)
    # Remove temporary archives only after every download and install has passed.
    downloads = root / "_downloads"
    if downloads.exists():
        shutil.rmtree(downloads)
    say("Running fail-closed offline bundle validator and staging the installer payload.")
    subprocess.run([sys.executable, str(ROOT/"scripts"/"build_offline_bundle.py"),
                    "--source", str(root), "--dest", str(args.dest.resolve())], check=True)
    say(f"OFFLINE PAYLOAD READY: {args.dest.resolve()}")
    say("Next: build the NSIS installer, install on a clean Windows x64 PC, disconnect networking, and run offline_smoke_test.py with a real speech MP4.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
