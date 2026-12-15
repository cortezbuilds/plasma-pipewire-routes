"""Build the portable widget from an explicit list of regular files."""

from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
CONTENTS = (
    "metadata.json",
    "contents/code/routes.py",
    "contents/ui/main.qml",
    "contents/ui/RouteStatus.qml",
    "contents/ui/Dashboard.qml",
    "contents/ui/Routes.qml",
    "contents/ui/Diagnostics.qml",
)


def archive(root, destination):
    destination.parent.mkdir(exist_ok=True, parents=True)
    # Stored entries keep these small sources identical across zlib versions.
    # Replace the previous package only after every input has been read.
    with NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        with ZipFile(temp, "w") as bundle:
            for name in ("LICENSE", *CONTENTS):
                path = root / name if name == "LICENSE" else root / "package" / name
                if path.resolve() != path.absolute() or not path.is_file():
                    raise ValueError(f"Missing or symlinked package input: {name}")
                info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                bundle.writestr(info, path.read_bytes())
        temp.chmod(0o644)
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    archive(ROOT, ROOT / "dist/plasma-pipewire-routes.plasmoid")
