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
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/pip install -q -e .
export PATH="$PWD/.venv/bin:$PATH"
if ! command -v ffmpeg >/dev/null; then       # بدون Homebrew ولا كلمة سر: نسخة ffmpeg اللي تجي مع مكتبة imageio-ffmpeg من PyPI
  .venv/bin/pip install -q "imageio-ffmpeg>=0.6"
  ln -sf "$(.venv/bin/python -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')" .venv/bin/ffmpeg
fi
ffmpeg -version >/dev/null || { echo "ffmpeg ما اشتغل على هالجهاز"; exit 1; }
DATA="$HOME/Library/Application Support/Grow padel"
mkdir -p "$DATA"
cat > "Grow padel.command" <<X
#!/bin/bash
cd "$PWD"
export PATH="$PWD/.venv/bin:\$PATH"
export PADEL_DATA_DIR="$DATA"
export PADEL_INBOX="$HOME/Downloads"
(for i in \$(seq 90); do curl -fs -o /dev/null http://127.0.0.1:8000 && break; sleep 1; done; open http://127.0.0.1:8000) &
exec .venv/bin/padel serve
X
cat > "Claude key.command" <<X
#!/bin/bash
cd "$PWD"
exec .venv/bin/padel key
X
chmod +x "Grow padel.command" "Claude key.command"
echo "جاهز. افتح Claude key.command مرة وحدة وحط مفتاحك، وبعدها Grow padel.command كل ما تبي التطبيق."
