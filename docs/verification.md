# Docker verification

[English usage](../README.md) · [中文用法](../README.zh-CN.md)

These are results from the 2026-12-29 test run. The official `-latest` tags can move. Use `python3 redroid.py --list` for the options exposed by the current script.

## What ran

Docker Engine 29.10.2 built the images on Linux x86_64. Android ran offline. Checks included the original script, fresh data directories and stock images to isolate failures. The KVM test environment used Linux 7.3.9-zen, BinderFS, cgroup v2, loop devices and device-mapper.

The table summarizes the components still available in the builder. Rows can include several runs with different Google packages or translators.

| Android | Components checked in running containers | Observations |
| --- | --- | --- |
| 8.1 | LiteGapps, Houdini, Magisk | ARM32 code ran. Streaming the APK to the package manager fixed manager installation. |
| 9 | LiteGapps, Houdini, Magisk | ARM32 code ran. |
| 10 | LiteGapps, Magisk | Play services, Play Store and the manager were installed. |
| 11 | Open GApps, LiteGapps, NDK, Houdini, Magisk, Widevine | Both translators ran ARM32 and ARM64 code. The `-gmnw` components worked together with a custom 720 × 1280 display. MediaDrm reported L3. |
| 12 | LiteGapps, MindTheGapps, NDK, Houdini, Magisk, Widevine | Both translators ran ARM32 and ARM64 code. MediaDrm reported L3. |
| 12, 64-bit only | LiteGapps, MindTheGapps, NDK, Magisk | ARM64 ran repeatedly with Zork R136. The old bridge could crash after returning from JNI. |
| 13 | LiteGapps, MindTheGapps, NDK, Houdini, Magisk, Widevine | Both translators ran ARM32 and ARM64 code. MediaDrm reported L3. |
| 13, 64-bit only | MindTheGapps, NDK, Magisk | ARM64 code ran repeatedly. |
| 14 | LiteGapps, MindTheGapps, NDK, Houdini, Magisk | Both translators ran ARM32 and ARM64 code. |
| 14, 64-bit only | LiteGapps, NDK, Magisk | ARM64 code ran repeatedly. |
| 15 | LiteGapps, NDK, Magisk | ARM32 and ARM64 code ran. The x86_64 MindTheGapps release failed repeatedly and is excluded. |
| 15, 64-bit only | LiteGapps, NDK, Magisk | ARM64 code ran repeatedly. The build with `--no-download-cache` removed its temporary downloads. |
| 16 | LiteGapps, NDK, Magisk | ARM32 and ARM64 JNI each passed six cold starts. |
| 16, 64-bit only | LiteGapps, NDK, Magisk | ARM64 JNI passed six cold starts. Magisk returned UID 0. |

Package staging on x86_64 covered downloads, checksum checks and extraction for both x86_64 and arm64 packages. ARM-only apps on an x86_64 host exercise translation. Podman and native ARM64 boot were outside this run.

<details>
<summary>ReDroid base image digests for this run</summary>

