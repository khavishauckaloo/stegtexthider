#!/bin/sh
# Builds dist/stegtexthider_all.deb with dpkg-deb only.
set -eu
cd "$(dirname "$0")/.."
version=$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml)
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"
lib="$root/usr/lib/python3/dist-packages/stegtexthider"
mkdir -p "$root/DEBIAN" "$root/usr/bin" "$lib" "$root/usr/share/doc/stegtexthider" dist
install -m644 src/stegtexthider/*.py "$lib/"
install -m644 README.md "$root/usr/share/doc/stegtexthider/"
install -m644 LICENSE "$root/usr/share/doc/stegtexthider/copyright"
printf '#!/bin/sh\nexec /usr/bin/python3 -B -m stegtexthider "$@"\n' >"$root/usr/bin/stegtexthider"
chmod 755 "$root/usr/bin/stegtexthider"
cat >"$root/DEBIAN/control" <<CONTROL
Package: stegtexthider
Version: $version
Architecture: all
Maintainer: Khavish Auckaloo <a.khavish.personal@gmail.com>
Depends: python3 (>= 3.9), python3-cryptography
Section: utils
Priority: optional
Homepage: https://github.com/khavishauckaloo/stegtexthider
Description: hide a password-protected message inside ordinary text
 Use it in the browser or from the terminal. It can also find and remove
 invisible characters in files.
CONTROL
dpkg-deb --root-owner-group --build "$root" dist/stegtexthider_all.deb
