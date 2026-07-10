import os, platform, urllib.request, zipfile, shutil, stat, time
from pathlib import Path


def log(msg):
    print(msg)
    with open("install.log", "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - {msg}\n")


def _platform_target():
    system = platform.system().lower()
    machine = platform.machine().lower()
    arch = "x64" if machine in ("x86_64", "amd64") else "arm64"
    if system == "windows":
        return "win32", arch, "bun.exe", ".cmd"
    if system == "darwin":
        return "darwin", arch, "bun", ""
    return "linux", arch, "bun", ""  # Render / most cloud hosts


def install():
    workspace = Path(__file__).parent
    runtime_dir = workspace / "adal_runtime"
    runtime_dir.mkdir(exist_ok=True)

    log("Starting AdaL installation script...")

    version = "1.4.1"
    os_name, arch, bun_name, wrapper_ext = _platform_target()
    filename = f"adal-{version}-{os_name}-{arch}.zip"
    download_url = f"https://d35qg8ac0yw4p7.cloudfront.net/cli/{version}/{filename}"
    zip_path = runtime_dir / filename

    log(f"Detected platform: {os_name}-{arch}. Downloading {download_url}")
    try:
        req = urllib.request.Request(
            download_url,
            headers={'User-Agent': 'Mozilla/5.0 (compatible; AdalInstaller)'}
        )
        with urllib.request.urlopen(req, timeout=30) as response:
            total_size = int(response.headers.get('content-length', 0))
            log(f"Total size: {total_size / 1024 / 1024:.2f} MB")
            downloaded = 0
            block_size = 1024 * 1024
            with open(zip_path, 'wb') as out_file:
                while True:
                    buffer = response.read(block_size)
                    if not buffer:
                        break
                    downloaded += len(buffer)
                    out_file.write(buffer)
        log("Download completed successfully.")
    except Exception as e:
        log(f"Download failed: {e}")
        return None

    log("Extracting archive...")
    extracted_dir = runtime_dir / "extracted"
    if extracted_dir.exists():
        shutil.rmtree(extracted_dir)
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extracted_dir)
        log("Extraction completed.")
    except Exception as e:
        log(f"Extraction failed: {e}")
        return None

    subdirs = [d for d in extracted_dir.iterdir() if d.is_dir()]
    source_dir = subdirs[0] if subdirs else extracted_dir

    current_dir = runtime_dir / "versions" / "current"
    if current_dir.exists():
        shutil.rmtree(current_dir.parent)
    current_dir.mkdir(parents=True, exist_ok=True)

    log(f"Moving files from {source_dir} to {current_dir}...")
    for item in source_dir.iterdir():
        dest = current_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dest)
        else:
            shutil.copy2(item, dest)

    bin_dir = runtime_dir / "bin"
    bin_dir.mkdir(exist_ok=True)
    bun_path = (current_dir / "runtime" / bun_name).resolve()
    cli_js = (current_dir / "adal-cli.js").resolve()
    wrapper_path = bin_dir / f"adal{wrapper_ext}"

    if wrapper_ext == ".cmd":
        # Windows batch wrapper
        wrapper_path.write_text(f'@echo off\n"{bun_path}" "{cli_js}" %*\n', encoding="ascii")
    else:
        # Linux/macOS shell wrapper
        wrapper_path.write_text(f'#!/bin/sh\nexec "{bun_path}" "{cli_js}" "$@"\n', encoding="utf-8")
        for p in (wrapper_path, bun_path):
            try:
                st = os.stat(p)
                os.chmod(p, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
            except FileNotFoundError:
                pass

    log(f"AdaL CLI successfully installed locally to {wrapper_path}")

    shutil.rmtree(extracted_dir, ignore_errors=True)
    if zip_path.exists():
        zip_path.unlink()

    return str(wrapper_path.resolve())


def ensure_installed() -> str | None:
    """Idempotent bootstrap: install only if the wrapper is missing.

    Call this once at import time (see video_chat_agent.py) so the app
    "just works" on any platform without a manual install step.
    """
    _, _, _, wrapper_ext = _platform_target()
    wrapper_path = Path(__file__).parent / "adal_runtime" / "bin" / f"adal{wrapper_ext}"
    if wrapper_path.exists():
        return str(wrapper_path.resolve())
    return install()


if __name__ == "__main__":
    install()