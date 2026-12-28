"""The Last Dither.   python main.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.abspath(sys.argv[sys.argv.index('--check') + 1]) if '--check' in sys.argv[:-1] else None      # see game/selfcheck.py
sys.argv[0] = os.path.abspath(sys.argv[0])       # the engine looks beside it later, when we have moved
os.chdir(HERE)

from panda3d.core import loadPrcFileData   # noqa: E402

loadPrcFileData('', 'window-title The Last Dither\nsync-video 1\nmulti-samples 0\naudio-library-name p3openal_audio\nmodel-cache-dir\ngl-coordinate-system default\n')

if sys.platform == 'darwin':              # a Mac only runs shaders this new if it is asked for a core context
    loadPrcFileData('', 'gl-version 3 2')
if CHECK:
    from game import selfcheck
    selfcheck.prepare(CHECK)

from ursina import Ursina, application, mouse, window   # noqa: E402

app = Ursina(title='The Last Dither', icon='assets/icon.ico', borderless=False, development_mode=False, editor_ui_enabled=False, fullscreen=not CHECK and '--window' not in sys.argv)
window.exit_button.visible = window.exit_button.enabled = False
window.fps_counter.enabled = False
window.cog_button.enabled = False if hasattr(window, 'cog_button') else None
try:
    window.collider_counter.enabled = window.entity_counter.enabled = False
except AttributeError:
    pass
application.hotkeys = {}

gsg = app.win.getGsg()
if not CHECK and (gsg.getDriverShaderVersionMajor(), gsg.getDriverShaderVersionMinor()) < (3, 30):
    words = 'The Last Dither needs a graphics driver with OpenGL 3.3.\n\nUpdating the driver from the maker of your graphics card usually helps.'
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, words, 'The Last Dither', 0x10)
    sys.exit(words)

from ursina import time as _time   # noqa: E402

from game.core import Game   # noqa: E402

from game.touchpad import Touchpad   # noqa: E402

game = Game(app)
pad = Touchpad(game.settings)
game.to_title()


def update():
    game.update(_time.dt)
    pad.update(app.win.getProperties().getForeground())


def input(key):
    game.input(key)


if __name__ == '__main__':
    if CHECK:
        selfcheck.run(game, CHECK)
    app.run()
