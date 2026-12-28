"""
gfx.py  -  How the world is drawn.

The world is rendered small (one world pixel = 2-3 screen pixels) into an off-screen buffer and
then put through a real 4x4 ordered dither, with black ink lines where depth breaks.  The
interface is drawn on top at full resolution.

  Renderer   buffers, cameras, the dither pass, lights and screen effects
  Sheet      a sprite sheet (one texture + named animations)
  Sprite     one lit, upright billboard showing a Sheet frame
  MeshBatch  collects quads/triangles per texture and turns them into few Geoms
  Foliage    thousands of animated billboards in a handful of draw calls
"""
import json
import math
import os
import random

import numpy as np
from PIL import Image
from panda3d.core import (AmbientLight, BoundingBox, BoundingSphere, CardMaker, Geom, GeomNode, GeomTriangles,  # noqa: F401
                          GeomVertexArrayFormat, GeomVertexData, GeomVertexFormat, InternalName, NodePath,
                          OmniBoundingVolume, PerspectiveLens, PNMImage, PTA_LVecBase4f, SamplerState, Shader,
                          Texture as PTexture, TransparencyAttrib, LVecBase4f, Vec2, Vec3, Vec4, Point3,
                          FrameBufferProperties, WindowProperties, GraphicsPipe, GraphicsOutput, ColorBlendAttrib)

MAX_LIGHTS = 8

LIGHT_GLSL = '''
uniform vec4 L_pos[8];
uniform vec4 L_col[8];
uniform vec3 amb;
uniform vec3 sun_col;
uniform vec3 sun_dir;
uniform vec4 fog;          // rgb + density
uniform float flick;
uniform vec3 eye;
vec3 dyn_light(vec3 p, vec3 n, float wrap) {
    vec3 s = vec3(0.0);
    for (int i = 0; i < 8; i++) {
        vec3 d = L_pos[i].xyz - p;
        float ds = length(d);
        float a = clamp(1.0 - ds / max(L_pos[i].w, 0.01), 0.0, 1.0);
        a *= a;
        float l = mix(max(dot(n, d / max(ds, 0.01)), 0.0), 1.0, wrap);
        s += L_col[i].rgb * a * l;
    }
    return s;
}
vec3 fogged(vec3 c, float dist) {
    float f = clamp(1.0 - exp(-dist * fog.a), 0.0, 1.0);
    return mix(c, fog.rgb, f);
}
'''

WORLD_V = '''#version 330
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex; in vec2 p3d_MultiTexCoord0; in vec4 p3d_Color; in vec3 bake;
out vec3 wp; out vec2 uv; out vec4 vc; out vec3 bk;
uniform vec2 scroll; uniform float time; uniform float wave;
void main() {
    vec4 v = p3d_Vertex;
    vec4 w = p3d_ModelMatrix * v;
    if (wave > 0.0) { float dy = (sin(w.x * 0.35 + time * 1.1) + sin(w.z * 0.27 - time * 0.8)) * wave; v.y += dy; w.y += dy; }
    gl_Position = p3d_ModelViewProjectionMatrix * v;
    wp = w.xyz; uv = p3d_MultiTexCoord0 + scroll * time; vc = p3d_Color; bk = bake;
}'''
WORLD_F = '''#version 330
''' + LIGHT_GLSL + '''
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
uniform float glow;
in vec3 wp; in vec2 uv; in vec4 vc; in vec3 bk;
out vec4 o;
void main() {
    vec4 t = texture(p3d_Texture0, uv);
    if (t.a < 0.5) discard;
    vec3 n = normalize(cross(dFdx(wp), dFdy(wp)));
    vec3 e = eye - wp;
    if (dot(n, e) < 0.0) n = -n;
    vec3 li = amb * (0.72 + 0.28 * n.y) + sun_col * max(dot(n, sun_dir), 0.0) + bk * flick + dyn_light(wp, n, 0.3);
    vec3 c = t.rgb * vc.rgb * p3d_ColorScale.rgb;
    float g = max(glow, 1.0 - vc.a);
    c = c * mix(li, vec3(1.0), g);
    o = vec4(fogged(c, length(e) * (1.0 - 0.7 * g)), 1.0);
}'''

