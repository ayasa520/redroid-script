"""Google Apps packages. ReDroid 12 is API 31 even on the 64-bit-only image."""

import shutil
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from stuff.general import Source, extract_file, extract_tree

API = {8: 27, 9: 28, 10: 29, 11: 30, 12: 31, 13: 33, 14: 34, 15: 35, 16: 36}
_SF = "https://downloads.sourceforge.net/project"
_OPEN = {
    "x86_64": "a0b0734eb8053ceba7d076456bb642350805c95b0c4c38f402e65936c2cdcfb0",
    "arm64": "11c4ff4db8ce7a7876f7d30bec46d853e52b82cc702aa717b421a2602988112b",
}

# Android 11 and 13 use the builds packaged by Waydroid Helper. Other
# releases are pinned to the upstream Lite distribution on SourceForge.
_LITE = {
    (8, "arm64"): ("20261001", "0be1e108da1614d4feeba48773a5c38f8c6f6b491f86e252956b09f23a2b53c5"),
    (8, "x86_64"): ("20261001", "d91170215be86923bc491add406ff4074b2f3d7659d48325161f423cfdaccc39"),
    (9, "arm64"): ("20261001", "0d72b493dc28575db0302bc304fbdb5d85d489f80025942f4f7bbcd2c78526cb"),
    (9, "x86_64"): ("20261001", "51c27db6214195f823659469421c194604c90b5e06e97a55c00cae1a75f4814a"),
    (10, "arm64"): ("20261001", "380d0c347ed8033a7546176aa855967f640025b40a6d935cbf8dd06b390f9c6d"),
    (10, "x86_64"): ("20261001", "b07b0b16f9b66952d58dd87d3ae036a5daa3cdd36d81e04105db9c17cbd1b157"),
    (11, "arm64"): ("20250810", "e075a61ffc457bd74fd1449c3a1ebc6ec374bdbe7956ae628270af785b815cfd"),
    (11, "x86_64"): ("20250810", "d49612af6b44d17db7db45538356d6b10527c39db9e3df929dc95914833ca47b"),
    (12, "arm64"): ("20261204", "1b04376581c60e30ad556476e68b7fb6abe0294e114048fe444441c182998853"),
    (12, "x86_64"): ("20261205", "57b35ed76b3211d30b368f219ba7c271868bcd9be35983cc4695efd1508ecf6e"),
    (13, "arm64"): ("20250810", "c14b23028134a859e0987b81cf700a4b6c848ab0f1149ff384b4da9c4376ec22"),
    (13, "x86_64"): ("20250810", "75f6643d4ca10e1fe005fed4c3db54d174b2470442f4da006bd137ebfb94083a"),
    (14, "arm64"): ("20261204", "9cb2518544550c6688734a46d09f2ec527f5e588e55525d98e78f807b112a89c"),
    (14, "x86_64"): ("20261205", "f6f7fca70f18c19d0598df207e59b5d0338387c2929c228e0a93748078143341"),
    (15, "arm64"): ("20261204", "d2b00eef2200a693f0db1dd7474c422c29d8431efa8d2fb60b0d9c5e8dc97cfa"),
    (15, "x86_64"): ("20261204", "2d4a8bec3cc89445415206b51de383b352bdb78a7529bbf9c74b07c03566afb1"),
    (16, "arm64"): ("20261204", "fa5e60f9ff5c34c798ccde6a6a361c235455deb54bbc170f5bf16c92a289c756"),
    (16, "x86_64"): ("20261204", "9d4c96f3b6d9037b1e73d6ffdf03df9779a5c7df38acd7599de402c4a80d082f"),
}

_MIND = {
    (12, "arm64"): ("20240619", "b8c28e92f8434975c58747278db677050b481dc65232fd1d79374df3806f3d9b"),
    (12, "x86_64"): ("20240619", "2f0d7d0f2a5608fb96f8c9c8aad1d1e8f24e14607650622395a72d3f408735f9"),
    (13, "arm64"): ("20250913", "168aa3fc8d0c93b300fa4fac64732ccc4978c977183df4d9feca403c702389d6"),
    (13, "x86_64"): ("20250913", "71cf70e6358ecc4d536b9426e6e256d35d128741da48efab69ab6bf7544c6228"),
    (14, "arm64"): ("20250913", "359432cb5956a33e483ca32a5bc4d9194d2c021686a18bbbf02b9aa7042f2f59"),
    (14, "x86_64"): ("20250913", "c33af1cd0565ff80a82561f127dbaf3889e3779937afe7ccce7ee68cc00446a1"),
    (15, "arm64"): ("20250913", "ebff3f9b7d3b8ffa4bc557253b03db96318b1f1812b4b3a78aa799cf514e1ec3"),
    # The x86_64 Android 15 build bundles GmsCore 22.21.16, which crashes
    # repeatedly looking for the removed GSF gservices provider. Use LiteGapps.
}


