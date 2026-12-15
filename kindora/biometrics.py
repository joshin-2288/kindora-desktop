"""Touch ID and Face ID on macOS.

`LocalAuthentication` asks the operating system to check the person in front of
the screen. The app never sees the fingerprint or the face, only whether the
check passed. On a Mac without a sensor, or on any other operating system, the
functions say so and the passcode is used instead.

The framework is loaded through PyObjC's bridge support rather than a Python
package, so there is nothing extra to install.
"""
from __future__ import annotations

import sys
import threading

# LAPolicyDeviceOwnerAuthentication: biometrics when enrolled, otherwise the
# account password. The system decides, which is what "password or fingerprint"
# means on a Mac.
_POLICY = 2

# LABiometryType values.
_NAMES = {0: "none", 1: "Touch ID", 2: "Face ID", 3: "Optic ID", 4: "Optic ID"}


def _context():
    """An LAContext, or None when this machine cannot offer one."""
    if sys.platform != "darwin":
        return None
    try:
        import objc

        namespace: dict = {}
        objc.loadBundle(
            "LocalAuthentication",
            namespace,
            bundle_path="/System/Library/Frameworks/LocalAuthentication.framework",
        )
        context = namespace["LAContext"].alloc().init()
        return context
    except Exception:
        return None


def available() -> bool:
    """True when the system can run a Touch ID / Face ID / password check."""
    context = _context()
    if context is None:
        return False
    try:
        return bool(context.canEvaluatePolicy_error_(_POLICY, None))
    except Exception:
        return False


def kind() -> str:
    """Which check the system would use: "Touch ID", "Face ID" or "none"."""
    context = _context()
    if context is None:
        return "none"
    try:
        return _NAMES.get(int(context.biometryType()), "none")
    except Exception:
        return "none"


def label() -> str:
    """A short name for the check, for buttons and hints."""
    name = kind()
    return name if name != "none" else "password"


def verify(reason: str = "Unlock Kindora") -> bool:
    """Ask the system to check who is here. Blocks until it answers.

    Returns False on a cancel, a failure, or a machine that cannot ask.
    """
    context = _context()
    if context is None:
        return False
    done = threading.Event()
    answer = {"ok": False}

    def reply(success, error) -> None:  # noqa: ANN001 - ObjC callback
        answer["ok"] = bool(success)
        done.set()

    try:
        context.evaluatePolicy_localizedReason_reply_(_POLICY, str(reason), reply)
    except Exception:
        return False
    # The reply arrives on a queue the run loop feeds, so pump while waiting.
    try:
        from Foundation import NSDate, NSDefaultRunLoopMode, NSRunLoop

        deadline = NSDate.dateWithTimeIntervalSinceNow_(120.0)
        while not done.is_set() and NSDate.date().compare_(deadline) < 0:
            NSRunLoop.currentRunLoop().runMode_beforeDate_(
                NSDefaultRunLoopMode, NSDate.dateWithTimeIntervalSinceNow_(0.05)
            )
    except Exception:
        done.wait(120)
    return answer["ok"]
