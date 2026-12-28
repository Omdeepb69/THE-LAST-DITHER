# PyInstaller recipe.   pyinstaller packaging/the-last-dither.spec     ->  dist/
import os
import sys

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.dirname(SPECPATH)
NAME = 'TheLastDither'
VERSION = os.environ.get('GAME_VERSION', '0.0.0').lstrip('v')

datas, binaries, hidden = [(os.path.join(ROOT, 'assets'), 'assets')], [], []
for pkg in ('ursina', 'panda3d'):                       # both look for their own files at run time
    d, b, h = collect_all(pkg)
    datas, binaries, hidden = datas + d, binaries + b, hidden + h
# places are loaded by name, so nothing would notice they are needed
hidden += ['game.areas.' + f[:-3] for f in os.listdir(os.path.join(ROOT, 'game', 'areas')) if f.endswith('.py') and f != '__init__.py']

a = Analysis([os.path.join(ROOT, 'main.py')], pathex=[ROOT], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=['tkinter', 'matplotlib', 'IPython', 'pytest'])
if sys.platform.startswith('linux'):
    # an old C++ library next to the game stops a newer computer's graphics driver from loading
    a.binaries = [b for b in a.binaries if not os.path.basename(b[0]).startswith(('libstdc++', 'libgcc_s'))]

icon = os.path.join(SPECPATH, 'icon.png')
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name=NAME, console=False, upx=False,
          icon=None if sys.platform.startswith('linux') else icon)
coll = COLLECT(exe, a.binaries, a.datas, name=NAME, upx=False)
if sys.platform == 'darwin':
    BUNDLE(coll, name='The Last Dither.app', icon=icon, bundle_identifier='com.omdeepb69.thelastdither', version=VERSION,
           info_plist={'CFBundleDisplayName': 'The Last Dither', 'NSHighResolutionCapable': False,
                       'LSApplicationCategoryType': 'public.app-category.action-games'})
