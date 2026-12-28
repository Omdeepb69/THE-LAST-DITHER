"""title.py  -  Before you wake.  And after."""
import math
import random

from panda3d.core import Vec3

from .state import State


class Scene:
    """The camera goes round a fire that somebody keeps relighting."""

    def __init__(self, g):
        self.g = g
        s = State.load()
        self.after = (s.ending if s else None)
        g.st = State()
        if s:
            g.st.flags = {k: v for k, v in s.flags.items() if k in ('brazier',) or k.startswith('stone')}
        g.st.flags['woke'] = 1
        g.load('valley')
        g.p.vmodel.root.hide()
        for f in list(g.foes):
            f.remove()
        g.foes.clear()
        for t in g.things:
            t.on = False
        from .gfx import Sprite
        self.sleeper = Sprite(g.r, 'img:assets/props/sitter.png', (2.4, g.lv.floor_at(2.4, 3.6, 99), 3.6), 1.6, tint=(1.1, 1.05, 1.0))
        self.man = Sprite(g.r, 'dir:assets/cartographer', (-3.0, g.lv.floor_at(-3, 4.2, 99), 4.2), 3.2, tint=(1.1, 1.1, 1.1))
        from .ui import Pic, text
        from pixel_ui import build_title
        self.t1 = Pic(.5, .5, 0, 100, sort=84, img=build_title('The Last Dither', 4, 3))
        self.t2 = Pic(.5, .5, 0, 62, sort=84, img=text({None: 'an eclipse, seen from close up', 'keep': 'it stays just as it is', 'pass': 'it took about as long as boiling an egg', 'remainder': 'seven, three, five, one'}[self.after], 'dim'))
        self.t = 0
        if self.after in ('pass', 'remainder'):
            from .finale import dawn
            dawn(g, 1.0 if self.after == 'pass' else .55)
        g.snd.ambience({'amb_wind': .4, 'fire_loop': .25})
        g.snd.music('title', 2)

    def update(self, dt):
        g = self.g
        self.t += dt
        a = math.sin(self.t * .05) * .5 + math.pi
        x, z = math.sin(a) * 9.5, 1.5 + math.cos(a) * 9.5
        y = g.lv.floor_at(x, z, 99) + 1.7
        c = g.camera
        c.setPos(x, y, z)
        c.setHpr(-math.degrees(math.atan2(-x, 1.5 - z)), 9, 0)
        c.fov = 72
        for t in g.things:
            t.update(dt)
        self.man.tick(dt)
        g.p.x, g.p.z = x, z
        g.lv.update(dt, x, z)
        g.area.update(dt)
        g.parts.update(dt)
        g.r.update(dt)

    def remove(self):
        self.t1.remove()
        self.t2.remove()
        self.sleeper.remove()
        self.man.remove()
        self.g.p.vmodel.root.show()


def scene(g):
    return Scene(g)


def begin(g, cont, again=False):
    g.ui.close_all()
    g.mode = 'title'

    def go():
        g.leave_title()
        g.mode = 'play'
        if cont:
            g.continue_game()
        else:
            old = State.load() if again else None
            g.new_game(old.again() if old else None)
            g.load('valley', 'start')
        from ursina import mouse
        mouse.locked = True
        g.save()
        g.fade(0, 1.6)
    g.snd.play('title_sting', .8)
    g.fade(1, 1.2, go)