SPRITE_V = '''#version 330
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex; in vec2 p3d_MultiTexCoord0;
uniform vec4 uvr;
out vec2 uv; out vec2 quv; out vec3 wp; flat out vec3 ctr;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    quv = p3d_MultiTexCoord0;
    uv = uvr.xy + p3d_MultiTexCoord0 * uvr.zw;
    wp = (p3d_ModelMatrix * p3d_Vertex).xyz;
    ctr = (p3d_ModelMatrix * vec4(0.0, 0.35, 0.0, 1.0)).xyz;
}'''
SPRITE_F = '''#version 330
''' + LIGHT_GLSL + '''
uniform sampler2D p3d_Texture0;
uniform vec4 tint;          // rgb, a = visibility (dithered)
uniform vec3 local_l;       // baked light where it stands
uniform vec4 flash;         // rgb + amount
uniform float dissolve;
uniform vec3 edge_hot; uniform vec3 edge_cold;
uniform float glow;
uniform vec2 cells;
in vec2 uv; in vec2 quv; in vec3 wp; flat in vec3 ctr;
out vec4 o;
float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
const float B[16] = float[16](0.,8.,2.,10.,12.,4.,14.,6.,3.,11.,1.,9.,15.,7.,13.,5.);
void main() {
    vec4 c = texture(p3d_Texture0, uv);
    if (c.a < 0.5) discard;
    ivec2 ip = ivec2(gl_FragCoord.xy) & 3;
    if (tint.a < 0.999 && tint.a <= (B[ip.y * 4 + ip.x] + 0.5) / 16.0) discard;
    vec2 cell = floor(quv * cells);
    float n = hash(cell) * 0.65 + quv.y * 0.35;
    float t = dissolve * 1.3 - 0.15;
    if (dissolve > 0.0 && n < t) discard;
    float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
    float ember = smoothstep(0.25, 0.5, c.r - c.b) * step(0.5, c.r);
    vec3 vd = normalize(vec3(eye.x - ctr.x, 0.0, eye.z - ctr.z) + 1e-5);
    vec3 li = amb * 1.05 + sun_col * 0.45 + local_l * flick + dyn_light(ctr, vd, 0.55);
    vec3 col = c.rgb * tint.rgb * mix(li, vec3(1.0), max(ember, glow));
    float e = (n - t) / 0.07;
    if (dissolve > 0.0 && e < 1.0) col = mix(edge_hot, edge_cold, e);
    col = mix(col, flash.rgb, flash.a * step(0.02, mx + flash.a - 0.3));
    o = vec4(fogged(col, length(eye - ctr) * (1.0 - 0.7 * max(ember, glow))), 1.0);
}'''

FOL_V = '''#version 330
uniform mat4 p3d_ViewProjectionMatrix;
''' + LIGHT_GLSL + '''
uniform vec3 cam_right; uniform float time; uniform float frames; uniform float fps; uniform float full_bb; uniform vec3 cam_up;
in vec4 p3d_Vertex; in vec2 p3d_MultiTexCoord0; in vec4 p3d_Color; in vec3 bake;  // bake = w, h, phase
out vec2 uv; out vec3 li; out float dist; out float nr;
void main() {
    vec2 q = p3d_MultiTexCoord0;
    vec3 up = mix(vec3(0.0, 1.0, 0.0), cam_up, full_bb);
    vec3 p = p3d_Vertex.xyz + cam_right * (q.x - 0.5) * bake.x + up * q.y * bake.y;
    gl_Position = p3d_ViewProjectionMatrix * vec4(p, 1.0);
    float f = floor(mod(time * fps + bake.z * frames, frames));
    uv = vec2((f + q.x) / frames, q.y);
    vec3 c = p3d_Vertex.xyz + vec3(0.0, 1.0, 0.0);
    vec3 vd = normalize(vec3(eye.x - c.x, 0.0, eye.z - c.z) + 1e-5);
    li = (amb * 1.05 + sun_col * 0.45 + dyn_light(c, vd, 0.55)) * p3d_Color.rgb;
    li = mix(li, p3d_Color.rgb, 1.0 - p3d_Color.a);
    dist = length(eye - c) * (0.3 + 0.7 * p3d_Color.a);
    nr = length(eye.xz - p3d_Vertex.xz) / max(bake.x, 0.01);
}'''
FOL_F = '''#version 330
uniform sampler2D p3d_Texture0;
uniform vec4 fog;
in vec2 uv; in vec3 li; in float dist; in float nr;
out vec4 o;
const float B[16] = float[16](0.,8.,2.,10.,12.,4.,14.,6.,3.,11.,1.,9.,15.,7.,13.,5.);
void main() {
    vec4 c = texture(p3d_Texture0, uv);
    if (c.a < 0.5) discard;
    ivec2 ip = ivec2(gl_FragCoord.xy) & 3;
    if (nr < 0.5 && nr * 2.0 < (B[ip.y * 4 + ip.x] + 0.5) / 16.0 + 0.25) discard;   // melt away when you stand in it
    float f = clamp(1.0 - exp(-dist * fog.a), 0.0, 1.0);
    o = vec4(mix(c.rgb * li, fog.rgb, f), 1.0);
}'''

SKY_V = '''#version 330
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex; in vec2 p3d_MultiTexCoord0; in vec4 p3d_Color; uniform vec4 uvr;
out vec2 uv; out vec4 vc;
void main() { gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex; uv = uvr.xy + p3d_MultiTexCoord0 * uvr.zw; vc = p3d_Color; }'''
SKY_F = '''#version 330
uniform sampler2D p3d_Texture0; uniform vec4 p3d_ColorScale;
in vec2 uv; in vec4 vc; out vec4 o;
void main() { vec4 c = texture(p3d_Texture0, uv); if (c.a < 0.5) discard; o = vec4(c.rgb * p3d_ColorScale.rgb * vc.rgb, 1.0); }'''
DOME_F = '''#version 330
uniform vec3 sky_top; uniform vec3 sky_low; uniform vec3 sky_glow; uniform vec3 glow_dir; uniform float glow_pow;
in vec2 uv; in vec4 vc; out vec4 o;
void main() {
    vec3 d = normalize(vc.rgb * 2.0 - 1.0);
    vec3 c = mix(sky_low, sky_top, smoothstep(-0.05, 0.6, d.y));
    c += sky_glow * pow(max(dot(d, normalize(glow_dir)), 0.0), glow_pow);
    o = vec4(c, 1.0);
}'''

