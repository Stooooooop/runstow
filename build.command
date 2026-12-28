#!/bin/zsh -f
set -euo pipefail
cd "$(dirname "$0")"
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PYTHONDONTWRITEBYTECODE=1
work=${RUNSTOW_BUILD_DIR:-"$PWD/.build"}
mkdir -p "$work/cache"
app="$PWD/RunStow.app"
if [[ -e "$app" ]]; then
  test "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$app/Contents/Info.plist")" = "io.github.stooooooop.RunStow"
fi
python3 -B build.py
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp mac/Info.plist "$app/Contents/"
plutil -lint "$app/Contents/Info.plist"
cp RunStow.html runstow.py "$app/Contents/Resources"
swift -module-cache-path "$work/cache" mac/icon.swift "$app/Contents/Resources/RunStow.icns"
swiftc -swift-version 5 -O -module-cache-path "$work/cache" -target "$(uname -m)-apple-macosx13.0" mac/main.swift -o "$app/Contents/MacOS/RunStow"
codesign --force --sign - --timestamp=none "$app"
codesign --verify --deep --strict "$app"
echo "Built $app"
