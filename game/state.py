"""state.py  -  Everything the game remembers, and the arsenal it remembers it about."""
import json
import os

SAVE_DIR = os.environ.get('DITHER_SAVE_DIR') or os.path.join(os.path.expanduser('~'), '.local', 'share', 'the-last-dither')
SETTINGS_DEF = dict(sens=1.0, volume=.8, music=.7, invert_y=False, shake=1.0, bright=1.0, fov=90, voice=.95, gentle=False, touchpad=True, assist=True)


def S(path, wind, act, rec, dmg, post, stam, reach, arc, step=1.5):
    return dict(path=path, wind=wind, act=act, rec=rec, dmg=dmg, post=post, stam=stam, reach=reach, arc=arc, step=step)


# dmg / post are multipliers of the weapon's own power
WEAPONS = {
    'doomstring': dict(name='Doomstring', kind='bow', power=30, desc='A bow strung with a captured scream. Hold J or the right button to draw, let go to loose.',
                       art='Full Voice', art_desc='An arrow that passes through everyone in its way.', art_cost=45, trait='Drawn long, it hits twice as hard.',
                       lights=[S('bash', .16, .1, .3, .35, 1.2, 12, 2.4, 60)], heavy=S('bash', .3, .1, .4, .5, 2, 18, 2.6, 60)),
    'straightedge': dict(name='The Straightedge', power=23, desc='A draughtsman\'s steel rule, ground down to a sword. The marks along it go from nought to fifteen.',
                         art='Rule a Line', art_desc='One long cut, straight through whoever is standing on the line.', art_cost=30, trait='A true sword. Turning a blow sharpens the next cut.',
                         lights=[S('slashR', .13, .12, .24, 1, 1, 14, 3.4, 105), S('slashL', .12, .12, .24, 1, 1, 14, 3.4, 105), S('slashR', .12, .12, .26, 1.1, 1.1, 14, 3.4, 105), S('thrust', .18, .1, .36, 1.6, 1.5, 18, 3.9, 40, 2.5)],
                         heavy=S('over', .46, .14, .46, 2.2, 2.4, 28, 3.7, 70, 2)),
    'crook': dict(name="Lamplighter's Crook", power=22, desc='For reaching lamps that hang too high. It reaches other things too.',
                  art='Gather', art_desc='Hooks whoever is ahead and drags them to your feet, off balance.', art_cost=30, trait='Even in everything.',
                  lights=[S('slashR', .16, .12, .26, 1, 1, 14, 3.3, 95), S('slashL', .14, .12, .26, 1, 1, 14, 3.3, 95), S('over', .22, .12, .38, 1.45, 1.5, 18, 3.5, 60)],
                  heavy=S('over', .5, .14, .5, 2.1, 2.6, 28, 3.7, 70, 2.5)),
    'trimmer': dict(name='Wicktrimmers', power=15, desc='Oshemi used them to cut the black from a wick. Two quick mouths.',
                    art='Snip', art_desc='You are past them before they feel it. Cuts twice as deep from behind.', art_cost=25, trait='Doubles its bite against backs and the broken.',
                    lights=[S('slashR', .09, .08, .14, 1, .7, 8, 2.5, 80), S('slashL', .08, .08, .14, 1, .7, 8, 2.5, 80), S('thrust', .09, .08, .16, 1.1, .8, 9, 2.8, 50, 2), S('slashR', .08, .08, .16, 1.1, .8, 9, 2.5, 90), S('thrust', .12, .1, .3, 1.8, 1.2, 12, 3.0, 55, 3)],
                    heavy=S('thrust', .32, .1, .34, 2.9, 1.8, 20, 3.2, 50, 4)),
    'clapper': dict(name='Temple Clapper', power=40, desc="The Doorward's bell, with the tongue still in it.",
                    art='Toll', art_desc='Rings the ground. Everything near you loses its footing.', art_cost=40, trait='Breaks a stance faster than anything else you can lift.',
                    lights=[S('slashR', .38, .14, .46, 1, 1.5, 25, 3.5, 110), S('over', .46, .14, .56, 1.4, 2.0, 30, 3.5, 60)],
                    heavy=S('over', .85, .16, .7, 2.3, 3.4, 42, 3.9, 80, 2)),
    'needle': dict(name='Drafting Needle', power=19, desc='One leg of a pair of dividers. It has only ever measured.',
                   art='Plot', art_desc='Three points on a line, faster than the line.', art_cost=35, trait='Turned blows leave them open for longer.',
                   lights=[S('thrust', .15, .1, .2, 1, .9, 12, 4.3, 26, 1.5), S('thrust', .13, .1, .22, 1.05, .9, 12, 4.3, 26, 1.5), S('slashL', .16, .12, .3, 1.2, 1.1, 14, 3.8, 90)],
                   heavy=S('thrust', .42, .12, .42, 2.7, 2.0, 26, 5.2, 28, 6)),
    'halfmoon': dict(name='Half-Moon', power=25, desc='Halftone cut its rice and its citizens with the same blade. One edge is lit. One is not.',
                     art='Turn the Blade', art_desc='A full circle with the dark edge. Drinks light from whoever it opens.', art_cost=40, trait='Every second cut is with the dark edge, and gives a little light back.',
                     lights=[S('slashR', .2, .13, .24, 1, 1.1, 16, 3.4, 130), S('slashL', .18, .13, .24, 1, 1.1, 16, 3.4, 130), S('slashR', .2, .13, .36, 1.4, 1.3, 19, 3.5, 150)],
                     heavy=S('spin', .45, .2, .45, 2.0, 2.2, 32, 3.7, 360, 1)),
    'corona': dict(name='Corona', power=21, desc='A ring of light somebody was still wearing.',
                   art='Halo', art_desc='The ring circles you and cuts whatever comes close.', art_cost=45, trait='Thrown. It cuts going out and coming back.', thrown=True,
                   lights=[S('throw', .18, .1, .3, 1, .9, 16, 13, 20)], heavy=S('throw', .4, .1, .4, 1.8, 1.6, 26, 20, 20)),
    'minutes': dict(name='Seven Minutes', power=30, desc='The minute hand of the Count. It has been waiting for the fourth minute to end.',
                    art='Hold the Minute', art_desc='Everyone but you stops, briefly, where they are.', art_cost=60, trait='Each cut that lands makes the next one worse, seven times.',
                    lights=[S('slashR', .3, .14, .34, 1, 1.3, 20, 3.9, 110), S('slashL', .26, .14, .34, 1.05, 1.3, 20, 3.9, 110), S('over', .36, .14, .5, 1.6, 1.9, 26, 4.1, 65)],
                    heavy=S('spin', .62, .2, .6, 2.3, 2.8, 36, 4.1, 360, 2)),
}
WEAPON_ORDER = list(WEAPONS)
# the number key for each, the same from the first hour to the last
WEAPON_KEYS = ['straightedge', 'doomstring', 'trimmer', 'crook', 'clapper', 'halfmoon', 'needle', 'corona', 'minutes']

