"""touchpad.py  -  Laptops switch the touchpad off while a key is held ("disable while typing"), which means
you could not run and look around at once.  On GNOME this asks for it to stay on while the game has the
window, and puts the setting back the way it was on the way out.  Options -> 'Touchpad while running'.
"""
import atexit
import os
import shutil
import subprocess

from .state import SAVE_DIR

KEY = ('org.gnome.desktop.peripherals.touchpad', 'disable-while-typing')
# a packaged game carries its own libraries; the system's programs must not be made to use them
ENV = {k: v for k, v in os.environ.items() if k != 'LD_LIBRARY_PATH'}
if 'LD_LIBRARY_PATH_ORIG' in ENV:
    ENV['LD_LIBRARY_PATH'] = ENV['LD_LIBRARY_PATH_ORIG']
MARK = os.path.join(SAVE_DIR, 'touchpad_was_on')      # left behind only if the game was killed


def _run(*a):
    try:
        r = subprocess.run(['gsettings', *a], capture_output=True, text=True, timeout=2, env=ENV)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


class Touchpad:
    def __init__(self, settings):
        self.s = settings
        self.held, self.watcher = False, None
        self.can = bool(shutil.which('gsettings'))
        if self.can and os.path.exists(MARK):
            self.held = True
            self.release()
        self.can = self.can and _run('get', *KEY) == 'true'
        atexit.register(self.release)

    def hold(self):
        if self.can and not self.held:
            os.makedirs(SAVE_DIR, exist_ok=True)
            open(MARK, 'w').close()
            self.held = True
            _run('set', *KEY, 'false')
            self.watch()

    def watch(self):
        """If the game is killed or crashes it cannot tidy up, so a small process waits for that and does it."""
        if self.watcher and self.watcher.poll() is None:
            return
        sh = 'while kill -0 "$1" 2>/dev/null; do sleep 1; done; [ -f "$2" ] && gsettings set "$3" "$4" true && rm -f "$2"'
        try:
            self.watcher = subprocess.Popen(['sh', '-c', sh, 'touchpad', str(os.getpid()), MARK, *KEY], start_new_session=True, env=ENV,
                                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.watcher = None

    def release(self):
        if self.held:
            _run('set', *KEY, 'true')
            self.held = False
            if os.path.exists(MARK):
                os.remove(MARK)

    def update(self, focused):
        if self.can or self.held:
            if focused and self.s.get('touchpad', True):
                self.hold()
            else:
                self.release()
