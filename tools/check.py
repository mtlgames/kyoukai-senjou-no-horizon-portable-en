"""check.py: the repo's one-command check (the pre-commit hook runs it). Runs its steps side by side, prints each
step's result, exits 1 if any step fails.

    python -X utf8 tools/check.py"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]


def steps():
    yield "dump", PY + ["tools/check_rom.py"]
    yield "lint", PY + ["tools/batches.py", "lint"]
    # A temporary image from the current inputs: every byte accounted, and the Japanese left in it (docs/jp-kept.tsv).
    yield "disc", PY + ["tools/disccheck.py", "--fresh"]
    for test in sorted((ROOT / "tests").glob("test_*.py")):
        yield test.name, PY + ["-m", "pytest", "-q", "-p", "no:cacheprovider", str(test)]


def run(step):
    name, cmd = step
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return name, p.returncode, (p.stdout + p.stderr).strip()


if __name__ == "__main__":
    import build
    build.prepare()  # without work/EBOOT.ELF and work/unpacked, tests would be skipped
    bad = 0
    with ThreadPoolExecutor(4) as pool:
        for name, code, out in pool.map(run, steps()):
            print(f"{'PASS' if code == 0 else 'FAIL'} {name}")
            if code:
                bad += 1
                print(out)
    sys.exit(1 if bad else 0)