SEA_V = '''#version 330
uniform mat4 p3d_ModelViewProjectionMatrix; uniform mat4 p3d_ModelMatrix; uniform vec2 off;
in vec4 p3d_Vertex; in vec2 p3d_MultiTexCoord0; out vec2 uv; out vec3 wp;
void main() { gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex; uv = p3d_MultiTexCoord0 + off; wp = (p3d_ModelMatrix * p3d_Vertex).xyz; }'''
SEA_F = '''#version 330
''' + LIGHT_GLSL + '''
uniform sampler2D p3d_Texture0; uniform vec3 tint; uniform float clip_v;
in vec2 uv; in vec3 wp; out vec4 o;
void main() {
    if (clip_v > 0.0 && (uv.y < 0.0 || uv.y > 1.0)) discard;
    vec4 t = texture(p3d_Texture0, uv);
    if (t.a < 0.5) discard;
    vec3 c = t.rgb * tint * (1.0 + 0.5 * dyn_light(wp, vec3(0.0, 1.0, 0.0), 0.6));
    o = vec4(fogged(c, length(eye - wp) * 0.8), 1.0);
}'''

POST_V = '''#version 330
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex; in vec2 p3d_MultiTexCoord0; out vec2 uv;
void main() { gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex; uv = p3d_MultiTexCoord0; }'''
POST_F = '''#version 330
uniform sampler2D world; uniform sampler2D depth; uniform vec2 res;
uniform float levels; uniform float ink; uniform float invert; uniform float fade; uniform float white; uniform float hurt;
uniform float dread; uniform float gain; uniform float colour; uniform vec3 paper; uniform float warp; uniform float time; uniform vec2 nf;
in vec2 uv; out vec4 o;
const float B[16] = float[16](0.,8.,2.,10.,12.,4.,14.,6.,3.,11.,1.,9.,15.,7.,13.,5.);
float lin(vec2 p) { float z = texture(depth, p).r; return nf.x * nf.y / (nf.y - z * (nf.y - nf.x)); }
void main() {
    vec2 p = uv;
    if (warp > 0.0) p.x += sin(p.y * 40.0 + time * 7.0) * 0.012 * warp;
    ivec2 ip = ivec2(floor(p * res));
    vec2 q = (vec2(ip) + 0.5) / res;
    vec3 c = texture(world, q).rgb * gain;
    ivec2 b2 = ip & 3;
    float b = (B[b2.y * 4 + b2.x] + 0.5) / 16.0;
    // ink: a black line wherever the ground behind drops away
    vec2 e = 1.0 / res;
    float d0 = lin(q);
    float dd = max(max(lin(q + vec2(e.x, 0)), lin(q - vec2(e.x, 0))), max(lin(q + vec2(0, e.y)), lin(q - vec2(0, e.y))));
    float edge = smoothstep(0.10, 0.22, (dd - d0) / (d0 + 0.5)) * ink * (1.0 - smoothstep(18.0, 45.0, d0));
    float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
    float sat = mx > 0.001 ? (mx - mn) / mx : 0.0;
    c *= 1.0 - edge * 0.9;
    mx = max(c.r, max(c.g, c.b));
    if (invert > 0.0) {                              // the Overlit: paper white, drawn on in black
        float keep = smoothstep(0.35, 0.6, sat);
        vec3 inv = paper * (1.0 - clamp(mx * 1.25, 0.0, 1.0));
        c = mix(c, mix(inv, c, keep), invert);
        mx = max(c.r, max(c.g, c.b));
    }
    float g = pow(clamp(mx, 0.0, 1.0), 0.72);        // quantise in a perceptual curve so darks keep shape
    float k = floor(g * levels + b * 0.98) / levels;
    k = pow(k, 1.0 / 0.72);
    vec3 z = mx > 0.0005 ? c * (k / mx) : vec3(0.0);
    c = mix(z, c, colour * 0.75);
    vec2 v = uv * 2.0 - 1.0;
    float vg = dot(v * vec2(0.8, 0.85), v * vec2(0.8, 0.85));
    if (b < ((vg - 0.72) * (0.9 + dread * 1.6) + dread * 0.25 * vg) * (1.0 - 0.75 * invert)) c *= 0.12;
    if (hurt > 0.0 && b < (vg * 1.1 - 0.35) * hurt * 1.5) c = vec3(0.30, 0.02, 0.06);
    if (white > 0.0 && b < white) c = vec3(0.98, 0.96, 0.9);
    if (fade > 0.0 && b < fade * 1.02) c = vec3(0.0);
    o = vec4(c, 1.0);
}'''


