import os
import subprocess
import sys


def _find_repo_venv_python():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base_dir, "venv", "Scripts", "python.exe"),
        os.path.join(base_dir, ".venv", "Scripts", "python.exe"),
        os.path.join(base_dir, "venv", "bin", "python"),
        os.path.join(base_dir, ".venv", "bin", "python"),
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return None


def _restart_with_repo_venv(missing_module):
    venv_python = _find_repo_venv_python()
    if not venv_python:
        return False

    current_python = os.path.normcase(os.path.abspath(sys.executable))
    candidate_python = os.path.normcase(os.path.abspath(venv_python))
    if current_python == candidate_python:
        return False

    sys.stderr.write(
        f"[backend] Missing Python package '{missing_module}' in {sys.executable}. "
        f"Retrying with repo virtualenv: {venv_python}\n"
    )
    completed = subprocess.run([venv_python, __file__, *sys.argv[1:]], check=False)
    raise SystemExit(completed.returncode)


def main():
    try:
        from app import run_server
    except ModuleNotFoundError as exc:
        if _restart_with_repo_venv(getattr(exc, "name", "") or "unknown"):
            return
        raise

    run_server(use_reloader=False)


if __name__ == "__main__":
    main()
