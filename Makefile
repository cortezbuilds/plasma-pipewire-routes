.PHONY: check package
PYTHON ?= python3
QMLLINT ?= $(shell qmake6 -query QT_INSTALL_BINS)/qmllint

check:
	$(PYTHON) -B -m unittest discover -s tests -v
	$(QMLLINT) -W 0 package/contents/ui/*.qml

# Explicit inputs keep caches, editor backups and local files out of the release.
define build
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
root = Path("package")
with ZipFile("dist/plasma-pipewire-routes.plasmoid", "w", ZIP_DEFLATED) as archive:
    archive.write("LICENSE")
    for name in ("metadata.json", "contents/code/routes.py", "contents/ui/*.qml"):
        for path in sorted(root.glob(name)):
            archive.write(path, path.relative_to(root))
endef
export build

package:
	mkdir -p dist
	$(PYTHON) -c "$$build"