def sources(major, arch):
    if major == 11:
        name = f"open_gapps-{arch}-11.0-pico-20220503.zip"
        yield "gapps", Source("Open GApps Pico", f"{_SF}/opengapps/{arch}/20220503/{name}", _OPEN[arch])

    if (major, arch) in _LITE:
        date, digest = _LITE[major, arch]
        version = "8.1" if major == 8 else f"{major}.0"
        basename = f"LiteGapps-{arch}-{version}-{date}"
        if major in (11, 13):
            url = f"https://github.com/ayasa520/litegapps/releases/download/{date}/{basename}-unofficial.zip"
        else:
            folder = f"{date[:4]}-{date[4:6]}-{date[6:]}"
            url = f"{_SF}/litegapps/litegapps/{arch}/{API[major]}/lite/{folder}/{basename}-official.zip"
        yield "litegapps", Source(f"LiteGapps · {date}", url, digest)

    if (major, arch) in _MIND:
        date, digest = _MIND[major, arch]
        owner = "ayasa520" if major >= 13 else "s1204IT"
        version = "12.1.0" if major == 12 else f"{major}.0.0"
        name = f"MindTheGapps-{version}-{arch}-{date}.zip"
        url = f"https://github.com/{owner}/MindTheGappsBuilder/releases/download/{date}/{name}"
        yield "mindthegapps", Source(f"MindTheGapps · {date}", url, digest)


def open_gapps_tar():
    if shutil.which("bsdtar"):
        return ["bsdtar"]
    if shutil.which("tar") and shutil.which("lzip"):
        return ["tar", "--lzip"]
    raise ValueError("Open GApps requires bsdtar or GNU tar with lzip")


def _open(archive, system):
    tar = open_gapps_tar()
    system.mkdir(parents=True)
    with TemporaryDirectory(prefix="redroid-open-") as tmp:
        package = Path(tmp) / "core.tar.lz"
        for name in archive.namelist():
            if not name.startswith("Core/") or not name.endswith(".tar.lz"):
                continue
            if name.startswith("Core/setupwizard"):
                continue
            # Each archive is <component>/{common,nodpi}/<system path>.
            extract_file(archive, name, package)
            subprocess.run(
                tar
                + ["-xf", str(package), "-C", str(system), "--strip-components=2", "--no-same-owner"],
                check=True,
            )


def _lite(archive, system, arch, major):
    prefix = f"{arch}/{API[major]}/system/"
    if "files/files.tar.xz" not in archive.namelist():
        raise ValueError(f"Missing LiteGapps payload in {archive.filename}")
    with (
        archive.open("files/files.tar.xz") as stream,
        tarfile.open(fileobj=stream, mode="r|xz") as files,
    ):
        for member in files:
            if not member.isfile() or not member.name.startswith(prefix):
                continue
            relative = Path(member.name[len(prefix) :])
            if not relative.parts or relative.is_absolute() or ".." in relative.parts:
                raise ValueError(f"Invalid LiteGapps member {member.name}")
            target = system / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with files.extractfile(member) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)


def install(kind, package, root, arch, major):
    system = root / "system"
    with ZipFile(package) as archive:
        if kind == "gapps":
            _open(archive, system)
        elif kind == "litegapps":
            _lite(archive, system, arch, major)
        else:
            extract_tree(archive, "system/", system)
            # ReDroid provisions the user itself. SetupWizard can crash even
            # when ro.setupwizard.mode is DISABLED (e.g. Android 12 Wi-Fi).
            wizard = system / "system_ext/priv-app/SetupWizard"
            if wizard.exists():
                shutil.rmtree(wizard)
            (system / "product/overlay/GmsSetupWizardOverlay.apk").unlink(missing_ok=True)

    apks = {path.name for path in system.rglob("*.apk")}
    if not {"GoogleServicesFramework.apk", "Phonesky.apk"} <= apks or not any(
        "GmsCore" in name for name in apks
    ):
        raise ValueError(f"Incomplete {kind} package for {arch} API {API[major]}")
