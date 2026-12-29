"""Magisk 31.1 Direct System Install, based on Waydroid Helper's system package."""

import gzip
import shutil
from zipfile import ZipFile

from stuff.general import ABIS, Source, extract_file

MAGISK = Source(
    "Magisk 31.1",
    "https://github.com/ayasa520/Magisk/releases/download/v31.1/Magisk-v31.1.apk",
    "9d514204826bbe3765e6dbe1e958a9db97cb5c10a439b18125e63450ddf2cc3c",
)

BOOTANIM = """service bootanim /system/bin/bootanimation
    class core animation
    user graphics
    group graphics audio
    disabled
    oneshot
"""

# Keep bootanim.rc.gz for the manager's Direct System Install update path.
ACTIONS = """
on post-fs-data
    start logd
    mkdir /data/adb 0700 root root
    mkdir /data/adb/magisk 0755 root root
    exec -- /system/bin/sh -c "cd /system/etc/init/magisk && cp -p busybox magisk magiskboot magiskinit magiskpolicy bootctl init-ld config *.sh /data/adb/magisk/"
    exec u:r:su:s0 root root -- /system/etc/init/magisk/magisk --auto-selinux --setup-sbin /system/etc/init/magisk /sbin
    exec u:r:su:s0 root root -- /sbin/magisk --auto-selinux --post-fs-data

on nonencrypted
    exec u:r:su:s0 root root -- /sbin/magisk --auto-selinux --service

on property:vold.decrypt=trigger_restart_framework
    exec u:r:su:s0 root root -- /sbin/magisk --auto-selinux --service

on property:sys.boot_completed=1
    exec u:r:su:s0 root root -- /sbin/magisk --auto-selinux --boot-complete
    start redroid_magisk_manager

service redroid_magisk_manager /system/bin/sh /system/etc/init/magisk/install-manager.sh
    user root
    group root
    disabled
    oneshot

on property:init.svc.zygote=restarting
    exec u:r:su:s0 root root -- /sbin/magisk --auto-selinux --zygote-restart

on property:init.svc.zygote=stopped
    exec u:r:su:s0 root root -- /sbin/magisk --auto-selinux --zygote-restart
"""

INSTALL_MANAGER = r"""#!/system/bin/sh
apk=/system/etc/init/magisk/magisk.apk
# Android 8.1 lacks "cmd package path" and requires a streamed APK.
installed=$(cmd package list packages -f --user 0 com.topjohnwu.magisk |
    sed -n 's/^package:\(.*\)=com\.topjohnwu\.magisk$/\1/p' | head -n 1)
if [ -n "$installed" ] && cmp -s "$apk" "$installed"; then
    exit 0
fi
if result=$(cmd package install -r -S "$(stat -c %s "$apk")" < "$apk" 2>&1); then
    log -t ReDroidMagisk "Manager installed $result"
else
    log -p e -t ReDroidMagisk "Manager install failed $result"
    exit 1
fi
"""


def install(apk, root, arch, android):
    init = root / "system/etc/init"
    target = init / "magisk"
    target.mkdir(parents=True)
    (root / "sbin").mkdir()
    abi, secondary = ABIS[arch]
    with ZipFile(apk) as archive:
        for name in (
            "busybox",
            "magisk",
            "magiskboot",
            "magiskinit",
            "magiskpolicy",
            "bootctl",
            "init-ld",
        ):
            extract_file(archive, f"lib/{abi}/lib{name}.so", target / name, 0o755)
        if not android.endswith("_64only"):
            extract_file(archive, f"lib/{secondary}/libmagisk.so", target / "magisk32", 0o755)
        for path in archive.namelist():
            if path.startswith("assets/") and path.endswith(".sh"):
                extract_file(archive, path, target / path.split("/")[-1], 0o755)

    if "MAGISK_VER_CODE=31100" not in (target / "util_functions.sh").read_text().splitlines():
        raise ValueError("Magisk 31.1 companion scripts missing")
    binary = (target / "magisk").read_bytes()
    if not all(flag in binary for flag in (b"--setup-sbin", b"--auto-selinux")):
        raise ValueError("This Magisk APK lacks Direct System Install support")

    shutil.copyfile(apk, target / "magisk.apk")
    (target / "config").write_text("SYSTEMMODE=true\nRECOVERYMODE=false\n")
    (target / "install-manager.sh").write_text(INSTALL_MANAGER)
    (target / "install-manager.sh").chmod(0o755)
    # Match the original boot animation service on each generation of ReDroid.
    if int(android.split(".")[0]) < 11:
        service = BOOTANIM + "    writepid /dev/stune/top-app/tasks\n"
    else:
        service = BOOTANIM + "    ioprio rt 0\n    task_profiles MaxPerformance\n"
    (init / "bootanim.rc.gz").write_bytes(gzip.compress(service.encode(), mtime=0))
    (init / "bootanim.rc").write_text(service + ACTIONS)
