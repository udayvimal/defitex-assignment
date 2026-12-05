"""One-command local run without Docker: `python run.py`, then open http://localhost:8000.

Creates backend/.venv, installs dependencies, creates backend/.env, builds the frontend
(only when needed), migrates, seeds demo data and starts the server. Safe to re-run.
Uses only the standard library, so it works before anything is installed.
"""

import argparse
import contextlib
import hashlib
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = BACKEND / ".venv"
MIN_PYTHON = (3, 10)


def step(message: str) -> None:
    print(f"\n==> {message}", flush=True)


def fail(message: str) -> None:
    print(f"\nERROR: {message}", file=sys.stderr)
    sys.exit(1)


def run(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    result = subprocess.run(cmd, cwd=cwd, env=env)
    if result.returncode != 0:
        fail(f"command failed ({result.returncode}): {' '.join(cmd)}")


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def install_backend() -> Path:
    python = venv_python()
    if not python.exists():
        step("Creating virtual environment in backend/.venv")
        venv.create(VENV, with_pip=True)

    requirements = BACKEND / "requirements.txt"
    digest = hashlib.sha256(requirements.read_bytes()).hexdigest()
    marker = VENV / ".requirements.sha256"
    if not marker.exists() or marker.read_text() != digest:
        step("Installing Python dependencies")
        pip = [str(python), "-m", "pip", "install", "--disable-pip-version-check", "-q"]
        run([*pip, "-r", str(requirements)], BACKEND)
        marker.write_text(digest)
    return python


def ensure_env_file() -> None:
    env_file = BACKEND / ".env"
    if env_file.exists():
        return
    step("Creating backend/.env from .env.example")
    shutil.copyfile(BACKEND / ".env.example", env_file)
    print("    Add your free Groq key (LLM_API_KEY=...) to backend/.env to enable the assistant.")


def frontend_is_stale() -> bool:
    index = FRONTEND / "dist" / "index.html"
    if not index.exists():
        return True
    built_at = index.stat().st_mtime
    sources = [FRONTEND / "index.html", FRONTEND / "package.json", *FRONTEND.joinpath("src").rglob("*")]
    return any(path.is_file() and path.stat().st_mtime > built_at for path in sources)


def build_frontend(force: bool) -> None:
    if not force and not frontend_is_stale():
        return
    npm = shutil.which("npm")
    if not npm:
        fail("Node.js 20+ is needed once to build the frontend (nodejs.org), or run `docker compose up --build`.")
    step("Building the frontend (first run only)")
    if not (FRONTEND / "node_modules").exists():
        run([npm, "ci", "--no-audit", "--no-fund"], FRONTEND)
    run([npm, "run", "build"], FRONTEND)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--rebuild", action="store_true", help="Rebuild the frontend even if it looks up to date.")
    parser.add_argument("--setup-only", action="store_true", help="Install and seed, but do not start the server.")
    args = parser.parse_args()

    if sys.version_info < MIN_PYTHON:
        fail(f"Python {'.'.join(map(str, MIN_PYTHON))}+ is required (found {sys.version.split()[0]}).")

    python = install_backend()
    ensure_env_file()
    build_frontend(args.rebuild)

    manage = [str(python), "manage.py"]
    step("Preparing the database")
    run([*manage, "migrate", "--noinput", "-v", "0"], BACKEND)
    run([*manage, "seed_demo"], BACKEND)

    if args.setup_only:
        step("Setup complete")
        return

    step(f"Hiring Desk is running at http://localhost:{args.port}  (logins: riya / arjun / guest, password demo1234)")
    print("    Press Ctrl+C to stop.", flush=True)
    with contextlib.suppress(KeyboardInterrupt):
        subprocess.run([*manage, "runserver", f"127.0.0.1:{args.port}", "--noreload"], cwd=BACKEND)


if __name__ == "__main__":
    main()
