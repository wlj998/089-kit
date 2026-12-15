#!/usr/bin/env bash
# 089-kit 安装入口。
# 在车机上（ssh 进去后）:
#   curl -fsSL https://gh-proxy.com/https://raw.githubusercontent.com/wlj998/089-kit/main/install.sh | bash -s zh-CN
# 或在已经下载好的库目录里:
#   bash install.sh zh-CN
# 可加参数: --force --check --no-restart --list
set -u

REPO="wlj998/089-kit"
BRANCH="main"
SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"

# 读取车机 openpilot 环境（拿 python3 的 PATH）
if [ -f /data/openpilot/launch_env.sh ]; then
  set +u
  # shellcheck disable=SC1091
  . /data/openpilot/launch_env.sh >/dev/null 2>&1 || true
  set -u
fi

PY="$(command -v python3 2>/dev/null || true)"
if [ -z "$PY" ]; then
  for p in /usr/bin/python3 /system/bin/python3 /usr/local/bin/python3; do
    [ -x "$p" ] && PY="$p" && break
  done
fi
if [ -z "$PY" ]; then
  echo "[!] 找不到 python3" >&2
  exit 1
fi

# 1) 如果本脚本就在库目录里（packages/ 在隔壁），直接用本地库
if [ -n "$SELF_DIR" ] && [ -f "$SELF_DIR/tools/apply.py" ] && [ -d "$SELF_DIR/packages" ]; then
  exec "$PY" "$SELF_DIR/tools/apply.py" "$@"
fi

# 2) 否则从 GitHub 拉整个库（带镜像回退）
TMP="$(mktemp -d /tmp/089kit.XXXXXX)" || exit 1
fetch() {
  local url="$1" out="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL --connect-timeout 10 -m 90 "$url" -o "$out" 2>/dev/null && return 0
    return 1
  elif command -v wget >/dev/null 2>&1; then
    wget -q -T 20 -O "$out" "$url" 2>/dev/null && return 0
    return 1
  else
    "$PY" - "$url" "$out" <<'PYEOF' 2>/dev/null
import sys, urllib.request
u, o = sys.argv[1], sys.argv[2]
req = urllib.request.Request(u, headers={"User-Agent": "089-kit"})
with urllib.request.urlopen(req, timeout=30) as r, open(o, "wb") as f:
    f.write(r.read())
PYEOF
    return $?
  fi
}

GH_ARCHIVE="https://github.com/${REPO}/archive/refs/heads/${BRANCH}.tar.gz"
URLS="
${GH_ARCHIVE}
https://gh-proxy.com/${GH_ARCHIVE}
https://ghfast.top/${GH_ARCHIVE}
https://codeload.github.com/${REPO}/tar.gz/refs/heads/${BRANCH}
"

OK=0
for u in $URLS; do
  echo "[i] 拉取 ${u}"
  if fetch "$u" "$TMP/kit.tar.gz" && [ -s "$TMP/kit.tar.gz" ]; then
    if tar -xzf "$TMP/kit.tar.gz" -C "$TMP" 2>/dev/null; then
      OK=1
      break
    fi
  fi
done
if [ "$OK" != "1" ]; then
  echo "[!] 拉取 089-kit 失败（网络/镜像都不通），请换个网络重试" >&2
  rm -rf "$TMP"
  exit 1
fi

KIT="$(find "$TMP" -maxdepth 2 -type d -name "089-kit-*" 2>/dev/null | head -n 1)"
if [ -z "$KIT" ] || [ ! -f "$KIT/tools/apply.py" ]; then
  echo "[!] 解压后的库目录不完整" >&2
  rm -rf "$TMP"
  exit 1
fi

"$PY" "$KIT/tools/apply.py" "$@"
RC=$?
rm -rf "$TMP"
exit $RC
