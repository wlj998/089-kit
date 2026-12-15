#!/usr/bin/env python3
# 089-kit 通用安装器（在车机上运行）
# 用法: python3 tools/apply.py <package> [--force] [--no-restart] [--openpilot DIR] [--params DIR]
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

KIT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGES_DIR = os.path.join(KIT_DIR, "packages")


def die(msg, code=1):
  print("[!] " + msg, file=sys.stderr)
  sys.exit(code)


def md5_of(path):
  h = hashlib.md5()
  with open(path, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
      h.update(chunk)
  return h.hexdigest()


def read_text(path):
  try:
    with open(path, "r", errors="ignore") as f:
      return f.read().strip()
  except Exception:
    return ""


def get_version(openpilot):
  s = read_text(os.path.join(openpilot, "common", "version.h"))
  m = re.search(r'"([^"]+)"', s)
  return m.group(1) if m else ""


def get_commit(openpilot):
  try:
    return subprocess.check_output(
      ["git", "-C", openpilot, "rev-parse", "HEAD"],
      stderr=subprocess.DEVNULL, text=True, timeout=10,
    ).strip()
  except Exception:
    return ""


def list_packages():
  if not os.path.isdir(PACKAGES_DIR):
    return []
  out = []
  for name in sorted(os.listdir(PACKAGES_DIR)):
    mp = os.path.join(PACKAGES_DIR, name, "manifest.json")
    if os.path.isfile(mp):
      with open(mp, "r", encoding="utf-8") as f:
        m = json.load(f)
      out.append(m)
  return out


def cmd_list():
  pkgs = list_packages()
  if not pkgs:
    print("(库里没有包)")
    return
  for m in pkgs:
    print("%-12s %s  —  %s" % (m["name"], m.get("title", ""), m.get("desc", "")))


def put_param(params_dir, key, value):
  os.makedirs(params_dir, exist_ok=True)
  dst = os.path.join(params_dir, key)
  tmp = os.path.join(params_dir, "." + key + ".tmp")
  with open(tmp, "w") as f:
    f.write(str(value))
  os.chmod(tmp, 0o600)
  if hasattr(os, "chown") and os.geteuid() == 0:
    try:
      os.chown(tmp, 0, 0)
    except OSError:
      pass
  os.replace(tmp, dst)


def restart_ui():
  # 找到 _ui / _ui_nonav 进程发 SIGTERM，manager 会自动把它拉起来重新加载翻译
  killed = []
  for pid in os.listdir("/proc"):
    if not pid.isdigit():
      continue
    try:
      with open("/proc/%s/cmdline" % pid, "rb") as f:
        argv0 = f.read().split(b"\x00")[0].decode("utf-8", "ignore")
    except Exception:
      continue
    if os.path.basename(argv0) in ("_ui", "_ui_nonav"):
      try:
        os.kill(int(pid), signal.SIGTERM)
        killed.append(pid)
      except Exception:
        pass
  return killed


def main():
  ap = argparse.ArgumentParser()
  ap.add_argument("package", nargs="?", help="包名，例如 zh-CN")
  ap.add_argument("--list", action="store_true", help="列出所有包")
  ap.add_argument("--force", action="store_true", help="忽略版本检查")
  ap.add_argument("--no-restart", action="store_true", help="装完不重启 UI")
  ap.add_argument("--check", action="store_true", help="只检查目标版本和包完整性，不写入")
  ap.add_argument("--openpilot", default=os.environ.get("OPENPILOT", "/data/openpilot"))
  ap.add_argument("--params", default=os.environ.get("PARAMS_DIR", "/data/params/d"))
  args = ap.parse_args()

  if args.list or not args.package or args.package == "--list":
    return cmd_list()

  pkg_dir = os.path.join(PACKAGES_DIR, args.package)
  mp = os.path.join(pkg_dir, "manifest.json")
  if not os.path.isfile(mp):
    die("库里没有这个包: %s（用 --list 看有哪些）" % args.package)

  with open(mp, "r", encoding="utf-8") as f:
    m = json.load(f)

  openpilot = args.openpilot
  if not os.path.isdir(openpilot):
    die("找不到 openpilot 目录: %s" % openpilot)

  ver = get_version(openpilot)
  commit = get_commit(openpilot)
  print("== %s (%s) ==" % (m["name"], m.get("title", "")))
  print("目标: %s  version=%s  commit=%s" % (openpilot, ver or "?", (commit[:7] if commit else "?")))

  req_ver = m.get("requires_version", "")
  req_commit = m.get("requires_commit", "")
  ok = True
  if req_ver and ver != req_ver:
    ok = False
    print("[!] 版本不匹配: 需要 %s，当前 %s" % (req_ver, ver or "未知"))
  if req_commit and commit and not commit.startswith(req_commit):
    ok = False
    print("[!] commit 不匹配: 需要 %s*，当前 %s" % (req_commit, commit[:10]))
  if not ok:
    if not args.force:
      die("版本不匹配，已中止（确认要硬装可加 --force）")
    print("[!] --force: 忽略版本不匹配继续")

  # 预检：包内文件都在、md5 对
  for e in m.get("files", []):
    src = os.path.join(pkg_dir, e["src"])
    if not os.path.isfile(src):
      die("包文件缺失: %s" % e["src"])
    if e.get("md5") and md5_of(src) != e["md5"]:
      die("包文件校验失败: %s" % e["src"])
  print("包文件检查通过 (%d 个文件)" % len(m.get("files", [])))
  if args.check:
    return

  ts = time.strftime("%Y%m%d_%H%M%S")
  for e in m.get("files", []):
    src = os.path.join(pkg_dir, e["src"])
    dst = os.path.join(openpilot, e["dst"])
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.isfile(dst) and md5_of(dst) == md5_of(src):
      print("  已是最新: %s" % e["dst"])
      continue
    if os.path.isfile(dst):
      bak = "%s.bak.%s" % (dst, ts)
      shutil.copy2(dst, bak)
      print("  备份 %s -> %s" % (e["dst"], os.path.basename(bak)))
    tmp = dst + ".new.tmp"
    shutil.copyfile(src, tmp)
    os.chmod(tmp, int(e.get("mode", "600"), 8))
    if os.geteuid() == 0:
      try:
        shutil.chown(tmp, "root", "root")
      except Exception:
        pass
    os.replace(tmp, dst)
    print("  写入 %s (md5 %s)" % (e["dst"], md5_of(dst)))

  for k, v in m.get("params", {}).items():
    put_param(args.params, k, v)
    print("  参数 %s = %s" % (k, v))

  if m.get("run"):
    run_path = os.path.join(pkg_dir, m["run"])
    env = dict(os.environ)
    env["OPENPILOT"] = openpilot
    env["PARAMS_DIR"] = args.params
    env["KIT_PKG_DIR"] = pkg_dir
    py_dir = os.path.dirname(sys.executable)
    env["PATH"] = py_dir + ":" + env.get("PATH", "")
    print("执行 %s ..." % m["run"])
    rc = subprocess.call(["bash", run_path], env=env)
    if rc != 0:
      die("包脚本 %s 失败 (rc=%d)" % (m["run"], rc))

  if m.get("restart_ui") and not args.no_restart:
    onroad = read_text(os.path.join(args.params, "IsOnroad"))
    if onroad == "1":
      print("[i] 车辆处于行进状态，未重启 UI；停车后再重启车机生效")
    else:
      killed = restart_ui()
      if killed:
        print("已重启 UI 进程 (pid %s)，几秒后新界面生效" % ",".join(killed))
      else:
        print("[i] 没找到 UI 进程；重启车机后生效")

  print("== 完成: %s ==" % m["name"])


if __name__ == "__main__":
  main()
