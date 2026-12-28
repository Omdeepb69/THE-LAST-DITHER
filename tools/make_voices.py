"""
make_voices.py  -  Everybody's voice.

    python tools/make_voices.py --list             every spoken line in the game, and who says it
    python tools/make_voices.py                    record whatever is missing  -> assets/voice/<hash>.ogg
    python tools/make_voices.py --prune            also delete recordings of lines that no longer exist

The lines are read out of the game's own source, so a line that is changed is simply recorded again.
The voices are Kokoro-82M (Apache 2.0), run on this computer; nothing is sent anywhere.  It needs
`pip install kokoro-onnx soundfile`, ffmpeg, and KOKORO=<folder with the .onnx model and the voices .bin>.
"""
import ast
import glob
import hashlib
import itertools
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
OUT = 'assets/voice'

# ── who sounds like what ────────────────────────────────────────────────────────────────────
#  voice: a Kokoro voice or a blend; pitch: resampled (1.1 = higher); fx: an ffmpeg filter
ROOM = 'aecho=.9:.5:38|71:.16|.1'
CAST = {
    '': dict(voice='bf_emma', speed=.8),                                        # she is close to your ear
    'Namue': dict(voice='bf_emma', speed=.8, fx='aecho=.9:.7:60|130|230:.3|.22|.14'),   # the same woman, at the far end of a cistern
    'The Cartographer': dict(voice='bm_george', speed=.86, pitch=.96, fx=ROOM),
    'Sopemaru': dict(voice='bm_fable', speed=.95, pitch=1.02, fx='highpass=f=220,chorus=.7:.8:42:.35:.3:1.6,aecho=.9:.6:55|120:.22|.14'),
    'Oshemi': dict(voice='bf_isabella', speed=.95, pitch=.95, fx=ROOM),
    'Tobaru': dict(voice='bm_lewis', speed=.97, fx=ROOM),
    'Three': dict(voice={'af_sarah': .5, 'bf_alice': .5}, speed=1.06, fx=ROOM),
    'Kaseko': dict(voice='am_puck', speed=1.1, pitch=1.07, fx='aecho=.9:.6:70|150|260:.25|.2|.12'),
    'Basaru': dict(voice='am_onyx', speed=.88, pitch=.84, fx='lowpass=f=5400,aecho=.9:.7:90|190|320:.2|.15|.1'),
    'The Magistrate': dict(voice='bm_daniel', speed=.88, pitch=.95, double=.9, fx='aecho=.9:.7:80|170:.25|.18'),
    'The Redactor': dict(voice='am_michael', speed=.88, pitch=.93, fx='highpass=f=380,lowpass=f=3000,tremolo=f=11:d=.75,' + ROOM),
    'The Long Shadow': dict(voice='am_adam', speed=.84, pitch=1.04, fx='highpass=f=320,aecho=.8:.75:45|95|160:.4|.3|.2'),
    'Apogee': dict(voice='af_alloy', speed=.82, pitch=.88, fx='chorus=.6:.9:18|27:.5|.4:.2|.3:1.2|.9,aecho=.9:.8:23|47:.5|.35'),
    'Iri': dict(voice='bf_lily', speed=.98, pitch=1.14),
}
# how the names are said (the speller guesses English, and these aren't)
NAMES = {'Iri': 'ˈiːɹi', 'Namue': 'nˈɑːmuːeɪ', 'Sopemaru': 'sˌɒpeɪmˈɑːɹuː', 'Oshemi': 'əʊʃˈeɪmi', 'Tobaru': 'təʊbˈɑːɹuː', 'Kaseko': 'kˈasɛkəʊ', 'Basaru': 'bəsˈɑːɹuː', 'Nagai': 'nəɡˈaɪ', 'Haro': 'hˈɑːɹəʊ',
         'Haru': 'hˈɑːɹuː', 'Ametsu': 'amˈɛtsuː', 'Mikori': 'mˈiːkəɹi', 'Setsu': 'sˈɛtsuː'}
SAY = [(r'(?m)^O\. ', 'Oh '), (r'(?m)^S\. ', 'Ess '), (r'looking at O\.', 'looking at Oh.'), (r'\s*-{3,}\s*-*\.?', ' … '), (r' / ', '. '), (r'\.\.\.', '…')]


