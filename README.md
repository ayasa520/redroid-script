# ReDroid image builder

[简体中文](README.zh-CN.md) · [Docker verification notes](docs/verification.md)

Add Google apps, an ARM translator, Magisk or Widevine to an [official ReDroid image](https://github.com/remote-android/redroid-doc). The menu shows compatible packages for your host architecture and Android release.

```sh
python3 redroid.py
```

![ReDroid menu with Open GApps, NDK Translation, Magisk and Widevine selected](assets/menu-en.png)

Use **↑ ↓** to move and **← →** or **Space** to change a choice. **Enter** opens a review with the selected versions, image tag and equivalent command. Press **Enter** again to build, **Esc** to edit or **Q** to quit. Changing Android drops incompatible choices and shows what changed.

## Requirements

- Linux (x86_64 or arm64) with a local Docker or Podman engine.
- Python 3.10 or later. The interactive menu uses the `curses` module.
- Open GApps requires `bsdtar` or GNU tar with `lzip`.

## Build from the command line

```sh
# See the compatibility matrix or preview a build offline
python3 redroid.py --list
python3 redroid.py -a 11 -gmnw --dry-run

# Start the menu with a preset, or use it in preview mode
python3 redroid.py --interactive -a 13 -lg -n
python3 redroid.py --lang en --dry-run

# Build directly
python3 redroid.py -a 11.0.0 -gmnw
python3 redroid.py -a 12_64only -mtg -n -m
python3 redroid.py -a 13 -lg -i -t local/redroid:android13
python3 redroid.py -c podman -a 14 -lg -m

# Discard the downloads at the end of this build
python3 redroid.py -a 15_64only -lg -n -m --no-download-cache
```

The default is Android 11 with Docker. Both `13` and `13.0.0` select the same release. Use `--lang en` or `--lang zh` to choose the menu language. Set `NO_COLOR=1` for monochrome. In a non-interactive environment, `python3 redroid.py` builds the default image directly.

| Option | What it adds |
| --- | --- |
| `-g`, `-lg`, `-mtg` | Choose one of Open GApps Pico, LiteGapps or MindTheGapps. ReDroid handles initial provisioning. |
| `-n`, `-i` | Choose NDK Translation or Houdini on x86_64. ARM32 apps need a multilib image. |
| `-m` | Magisk 31.1 in system mode, with the manager installed after Android boots. |
| `-w` | Widevine L3 on compatible releases. Media service and content support vary. |

Run `python3 redroid.py --help` for all options. The builder generates a Dockerfile and stages the selected packages in a temporary directory.

The script checks each package against a pinned SHA-256 digest and caches it under `$XDG_CACHE_HOME/redroid/downloads`, normally `~/.cache/redroid/downloads`. With `--no-download-cache`, the builder stores downloads in a temporary directory and removes them when the build ends.

## Start an image

[ReDroid](https://github.com/remote-android/redroid-doc#quick-start) requires Binder support in the host kernel. Android 15 and 16 also need loop devices for APEX. This example starts the image built with `-a 11 -gmnw`.

```sh
docker run -d --rm --privileged --name redroid \
  -v redroid-11.0.0_gapps_ndk_magisk_widevine:/data \
  -p 127.0.0.1:5555:5555 \
  redroid/redroid:11.0.0_gapps_ndk_magisk_widevine

docker exec redroid /system/bin/getprop sys.boot_completed
adb connect 127.0.0.1:5555
scrcpy -s 127.0.0.1:5555
```

Wait for `sys.boot_completed` to print `1` before connecting ADB. The example binds ADB to the host's loopback address and stores Android data in a named volume. To set the resolution, append `androidboot.redroid_width=720 androidboot.redroid_height=1280` after the image name.

## Troubleshooting

- If an option is unavailable, check `--list` for your architecture. On Android 15 x86_64, choose LiteGapps. The published MindTheGapps package repeatedly crashed on this target.
- For a failed download, check the reported URL and checksum. A failed update leaves the previous cache entry intact.
- For boot or app failures, see the [test results and known limitations](docs/verification.md).
- To report a problem, include the output of `--dry-run`, the Docker or Podman version and the relevant error message. Omit personal identifiers.

## Credits

[ReDroid](https://github.com/remote-android) · [Waydroid Helper extension catalog](https://github.com/waydroid-helper/extension-catalog) · [waydroid_script](https://github.com/casualsnek/waydroid_script) · [Magisk](https://github.com/topjohnwu/Magisk) · [Magisk system build](https://github.com/ayasa520/Magisk) · [NDK Translation](https://github.com/supremegamers/vendor_google_proprietary_ndk_translation-prebuilt) · [Houdini](https://github.com/rote66/vendor_intel_proprietary_houdini) · [Widevine](https://github.com/supremegamers/vendor_google_proprietary_widevine-prebuilt)