def make_shader(v, f):
    return Shader.make(Shader.SL_GLSL, v, f)


def _vformat():
    fmt = GeomVertexFormat()
    arr = GeomVertexArrayFormat()
    arr.addColumn(InternalName.getVertex(), 3, Geom.NTFloat32, Geom.CPoint)
    arr.addColumn(InternalName.getTexcoord(), 2, Geom.NTFloat32, Geom.CTexcoord)
    arr.addColumn(InternalName.getColor(), 4, Geom.NTFloat32, Geom.CColor)
    arr.addColumn(InternalName.make('bake'), 3, Geom.NTFloat32, Geom.COther)
    fmt.addArray(arr)
    return GeomVertexFormat.registerFormat(fmt)


_FMT = None


def build_geom(verts, uvs, cols, bake, tris, name='mesh', bounds_pad=0.0):
    """numpy arrays -> GeomNode. verts (n,3) uvs (n,2) cols (n,4) bake (n,3) tris (m,3)."""
    global _FMT
    if _FMT is None:
        _FMT = _vformat()
    n = len(verts)
    data = np.empty((n, 12), dtype=np.float32)
    data[:, 0:3], data[:, 3:5], data[:, 5:9], data[:, 9:12] = verts, uvs, cols, bake
    vd = GeomVertexData(name, _FMT, Geom.UHStatic)
    vd.uncleanSetNumRows(n)
    memoryview(vd.modifyArray(0)).cast('B')[:] = data.tobytes()
    prim = GeomTriangles(Geom.UHStatic)
    prim.setIndexType(Geom.NTUint32)
    ia = np.asarray(tris, dtype=np.uint32)
    h = prim.modifyVertices()
    h.uncleanSetNumRows(ia.size)
    memoryview(h).cast('B')[:] = ia.tobytes()
    geom = Geom(vd)
    geom.addPrimitive(prim)
    node = GeomNode(name)
    node.addGeom(geom)
    if bounds_pad:
        lo, hi = data[:, 0:3].min(0) - bounds_pad, data[:, 0:3].max(0) + bounds_pad
        node.setBounds(BoundingBox(Point3(*map(float, lo)), Point3(*map(float, hi))))
        node.setFinal(True)
    return node


# ── textures ────────────────────────────────────────────────────────────────────────────────
_tex = {}


def pil_to_tex(img, repeat=False, name='t'):
    img = img.convert('RGBA')
    t = PTexture(name)
    t.setup2dTexture(img.width, img.height, PTexture.TUnsignedByte, PTexture.FRgba)
    a = np.asarray(img)[::-1, :, [2, 1, 0, 3]]
    t.setRamImage(a.tobytes())
    t.setMagfilter(SamplerState.FTNearest)
    t.setMinfilter(SamplerState.FTNearestMipmapLinear if repeat else SamplerState.FTNearest)
    w = SamplerState.WMRepeat if repeat else SamplerState.WMClamp
    t.setWrapU(w)
    t.setWrapV(w)
    return t


def texture(path):
    """A tiling world texture: 'plaster' -> assets/world/plaster.png, or a full assets/ path."""
    if path not in _tex:
        p = path if path.endswith(('.png', '.jpg')) else f'assets/world/{path}.png'
        if not os.path.exists(p):
            print('missing texture', p)
            _tex[path] = pil_to_tex(Image.new('RGBA', (8, 8), (255, 0, 255, 255)), True)
        else:
            _tex[path] = pil_to_tex(Image.open(p), True, path)
    return _tex[path]


