"""One set of build choices for the command line, menu and Dockerfile."""

import json
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from stuff import gapps, magisk, native
from stuff.general import ABIS
from tools.helper import download

VERSIONS = (
    "8.1.0",
    "9.0.0",
    "10.0.0",
    "11.0.0",
    "12.0.0",
    "12.0.0_64only",
    "13.0.0",
    "13.0.0_64only",
    "14.0.0",
    "14.0.0_64only",
    "15.0.0",
    "15.0.0_64only",
    "16.0.0",
    "16.0.0_64only",
)
ENGINES = ("docker", "podman")
GOOGLE = ("gapps", "litegapps", "mindthegapps")
BRIDGES = ("ndk", "houdini")
EXTRAS = ("magisk", "widevine")
# Stable order also preserves the image tags produced by earlier releases.
OPTIONS = {
    "gapps": ("Open GApps", "-g", "--install-gapps"),
    "litegapps": ("LiteGapps", "-lg", "--install-litegapps"),
    "mindthegapps": ("MindTheGapps", "-mtg", "--install-mindthegapps"),
    "ndk": ("NDK Translation", "-n", "--install-ndk-translation"),
    "houdini": ("Houdini", "-i", "--install-houdini"),
    "magisk": ("Magisk", "-m", "--install-magisk"),
    "widevine": ("Widevine L3", "-w", "--install-widevine"),
}


def available(android, arch):
    major = int(android.split(".")[0])
    packages = dict(gapps.sources(major, arch))
    if arch == "x86_64":
        if major in native.NDK:
            packages["ndk"] = native.NDK[major]
        if major in native.HOUDINI and not android.endswith("_64only"):
            packages["houdini"] = native.HOUDINI[major]
    packages["magisk"] = magisk.MAGISK
    if (arch, major) in native.WIDEVINE and not android.endswith("_64only"):
        packages["widevine"] = native.WIDEVINE[arch, major]
    return packages


@dataclass(frozen=True)
class Plan:
    android: str
    arch: str
    engine: str = "docker"
    selected: frozenset[str] = frozenset()
    tag: str = ""
    no_download_cache: bool = False

    @property
    def major(self):
        return int(self.android.split(".")[0])

    @property
    def components(self):
        return [key for key in OPTIONS if key in self.selected]

    @property
    def suffix(self):
        return "_".join([self.android, *self.components])

    @property
    def image(self):
        return self.tag or f"redroid/redroid:{self.suffix}"

    def validate(self):
        if self.android not in VERSIONS or self.engine not in ENGINES or self.arch not in ABIS:
            raise ValueError("Unknown Android version, architecture or container engine")
        for group in (GOOGLE, BRIDGES):
            if len(self.selected.intersection(group)) > 1:
                raise ValueError("Choose only one of " + ", ".join(OPTIONS[key][1] for key in group))
        missing = self.selected.difference(available(self.android, self.arch))
        if missing:
            names = ", ".join(OPTIONS[key][0] if key in OPTIONS else key for key in sorted(missing))
            hint = "Try -lg or see --list." if missing.intersection(GOOGLE) else "See --list."
            raise ValueError(f"{names} unavailable for Android {self.android} on {self.arch}. {hint}")
        if self.tag and (self.tag.startswith("-") or any(c.isspace() for c in self.tag)):
            raise ValueError(f"Invalid image tag {self.tag!r}")

    def command(self):
        args = ["python3", "redroid.py", "-a", self.android]
        if self.engine != "docker":
            args.extend(["-c", self.engine])
        args.extend(OPTIONS[key][1] for key in self.components)
        if self.tag:
            args.extend(["-t", self.tag])
        if self.no_download_cache:
            args.append("--no-download-cache")
        return shlex.join(args)

    def runtime_args(self):
        args = ["androidboot.use_memfd=1"]
        if "mindthegapps" in self.selected:
            args.append("ro.setupwizard.mode=DISABLED")
        if not self.selected.intersection(BRIDGES):
            return args

        ndk = "ndk" in self.selected
        bridge = "libndk_translation.so" if ndk else "libhoudini.so"
        arm64 = self.major >= 11
        arm32 = not self.android.endswith("_64only")
        abi64 = "x86_64,arm64-v8a" if arm64 else "x86_64"
        abi32 = "x86,armeabi-v7a,armeabi"
        args += [
            "ro.product.cpu.abilist=" + abi64 + ("," + abi32 if arm32 else ""),
            "ro.product.cpu.abilist64=" + abi64,
            "ro.dalvik.vm.native.bridge=" + bridge,
            "ro.enable.native.bridge.exec=1",
        ]
        if arm64:
            args.append("ro.dalvik.vm.isa.arm64=x86_64")
        if arm32:
            args.extend(["ro.product.cpu.abilist32=" + abi32, "ro.dalvik.vm.isa.arm=x86"])
        if ndk:
            args.extend(
                [
                    "ro.vendor.enable.native.bridge.exec=1",
                    "ro.vendor.enable.native.bridge.exec64=1",
                    "ro.ndk_translation.version=0.2.3",
                ]
            )
        return args

    def dockerfile(self):
        lines = [f"FROM redroid/redroid:{self.android}-latest"]
        lines.extend(f"COPY {key} /" for key in self.components)
        # Extend the official entrypoint so passing a resolution or frame rate
        # to docker run cannot accidentally discard the native bridge settings.
        entrypoint = ["/init", "qemu=1", "androidboot.hardware=redroid", *self.runtime_args()]
        lines.append("ENTRYPOINT " + json.dumps(entrypoint))
        return "\n".join(lines) + "\n"

    def run_command(self):
        return shlex.join(
            [
                self.engine,
                "run",
                "-d",
                "--rm",
                "--privileged",
                "--name",
                "redroid",
                "-v",
                f"redroid-{self.suffix}:/data",
                "-p",
                "127.0.0.1:5555:5555",
                self.image,
            ]
        )


