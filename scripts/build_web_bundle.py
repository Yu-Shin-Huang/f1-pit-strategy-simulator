"""Bundle pure-Python simulator modules (no Pi/agent files) into docs/py_bundle.zip."""

from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "py_bundle.zip"

TOP_LEVEL_FILES = [
    "models.py",
    "physics.py",
    "scenarios.py",
    "solver.py",
]

EXCLUDED_PREFIXES = (
    "agent_",
    "pi_",
    "provider_diagnostics",
    "monte_carlo",
    "phase_six_",
    "phase_five_",
)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in TOP_LEVEL_FILES:
            path = ROOT / name
            zf.write(path, arcname=name)
            count += 1
        for path in sorted((ROOT / "full_race").glob("*.py")):
            if path.name.startswith(EXCLUDED_PREFIXES):
                continue
            zf.write(path, arcname=f"full_race/{path.name}")
            count += 1
    size_kb = OUT.stat().st_size / 1024
    print(f"Built {OUT.relative_to(ROOT)} with {count} pure-Python files ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