def key(who, text):
    return hashlib.sha1(f'{who}|{text}'.encode()).hexdigest()[:14]


# ── finding the lines ───────────────────────────────────────────────────────────────────────
class Finder:
    """Works out every string an expression could turn into."""

    def __init__(self, path):
        self.path = path
        self.tree = ast.parse(open(path).read())
        self.names = {}
        self.odd = []
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        self.names.setdefault(t.id, []).append(n.value)
                    elif isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple) and len(t.elts) == len(n.value.elts):
                        for a, b in zip(t.elts, n.value.elts):
                            if isinstance(a, ast.Name):
                                self.names.setdefault(a.id, []).append(b)
            elif isinstance(n, (ast.For, ast.comprehension)) and isinstance(n.iter, (ast.Tuple, ast.List)):
                for e in n.iter.elts:
                    if isinstance(n.target, ast.Tuple) and isinstance(e, ast.Tuple):
                        for a, b in zip(n.target.elts, e.elts):
                            if isinstance(a, ast.Name):
                                self.names.setdefault(a.id, []).append(b)

    def ev(self, n, deep=0):
        if deep > 6:
            return []
        if isinstance(n, ast.Constant):
            return [n.value] if isinstance(n.value, str) else []
        if isinstance(n, ast.IfExp):
            return self.ev(n.body, deep + 1) + self.ev(n.orelse, deep + 1)
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            return [a + b for a, b in itertools.product(self.ev(n.left, deep + 1), self.ev(n.right, deep + 1))]
        if isinstance(n, (ast.Tuple, ast.List)):
            return [s for e in n.elts for s in self.ev(e, deep + 1)]
        if isinstance(n, ast.Subscript):
            return self.ev(n.value, deep + 1)
        if isinstance(n, ast.Dict):
            return [s for e in n.values for s in self.ev(e, deep + 1)]
        if isinstance(n, ast.Starred):
            return self.ev(n.value, deep + 1)
        if isinstance(n, ast.Name):
            return [s for v in self.names.get(n.id, []) for s in self.ev(v, deep + 1)]
        if isinstance(n, ast.Attribute):                           # S.C and friends
            return STORY.ev(ast.Name(n.attr), deep + 1) if STORY else []
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'choice':
            return self.ev(n.args[0], deep + 1)
        return []


STORY = None


