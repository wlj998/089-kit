#!/usr/bin/env bash
# no-update 包的收尾脚本：在车机上执行
set -e
OP="${OPENPILOT:-/data/openpilot}"
PD="${PARAMS_DIR:-/data/params/d}"

cd "$OP"

# 1) 注释掉 process_config.py 里的 updated 进程；已有备份则保留最老的
BAK="selfdrive/manager/process_config.py.wb_bak_upd"
if [ ! -f "$BAK" ]; then
  cp selfdrive/manager/process_config.py "$BAK"
fi

python3 - "$OP" <<'PY'
import sys
p = sys.argv[1] + '/selfdrive/manager/process_config.py'
s = open(p).read()
old = '  PythonProcess("updated", "selfdrive.updated", enabled=not PC, onroad=False, offroad=True),'
new = '  # PythonProcess("updated", "selfdrive.updated", enabled=not PC, onroad=False, offroad=True),  # disabled by 089-kit no-update'
if old in s:
    s = s.replace(old, new, 1)
    open(p, 'w').write(s)
    print("patched process_config.py: updated disabled")
elif 'no-update' in s:
    print("process_config.py 已是关闭状态")
else:
    print("WARN: 没找到 updated 那一行，process_config.py 可能不是 089 原版，跳过源码修改")
PY

python3 -m py_compile selfdrive/manager/process_config.py
echo "process_config.py 语法检查通过"

# 2) 杀掉当前可能还在跑的 updated
pkill -f "system.updated.updated" 2>/dev/null || true

# 3) 把残留的更新暂存目录挪走，避免更新状态又出现 fetch available
if [ -d /data/safe_staging ]; then
  mv /data/safe_staging "/data/safe_staging.disabled.$(date +%Y%m%d_%H%M%S)" 2>/dev/null || true
  echo "已挪走 /data/safe_staging"
fi

# 4) 再次写入状态参数（防止 updated 退出时覆盖）
for kv in "DisableUpdates=1" "UpdaterState=idle" "UpdaterFetchAvailable=0" "UpdateAvailable=0" "UpdateFailedCount=0"; do
  k="${kv%%=*}"; v="${kv#*=}"
  printf '%s' "$v" > "$PD/.$k.tmp"
  chmod 600 "$PD/.$k.tmp"
  mv "$PD/.$k.tmp" "$PD/$k"
done
echo "更新已关闭: updated 进程停用, 状态已清"
