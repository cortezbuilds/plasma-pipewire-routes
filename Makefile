.PHONY: test check preview package verify install arch
PYTHON ?= python3
QT_BINS ?= $(shell qmake6 -query QT_INSTALL_BINS)
QMLLINT ?= $(QT_BINS)/qmllint
QMLTESTRUNNER ?= $(QT_BINS)/qmltestrunner
ARCHIVE = dist/plasma-pipewire-routes.plasmoid

test:
	$(PYTHON) -B -m unittest discover -s tests -v

check: test preview
	$(QMLLINT) -W 0 package/contents/ui/*.qml

preview:
	mkdir -p dist
	$(PYTHON) -B -m tests.fixtures > dist/Fixtures.js
	QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software $(QMLTESTRUNNER) -input tests

package:
	$(PYTHON) -IB tools/package.py

verify: check package
	bash tools/verify-install.sh "$(ARCHIVE)"

install: package
	kpackagetool6 -t Plasma/Applet -i "$(ARCHIVE)"

arch:
	mkdir -p dist
	PKGDEST="$(CURDIR)/dist" makepkg