class Sheet:
    """A horizontal strip atlas: anims = {name: (first, count, fps, loop)}."""
    cache = {}

    def __init__(self, img, fw, fh, anims, base=6, cols=None):
        self.fw, self.fh, self.anims, self.base = fw, fh, anims, base
        self.cols = cols or img.width // fw
        self.rows = max(1, img.height // fh)
        self.tex = pil_to_tex(img)
        self.img = img
        self.n = self.cols * self.rows

    def uvr(self, i):
        c, r = i % self.cols, i // self.cols
        return Vec4(c / self.cols, 1 - (r + 1) / self.rows, 1 / self.cols, 1 / self.rows)

    def frame(self, i):
        c, r = i % self.cols, i // self.cols
        return self.img.crop((c * self.fw, r * self.fh, (c + 1) * self.fw, (r + 1) * self.fh))

    @staticmethod
    def foot(ims, lowest):
        """The row the drawing stands on.  Specks of dust under the roots don't count: they used to
        lift whole trees off the ground."""
        rows = []
        for im in ims:
            c = (np.asarray(im)[..., 3] > 0).sum(1)
            r = int(c.argmax())
            while r < len(c) and c[r] >= 2:
                r += 1
            rows.append(r)
        m = int(np.median(rows))
        return m if lowest - m <= 12 else lowest

    @classmethod
    def get(cls, name):
        """'wickman' -> assets/sheets/wickman.png+json ; 'dir:assets/onibi' -> folder of frames ;
        'img:assets/x.png' -> a still."""
        if name in cls.cache:
            return cls.cache[name]
        if name.startswith('dir:') or name.startswith('img:'):
            p = name[4:]
            if name.startswith('img:'):
                files = [p]
            else:
                files = [os.path.join(p, f) for f in os.listdir(p) if f.endswith('.png')]
                files.sort(key=lambda s: int(''.join(c for c in os.path.basename(s) if c.isdigit()) or 0))
            ims = [Image.open(f).convert('RGBA') for f in files]
            w, h = ims[0].size
            st = Image.new('RGBA', (w * len(ims), h))
            for i, im in enumerate(ims):
                st.paste(im, (i * w, 0))
            bb = None
            for im in ims:
                b = im.getbbox()
                if b:
                    bb = b if bb is None else (min(bb[0], b[0]), min(bb[1], b[1]), max(bb[2], b[2]), max(bb[3], b[3]))
            s = cls(st, w, h, {'idle': (0, len(ims), 10, True)}, base=h - cls.foot(ims, bb[3]) if bb else 0)
        else:
            meta = json.load(open(f'assets/sheets/{name}.json'))
            s = cls(Image.open(f'assets/sheets/{name}.png').convert('RGBA'), meta['fw'], meta['fh'],
                    {k: tuple(v) for k, v in meta['anims'].items()}, meta.get('base', 6), meta.get('cols'))
        cls.cache[name] = s
        return s


_quad = None


def unit_quad():
    """A 1x1 quad, origin at its bottom centre."""
    global _quad
    if _quad is None:
        v = np.array([[-.5, 0, 0], [.5, 0, 0], [.5, 1, 0], [-.5, 1, 0]], np.float32)
        node = build_geom(v, np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32), np.ones((4, 4), np.float32),
                          np.zeros((4, 3), np.float32), [[0, 1, 2], [0, 2, 3]], 'quad')
        _quad = NodePath(node)
    return _quad


WHITE = Vec4(1, 1, 1, 1)


class Sprite:
    """An upright billboard. `size` is the height of the whole canvas in world units; the canvas'
    base line sits on y."""

    def __init__(self, r, sheet, pos=(0, 0, 0), size=3.0, anim='idle', parent=None, billboard=True, glow=0.0,
                 tint=(1, 1, 1), flip=False, local=(0, 0, 0)):
        self.r = r
        self.sheet = Sheet.get(sheet) if isinstance(sheet, str) else sheet
        self.np = unit_quad().copyTo(parent or r.world)
        self.np.setShader(r.sh_sprite, 10)
        self.np.setTexture(self.sheet.tex, 10)
        self.np.setTwoSided(True)
        if billboard:
            self.np.setBillboardAxis()
        self.size, self.flip = size, flip
        self.np.setShaderInputs(tint=Vec4(*tint, 1), flash=Vec4(0, 0, 0, 0), dissolve=0.0, glow=glow,
                                edge_hot=Vec3(1, .86, .52), edge_cold=Vec3(.92, .36, .1), local_l=Vec3(*local),
                                cells=Vec2(self.sheet.fw / 2, self.sheet.fh / 2), uvr=self.sheet.uvr(0))
        self.sx = self.sy = 1.0
        self._scale()
        self.pos = Vec3(*pos)
        self.lift = 0.0
        self._place()
        self.gone = False
        self.anim, self.i, self.t, self.speed = None, 0, 0.0, 1.0
        self.done = False
        self._tint = Vec4(*tint, 1)
        self.play(anim)
        self.t = random.random() * 0.1

    def _scale(self):
        w = self.size * self.sheet.fw / self.sheet.fh * self.sx
        self.np.setScale(-w if self.flip else w, self.size * self.sy, 1)

    def squash(self, sx, sy):
        self.sx, self.sy = sx, sy
        self._scale()
        self._place()

    def _place(self):
        self.np.setPos(self.pos.x, self.pos.y - self.size * self.sy * self.sheet.base / self.sheet.fh + self.lift, self.pos.z)

    def move(self, x, y, z):
        self.pos = Vec3(x, y, z)
        self._place()

    def set_flip(self, f):
        if f != self.flip:
            self.flip = f
            self._scale()

    def play(self, anim, restart=False, speed=1.0):
        self.speed = speed
        if anim not in self.sheet.anims:
            anim = 'idle' if 'idle' in self.sheet.anims else next(iter(self.sheet.anims))
        if anim == self.anim and not restart:
            return
        self.anim, self.i, self.t, self.done = anim, 0, 0.0, False
        self._show()

    def _show(self):
        a = self.sheet.anims[self.anim]
        self.np.setShaderInput('uvr', self.sheet.uvr(a[0] + self.i))

    def set_frame(self, k):
        """k in 0..1 through the current animation (attacks drive their own timing)."""
        a = self.sheet.anims[self.anim]
        i = max(0, min(a[1] - 1, int(k * a[1])))
        if i != self.i:
            self.i = i
            self._show()

    def tick(self, dt):
        first, n, fps, loop = self.sheet.anims[self.anim]
        if n < 2 or fps <= 0:
            return
        self.t += dt * self.speed
        if self.t >= 1.0 / fps:
            self.t = 0.0
            if self.i + 1 < n:
                self.i += 1
            elif loop:
                self.i = 0
            else:
                self.done = True
                return
            self._show()

    def tint(self, r, g, b, a=1.0):
        self._tint = Vec4(r, g, b, a)
        self.np.setShaderInput('tint', self._tint)

    def alpha(self, a):
        self._tint.w = a
        self.np.setShaderInput('tint', self._tint)

    def flash(self, r, g, b, a):
        self.np.setShaderInput('flash', Vec4(r, g, b, a))

    def set(self, **kw):
        self.np.setShaderInputs(**kw)

    def show(self, on=True):
        self.np.show() if on else self.np.hide()

    def remove(self):
        if not self.gone:
            self.gone = True
            self.np.removeNode()
            self.np = NodePath('gone')           # whoever still holds us may go on talking to nobody


