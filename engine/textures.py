"""Procedural surface materials (no image files). Each returns a cached bpy Material usable anywhere a colour is."""
import bpy
from lib3d import col, _mats

def _new(key):
    if key in _mats: return None, None
    m = bpy.data.materials.new("tx%d" % len(_mats)); m.use_nodes = True
    _mats[key] = m
    return m, m.node_tree

def _ramp(nt, c0, c1, pos=(0.0, 1.0), constant=False):
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (*col(c0), 1); r.color_ramp.elements[1].color = (*col(c1), 1)
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = pos
    if constant: r.color_ramp.interpolation = "CONSTANT"
    return r

def _coords(nt, scale=1.0):
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    return mp.outputs["Vector"]

def _bump(nt, height_socket, strength=0.3):
    b = nt.nodes.new("ShaderNodeBump"); b.inputs["Strength"].default_value = strength
    nt.links.new(height_socket, b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])

def grass(c0="3f9a2c", c1="6cc23f", stripes=True, scale=1.0):
    m, nt = _new(("grass", c0, c1, stripes, scale))
    if not m: return _mats[("grass", c0, c1, stripes, scale)]
    v = _coords(nt, scale)
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 3.0; n.inputs["Detail"].default_value = 6
    nt.links.new(v, n.inputs["Vector"])
    r = _ramp(nt, c0, c1, (0.35, 0.7)); nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
    out = r.outputs["Color"]
    if stripes:
        w = nt.nodes.new("ShaderNodeTexWave"); w.bands_direction = "X"; w.inputs["Scale"].default_value = 0.08
        nt.links.new(v, w.inputs["Vector"])
        st = _ramp(nt, "000000", "ffffff", (0.5, 0.5), True); nt.links.new(w.outputs["Fac"], st.inputs["Fac"])
        mx = nt.nodes.new("ShaderNodeMixRGB"); mx.blend_type = "MULTIPLY"; mx.inputs["Fac"].default_value = 0.12
        nt.links.new(out, mx.inputs[1]); nt.links.new(st.outputs["Color"], mx.inputs[2]); out = mx.outputs[0]
    nt.links.new(out, nt.nodes["Principled BSDF"].inputs["Base Color"])
    fine = nt.nodes.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 180; nt.links.new(v, fine.inputs["Vector"])
    _bump(nt, fine.outputs["Fac"], 0.35)
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    return m

