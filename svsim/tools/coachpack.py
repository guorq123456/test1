"""Install the allowlisted league coaches from a local host's frozen submission files."""
import argparse
import tempfile
from pathlib import Path
from svsim.ui.league_coach import PACK, digest, roster, source


def install(host):
    if (PACK / "__init__.py").is_file():
        for row, _ in roster():
            if digest(source(row)) != row["sha256"]:
                raise ValueError(f"{source(row).name} does not match the pinned source")
        return
    PACK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PACK) as tmp:
        stage = Path(tmp)
        marker = stage / "__init__.py"
        for row, _ in roster():
            name = source(row).name
            staged = stage / name
            staged.write_bytes((host / "subs/code" / name).read_bytes())
            if digest(staged) != row["sha256"]:
                raise ValueError(f"{name} does not match the pinned source")
        for staged in stage.iterdir():
            staged.replace(PACK / staged.name)
        # A new session may use the pack only after every verified source is in place.
        marker.write_text("# Frozen historical league pilots.\n", encoding="utf-8")
        marker.replace(PACK / marker.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, default=Path("C:/claude/ladder-host"))
    install(parser.parse_args().host)
    print(PACK)