class MeshBatch:
    """Accumulates geometry per texture; flush() makes one GeomNode per (texture, chunk)."""

    def __init__(self, chunk=36.0):
        self.chunk = chunk
        self.b = {}

    def poly(self, tex, pts, uvs, col=(1, 1, 1, 1), bake=None):
        """A convex fan. pts: list of (x,y,z)."""
        cx = sum(p[0] for p in pts) / len(pts)
        cz = sum(p[2] for p in pts) / len(pts)
        key = (tex, int(cx // self.chunk), int(cz // self.chunk))
        b = self.b.setdefault(key, ([], [], [], [], []))
        k = len(b[0])
        b[0].extend(pts)
        b[1].extend(uvs)
        b[2].extend([col] * len(pts) if not isinstance(col, list) else col)
        b[3].extend(bake if bake is not None else [None] * len(pts))
        for i in range(1, len(pts) - 1):
            b[4].append((k, k + i, k + i + 1))

    def box(self, tex, x0, y0, z0, x1, y1, z1, scale=2.0, col=(1, 1, 1, 1), faces='nsewtb', top=None):
        s = scale
        top = top or tex
        F = {'s': [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], 'n': [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
             'w': [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], 'e': [(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)]}
        for f in faces:
            if f in F:
                p = F[f]
                h = 0 if f in 'ns' else 2
                self.poly(tex, p, [(v[h] / s, v[1] / s) for v in p], col)
            elif f == 't':
                p = [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]
                self.poly(top, p, [(v[0] / s, v[2] / s) for v in p], col)
            else:
                p = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]
                self.poly(tex, p, [(v[0] / s, v[2] / s) for v in p], col)

    def cyl(self, tex, x, y0, z, r0, h, r1=None, sides=12, scale=3.0, col=(1, 1, 1, 1), cap=True, jag=None, axis='y'):
        r1 = r0 if r1 is None else r1
        tops = [h - (jag.uniform(0, h * .22) if jag else 0) for _ in range(sides)]

        def P(a, r, y):
            if axis == 'y':
                return (x + math.cos(a) * r, y0 + y, z + math.sin(a) * r)
            if axis == 'x':
                return (x + y, y0 + math.cos(a) * r, z + math.sin(a) * r)
            return (x + math.cos(a) * r, y0 + math.sin(a) * r, z + y)
        for k in range(sides):
            a0, a1 = k / sides * math.tau, (k + 1) / sides * math.tau
            t0, t1 = tops[k], tops[(k + 1) % sides]
            u0, u1 = k / sides * 2, (k + 1) / sides * 2
            self.poly(tex, [P(a0, r0, 0), P(a1, r0, 0), P(a1, r1, t1), P(a0, r1, t0)],
                      [(u0, 0), (u1, 0), (u1, t1 / scale), (u0, t0 / scale)], col)
            if cap:
                self.poly(tex, [P(0, 0, sum(tops) / sides), P(a0, r1, t0), P(a1, r1, t1)],
                          [(.5, .5), (math.cos(a0) * .4 + .5, math.sin(a0) * .4 + .5), (math.cos(a1) * .4 + .5, math.sin(a1) * .4 + .5)], col)

    def flush(self, r, parent, light_fn=None):
        out = {}
        for (tex, cx, cz), (v, u, c, bk, t) in self.b.items():
            V = np.array(v, np.float32)
            if light_fn is not None:
                L = light_fn(V)
                for i, x in enumerate(bk):
                    if x is not None:
                        L[i] = x
            else:
                L = np.zeros((len(V), 3), np.float32)
            np_ = parent.attachNewNode(build_geom(V, np.array(u, np.float32), np.array(c, np.float32), L, t, tex))
            np_.setTexture(texture(tex), 5)
            out.setdefault(tex, []).append(np_)
        self.b = {}
        return out


class Foliage:
    """Batched animated billboards. add() then flush(). size = canvas height in world units."""

    def __init__(self, cell=26.0):
        self.cell = cell
        self.items = {}

    def add(self, sheet, x, y, z, size, tint=1.0, glow=0.0, w=1.0):
        s = Sheet.get(sheet)
        y -= size * s.base / s.fh
        if isinstance(tint, (int, float)):
            tint = (tint, tint, tint)
        self.items.setdefault((sheet, int(x // self.cell), int(z // self.cell)), []).append(
            (x, y, z, size * s.fw / s.fh * w, size, random.random(), *tint, 1 - glow))

    def flush(self, r, parent, full=False, fps=None):
        nodes = []
        for (sheet, _, _), lst in self.items.items():
            s = Sheet.get(sheet)
            a = np.array(lst, np.float32)
            n = len(a)
            v = np.repeat(a[:, 0:3], 4, 0)
            q = np.tile(np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32), (n, 1))
            c = np.repeat(a[:, 6:10], 4, 0)
            b = np.repeat(a[:, 3:6], 4, 0)
            idx = (np.arange(n) * 4)[:, None, None] + np.array([[0, 1, 2], [0, 2, 3]])[None]
            np_ = parent.attachNewNode(build_geom(v, q, c, b, idx.reshape(-1, 3), 'fol', bounds_pad=float(a[:, 3:5].max())))
            np_.setShader(r.sh_fol, 10)
            np_.setTexture(s.tex, 10)
            np_.setTwoSided(True)
            np_.setShaderInputs(frames=float(s.n), fps=float(fps or s.anims['idle'][2]), full_bb=1.0 if full else 0.0)
            nodes.append(np_)
        self.items = {}
        return nodes


class Renderer:
    def __init__(self, base, camera, scene, window):
        self.base, self.camera, self.window = base, camera, window
        self.world = NodePath('world')
        self.world.reparentTo(scene)
        self.sh_world = make_shader(WORLD_V, WORLD_F)
        self.sh_sprite = make_shader(SPRITE_V, SPRITE_F)
        self.sh_fol = make_shader(FOL_V, FOL_F)
        self.sh_sky = make_shader(SKY_V, SKY_F)
        self.sh_dome = make_shader(SKY_V, DOME_F)
        self.sh_post = make_shader(POST_V, POST_F)
        self.sh_sea = make_shader(SEA_V, SEA_F)
        self.vm = NodePath('viewmodel')
        self.sky = NodePath('sky')
        self.time = 0.0
        self.lights = []                      # transient: (pos, radius, (r,g,b), life, maxlife)
        self.steady = {}                      # key -> (pos, radius, rgb)
        self.pos_a = PTA_LVecBase4f.emptyArray(MAX_LIGHTS)
        self.col_a = PTA_LVecBase4f.emptyArray(MAX_LIGHTS)
        for root in (self.world, self.vm):
            root.setShader(self.sh_world, 1)
            root.setTwoSided(True)
            root.setShaderInputs(L_pos=self.pos_a, L_col=self.col_a, amb=Vec3(.1), sun_col=Vec3(.1), sun_dir=Vec3(0, 1, 0),
                                 fog=Vec4(0, 0, 0, .05), flick=1.0, eye=Vec3(0), glow=0.0, scroll=Vec2(0, 0), time=0.0, wave=0.0,
                                 cam_right=Vec3(1, 0, 0), cam_up=Vec3(0, 1, 0))
        # viewmodel sprites light themselves
        self.vm.setShaderInputs(fog=Vec4(0, 0, 0, 0))
        self.sky.setShader(self.sh_sky, 1)
        self.sky.setTwoSided(True)
        self.sky.setDepthWrite(False)
        self.sky.setDepthTest(False)
        self.sky.setShaderInput('uvr', Vec4(0, 0, 1, 1))
        self.fx = dict(levels=7.0, ink=1.0, invert=0.0, fade=1.0, white=0.0, hurt=0.0, dread=0.0, gain=1.0, colour=0.0,
                       paper=Vec3(1, .985, .95), warp=0.0)
        self.buf = None
        self.quad = None
        self.size = None
        camera.display_region.setActive(False)
        camera.overlay.hide()                 # a clear sheet we never use; where OpenGL is core only (every Mac) it comes out black
        self.world_cam_lens = base.camLens
        self.vm_lens = PerspectiveLens()
        self.vm_lens.setNearFar(.05, 50)
        self.build_buffers()

    # ── buffers ────────────────────────────────────────────────────────────────────────────
    def build_buffers(self):
        w, h = self.base.win.getXSize(), self.base.win.getYSize()
        if self.size == (w, h) or w < 64 or h < 64:
            return
        self.size = (w, h)
        if self.buf:
            self.base.graphicsEngine.removeWindow(self.buf)
            for c in (self.cam_sky, self.cam_w, self.cam_v):
                c.removeNode()
            self.quad.removeNode()
        px = max(2, int(round(h / 360)))
        rw, rh = w // px, h // px
        self.res = (rw, rh)
        self.px = px
        self.ctex, self.dtex = PTexture('world'), PTexture('depth')
        for t in (self.ctex, self.dtex):
            t.setMagfilter(SamplerState.FTNearest)
            t.setMinfilter(SamplerState.FTNearest)
            t.setWrapU(SamplerState.WMClamp)
            t.setWrapV(SamplerState.WMClamp)
        fb = FrameBufferProperties()
        fb.setRgbColor(True)
        fb.setRgbaBits(16, 16, 16, 0)
        fb.setFloatColor(True)
        fb.setDepthBits(24)
        self.buf = self.base.graphicsEngine.makeOutput(self.base.pipe, 'world', -50, fb, WindowProperties.size(rw, rh),
                                                       GraphicsPipe.BFRefuseWindow, self.base.win.getGsg(), self.base.win)
        self.buf.addRenderTexture(self.ctex, GraphicsOutput.RTMBindOrCopy, GraphicsOutput.RTPColor)
        self.buf.addRenderTexture(self.dtex, GraphicsOutput.RTMBindOrCopy, GraphicsOutput.RTPDepth)
        self.buf.setClearColor(Vec4(0, 0, 0, 1))
        self.buf.setClearColorActive(True)
        self.buf.setClearDepthActive(True)
        self.world_cam_lens.setAspectRatio(w / h)
        self.vm_lens.setAspectRatio(w / h)
        self.vm_lens.setFov(90)

        def cam(name, lens, root, sort, clear_depth, attach):
            from panda3d.core import Camera
            c = NodePath(Camera(name, lens))
            c.reparentTo(attach)
            c.node().setScene(root)
            dr = self.buf.makeDisplayRegion()
            dr.setSort(sort)
            dr.setClearDepthActive(clear_depth)
            dr.setCamera(c)
            return c
        self.cam_sky = cam('sky', self.world_cam_lens, self.sky, 0, False, self.sky)
        self.cam_w = cam('world', self.world_cam_lens, self.base.render, 1, True, self.base.cam)
        self.cam_v = cam('vm', self.vm_lens, self.vm, 2, True, self.vm)
        cm = CardMaker('post')
        cm.setFrameFullscreenQuad()
        self.quad = self.base.render2d.attachNewNode(cm.generate())
        self.quad.setShader(self.sh_post)
        self.quad.setShaderInputs(world=self.ctex, depth=self.dtex, res=Vec2(rw, rh), time=0.0,
                                  nf=Vec2(self.world_cam_lens.getNear(), self.world_cam_lens.getFar()), **self.fx)
        self.quad.setBin('background', 0)
        self.quad.setDepthTest(False)
        self.quad.setDepthWrite(False)

    def build_sky_cam(self):
        """After the sky has been emptied, the eye that looks at it goes back in."""
        self.cam_sky.reparentTo(self.sky)

    def set_fx(self, **kw):
        ch = {k: v for k, v in kw.items() if self.fx.get(k) != v}
        if ch:
            self.fx.update(ch)
            self.quad.setShaderInputs(**ch)

    # ── lights ────────────────────────────────────────────────────────────────────────────
    def flash_light(self, pos, radius, rgb, life=.25):
        self.lights.append([Vec3(*pos), radius, rgb, life, life])

    def mood(self, amb, sun, sun_dir, fog_rgb, fog_density):
        self.mood_v = (Vec3(*amb), Vec3(*sun), Vec3(*sun_dir).normalized(), Vec4(*fog_rgb, fog_density))
        a, s, d, f = self.mood_v
        self.world.setShaderInputs(amb=a, sun_col=s, sun_dir=d, fog=f)
        self.vm.setShaderInputs(amb=a * .6 + Vec3(.42), sun_col=s * .5, sun_dir=d)

    def fog_density(self, k):
        f = Vec4(self.mood_v[3])
        f.w *= k
        self.world.setShaderInput('fog', f)

    def update(self, dt):
        self.time += dt
        if (self.base.win.getXSize(), self.base.win.getYSize()) != self.size:
            self.build_buffers()
        cam = self.base.cam
        p = cam.getPos(self.base.render)
        q = cam.getQuat(self.base.render)
        right, up = q.xform(Vec3(1, 0, 0)), q.xform(Vec3(0, 1, 0))
        flat = Vec3(right.x, 0, right.z)
        flat.normalize()
        self.cam_sky.setQuat(self.cam_sky.getParent(), cam.getQuat(self.base.render))
        t = self.time
        flick = 1 + .05 * math.sin(t * 9) + .04 * math.sin(t * 23.7)
        for li in self.lights:
            li[3] -= dt
        self.lights = [li for li in self.lights if li[3] > 0]
        alls = [(li[0], li[1], li[2], li[3] / li[4]) for li in self.lights] + [(v[0], v[1], v[2], 1.0) for v in self.steady.values()]
        if len(alls) > MAX_LIGHTS:
            alls.sort(key=lambda a: (a[0] - p).length() - a[1])
        for i in range(MAX_LIGHTS):
            if i < len(alls):
                a = alls[i]
                self.pos_a.setElement(i, Vec4(a[0].x, a[0].y, a[0].z, a[1]))
                self.col_a.setElement(i, Vec4(a[2][0] * a[3], a[2][1] * a[3], a[2][2] * a[3], 0))
            else:
                self.pos_a.setElement(i, Vec4(0, -999, 0, .01))
                self.col_a.setElement(i, Vec4(0, 0, 0, 0))
        self.world.setShaderInputs(eye=Vec3(p), time=t, flick=flick, cam_right=flat, cam_up=Vec3(up), L_pos=self.pos_a, L_col=self.col_a)
        self.quad.setShaderInput('time', t)