def stage(plan, key, source, target, download_dir=None):
    package = download(source, download_dir)
    if key in GOOGLE:
        gapps.install(key, package, target, plan.arch, plan.major)
    elif key == "ndk":
        native.install_prebuilts(package, target / "system")
    elif key == "houdini":
        config = download(native.LINKER_CONFIG, download_dir) if plan.major != 8 else None
        native.install_houdini(package, config, target, plan.android)
    elif key == "magisk":
        magisk.install(package, target, plan.arch, plan.android)
    elif key == "widevine":
        native.install_widevine(package, target, plan.arch, plan.major)
    else:
        raise ValueError(f"Unknown component {key}")

    # Docker preserves host modes. A private umask must not make Android
    # packages inaccessible to the package manager or change symlink targets.
    for path in target.rglob("*"):
        if not path.is_symlink():
            path.chmod(0o755 if path.is_dir() or path.stat().st_mode & 0o111 else 0o644)


def build(plan):
    plan.validate()
    if not shutil.which(plan.engine):
        raise ValueError(f"Cannot find {plan.engine} on PATH")
    if "gapps" in plan.selected:
        gapps.open_gapps_tar()
    subprocess.run([plan.engine, "info"], stdout=subprocess.DEVNULL, check=True)
    packages = available(plan.android, plan.arch)
    count = len(plan.components) + 1
    with TemporaryDirectory(prefix="redroid-build-") as temp:
        context = Path(temp) / "context"
        context.mkdir()
        downloads = Path(temp) / "downloads" if plan.no_download_cache else None
        for index, key in enumerate(plan.components, 1):
            package = packages[key]
            print(f"[{index}/{count}] {package.label}", flush=True)
            stage(plan, key, package, context / key, downloads)
        (context / "Dockerfile").write_text(plan.dockerfile())
        print(f"[{count}/{count}] {plan.engine} build · {plan.image}", flush=True)
        subprocess.run([plan.engine, "build", "-t", plan.image, str(context)], check=True)