def lines():
    """-> ordered {(who, text)}"""
    global STORY
    STORY = Finder('game/story.py')
    out = {}

    def add(who, text):
        if re.search(r'\w', text) and who.removeprefix('page:') in CAST:
            out[(who, text)] = 1
    # the order here is the order they are recorded in: the beginning of the game first
    files = ['game/cutscenes.py', 'game/areas/valley.py', 'game/story.py', 'game/bosses.py', 'game/core.py', 'game/things.py', 'game/peddler.py', 'game/finale.py'] + sorted(glob.glob('game/areas/*.py'))
    for p in dict.fromkeys(files):
        f = STORY if p.endswith('story.py') else Finder(p)
        for n in ast.walk(f.tree):
            if isinstance(n, ast.Tuple) and len(n.elts) > 2 and isinstance(n.elts[0], ast.Constant) and n.elts[0].value in ('say', 'vo'):
                [add(w, q) for w in f.ev(n.elts[1]) for q in f.ev(n.elts[2])]
            if not isinstance(n, ast.Call):
                continue
            nm = n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id if isinstance(n.func, ast.Name) else ''
            a = n.args
            if p.endswith('finale.py') and nm == 'say':
                [add('', s) for s in f.ev(a[0])]
            elif nm in ('say', 'vo', 'say_line') and len(a) > 1:
                who = f.ev(a[0])
                for q in (a[1:] if nm != 'say_line' else a[1:2]):
                    ss = f.ev(q)
                    if not ss and not isinstance(q, ast.JoinedStr):
                        f.odd.append((nm, n.lineno))
                    for w in dict.fromkeys(who):
                        for s in ss:
                            add(w, s)
            elif nm == 'says' and len(a) > 5:
                [add('', s) for s in f.ev(a[5])]
            elif nm in ('npc', 'npc_at', 'NPC'):
                for k in n.keywords:
                    if k.arg == 'bark':
                        name = f.ev(a[0]) or f.ev(a[1])
                        [add(name[0], s) for s in f.ev(k.value) if s]
            elif nm in ('Gift', 'g_at', 'gift'):
                for k in n.keywords:
                    if k.arg == 'words':
                        [add('', s) for s in f.ev(k.value)]
    for w in ('Three', 'Oshemi', 'Sopemaru', 'Tobaru', 'Kaseko', 'The Cartographer'):
        for s in ('Careful with that.', 'I would rather you did not.', 'Is that how you say hello?'):
            add(w, s)
    sys.path.insert(0, ROOT)
    os.environ.setdefault('DITHER_MUTE', '1')
    # tables of lines
    d = {}
    src = open('game/cutscenes.py').read()
    t = Finder('game/cutscenes.py')
    env = {k: t.ev(v[0])[0] for k, v in t.names.items() if len(v) == 1 and isinstance(v[0], ast.Constant) and isinstance(v[0].value, str)}
    env.update(BAS='Basaru', MAG='The Magistrate', RED='The Redactor', SHA='The Long Shadow', APO='Apogee', TH='Three', N='', C='The Cartographer', NA='Namue')
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ('FERRY', 'ARRIVE', 'MEET', 'LAST', 'WEAPON_TALE'):
            d[n.targets[0].id] = eval(compile(ast.Expression(n.value), 'x', 'eval'), dict(env))   # our own literals
    for v in list(d['FERRY'].values()) + list(d['MEET'].values()):
        [add(w, s) for w, s in v]
    [add('', s) for _, ls in d['ARRIVE'].values() for s in ls]
    [add(w, s) for w, s in d['LAST'].values()]
    [add('', s) for _, ls in d['WEAPON_TALE'].values() for s in ls]
    seats = next(ast.literal_eval(n.value) for n in Finder('game/areas/under.py').tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'QUEST')
    for q in seats.values():
        add('', q[0])
    # lines with a number in them
    kneel = next(ast.literal_eval(n.value) for n in STORY.tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'KNEEL')
    for a, _ in kneel.values():
        add('', a)
    add('', 'It does not get up. Its hands are open.')
    for n in range(0, 13):
        if n:
            add('', f'It does not get up. It is holding {n} ember{"s" if n > 1 else ""}. You can see its face a little.')
            add('', f'It closes its hands around it. It is holding {n}.')
        add('', f'It lets you. It is holding {n}.')
    for s in ('Mikori', 'Jobe', 'Setsu'):
        add('', f'"{s}."')
    # pages, each read by the hand that wrote it
    reads = next(n.value for n in STORY.tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'READS')
    reads = {k.value: STORY.ev(v)[0] for k, v in zip(reads.keys, reads.values)}
    lore = next(ast.literal_eval(n.value) for n in STORY.tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'LORE')
    for k, v in lore.items():
        add('page:' + reads.get(k, ''), v[1])
    return list(out)


# ── recording them ──────────────────────────────────────────────────────────────────────────
def spoken(s):
    for a, b in SAY:
        s = re.sub(a, b, s)
    s = s.replace('\n\n', ' … ')
    s = re.sub(r'([.!?:…])\n', r'\1 ', s).replace('\n', '. ')
    s = re.sub(r"\b([A-Z]{2,})('[A-Z]+)?\b", lambda m: m[0].capitalize() if m[0].capitalize() in NAMES else m[0].lower(), s)        # shouted, not spelled out
    s = re.sub(r'^\W*…\s*', '', s) if re.search(r'\w', s) else s
    return re.sub(r'["()]', '', s).strip()


def phonemes(tok, s):
    """The names go in by hand; everything between them is worked out."""
    out = ''
    for bit in re.split(r'\b(' + '|'.join(NAMES) + r')\b', s):
        if bit in NAMES:
            out = out.rstrip() + (' ' if out else '') + NAMES[bit]
        elif re.search(r'\w', bit):
            out += (' ' if out and re.match(r'\s*\w', bit) else '') + tok.phonemize(bit.strip(), 'en-gb')
        else:
            out += bit.rstrip()
    return out


# A word or two on its own comes out mangled, so it is spoken at the end of a sentence and cut free.
SHORT = 30
CARRIER = 'She said it once, very quietly. … '