CHARMS = {
    'c_moth': ('Moth Paper', 'Sleeping things take longer to notice you.'),
    'c_bell': ('Cracked Bell', 'A turned blow unbalances them half again as much.'),
    'c_seven': ('Seventh Bead', 'Slipping past a blow by a hair slows the world for a moment.'),
    'c_thread': ('Red Thread', 'The bow recovers its voice faster.'),
    'c_door': ('Hinge Pin', 'Blocking costs far less breath.'),
    'c_tooth': ("Hound's Tooth", 'Finishing a broken enemy gives back light.'),
    'c_even': ('Even Coin', 'The less light you have, the harder you hit.'),
    'c_comb': ("Namue's Comb", 'Once per rest, going out leaves you with a spark.'),
    'c_quill': ('Spare Quill', 'More grain from the fallen.'),
    'c_sun': ('Splinter of Noon', 'Heavy blows hit harder. You take more in return.'),
    'c_zero': ('The Empty Ring', 'Dashing costs half the breath.'),
    'c_remainder': ('The Remainder', 'What you cannot hold, passes on: drinking an ember also burns those near you.'),
}

ITEMS = {
    'lens': ('Noon Lens', 'Ground from the brightest place there is.', 'lens'),
    'pupil': ('Midnight Lens', 'The dark half of an eye.', 'pupil'),
    'letter_so': ("Sopemaru's Letter", 'For Oshemi, at the temple. The seal is a thumbprint in soot.', 'letter'),
    'letter_os': ("Oshemi's Answer", 'It is warm. She held it for a long time before giving it to you.', 'letter'),
    'housekey': ('House Key', 'Third house, lit side. There is a child\'s knot tied to it.', 'key'),
    'tuning': ('Tuning Rod', 'Tobaru wants it back. Tobaru wants everything back.', 'key'),
}


