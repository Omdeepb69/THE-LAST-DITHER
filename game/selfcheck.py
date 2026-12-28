"""selfcheck.py  -  `--check FOLDER`: does this copy of the game work on this machine?
Opens a window, visits every place, listens to every kind of sound file, leaves pictures and check.txt in FOLDER
and exits with 0 if all is well.  The release workflow runs it on each build before anything is published.
"""
import os
import sys
import tempfile
import time
import traceback

AREAS = ('valley', 'halftone', 'drafting', 'under', 'overlit', 'count', 'pier')
FILES = dict(voice=500, music=18, sfx=90)


def prepare(folder):
    """Before the engine wakes: nothing here may touch a real save."""
    os.makedirs(folder, exist_ok=True)
    os.environ['DITHER_SAVE_DIR'] = tempfile.mkdtemp(prefix='dither_check_')
    if sys.platform == 'darwin':                         # build machines have no graphics card: allow Apple's software one
        from panda3d.core import loadPrcFileData
        loadPrcFileData('', 'framebuffer-hardware 0\nframebuffer-software 0\nnotify-level-cocoadisplay debug')


def run(g, folder):
    from panda3d.core import Filename, MovieAudio, PNMImage
    app = g.base
    g.settings['touchpad'] = False                       # leave the machine's own settings alone
    lines, bad = [], []

    def say(ok, words):
        lines.append(('ok    ' if ok else 'BAD   ') + words)
        if not ok:
            bad.append(words)
        with open(os.path.join(folder, 'check.txt'), 'w') as f:
            f.write('\n'.join(lines) + '\n')
        if sys.stdout:
            print(lines[-1], flush=True)

    def frames(n):
        for _ in range(n):
            app.taskMgr.step()

    def picture(name):
        im = PNMImage()
        app.win.getScreenshot(im)
        im.write(Filename.fromOsSpecific(os.path.join(folder, name + '.png')))
        # the middle of the picture, clear of the bars: black, or one flat colour, if the world did not draw
        x, y = im.getXSize(), im.getYSize()
        mid = PNMImage(x // 2, y // 3)
        mid.copySubImage(im, 0, 0, x // 4, y // 3)
        tones = {round(mid.getBright(i, j) * 20) for i in range(0, mid.getXSize(), 7) for j in range(0, mid.getYSize(), 7)}
        light = sum(mid.getAverageXel()) / 3
        return light > .004 and len(tones) > 2, f'{name:9}light {light:.3f}, {len(tones)} tones'

    try:
        gsg = app.win.getGsg()
        say(gsg.getDriverShaderVersionMajor() * 100 + gsg.getDriverShaderVersionMinor() >= 330,
            f'{sys.platform}, OpenGL {gsg.getDriverVersion()} on {gsg.getDriverRenderer()}')
        was = g.real
        frames(30)
        g.fade_v = g.fade_to = 0
        frames(5)
        say(g.real > was, 'the game is being updated')
        say(*picture('title'))
        g.ui.close_all()
        g.leave_title()
        g.new_game()
        for a in AREAS:
            t = time.time()
            g.st.flags.update({'woke': 1, 'seen_' + a: 1, 'met_carto': 1})
            g.load(a)
            g.queue.clear()
            g.mode = 'play'
            g.fade_v = g.fade_to = 0
            frames(12)
            ok, words = picture(a)
            say(ok, f'{words}   {time.time() - t:.1f} s')
        for kind, least in FILES.items():
            fs = [f for f in sorted(os.listdir(os.path.join('assets', kind))) if f.endswith(('.ogg', '.wav'))]
            say(len(fs) >= least, f'{len(fs)} files of {kind}')
            c = MovieAudio.get(Filename.fromOsSpecific(os.path.abspath(os.path.join('assets', kind, fs[0])))).open()
            say(bool(c) and c.length() > .02 and c.audioRate() > 8000, f'{kind} can be played')
        g.st.area = 'valley'
        g.st.save()
        say(type(g.st).load() is not None, 'saves and loads')
    except Exception:
        say(False, traceback.format_exc())
    say(not bad, 'ALL WELL' if not bad else f'{len(bad)} THINGS WRONG')
    if sys.stdout:
        sys.stdout.flush()
    os._exit(1 if bad else 0)
