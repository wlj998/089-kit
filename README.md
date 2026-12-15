# 089-kit · 速腾 EON 089 版本的小功能库

只给 **dragonpilot 089 版本**（`common/version.h` = `2023.04.13`，commit `c6efa83`）的 EON 用。
每个功能是一个“包”，一条命令从 GitHub 拉下来、校验版本、备份旧文件、放到正确位置。

仓库：https://github.com/wlj998/089-kit （public，任何 089 车机都能直接拉）

## 现有包

| 包名 | 作用 |
|---|---|
| `zh-CN` | 简体中文完整语言包：UI 461 条（`main_zh-CHS.qm/.ts`）+ 告警 91 条（`events.mo`），并把 `LanguageSetting` 设为 `main_zh-CHS`，装完自动重启 UI |
| `no-update` | 关闭自动更新：注释掉 `updated` 进程、清掉 `checking...` 状态，防止误点“下载”把车机代码覆盖成上游版本 |

## 用法一：SSH 连上手机后，一条命令（车机自己联网）

```bash
curl -fsSL https://gh-proxy.com/https://raw.githubusercontent.com/wlj998/089-kit/main/install.sh | bash -s zh-CN
```

车机没有 curl 时用 python3 版（效果一样，参数直接写在末尾，可加 `--force` / `--no-restart`）：

```bash
python3 -c "import urllib.request;open('/tmp/089install.sh','wb').write(urllib.request.urlopen('https://gh-proxy.com/https://raw.githubusercontent.com/wlj998/089-kit/main/install.sh').read())" && bash /tmp/089install.sh zh-CN
```

装完自动做：

1. 检查 `/data/openpilot` 是否为 089（版本 `2023.04.13` / `c6efa83`），不是就拒绝（加 `--force` 可硬装）；
2. 校验包内文件 md5；
3. 备份原文件为 `xxx.bak.<时间>`，覆盖到正确位置，root:root 600；
4. 写参数 `LanguageSetting=main_zh-CHS`；
5. 重启 UI 进程，几秒后中文生效。

其它包同理：把末尾的 `zh-CN` 换成 `no-update`。
参数：`--check` 只检查不写；`--no-restart` 不重启 UI；`--force` 忽略版本检查。

> 如果车机直连 GitHub 慢/不通，`install.sh` 内部会依次尝试 github.com 直连、gh-proxy.com、ghfast.top、codeload。

## 用法二：在 Mac 上一条命令（Mac 有库，经 SSH 推过去）

```bash
# 库在  ~/Desktop/workbuddy/4. 汽车与诊断/速腾openpilot/089-kit
~/Desktop/workbuddy/4.\ 汽车与诊断/速腾openpilot/089-kit/eon zh-CN eon-remote
# 或把 eon 软链到 PATH 里后：
eon zh-CN                    # 默认走 $EON_TARGET 或 eon-remote
eon zh-CN eon                # 在家走 ssh 别名 eon
eon list
```

（`~/.workbuddy/bin/eon` 已建软链）

## 新增一个包

```
packages/<名字>/
  manifest.json
  files/...        # 可选：要覆盖的文件
  post.sh          # 可选：自定义脚本（manifest 里 "run": "post.sh"）
```

`manifest.json` 字段：`name`、`title`、`desc`、`requires_version`、`requires_commit`、
`files:[{src,dst,mode,md5}]`（`dst` 相对 `/data/openpilot`）、`params:{键:值}`、`run`、`restart_ui`。
改完 `git add/commit/push` 即可，车机端立刻能拉到。