def concrete(c="c9c6bf", slab=3.0):
    m, nt = _new(("concrete", c, slab))
    if not m: return _mats[("concrete", c, slab)]
    v = _coords(nt, 1.0)
    b = nt.nodes.new("ShaderNodeTexBrick"); b.inputs["Scale"].default_value = 1.0 / slab
    b.inputs["Mortar Size"].default_value = 0.012; b.offset = 0
    b.inputs["Color1"].default_value = (*col(c), 1); b.inputs["Color2"].default_value = (*[x * 0.93 for x in col(c)], 1)
    b.inputs["Mortar"].default_value = (*[x * 0.6 for x in col(c)], 1); b.inputs["Brick Width"].default_value = 1.0; b.inputs["Row Height"].default_value = 1.0
    nt.links.new(v, b.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 25; nt.links.new(v, n.inputs["Vector"])
    mx = nt.nodes.new("ShaderNodeMixRGB"); mx.blend_type = "OVERLAY"; mx.inputs["Fac"].default_value = 0.25
    nt.links.new(b.outputs["Color"], mx.inputs[1]); nt.links.new(n.outputs["Color"], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    return m

def asphalt(c="3d3e44"):
    m, nt = _new(("asphalt", c))
    if not m: return _mats[("asphalt", c)]
    v = _coords(nt, 1.0)
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 60; nt.links.new(v, n.inputs["Vector"])
    r = _ramp(nt, [x * 0.8 for x in col(c)], [min(1, x * 1.3) for x in col(c)]); nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    _bump(nt, n.outputs["Fac"], 0.2)
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    return m

def siding(c="6f9cd9", spacing=0.45):
    m, nt = _new(("siding", c, spacing))
    if not m: return _mats[("siding", c, spacing)]
    v = _coords(nt, 1.0)
    w = nt.nodes.new("ShaderNodeTexWave"); w.bands_direction = "Z"; w.wave_profile = "SAW"
    w.inputs["Scale"].default_value = 1.0 / spacing / 6.2832 * 6.2832 * 0.159
    nt.links.new(v, w.inputs["Vector"])
    r = _ramp(nt, [x * 0.72 for x in col(c)], c, (0.0, 0.25)); nt.links.new(w.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    _bump(nt, w.outputs["Fac"], 0.4)
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
    return m

def brickwall(c="9a8f80", mortar="d8d2c4", scale=0.8, stone=True):
    m, nt = _new(("brick", c, mortar, scale, stone))
    if not m: return _mats[("brick", c, mortar, scale, stone)]
    v = _coords(nt, 1.0)
    b = nt.nodes.new("ShaderNodeTexBrick"); b.inputs["Scale"].default_value = scale
    b.inputs["Color1"].default_value = (*col(c), 1); b.inputs["Color2"].default_value = (*[x * (0.75 if stone else 0.85) for x in col(c)], 1)
    b.inputs["Mortar"].default_value = (*col(mortar), 1); b.inputs["Mortar Size"].default_value = 0.025
    b.inputs["Brick Width"].default_value = 0.9 if stone else 0.5; b.inputs["Row Height"].default_value = 0.4 if stone else 0.2
    nt.links.new(v, b.inputs["Vector"])
    nt.links.new(b.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1
    nt.links.new(b.outputs["Fac"], inv.inputs[1]); _bump(nt, inv.outputs[0], 0.5)
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    return m

def wood(c="a8693a", planks=True, scale=1.0):
    m, nt = _new(("wood", c, planks, scale))
    if not m: return _mats[("wood", c, planks, scale)]
    v = _coords(nt, scale)
    b = nt.nodes.new("ShaderNodeTexBrick"); b.inputs["Scale"].default_value = 0.6
    b.inputs["Brick Width"].default_value = 3.0; b.inputs["Row Height"].default_value = 0.5; b.inputs["Mortar Size"].default_value = 0.01
    b.inputs["Color1"].default_value = (*col(c), 1); b.inputs["Color2"].default_value = (*[x * 0.8 for x in col(c)], 1)
    b.inputs["Mortar"].default_value = (*[x * 0.45 for x in col(c)], 1)
    nt.links.new(v, b.inputs["Vector"])
    w = nt.nodes.new("ShaderNodeTexWave"); w.inputs["Scale"].default_value = 2.5; w.inputs["Distortion"].default_value = 6
    nt.links.new(v, w.inputs["Vector"])
    mx = nt.nodes.new("ShaderNodeMixRGB"); mx.blend_type = "MULTIPLY"; mx.inputs["Fac"].default_value = 0.25
    nt.links.new(b.outputs["Color"], mx.inputs[1]); nt.links.new(w.outputs["Color"], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.45
    return m

def carpet(c="b22a2a"):
    m, nt = _new(("carpet", c))
    if not m: return _mats[("carpet", c)]
    v = _coords(nt, 1.0)
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 300; nt.links.new(v, n.inputs["Vector"])
    r = _ramp(nt, [x * 0.75 for x in col(c)], c); nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    _bump(nt, n.outputs["Fac"], 0.5)
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
    return m

def shingles(c="3b3f52"):
    m, nt = _new(("shingle", c))
    if not m: return _mats[("shingle", c)]
    v = _coords(nt, 1.0)
    b = nt.nodes.new("ShaderNodeTexBrick"); b.inputs["Scale"].default_value = 1.2
    b.inputs["Brick Width"].default_value = 0.6; b.inputs["Row Height"].default_value = 0.3; b.inputs["Mortar Size"].default_value = 0.01
    b.inputs["Color1"].default_value = (*col(c), 1); b.inputs["Color2"].default_value = (*[x * 0.8 for x in col(c)], 1)
    b.inputs["Mortar"].default_value = (*[x * 0.5 for x in col(c)], 1)
    nt.links.new(v, b.inputs["Vector"])
    nt.links.new(b.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    _bump(nt, b.outputs["Fac"], 0.3)
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    return m

def tiles(c1="e8e4dc", c2="c8c2b6", scale=0.5):
    m, nt = _new(("tiles", c1, c2, scale))
    if not m: return _mats[("tiles", c1, c2, scale)]
    v = _coords(nt, 1.0)
    b = nt.nodes.new("ShaderNodeTexBrick"); b.inputs["Scale"].default_value = scale; b.offset = 0
    b.inputs["Brick Width"].default_value = 1.0; b.inputs["Row Height"].default_value = 1.0; b.inputs["Mortar Size"].default_value = 0.015
    b.inputs["Color1"].default_value = (*col(c1), 1); b.inputs["Color2"].default_value = (*col(c2), 1)
    b.inputs["Mortar"].default_value = (0.5, 0.5, 0.5, 1)
    nt.links.new(v, b.inputs["Vector"])
    nt.links.new(b.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.25
    return m

def leaves(c="3f9b3a"):
    m, nt = _new(("leaves", c))
    if not m: return _mats[("leaves", c)]
    v = _coords(nt, 1.0)
    n = nt.nodes.new("ShaderNodeTexVoronoi"); n.inputs["Scale"].default_value = 6; nt.links.new(v, n.inputs["Vector"])
    r = _ramp(nt, [x * 0.65 for x in col(c)], [min(1, x * 1.25) for x in col(c)]); nt.links.new(n.outputs["Distance"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    _bump(nt, n.outputs["Distance"], 0.6)
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    return m

def snow(c0="eef4fb", c1="ffffff", scale=1.0):
    """Packed snow: soft blue-white noise, fine sparkle bump."""
    m, nt = _new(("snow", c0, c1, scale))
    if not m: return _mats[("snow", c0, c1, scale)]
    v = _coords(nt, scale)
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 0.8; n.inputs["Detail"].default_value = 4
    nt.links.new(v, n.inputs["Vector"])
    r = _ramp(nt, c0, c1, (0.3, 0.75)); nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    big = nt.nodes.new("ShaderNodeTexNoise"); big.inputs["Scale"].default_value = 1.6; nt.links.new(v, big.inputs["Vector"])
    _bump(nt, big.outputs["Fac"], 0.25)
    b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.7
    try: b.inputs["Subsurface Weight"].default_value = 0.15
    except Exception: pass
    return m

def rockface(c0="5d6068", c1="8a8e96"):
    m, nt = _new(("rock", c0, c1))
    if not m: return _mats[("rock", c0, c1)]
    v = _coords(nt, 0.08)
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 4; n.inputs["Detail"].default_value = 8
    nt.links.new(v, n.inputs["Vector"])
    r = _ramp(nt, c0, c1, (0.35, 0.65)); nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    _bump(nt, n.outputs["Fac"], 0.6)
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    return m

def snowcap():
    """Mountain material: rock below, snow above (by world height), streaky."""
    m, nt = _new(("snowcap",))
    if not m: return _mats[("snowcap",)]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 6; n.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Generated"], n.inputs["Vector"])
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"
    nt.links.new(sep.outputs["Z"], add.inputs[0])
    mlt = nt.nodes.new("ShaderNodeMath"); mlt.operation = "MULTIPLY"; mlt.inputs[1].default_value = 0.35
    nt.links.new(n.outputs["Fac"], mlt.inputs[0]); nt.links.new(mlt.outputs[0], add.inputs[1])
    r = _ramp(nt, "5a5e68", "f4f7fb", (0.45, 0.5), True); nt.links.new(add.outputs[0], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    _bump(nt, n.outputs["Fac"], 0.5)
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    return m
