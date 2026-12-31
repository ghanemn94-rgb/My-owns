#!/bin/bash
# تجهيز Grow padel على ماك. ينعاد بدون ضرر، وما يحذف شيء ولا يطلب المفتاح.
# bash tools/mac.sh
set -euo pipefail
cd "$(dirname "$0")/.."
PY=""
for p in python3.13 python3.12 /opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.12 python3; do
  if command -v "$p" >/dev/null && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 12))'; then PY="$p"; break; fi
done
[ -n "$PY" ] || { echo "ناقص Python 3.12 أو أحدث: brew install python@3.12"; exit 1; }
command -v ffmpeg >/dev/null || { echo "ناقص ffmpeg: brew install ffmpeg"; exit 1; }
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/pip install -q -e .
DATA="$HOME/Library/Application Support/Grow padel"
mkdir -p "$DATA"
cat > "Grow padel.command" <<X
#!/bin/bash
cd "$PWD"
export PADEL_DATA_DIR="$DATA"
(sleep 4; open http://127.0.0.1:8000) &
exec .venv/bin/padel serve
X
cat > "Claude key.command" <<X
#!/bin/bash
cd "$PWD"
exec .venv/bin/padel key
X
chmod +x "Grow padel.command" "Claude key.command"
echo "جاهز. افتح Claude key.command مرة وحدة وحط مفتاحك، وبعدها Grow padel.command كل ما تبي التطبيق."
