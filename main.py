"""The Last Dither.   python main.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

from panda3d.core import loadPrcFileData   # noqa: E402

loadPrcFileData('', 'window-title The Last Dither\nsync-video 1\nmulti-samples 0\naudio-library-name p3openal_audio\nmodel-cache-dir\ngl-coordinate-system default\n')

from ursina import Ursina, application, mouse, window   # noqa: E402

app = Ursina(title='The Last Dither', borderless=False, development_mode=False, editor_ui_enabled=False, fullscreen='--window' not in sys.argv)
window.exit_button.visible = window.exit_button.enabled = False
window.fps_counter.enabled = False
window.cog_button.enabled = False if hasattr(window, 'cog_button') else None
try:
    window.collider_counter.enabled = window.entity_counter.enabled = False
except AttributeError:
    pass
application.hotkeys = {}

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
    app.run()
