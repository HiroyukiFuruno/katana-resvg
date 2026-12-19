"""ローカル配布検査の Cargo 出力と公開候補の保存先を分ける。"""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
THUMBNAILER = ROOT / "tools/explorer-thumbnailer"


def target_environment(target):
    return dict(os.environ, CARGO_TARGET_DIR=str(target),
                CARGO_BUILD_TARGET_DIR=str(target), CARGO_BUILD_BUILD_DIR=str(target))


def metadata(manifest, target):
    result = subprocess.check_output(
        ["cargo", "metadata", "--locked", "--no-deps", "--format-version", "1",
         "--manifest-path", str(manifest)], cwd=ROOT, env=target_environment(target)
    )
    actual = Path(json.loads(result)["target_directory"]).resolve()
    if actual != target.resolve():
        raise RuntimeError(f"unexpected Cargo target: {actual}")
    return actual


def build(manifest, target, name):
    command = ["cargo", "build", "--release", "--locked", "--manifest-path", str(manifest)]
    env = target_environment(target)
    if name == "main":
        command.extend(["-p", "katana-resvg", "-p", "katana-usvg", "--bins"])
    else:
        env.pop("CARGO_ENCODED_RUSTFLAGS", None)
        env["RUSTFLAGS"] = "-Ctarget-feature=+crt-static"
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def installer(scratch, server):
    source = scratch / "install"
    source.mkdir()
    shutil.copy2(THUMBNAILER / "install/installer.iss", source)
    for license_file in ("LICENSE-SUMMARY.txt", "LICENSE-APACHE", "LICENSE-MIT"):
        shutil.copy2(THUMBNAILER / license_file, scratch)
    destination = scratch / "target/release"
    destination.mkdir(parents=True)
    shutil.copy2(server, destination)
    iscc = shutil.which("iscc.exe")
    if not iscc:
        iscc = Path(os.environ["ProgramFiles(x86)"]) / "Inno Setup 6/iscc.exe"
    subprocess.run([str(iscc), "installer.iss"], cwd=source, check=True)
    return source / "resvg-explorer-extension.exe"


def stage(artifacts, output):
    # 全ファイルの保存が完了した実行だけを配布候補として見せる。
    with tempfile.TemporaryDirectory(dir=output, prefix=".staging-") as folder:
        staging = Path(folder) / "artifacts"
        staging.mkdir()
        for file in artifacts:
            if not file.is_file() or not file.stat().st_size:
                raise ValueError(f"missing or empty artifact: {file}")
            shutil.copy2(file, staging)
        staging.rename(output / "artifacts")


def verify(output, metadata_only):
    if not metadata_only and sys.platform != "win32":
        raise SystemExit("Windows and Inno Setup 6 required. Use --metadata-only to inspect targets.")
    output.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(dir=output, prefix="run-"))
    info = {"status": "incomplete", "targets": {}}
    with tempfile.TemporaryDirectory(prefix="katana-resvg-release-") as tmp:
        scratch = Path(tmp).resolve()
        targets = {"main": scratch / "main", "thumbnailer": scratch / "thumbnailer"}
        manifests = {"main": ROOT / "Cargo.toml", "thumbnailer": THUMBNAILER / "Cargo.toml"}
        for name, target in targets.items():
            actual = metadata(manifests[name], target)
            info["targets"][name] = {"path": str(actual)}
        try:
            if not metadata_only:
                for name, target in targets.items():
                    build(manifests[name], target, name)
                main = targets["main"] / "release"
                server = targets["thumbnailer"] / "release/server.dll"
                setup = installer(scratch, server)
                stage([main / "resvg.exe", main / "usvg.exe", server, setup], run)
            info["status"] = "metadata-only" if metadata_only else "staged"
        finally:
            for name, target in targets.items():
                info["targets"][name]["bytes"] = sum(
                    p.stat().st_size for p in target.rglob("*") if p.is_file()
                )
            (run / "targets.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(run)
    return run


def interrupted(signum, _frame):
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--metadata-only", action="store_true")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, interrupted)
    try:
        verify(args.output.resolve(), args.metadata_only)
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
