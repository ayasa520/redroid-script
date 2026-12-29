"""Native bridges and vendor DRM packages for the official ReDroid images."""

from zipfile import ZipFile

from stuff.general import Source, extract_file, extract_tree


def github(label, repo, revision, sha256):
    return Source(label, f"https://github.com/{repo}/archive/{revision}.zip", sha256)


_NDK_REPO = "supremegamers/vendor_google_proprietary_ndk_translation-prebuilt"
_GUYBRUSH = github(
    "NDK · Guybrush R119",
    _NDK_REPO,
    "0c6b0aad45498bbdb22eb1311b145d08ff4ce1fc",
    "6733a22db198acccead8b41074e51751c9d4831039cb0df6c6309a6dc92b3196",
)
_ZORK = github(
    "NDK · Zork R136",
    _NDK_REPO,
    "68734c52556d3d7a6db34c603dd9276915c29f2f",
    "a142d1586c9eafb5edf62277110f2128bc03066179a6783bcaa33ee322e1cbd0",
)
# Guybrush can crash in AppProcessPostInit on Android 12 even after JNI returns.
NDK = {11: _GUYBRUSH, 12: _ZORK, 13: _ZORK, 14: _ZORK, 15: _ZORK, 16: _ZORK}

_HOUDINI_REPO = "rote66/vendor_intel_proprietary_houdini"
_LEGACY = github(
    "Houdini · ARM32",
    _HOUDINI_REPO,
    "46682f423b8497db3f96222f2669d770eff764c3",
    "15c3cdebbdf4d597ae52a7b5e296eaf01f6518dee06727b68fcbb01f812c3a78",
)
_HPE = github(
    "Houdini · HPE 14",
    _HOUDINI_REPO,
    "0c149b1e14d7bfd4b2af261afc6f2e80517dbd98",
    "41dd445b489549692a2b874b31f0c6b7c5c94547d7c9eca467b8f5794a78706e",
)
HOUDINI = {8: _LEGACY, 9: _LEGACY, 11: _HPE, 12: _HPE, 13: _HPE, 14: _HPE}
LINKER_CONFIG = github(
    "Houdini linker configuration",
    "rote66/redroid_libhoudini_hack",
    "a2194c5e294cbbfdfe87e51eb9eddb4c3621d8c3",
    "5c904d6db5e15adc37ffadde5f21437ccabf86c1e94a3a0e4f77371a90776983",
)

_WIDEVINE_REPO = "supremegamers/vendor_google_proprietary_widevine-prebuilt"
WIDEVINE = {
    ("x86_64", 11): github(
        "Widevine L3 · Hatch R107",
        _WIDEVINE_REPO,
        "48d1076a570837be6cdce8252d5d143363e37cc1",
        "2ba056f1778c9c2ae26efaf8098e6339d6922d7f35c2bf5eedbeaa2408184e56",
    ),
    ("arm64", 11): github(
        "Widevine L3",
        _WIDEVINE_REPO,
        "a1a19361d36311bee042da8cf4ced798d2c76d98",
        "177ef5bc164ddd19e9959ca84524cb8bde57112cf1ea0f7ccbf9adf56cca5070",
    ),
    ("x86_64", 12): github(
        "Widevine L3",
        _WIDEVINE_REPO,
        "3bba8b6e9dd5ffad5b861310433f7e397e9366e8",
        "f34282c4488a9c9519a1df13f7e18a99a77e25d9c4299809ec538f63c924325b",
    ),
    ("x86_64", 13): github(
        "Widevine L3 · Nissa R130",
        _WIDEVINE_REPO,
        "679552343d8b2e8d7a19b6df61c7a03963d0c75b",
        "ba7b0ceb9152df3b00f0a5893a52fe954edcbd8b95693c0e65105a34f4c519c2",
    ),
}


def install_prebuilts(package, target):
    with ZipFile(package) as archive:
        folder = archive.namelist()[0].split("/")[0]
        extract_tree(archive, f"{folder}/prebuilts/", target)


# ReDroid's own ndk_translation.rc already registers the files under
# /system/etc/binfmt_misc. Houdini supplies replacements at those same paths.
# Apply linker changes after APEX activation in a separate init script.
_LINKER_RC = """on post-fs-data
    exec -- /system/bin/sh -c "/system/bin/patch /linkerconfig/ld.config.txt < /system/etc/ld_config.patch"
    exec -- /system/bin/sh -c "/system/bin/patch /linkerconfig/com.android.media.swcodec/ld.config.txt < /system/etc/ld_config_swcodec.patch"
"""


def install_houdini(package, config, root, android):
    system = root / "system"
    install_prebuilts(package, system)
    if not config:
        return
    etc = system / "etc"
    with ZipFile(config) as archive:
        folder = archive.namelist()[0].split("/")[0]
        prefix = f"{folder}/{android}/etc/"
        if android == "9.0.0":
            extract_tree(archive, prefix, etc)
            return
        for name in ("ld_config.patch", "ld_config_swcodec.patch"):
            extract_file(archive, prefix + name, etc / name)
    (etc / "init").mkdir(exist_ok=True)
    (etc / "init/houdini.rc").write_text(_LINKER_RC)


def install_widevine(package, root, arch, major):
    vendor = root / "vendor"
    install_prebuilts(package, vendor)
    if arch == "x86_64" and major in (11, 13):
        for lib in ("lib", "lib64"):
            directory = vendor / lib
            directory.mkdir(exist_ok=True)
            (directory / "libprotobuf-cpp-lite.so").symlink_to("libprotobuf-cpp-lite-3.9.1.so")
