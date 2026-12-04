"""Device features: sound effects, haptics, sharing and choosing a photo.

Android uses pyjnius (bundled with Kivy on Android); desktop gets simple fallbacks.
Everything fails soft: if a feature isn't available, the call does nothing or reports failure,
and the game keeps running.
"""
import glob
import os
import shutil
import time

from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.utils import platform

ANDROID = platform == "android"
SOUND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sounds")
SOUNDS = ("slide", "tap", "star1", "star2", "star3", "win", "coin", "lose", "hint")
PHOTO_SIZE = 720  # photos are center-cropped to a square of at most this many pixels (Android)
PHOTO_REQUEST = 4242


# ---------- sound ----------
class Sounds:
    def __init__(self):
        self.cache = {}
        for name in SOUNDS:
            path = os.path.join(SOUND_DIR, name + ".wav")
            try:
                self.cache[name] = SoundLoader.load(path) if os.path.exists(path) else None
            except Exception:
                self.cache[name] = None

    def play(self, name):
        snd = self.cache.get(name)
        if snd:
            try:
                snd.stop()  # restart if it's still playing (fast slides)
                snd.play()
            except Exception:
                self.cache[name] = None


# ---------- haptics ----------
_vib = {}  # lazily filled with the Android Vibrator; {"off": True} once it has failed


def vibrate(ms, strength=80):
    """Short vibration on Android (strength 1-255). Needs the VIBRATE permission."""
    if not ANDROID or _vib.get("off"):
        return
    try:
        from jnius import autoclass, cast
        if not _vib:
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            service = activity.getSystemService(autoclass("android.content.Context").VIBRATOR_SERVICE)
            _vib["vibrator"] = cast("android.os.Vibrator", service)
            _vib["effect"] = (autoclass("android.os.VibrationEffect")
                              if autoclass("android.os.Build$VERSION").SDK_INT >= 26 else None)
        if _vib["effect"]:
            _vib["vibrator"].vibrate(_vib["effect"].createOneShot(ms, max(1, min(255, strength))))
        else:
            _vib["vibrator"].vibrate(ms)
    except Exception:
        _vib.clear()
        _vib["off"] = True


# ---------- leaving the app ----------
def move_to_background():
    """Android: send the app to the background, like the home button. Returns False if that isn't possible."""
    if not ANDROID:
        return False
    try:
        from jnius import autoclass
        return bool(autoclass("org.kivy.android.PythonActivity").mActivity.moveTaskToBack(True))
    except Exception:
        return False


# ---------- sharing ----------
def share_text(text, title="Share"):
    """Open the Android share sheet; on desktop copy to the clipboard.

    Returns "shared", "copied" or None if neither worked.
    """
    if ANDROID:
        try:
            from jnius import autoclass, cast
            Intent = autoclass("android.content.Intent")
            String = autoclass("java.lang.String")
            intent = Intent(Intent.ACTION_SEND)
            intent.setType("text/plain")
            intent.putExtra(Intent.EXTRA_TEXT, cast("java.lang.CharSequence", String(text)))
            chooser = Intent.createChooser(intent, cast("java.lang.CharSequence", String(title)))
            autoclass("org.kivy.android.PythonActivity").mActivity.startActivity(chooser)
            return "shared"
        except Exception:
            pass
    try:
        from kivy.core.clipboard import Clipboard
        Clipboard.copy(text)
        return "copied"
    except Exception:
        return None


# ---------- photos ----------
def new_photo_path(folder, ext):
    return os.path.join(folder, f"photo-{int(time.time() * 1000)}{ext}")


def remove_photos(folder, keep):
    """Delete saved photos other than `keep` (a file name)."""
    for path in glob.glob(os.path.join(folder, "photo-*")):
        if os.path.basename(path) != keep:
            try:
                os.remove(path)
            except OSError:
                pass


