#!/bin/sh
set -eu

APP_DIR="$HOME/zero-voice"
CONFIG_DIR="$HOME/.config/zero-voice"
AQUESTALK_URL="https://www.a-quest.com/archive/package/aquestalkpi-20220207.tgz"
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

mkdir -p "$APP_DIR/history" "$CONFIG_DIR"
chmod 700 "$APP_DIR/history" "$CONFIG_DIR"
cp "$SCRIPT_DIR/zero_voice.py" "$APP_DIR/zero_voice.py"
# Migrate settings from the pre-rename install, if present.
if [ ! -f "$CONFIG_DIR/env" ] && [ -f "$HOME/.config/muse-voice/env" ]; then
    cp "$HOME/.config/muse-voice/env" "$CONFIG_DIR/env"
    chmod 600 "$CONFIG_DIR/env"
fi
if [ ! -e "$APP_DIR/aquestalkpi" ] && [ -d "$HOME/muse-voice/aquestalkpi" ]; then
    cp -R "$HOME/muse-voice/aquestalkpi" "$APP_DIR/aquestalkpi"
fi
echo "AquesTalk Pi is free for personal, non-commercial use."
echo "Other use requires a licence from AQUEST:"
echo "  https://www.a-quest.com/products/aquestalkpi.html"

if [ ! -x "$APP_DIR/aquestalkpi/bin64/AquesTalkPi" ]; then
    echo "Downloading AquesTalk Pi from the official site..."
    tmpdir=$(mktemp -d)
    trap 'rm -rf "$tmpdir"' EXIT INT TERM
    curl -fL "$AQUESTALK_URL" -o "$tmpdir/aquestalkpi.tgz"
    mkdir -p "$tmpdir/extract"
    tar -xzf "$tmpdir/aquestalkpi.tgz" -C "$tmpdir/extract"
    bin=$(find "$tmpdir/extract" -path '*/bin64/AquesTalkPi' -type f | head -n 1)
    if [ -z "$bin" ]; then
        echo "AquesTalkPi binary was not found in the downloaded package." >&2
        exit 1
    fi
    src=$(dirname "$(dirname "$bin")")
    mkdir -p "$APP_DIR/aquestalkpi"
    cp -R "$src"/. "$APP_DIR/aquestalkpi/"
    rm -rf "$tmpdir"
    trap - EXIT INT TERM
fi

if [ ! -e "$APP_DIR/aquestalkpi/bin64/aq_dic" ]; then
    ln -s ../aq_dic "$APP_DIR/aquestalkpi/bin64/aq_dic"
fi
chmod +x "$APP_DIR/aquestalkpi/bin64/AquesTalkPi"

sudo install -D -m 0644 "$SCRIPT_DIR/zero_voice_100.png" \
    /usr/share/APPLaunch/share/images/zero_voice_100.png

sudo tee /usr/share/APPLaunch/applications/zero-voice.desktop >/dev/null <<EOF
[Desktop Entry]
Name=Zero Voice
Exec=/usr/bin/python3 $APP_DIR/zero_voice.py
Terminal=false
Icon=share/images/zero_voice_100.png
Type=Application
EOF

echo "Installed."
if [ ! -f "$CONFIG_DIR/env" ]; then
    echo "Create $CONFIG_DIR/env with MODEL_API_KEY=... and chmod 600 it."
fi
