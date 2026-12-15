# Build in a reviewed checkout with makepkg -si as a regular user.
pkgname=plasma-pipewire-routes
pkgver=2.1.0
pkgrel=1
pkgdesc='Playback routes and HDMI profiles for KDE Plasma 6'
arch=('any')
url="https://github.com/cortezbuilds/$pkgname"
license=('MIT')
depends=('libplasma' 'kirigami' 'plasma5support' 'pipewire' 'python>=3.9')
optdepends=('pavucontrol: open the volume mixer'
            'libpulse: switch HDMI profiles using pactl'
            'plasma-pa: open KDE Sound settings'
            'sonusmix: edit audio routing'
            'qpwgraph: inspect the PipeWire graph'
            'helvum: alternative graph viewer')
options=('!strip' '!debug')
source=()

build() {
    cd "$startdir"
    python3 -IB tools/package.py
}

check() {
    cd "$startdir"
    python3 -B -m unittest discover -s tests
}

package() {
    cd "$startdir"
    local widget="$pkgdir/usr/share/plasma/plasmoids/com.cortezbuilds.hdmihealth"
    install -d "$widget"
    bsdtar --no-same-owner -xf "dist/$pkgname.plasmoid" -C "$widget"
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
    install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
    install -Dm644 docs/routes.png "$pkgdir/usr/share/doc/$pkgname/docs/routes.png"
}