| Image tag | SHA-256 digest |
| --- | --- |
| `8.1.0-latest` | `ad6fd8ec7d9cdbc6856e0f3bd51ed06ebdde3d76ecbc71e886ed4314c3e9bfda` |
| `9.0.0-latest` | `abb10857bb832ee96dbfc754a2cc1599b4913bebd3a9875a7d19f8ec3610c2c2` |
| `10.0.0-latest` | `e8961d954d38eb05485077f91118f893b6ca6800b48a1005c4763d06e3b14fc9` |
| `11.0.0-latest` | `60b0810684be4578733a847be3314c50b70f73bc92405b5a627ebe9b633ebb5e` |
| `12.0.0-latest` | `52332b2d74f337982d5ac281a8020ec297fb1ea05cbdcdaaa9c19a2065ae1adc` |
| `12.0.0_64only-latest` | `a6c464bbedcf1dcb67dbf91f329fbb19bee5b50631f0ca6bda6ed7c41b0e64e2` |
| `13.0.0-latest` | `41e5f0c1ff27a4a474c474e5595168cedf6c40fc5dd102c5617f48c80f511e9e` |
| `13.0.0_64only-latest` | `5a42a569ee1d7c71796c0385e906cbaa4c3e0a162a56d9f26b29bdb1befac13b` |
| `14.0.0-latest` | `a3e654caad74faed03cd5ead057a989e06f507778cda678e5d3b9772e0092f1c` |
| `14.0.0_64only-latest` | `0a611199ba2e0b5d60af39b3327a517f6407231f4352114ed3bd3cbfe2be69aa` |
| `15.0.0-latest` | `81889852444606824d33eb0232fa5813bce3f0993afe871785120af0d7c991ad` |
| `15.0.0_64only-latest` | `b51bde9cef80f7bd7581148192f2b2f4d41f23c6344cfe88eceeb8ddd67490ee` |
| `16.0.0-latest` | `d89f520484bd16aac244e9832a150f72a8b9296f0b4439f3667c8181d1f3b77f` |
| `16.0.0_64only-latest` | `7b1e389bd15f37af3bcd06138f5b2ffa7cfba4332bd5ef54c53e99c2f160a15b` |

</details>

## What the checks mean

- Android had to report `sys.boot_completed=1`. Package checks covered Google Services Framework, Play services and the Play Store. Google authentication, certification and purchases were not tested.
- Magisk checks included the manager package, version code `31100` and a root shell from `/sbin/su -c id`. Zygisk and third-party modules were not exercised.
- Two locally built APKs contained a single JNI library each, for `armeabi-v7a` or `arm64-v8a`. Each loaded that library, returned its pointer width, called `uname` and logged the result. Repeated cold starts and the Android crash buffer helped detect failures after JNI returned.
- A separate Android probe queried the Widevine UUID with `MediaDrm.isCryptoSchemeSupported`, then read `securityLevel`. No protected content was played. The Android 13 service could not load the required DRM interface on Android 14, so it is not offered there.

## Known limitations

- Both Android 12 Google packages include Play services 21.48.15. On some clean boots the persistent process crashed once and restarted. The Play services process subsequently remained up during the checks.
- Bluetooth simulation errors appeared in the Android 13 stock image and in customized 13 and 14 images. Bluetooth functionality was not verified.
- Android 16 failed to boot on the initial test kernel. It booted with software rendering after the Android shared memory driver was loaded.
- During privileged runs, ReDroid changed host kernel settings and ARM `binfmt_misc` registrations. Some changes persisted after container removal.

## Recheck a build

[Start the image](../README.md#start-an-image), then inspect the running container.

```sh
docker exec redroid /system/bin/sh -c '
  getprop sys.boot_completed
  getprop ro.product.cpu.abilist
  getprop ro.dalvik.vm.native.bridge
  cmd package list packages | grep -E "android.gms|android.gsf|android.vending|magisk"
  if [ -x /sbin/magisk ]; then /sbin/magisk -V && /sbin/su -c id; fi
  logcat -b crash -d | tail -40
'
```

## Package provenance

The [Waydroid Helper catalog revision used for comparison](https://github.com/waydroid-helper/extension-catalog/tree/7d1c2ab273fb8fcf142adb062d3330ab302c9be3/packages) supplied the following references.

- Android 11 uses Guybrush R119 for NDK translation. Android 12–16 use Zork R136. The script retains ReDroid's own native bridge registration and applies Houdini linker changes separately from the base init file.
- Android 13 uses Nissa R130 for Widevine. Android 11 and 13 use the [20250810 LiteGapps builds](https://github.com/ayasa520/litegapps/releases/tag/20250810). Other LiteGapps versions use the corresponding Android API from SourceForge.
- The [MindTheGapps release](https://github.com/ayasa520/MindTheGappsBuilder/releases/tag/20250913) has a different ARM64 Android 13 checksum from the catalog. The pin here matches the downloaded ZIP, the release asset digest and the publisher-provided checksum.
- The builder streams the Magisk 31.1 manager APK to Android's package manager for compatibility with Android 8.1.
