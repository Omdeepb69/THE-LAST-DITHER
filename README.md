<div align="center">

![The Last Dither](docs/title.png)

# The Last Dither

**A first-person souls-like in dithered pixel light. An eclipse, seen from close up.**

![Python](https://img.shields.io/badge/Python-3.11+-e0702c?style=flat-square&labelColor=141215)
![Ursina](https://img.shields.io/badge/Ursina-7.0-e0702c?style=flat-square&labelColor=141215)
![Panda3D](https://img.shields.io/badge/Panda3D-1.10-e0702c?style=flat-square&labelColor=141215)
![OpenGL](https://img.shields.io/badge/OpenGL-3.3-7a1f2e?style=flat-square&labelColor=141215)
![Voices](https://img.shields.io/badge/fully-voiced-7a1f2e?style=flat-square&labelColor=141215)

[The game](#the-game) · [Run it](#run-it) · [Controls](#controls) · [Combat](#combat) · [How it is made](#how-it-is-made) · [Tests](#tests)

</div>

---

The eclipse has not moved for a hundred years. Sixteen Lantern Keepers decided there was not enough light for
everyone, and wrote down the order in which people would go dark.

You wake by a dead fire with somebody's blanket over you. It has happened before. You have one arm, a mark in the
palm of it, and a sword that used to be a ruler, which the mark holds up so that you don't have to.

![A fight in the square at Halftone](docs/combat.gif)

## The game

- **Seven places**, from a valley of dead trees to a town with exactly half its windows lit, the house where the
  Order was drawn, and a white waste where only shade will hold your weight.
- **Nine bosses.** Most of them sat at that table.
- **Nine weapons, each of which was somebody's.** Nothing lies about on the ground. You are given a weapon, or you
  take it from whoever carried it, and you are told whose it was.
- **Told in cutscenes and spoken throughout**: 515 recorded lines, 18 pieces of music, three endings.
- **Drawn in dither.** The world is rendered small, then every pixel is put through an ordered Bayer pattern.
- **Playable without a mouse**, and on a laptop touchpad.

| | |
|---|---|
| ![The Valley](docs/valley.png) | ![Halftone, from its harbour](docs/halftone.png) |
| **The Valley.** Three Stones, one lamp still burning | **Halftone.** It is prettiest from the water |
| ![The Drafting House](docs/drafting.png) | ![The Overlit](docs/overlit.png) |
| **The Drafting House.** Some of the drawings are wrong | **The Overlit.** Where all the light went |
| ![Basaru, the Doorward](docs/basaru.png) | ![Sopemaru](docs/sopemaru.png) |
| **Basaru, the Doorward.** The first to go dark | **Sopemaru.** Keeps a shop in the dark, and knows the way |

![Coming in to Halftone by boat](docs/arrive.gif)

<details>
<summary><b>The nine weapons</b> (mild spoilers)</summary>

![The nine weapons](docs/weapons.png)

![The Tab screen](docs/inventory.png)

</details>

<details>
<summary><b>Everyone you may meet</b> (spoilers)</summary>

![The cast](docs/cast.png)

</details>

## Run it

### Download

Builds for **Windows**, **macOS** and **Linux** go on the
[Releases page](https://github.com/Omdeepb69/THE-LAST-DITHER/releases), with a note on which file to take. They need no Python.

### From the source

```bash
git clone https://github.com/Omdeepb69/THE-LAST-DITHER.git
cd THE-LAST-DITHER
python -m venv dith && source dith/bin/activate      # Windows: dith\Scripts\activate
pip install -r req.txt
python main.py                                        # fullscreen;  --window for a window
```

You need Python 3.11 or newer and a graphics card that can do OpenGL 3.3. It is developed and tested on Linux.
Saves and settings live in `~/.local/share/the-last-dither` (or in `$DITHER_SAVE_DIR`).

**Laptops:** many switch the touchpad off while a key is held, so you could not run and look around at once. On GNOME
the game asks for it to stay on while its window is in front, and puts your setting back afterwards. You can switch
this off under *Options > Touchpad while running*. Elsewhere, look for "disable while typing" in your system settings.

**Too hard?** *Options > Lighter blows.*

## Controls

| | |
|---|---|
| WASD, mouse | move, look |
| Shift, or tap W twice | run |
| Space | jump (a blow from the air lands harder) |
| tap Shift, Ctrl or Z | dash (nothing touches you for a moment) |
| Arrow keys | look around without a mouse |
| J, C or left button | cut, the moment you press it. Keep it held and it turns heavy: the longer, the heavier. Running, in the air or straight out of a dash it is a different cut; at someone broken it finishes them |
| L or B | heavy cut straight away; with the bow, a shove |
| K, V or right button | guard; pressed at the last instant it turns a white blow |
| J, C, K, V or right button, with the bow | hold to draw, let go to loose |
| F / R | the weapon's art / drink an ember |
| Q | lower your weapon (it means something) |
| 1 to 9 | each weapon has its own number: 1 the Straightedge, 2 the Doomstring, 3 Wicktrimmers, 4 Crook, 5 Clapper, 6 Half-Moon, 7 Needle, 8 Corona, 9 Seven Minutes |
| X / wheel | the last weapon / the next one |
| T, middle button | lock on |
| E | speak, take, open |
| G / H | lantern / ask the small light the way |
| Tab | what you carry: Weapons, Charms, Things, Pages, Map, You. Q / R turn the leaf, 1 to 9 take a weapon, E takes, F tells you whose it was |
| M / Esc | map / pause |
| in a cutscene | E, Space or click: next line. Esc: skip it |

A sign over an enemy tells you what is coming: **white** can be guarded and turned, **red** can only be dodged.

## Combat

| Do this | And |
|---|---|
| Keep the cut held | it turns heavy: the longer you hold it, the heavier |
| Cut straight out of a dash | a lunge |
| Cut at a run, or in the air | it comes down from above |
| Guard at the last instant | a **white** blow is turned, and leaves them open |
| Dash at the last instant | everything slows, and your next cut goes deeper |
| Cut someone who is **broken** | you finish them |

Whoever you put out stays out when you die. Resting at a fire brings them back.
After an ending, the title offers a further waking: you keep your strength and your weapons, and the valley has kept up.

## How it is made

It is written in Python on [Ursina](https://www.ursinaengine.org/) and Panda3D, with its own renderer, levels,
collision, cutscene camera and interface.

| | |
|---|---|
| `main.py` | entry point |
| `game/core.py` | the loop: areas, scenes, dying, resting, saving |
| `game/gfx.py`, `level.py`, `fx.py` | renderer and dither shader, level geometry and collision, particles and hazards |
| `game/player.py`, `foes.py`, `bosses.py` | combat. Boss tuning is the `TUNE` table in `bosses.py` |
| `game/state.py` | weapons, charms, the save file |
| `game/cine.py`, `cutscenes.py` | the camera work, and every cutscene |
| `game/story.py`, `finale.py`, `title.py` | the dialogue, the endings, the title |
| `game/areas/` | one file for each place |
| `game/ui.py`, `satchel.py`, `menus.py`, `pixel_ui.py` | interface: bars and captions, the Tab screen, menus |
| `game/selfcheck.py`, `packaging/` | what the release builds are made with, and how they are checked |
| `sound.py` | sound effects, streamed music, ambience |

`arms.py`, `config.py`, `entities/`, `systems/`, `utils/`, `orignalscript.py`, `sopemaru.py` and `test.py` are the
earlier prototype, kept for the record. The game does not use them.

<details>
<summary><b>Rebuilding the art, the music and the voices</b></summary>

Nearly everything you see and hear is made by a script in `tools/`, and can be made again:

```bash
python tools/make_music.py            # the score   (needs ffmpeg)
python tools/make_sounds.py           # sound effects
python tools/make_combat_sounds.py    # what a blow sounds like when it lands
python tools/draw_creatures.py        # enemy and boss sheets
python tools/draw_world.py            # textures, props, weapons, icons
python tools/draw_sword.py            # the first sword, frame by frame
python tools/draw_cartographer.py     # the Cartographer, waiting and fighting
python tools/draw_sopemaru.py         # Sopemaru, and Sopemaru with a hand
python tools/draw_fire.py             # the hearth and the torches
python tools/draw_shore.py            # the foam at the edge of the sea
python tools/draw_harbour.py          # the planks of the boat, and the sign over Halftone's harbour
python tools/make_voices.py           # the voices  (only records lines that are missing; --prune drops old ones)
```

The voices are synthesised offline with [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) (Apache 2.0) through
`kokoro-onnx`. Only the tool needs it, not the game: set `KOKORO` to the folder with `kokoro-v1.0.int8.onnx` and
`voices-v1.0.bin`. If you change a line, run the tool again, or that line will be silent.

</details>

## Releasing

`.github/workflows/release.yml` builds the game for all three systems. Push a tag and it does the rest:

```bash
git tag v1.0.0 && git push origin v1.0.0
```

Each build is started on its own system and has to show every place in the game before anything is published. To try it
without publishing, use *Actions > Release > Run workflow*. To check a copy on your own machine:

```bash
python main.py --check somewhere      # visits every place, leaves pictures and check.txt in ./somewhere
```

## Tests

None of these need a window.

```bash
python tools/playthrough.py pass      # one save, campfire to credits (also: keep, remainder)  *spoilers*
python tools/check_world.py valley    # is everything reachable on foot?
python tools/check_mechanics.py       # shadow bridges and moving platforms
python tools/check_combat.py          # timing, combos, reach and every special cut, measured
python tools/check_arenas.py          # no boss fight can be walked or jumped out of
python tools/check_rules.py           # what stays dead, who has the bow, jumping, the touchpad
python tools/balance.py all 2 .8      # a bot fights every boss with real inputs
python tools/balance_foes.py          # ... and every ordinary enemy
python tools/monkey.py 60             # mashes every key in every area
```
