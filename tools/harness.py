"""harness.py  -  Runs the game without a window, by the clock, for tests and screenshots."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.argv[0] = os.path.join(ROOT, 'main.py')
os.environ.setdefault('DITHER_MUTE', '1')
if 'DITHER_SAVE_DIR' not in os.environ:
    _tmp = tempfile.TemporaryDirectory(prefix='dither_test_')          # never touches the real save; gone when we are
    os.environ['DITHER_SAVE_DIR'] = _tmp.name
from panda3d.core import loadPrcFileData   # noqa: E402

W, H = int(os.environ.get('W', 1280)), int(os.environ.get('H', 720))
loadPrcFileData('', f'window-type offscreen\nsync-video 0\nwin-size {W} {H}\naudio-library-name null\nnotify-level-ursina error')
from ursina import Ursina, application, window   # noqa: E402

app = Ursina(window_type='offscreen', size=(W, H), development_mode=False, editor_ui_enabled=False)
application.hotkeys = {}
from ursina import camera   # noqa: E402
camera.ui_lens.setFilmSize(camera.ui_size * .5 * W / H, camera.ui_size * .5)
from ursina import mouse   # noqa: E402
type(mouse).locked = property(lambda s: False, lambda s, v: None)
type(mouse).x = property(lambda s: 0.0, lambda s, v: None)                 # there is no pointer without a window
type(mouse).y = property(lambda s: 0.0, lambda s, v: None)
from game.core import Game   # noqa: E402

g = Game(app)
g.brisk = 'CINE' not in os.environ            # scenes run, but nobody waits for them
DT = 1 / 60


def step(n=1, dt=DT, draw=False, each=None):
    """Advance n frames.  draw=False skips the GPU."""
    for _ in range(n):
        g.update(dt)
        if each:
            each()
        if draw:
            app.graphicsEngine.renderFrame()


def shot(path):
    step(1, 1e-4)
    app.graphicsEngine.renderFrame()
    app.graphicsEngine.renderFrame()
    app.win.saveScreenshot(path)


def start(area='valley', spawn='start', **st):
    g.new_game()
    g.st.weapons['doomstring'] = 0                        # (in the game Oshemi has it)
    g.st.slots[1] = 'doomstring'
    for k, v in st.items():
        setattr(g.st, k, v)
    g.load(area, spawn)
    g.mode = 'play'
    g.fade_v = g.fade_to = 0
