"""Run the Android build one phase at a time, so a failing CI step points at one part of the build.

    python tools/ci_build.py tools     # install the Android SDK, NDK and python-for-android
    python tools/ci_build.py libs      # compile Python, Kivy and the native libraries (python-for-android)
    python tools/ci_build.py debug     # package the debug APK with Gradle
    python tools/ci_build.py release   # package the signed release AAB (needs the P4A_RELEASE_* env vars)

Set BUILD_ARCHS (e.g. "arm64-v8a") to override android.archs from buildozer.spec; CI builds debug APKs for
arm64 only, which halves compile time, while release builds keep every arch from the spec.

The phases are exactly what `buildozer android debug` / `release` do internally, in the same order
(Buildozer.prepare_for_build, then Buildozer.build). Each phase repeats the earlier ones' checks, which are
quick because their work is already done.
"""
import os
import sys

from buildozer import Buildozer
from buildozer.exceptions import BuildozerCommandException, BuildozerException

PHASES = ("tools", "libs", "debug", "release")


def run(phase):
    b = Buildozer()
    archs = os.environ.get("BUILD_ARCHS", "").strip()
    if archs and archs != "spec":
        b.config.set("app", "android.archs", archs)  # read when the Android target is created, just below
    b.set_target("android")
    target = b.target
    b.logger.info(f"=== Phase: {phase} ===")
    target.check_requirements()
    target.install_platform()  # SDK, NDK, build tools and python-for-android
    if phase == "tools":
        return
    b.check_application_requirements()
    b.check_garden_requirements()
    target.compile_platform()  # python-for-android builds every recipe for every arch
    if phase == "libs":
        return
    b._build_prepared = True  # what prepare_for_build sets after the steps above
    target.build_mode = phase
    b.build()  # copies the app, then Gradle packages the APK/AAB


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in PHASES:
        sys.exit(f"usage: ci_build.py {'|'.join(PHASES)}")
    try:
        run(sys.argv[1])
    except BuildozerCommandException:
        sys.exit(1)  # the log already shows the failed command
    except BuildozerException as error:
        print(f"Buildozer error: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
