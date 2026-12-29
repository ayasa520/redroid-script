# ReDroid 镜像构建工具

[English](README.md) · [Docker 实测记录](docs/verification.md)

为 [ReDroid 官方镜像](https://github.com/remote-android/redroid-doc) 添加 Google 服务、ARM 转译、Magisk 和 Widevine。终端菜单会根据主机架构和 Android 版本显示可用组件。

```sh
python3 redroid.py
```

![选择了 Open GApps、NDK 转译、Magisk 和 Widevine 的中文菜单](assets/menu-zh.png)

按 **↑ ↓** 移动，按 **← →** 或 **空格** 切换。第一次按 **Enter** 可以核对组件版本、镜像名和等效命令。再次按 **Enter** 开始构建，按 **Esc** 返回修改，按 **Q** 退出。更换 Android 版本时，菜单会提示哪些不兼容的组件已移除。

## 准备环境

- Linux（x86_64 或 arm64）和本机 Docker 或 Podman。
- Python 3.10 或更高版本。交互菜单使用 `curses` 模块。
- 安装 Open GApps 需要 `bsdtar`，或 GNU tar 和 `lzip`。

## 常用命令

```sh
# 打开中文菜单，或预选组件后打开菜单
python3 redroid.py --lang zh
python3 redroid.py --interactive -a 13 -lg -n

# 离线查看可用组合和构建方案
python3 redroid.py --list
python3 redroid.py -a 11 -gmnw --dry-run
python3 redroid.py --lang zh --dry-run

# 跳过菜单，直接构建
python3 redroid.py -a 11.0.0 -gmnw
python3 redroid.py -a 12_64only -mtg -n -m
python3 redroid.py -a 13 -lg -i -t local/redroid:android13
python3 redroid.py -c podman -a 14 -lg -m

# 构建结束后清理本次下载
python3 redroid.py -a 15_64only -lg -n -m --no-download-cache
```

默认使用 Docker 和 Android 11。`-a 13` 与 `-a 13.0.0` 等效。`--lang en` 打开英文菜单，`NO_COLOR=1` 启用单色模式。在非交互环境中，`python3 redroid.py` 直接构建默认镜像。

| 选项 | 作用 |
| --- | --- |
| `-g`、`-lg`、`-mtg` | 从 Open GApps Pico、LiteGapps、MindTheGapps 中选一种。系统初始化由 ReDroid 完成。 |
| `-n`、`-i` | x86_64 主机可选择 NDK Translation 或 Houdini。运行 ARM32 应用需选用支持 32 位的镜像。 |
| `-m` | 安装系统模式的 Magisk 31.1，Android 启动后自动安装管理器。 |
| `-w` | 在兼容版本上添加 Widevine L3。具体媒体服务可用性取决于应用和内容。 |

运行 `python3 redroid.py --help` 查看全部参数。脚本在临时目录中生成 Dockerfile 并准备所选组件。

脚本用 SHA-256 校验安装包，缓存目录为 `$XDG_CACHE_HOME/redroid/downloads`，默认为 `~/.cache/redroid/downloads`。`--no-download-cache` 将本次下载存入临时目录，构建结束后自动清理。

## 启动镜像

[ReDroid](https://github.com/remote-android/redroid-doc#quick-start) 要求宿主机内核支持 Binder。Android 15 和 16 还需要 loop 设备来挂载 APEX。以下示例使用 `-a 11 -gmnw` 构建的镜像。

```sh
docker run -d --rm --privileged --name redroid \
  -v redroid-11.0.0_gapps_ndk_magisk_widevine:/data \
  -p 127.0.0.1:5555:5555 \
  redroid/redroid:11.0.0_gapps_ndk_magisk_widevine

docker exec redroid /system/bin/getprop sys.boot_completed
adb connect 127.0.0.1:5555
scrcpy -s 127.0.0.1:5555
```

等 `sys.boot_completed` 输出 `1` 后再连接 ADB。示例将 ADB 端口绑定到宿主机的回环地址，用户数据保存在命名卷中。在镜像名后追加 `androidboot.redroid_width=720 androidboot.redroid_height=1280` 可设置分辨率。

## 常见问题

- 找不到某个选项时，先看 `--list`。Android 15 的 x86_64 版 MindTheGapps 实测会导致 Play 服务反复崩溃，这个组合请使用 LiteGapps。
- 下载失败时，检查提示中的链接和校验值。新文件通过校验后才会替换旧缓存。
- 镜像启动或应用运行异常时，参阅 [实测记录与已知限制](docs/verification.md)。
- 提交问题时请附上 `--dry-run` 的输出、容器引擎版本和相关报错，注意去掉设备标识等个人信息。

组件来源和致谢见 [英文说明](README.md#credits)。