def level_cost(level):
    return int(70 * 1.17 ** (level - 1) + 14 * level)


class State:
    """The save file."""

    def __init__(self):
        self.flags = {}
        self.stats = dict(light=0, breath=0, edge=0, string=0)
        self.weapons = {'straightedge': 0}          # the bow is with Oshemi
        self.slots = ['straightedge', None]
        self.slot = 0
        self.charms = []
        self.worn = []
        self.charm_slots = 2
        self.items = []
        self.lore = []
        self.grain = 0
        self.clinker = 0
        self.flask_max = 3
        self.flask_power = 0
        self.flasks = 3
        self.area = 'valley'
        self.hearth = 'valley:camp'
        self.hearths = ['valley:camp']
        self.gone = []                 # unique things taken / killed / opened
        self.down = []                 # put out since you last rested
        self.snuffed = 0               # gloomers unmade by your hand
        self.names = []                # who they were
        self.given = {}                # who you gave light to
        self.shade = None              # where your dark fell: [area, x, y, z, grain]
        self.deaths = 0
        self.time = 0.0
        self.ending = None
        self.waking = 0                # how many times since the forty-second

    def again(self):
        """Put to bed once more.  Your hand remembers; the world doesn't."""
        s = State()
        for k in ('stats', 'weapons', 'slots', 'slot', 'charms', 'worn', 'charm_slots', 'clinker', 'grain', 'flask_max', 'flask_power', 'lore', 'deaths', 'time'):
            setattr(s, k, getattr(self, k))
        s.flasks = s.flask_max
        s.waking = self.waking + 1
        s.flags['endings'] = list(self.flags.get('endings', []))
        return s

    # derived ----------------------------------------------------------------------------------
    @property
    def level(self):
        return 1 + sum(self.stats.values())

    @property
    def max_hp(self):
        return 100 + 9 * self.stats['light']

    @property
    def max_st(self):
        return 100 + 6 * self.stats['breath']

    @property
    def max_scream(self):
        return 100 + 5 * self.stats['string']

    def power(self, w):
        d = WEAPONS[w]
        st = self.stats['string'] if d.get('kind') == 'bow' else self.stats['edge']
        return d['power'] * (1 + .14 * self.weapons.get(w, 0)) * (1 + .055 * st)

    def has(self, flag):
        return bool(self.flags.get(flag))

    def set(self, flag, v=True):
        self.flags[flag] = v

    def worn_(self, c):
        return c in self.worn

    # disk -------------------------------------------------------------------------------------
    @staticmethod
    def path():
        return os.path.join(SAVE_DIR, 'save.json')

    def save(self):
        os.makedirs(SAVE_DIR, exist_ok=True)
        tmp = self.path() + '.tmp'
        with open(tmp, 'w') as f:
            json.dump(self.__dict__, f)
        os.replace(tmp, self.path())

    @classmethod
    def load(cls):
        try:
            with open(cls.path()) as f:
                d = json.load(f)
        except (OSError, ValueError):
            return None
        s = cls()
        for k, v in d.items():
            if k in s.__dict__:
                s.__dict__[k] = v
        if 'straightedge' not in s.weapons:                   # saves from before there was a sword
            s.weapons['straightedge'] = 0
            if None in s.slots:
                s.slots[s.slots.index(None)] = 'straightedge'
        return s


def load_settings():
    d = dict(SETTINGS_DEF)
    try:
        with open(os.path.join(SAVE_DIR, 'settings.json')) as f:
            d.update({k: v for k, v in json.load(f).items() if k in d})
    except (OSError, ValueError):
        pass
    return d


def save_settings(d):
    os.makedirs(SAVE_DIR, exist_ok=True)
    with open(os.path.join(SAVE_DIR, 'settings.json'), 'w') as f:
        json.dump(d, f)