def after(a, w=240):
    """What follows the one long silence, or None if that isn't what we were given."""
    import numpy as np
    quiet = [np.abs(a[i:i + w]).max() < .02 for i in range(0, len(a) - w, w)]
    gaps, n = [], 0
    for i, q in enumerate(quiet):
        if q:
            n += 1
            continue
        if n >= 12 and i - n > 10:
            gaps.append((n, i))
        n = 0
    if not gaps or not .22 < max(gaps)[1] / len(quiet) < .93:
        return None
    return a[max(0, max(gaps)[1] * w - 500):]


def record(jobs, me=0):
    import numpy as np
    import onnxruntime as ort
    import soundfile as sf
    from kokoro_onnx import Kokoro
    d = os.environ['KOKORO']
    m = sorted(glob.glob(d + '/*.onnx'))[0]
    o = ort.SessionOptions()
    o.intra_op_num_threads = int(os.environ.get('THREADS', 2))
    K = Kokoro.from_session(ort.InferenceSession(m, o, providers=['CPUExecutionProvider']), glob.glob(d + '/voices*.bin')[0])
    for i, (who, text) in enumerate(jobs):
        c = CAST[who.removeprefix('page:')]
        page = who.startswith('page:')
        v = c['voice']
        style = K.get_voice_style(v) if isinstance(v, str) else sum(K.get_voice_style(a) * b for a, b in v.items())
        p = c.get('pitch', 1.0)
        say = lambda t, sp: np.asarray(K.create(phonemes(K.tokenizer, spoken(t)), voice=style, speed=sp / p, lang='en-gb', is_phonemes=True)[0], np.float32)   # noqa: E731
        sr = 24000
        a = after(say(CARRIER + text, c['speed'] * 1.04)) if len(text) < SHORT else None
        if a is None:
            a = say(text, max(.9, c['speed']) if len(text) < SHORT else c['speed'] * (1.1 if page else 1))
        on = np.where(np.abs(a) > .012)[0]
        if len(on):
            a = a[max(0, on[0] - 700):on[-1] + 2600]
        if c.get('double'):                                      # two halves of one man
            b = np.interp(np.arange(0, len(a), c['double']), np.arange(len(a)), a).astype(np.float32)      # slower, lower
            k = int(sr * .03)
            m_ = np.zeros(max(len(a), len(b) + k), np.float32)
            m_[:len(a)] += a * .75
            m_[k:k + len(b)] += b * .5
            a = m_
        r = np.sqrt(np.mean(a[np.abs(a) > .01] ** 2)) if (np.abs(a) > .01).any() else 1
        a = np.clip(a * min(.115 / r, .93 / max(1e-4, np.abs(a).max())), -1, 1)
        f = f'{OUT}/{key(who, text)}.ogg'
        wav = f'{OUT}/.{me}.wav'
        sf.write(wav, a, int(sr * p))
        fx = ',' + c['fx'] if c.get('fx') and not page else ''
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-af', f'aresample=24000{fx},alimiter=limit=.95', '-ac', '1', '-c:a', 'libvorbis', '-q:a', '3', f + '.part.ogg'], check=True)
        os.replace(f + '.part.ogg', f)
        os.remove(wav)
        if i % 20 == 19:
            print(f'  [{me}] {i + 1}/{len(jobs)}', flush=True)


if __name__ == '__main__':
    L = lines()
    if '--list' in sys.argv:
        for w, t in L:
            print(f'{key(w, t)}  {w or "-"}: {t}'.replace('\n', ' / '))
        sys.exit()
    os.makedirs(OUT, exist_ok=True)
    have = {os.path.basename(f)[:-4] for f in glob.glob(OUT + '/*.ogg')}
    todo = [q for q in L if key(*q) not in have]
    print(len(L), 'lines,', len(todo), 'to record')
    if '--part' in sys.argv:                                   # --part 0/3
        a, b = map(int, sys.argv[sys.argv.index('--part') + 1].split('/'))
        record(todo[a::b], a)
    elif todo:
        n = int(os.environ.get('WORKERS', 3))
        ps = [subprocess.Popen([sys.executable, __file__, '--part', f'{k}/{n}']) for k in range(n)]
        if any(p.wait() for p in ps):
            sys.exit('a recording failed')
    if '--prune' in sys.argv:
        keep = {key(*q) for q in L}
        for h in have - keep:
            os.remove(f'{OUT}/{h}.ogg')
            print('dropped', h)