def pick_photo(folder, done):
    """Let the player choose a photo and copy it into `folder`.

    Calls done(path, failed) on the Kivy thread: path is None if cancelled or failed.
    """
    try:
        (_pick_android if ANDROID else _pick_desktop)(folder, done)
    except Exception:
        Clock.schedule_once(lambda dt: done(None, True))


def _pick_desktop(folder, done):
    import tkinter
    from tkinter import filedialog
    root = tkinter.Tk()
    root.withdraw()
    try:
        src = filedialog.askopenfilename(title="Choose a photo",
                                         filetypes=[("Photos", "*.jpg *.jpeg *.png"), ("All files", "*.*")])
    finally:
        root.destroy()
    path, failed = None, False
    if src:
        try:
            path = new_photo_path(folder, os.path.splitext(src)[1].lower() or ".jpg")
            shutil.copyfile(src, path)
        except OSError:
            path, failed = None, True
    Clock.schedule_once(lambda dt: done(path, failed))


def _pick_android(folder, done):
    from android import activity  # python-for-android module
    from jnius import autoclass
    Intent = autoclass("android.content.Intent")
    act = autoclass("org.kivy.android.PythonActivity").mActivity

    def on_result(request, result, data):
        if request != PHOTO_REQUEST:
            return
        activity.unbind(on_activity_result=on_result)
        path, failed = None, False
        if result == -1 and data is not None and data.getData() is not None:  # -1 = Activity.RESULT_OK
            try:
                path = _save_android_photo(act, data.getData(), folder)
            except Exception:
                path, failed = None, True
        # This runs on the Android UI thread; hand the result to the Kivy thread.
        Clock.schedule_once(lambda dt: done(path, failed))

    activity.bind(on_activity_result=on_result)
    intent = Intent(Intent.ACTION_GET_CONTENT)
    intent.setType("image/*")
    intent.addCategory(Intent.CATEGORY_OPENABLE)
    act.startActivityForResult(intent, PHOTO_REQUEST)


def _save_android_photo(act, uri, folder):
    """Decode, rotate (EXIF), center-crop and shrink the photo, then save it as a JPEG."""
    from jnius import autoclass
    BitmapFactory = autoclass("android.graphics.BitmapFactory")
    Options = autoclass("android.graphics.BitmapFactory$Options")
    Bitmap = autoclass("android.graphics.Bitmap")
    CompressFormat = autoclass("android.graphics.Bitmap$CompressFormat")
    Matrix = autoclass("android.graphics.Matrix")
    ExifInterface = autoclass("android.media.ExifInterface")
    FileOutputStream = autoclass("java.io.FileOutputStream")
    resolver = act.getContentResolver()

    def read(fn):
        stream = resolver.openInputStream(uri)
        try:
            return fn(stream)
        finally:
            stream.close()

    bounds = Options()
    bounds.inJustDecodeBounds = True
    read(lambda s: BitmapFactory.decodeStream(s, None, bounds))
    sample = 1
    while min(bounds.outWidth, bounds.outHeight) // (sample * 2) >= PHOTO_SIZE:
        sample *= 2
    opts = Options()
    opts.inSampleSize = sample
    bmp = read(lambda s: BitmapFactory.decodeStream(s, None, opts))
    if bmp is None:
        raise ValueError("not an image")
    orientation = read(lambda s: ExifInterface(s).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1))
    side = min(bmp.getWidth(), bmp.getHeight())
    matrix = Matrix()
    matrix.postRotate(float({3: 180, 6: 90, 8: 270}.get(orientation, 0)))
    scale = min(1.0, PHOTO_SIZE / side)
    matrix.postScale(scale, scale)
    out = Bitmap.createBitmap(bmp, (bmp.getWidth() - side) // 2, (bmp.getHeight() - side) // 2,
                              side, side, matrix, True)
    path = new_photo_path(folder, ".jpg")
    stream = FileOutputStream(path)
    try:
        out.compress(CompressFormat.JPEG, 90, stream)
    finally:
        stream.close()
    return path
