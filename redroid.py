#!/usr/bin/env python3
"""Build a customized ReDroid image with Docker or Podman."""

import argparse
import os
import subprocess
import sys
from http.client import HTTPException
from lzma import LZMAError
from tarfile import TarError
from zipfile import BadZipFile

from tools.build import ENGINES, OPTIONS, VERSIONS, Plan, available, build
from tools.helper import host


def android_version(value):
    base, separator, variant = value.partition("_")
    if base == "8.1":
        base = "8.1.0"
    elif base.isdigit():
        base += ".0.0"
    version = base + separator + variant
    if version not in VERSIONS:
        raise argparse.ArgumentTypeError(f"Unknown Android version {value}. See --list.")
    return version


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Build a ReDroid image. Run python3 redroid.py in a terminal to open the menu.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "-a",
        "--android-version",
        dest="android",
        type=android_version,
        default="11.0.0",
        help="Android version, e.g. 11, 13.0.0 or 12.0.0_64only",
    )
    parser.add_argument("-c", "--container", choices=ENGINES, default="docker", help="Build engine")
    parser.add_argument("-t", "--tag", default="", help="Override the generated image name and tag")
    parser.add_argument("--interactive", action="store_true", help="Open the menu with these choices")
    parser.add_argument("--lang", choices=("en", "zh"), help="Open the menu in English or Chinese")
    parser.add_argument("--list", action="store_true", help="List choices for this host")
    parser.add_argument("--dry-run", action="store_true", help="Preview the build plan offline")
    parser.add_argument(
        "--no-download-cache",
        action="store_true",
        help="Remove this build's temporary downloads when it ends",
    )
    group = parser.add_argument_group("components")
    for key, (name, *flags) in OPTIONS.items():
        group.add_argument(*flags, dest="selected", action="append_const", const=key, help=name)
    return parser.parse_args(argv)


def list_choices(arch):
    columns = {key: "NDK" if key == "ndk" else option[0] for key, option in OPTIONS.items()}
    print(f"ReDroid · {arch}\n")
    print(f"{'Android':<14} " + " ".join(columns.values()))
    for version in VERSIONS:
        packages = available(version, arch)
        cells = [("✓" if key in packages else "·").center(len(name)) for key, name in columns.items()]
        print(f"{version:<14} " + " ".join(cells).rstrip())
    print("\nSee --help for flags.")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    args = parse_args(argv)
    try:
        arch = host()
        if args.list:
            list_choices(arch)
            return 0

        plan = Plan(
            args.android,
            arch,
            args.container,
            frozenset(args.selected or ()),
            args.tag,
            no_download_cache=args.no_download_cache,
        )
        plan.validate()
        locale = os.getenv("LC_ALL") or os.getenv("LC_MESSAGES") or os.getenv("LANG", "")
        language = args.lang or ("zh" if locale.startswith("zh") else "en")
        terminal = sys.stdin.isatty() and sys.stdout.isatty()
        if args.interactive or args.lang or (terminal and not argv):
            if not terminal:
                raise ValueError("Interactive mode needs a terminal. Use --list or --dry-run instead.")
            from tools.menu import choose

            plan = choose(plan, language, args.dry_run)
            if plan is None:
                return 0

        print(f"\n{plan.command()}\n", flush=True)
        if args.dry_run:
            packages = available(plan.android, plan.arch)
            for key in plan.components:
                print(f"  {packages[key].label}")
            if plan.components:
                print()
            print(plan.dockerfile())
            print(f"Image  {plan.image}")
        else:
            build(plan)
            print(f"\nSuccessfully built {plan.image}")
        print(f"\n{plan.run_command()}\n")
        return 0
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
    except subprocess.CalledProcessError as error:
        print(f"Error: {error.cmd[0]} exited with status {error.returncode}.", file=sys.stderr)
        return error.returncode if error.returncode > 0 else 1
    except (ValueError, OSError, HTTPException, BadZipFile, TarError, LZMAError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
