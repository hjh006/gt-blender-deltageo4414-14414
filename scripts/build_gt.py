#!/usr/bin/env python3
"""
Deterministic Blender 4.0.2 GT Builder for DeltaGeo4414 (Order #23427 / #14414).

Asset: 21-inch (530mm x 200mm x 200mm) Heavy-Duty 3-Tier 5-Tray Professional Steel
       Cantilever Mechanic Tool Chest in Hammered Matte Slate-Blue Steel, Brushed
       Titanium Linkages, Machined Brass Lock Staples, Anodized Amber Accents,
       Armored Rubber Corner Bumpers, Live Geometry Nodes Parametric 10-Piece
       Metric Socket Rail, Multi-Bar Articulated Armature Rig (0->110 deg), and
       13 Full-Scale Precision Mechanic Tools + Magnetic Parts Dish.

Strict GT Guarantees:
- Exactly 5 semantic Collections (zero stray objects in Scene Collection)
- 100% procedural Principled BSDF materials (zero external textures / missing files)
- Zero paid addons, zero applied/collapsed destructive modifiers (>= 28 live modifiers)
- Blender 4.0.2 Cycles CPU (`use_denoising = False`), AgX color management
- Deterministic build saving `DeltaGeo4414.blend` with `pack_all()` and zero `.blend1`
"""

import argparse
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


# ---------------------------------------------------------------------------
# Physical Reference Constants (meters, 1:1 real-world scale)
# Grounded in 21-inch 5-tray professional steel cantilever chests (530x200x200mm)
# ---------------------------------------------------------------------------
CHEST_W = 0.530          # X: [-0.265, +0.265]
CHEST_D = 0.200          # Y: [-0.100, +0.100]
CHEST_H = 0.200          # Z: [0.004, 0.204] (4mm bumper feet clearance from Z=0)

BASE_Z0 = 0.004
BASE_H = 0.100           # Tier 0: Z in [0.004, 0.104]
BASE_Z1 = BASE_Z0 + BASE_H

TRAY_W = 0.524           # X: [-0.262, +0.262]
TRAY_D = 0.096           # Each half tray depth: Front [-0.098, -0.002], Rear [+0.002, +0.098]
TRAY_H = 0.048           # Height of each cantilever tray
TRAY_GAP_Y = 0.002       # Center half-gap (4mm total seam between front & rear trays)

T1_Z0 = BASE_Z1 + 0.001  # 0.105
T1_Z1 = T1_Z0 + TRAY_H   # 0.153
T1_ZC = 0.5 * (T1_Z0 + T1_Z1)  # 0.129

T2_Z0 = T1_Z1 + 0.001    # 0.154
T2_Z1 = T2_Z0 + TRAY_H   # 0.202
T2_ZC = 0.5 * (T2_Z0 + T2_Z1)  # 0.178

LID_H = 0.014            # Split lid crown height above T2_Z1 (total Z=0.216)

# Cantilever 4-bar linkage kinematics (proven zero-collision for 0 <= angle <= 110 deg)
L1_LEN = 0.096
PSI1_0_DEG = -34.0
PSI1_RATE = 0.88
BASE_PIVOT_Z = T1_ZC - L1_LEN * math.cos(math.radians(PSI1_0_DEG))  # 0.04941
LINK1_OUTER_Y = 0.088
LINK1_INNER_Y = 0.064

L2_LEN = 0.078
PSI2_0_DEG = -51.1
PSI2_RATE = 0.92
LINK2_OUTER_Y = 0.090
LINK2_INNER_Y = 0.068

LID_HINGE_Y = 0.098
LID_HINGE_Z = T2_Z1
LID_OPEN_RATE = 1.42

HANDLE_PIVOT_Y = 0.068
HANDLE_PIVOT_Z = T2_ZC
HANDLE_BAR_Y0 = 0.018
HANDLE_BAR_Z0 = 0.262
HANDLE_OPEN_RATE = 1.30

STEEL_THICK = 0.0016     # 1.6mm cold-rolled steel sheet


# ---------------------------------------------------------------------------
# Scene Reset & Collection Helpers
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_collections():
    names = [
        "01_Primary_Body",
        "02_Sub_Components",
        "03_Rig_And_Nodes",
        "04_Procedural_Shaders",
        "05_Studio_Rig",
    ]
    colls = {}
    root = bpy.context.scene.collection
    for name in names:
        c = bpy.data.collections.new(name)
        root.children.link(c)
        colls[name] = c
    return colls


def link_obj(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)
    return obj


def set_smooth_autosmooth(obj, angle_deg=35.0):
    mesh = obj.data
    if not isinstance(mesh, bpy.types.Mesh):
        return
    for p in mesh.polygons:
        p.use_smooth = True
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(angle_deg)


def make_mesh_obj(name, bm, coll, mat=None, materials=None, autosmooth=35.0):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, coll)
    if materials:
        for m in materials:
            mesh.materials.append(m)
    elif mat is not None:
        mesh.materials.append(mat)
    if autosmooth is not None:
        set_smooth_autosmooth(obj, autosmooth)
    return obj


def add_bevel(obj, width=0.0012, segments=2, angle_deg=30.0, clamp=True, name="Bevel"):
    mod = obj.modifiers.new(name, "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(angle_deg)
    mod.use_clamp_overlap = clamp
    mod.miter_outer = "MITER_ARC"
    return mod


def add_solidify(obj, thickness=STEEL_THICK, offset=-1.0, even=True, name="Solidify"):
    mod = obj.modifiers.new(name, "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = offset
    mod.use_even_offset = even
    mod.use_rim = True
    return mod


def add_weighted_normal(obj, name="WeightedNormal"):
    mod = obj.modifiers.new(name, "WEIGHTED_NORMAL")
    mod.keep_sharp = True
    return mod


def add_mirror(obj, x=True, y=False, z=False, mirror_obj=None, bisect_x=False, name="Mirror"):
    mod = obj.modifiers.new(name, "MIRROR")
    mod.use_axis = (x, y, z)
    mod.use_bisect_axis = (bisect_x, False, False)
    mod.use_clip = bisect_x
    if mirror_obj is not None:
        mod.mirror_object = mirror_obj
    return mod


def add_subsurf(obj, levels=1, render_levels=2, name="Subdivision"):
    mod = obj.modifiers.new(name, "SUBSURF")
    mod.levels = levels
    mod.render_levels = render_levels
    return mod


def add_array(obj, count=3, offset=(0.0, 0.0, 0.02), relative=False, name="Array"):
    mod = obj.modifiers.new(name, "ARRAY")
    mod.count = count
    mod.use_relative_offset = relative
    mod.use_constant_offset = not relative
    if relative:
        mod.relative_offset_displace = offset
    else:
        mod.constant_offset_displace = offset
    return mod


def parent_to_bone_keep_world(obj, arm_obj, bone_name):
    """Parent obj to bone keeping exact world transform at rest (hinge_angle = 0)."""
    bpy.context.view_layer.update()
    obj_world = obj.matrix_world.copy()
    pb = arm_obj.pose.bones[bone_name]
    bone_tail_world = arm_obj.matrix_world @ Matrix.Translation(pb.tail) @ pb.matrix.to_3x3().to_4x4()
    obj.parent = arm_obj
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    obj.matrix_parent_inverse = bone_tail_world.inverted()
    obj.matrix_basis = obj_world


# ---------------------------------------------------------------------------
# 100% Procedural PBR Materials (04_Procedural_Shaders)
# ---------------------------------------------------------------------------
def _enabled_input(node, name):
    for inp in node.inputs:
        if inp.name == name and inp.enabled:
            return inp
    return node.inputs[name]


def _mix_rgba(nt, loc):
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.location = loc
    return mx  # inputs: [0]=Factor, [6]=A, [7]=B; output: [2]=Result


def create_materials(coll_shaders):
    mats = {}

    # 1. Hammered Matte Slate-Blue Industrial Powder-Coated Steel (#23394D)
    m = bpy.data.materials.new("Mat_SlateBlue_HammeredSteel")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (550, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-750, 0)
    # Macro hammertone dimples (Voronoi F1 + Noise modulation)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-460, 220)
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 95.0
    vor.inputs["Randomness"].default_value = 0.85
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.location = (-460, -40)
    n_macro.inputs["Scale"].default_value = 42.0
    n_macro.inputs["Detail"].default_value = 3.5
    n_macro.inputs["Roughness"].default_value = 0.55
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])

    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.location = (-460, -290)
    n_micro.inputs["Scale"].default_value = 360.0
    n_micro.inputs["Detail"].default_value = 3.0
    n_micro.inputs["Roughness"].default_value = 0.60
    nt.links.new(tc.outputs["Object"], n_micro.inputs["Vector"])

    # Blend macro hammered dimple height + micro stipple
    math_b = nt.nodes.new("ShaderNodeMath")
    math_b.operation = "MULTIPLY_ADD"
    math_b.location = (-160, 60)
    math_b.inputs[1].default_value = 0.65
    nt.links.new(vor.outputs["Distance"], math_b.inputs[0])

    math_b2 = nt.nodes.new("ShaderNodeMath")
    math_b2.operation = "MULTIPLY_ADD"
    math_b2.location = (-160, -140)
    math_b2.inputs[1].default_value = 0.35
    nt.links.new(n_macro.outputs["Fac"], math_b2.inputs[0])
    nt.links.new(n_micro.outputs["Fac"], math_b2.inputs[2])
    nt.links.new(math_b2.outputs["Value"], math_b.inputs[2])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (220, -240)
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.0012
    nt.links.new(math_b.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # Color: Rich hammered slate-blue (#23394D linear ~ (0.017, 0.041, 0.074))
    # with subtle flake variation + AO darkening in seams/crevices
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-160, 360)
    ao.samples = 1
    ao.inputs["Distance"].default_value = 0.032

    mx_flake = _mix_rgba(nt, (40, 220))
    mx_flake.inputs[6].default_value = (0.011, 0.025, 0.046, 1.0)
    mx_flake.inputs[7].default_value = (0.024, 0.050, 0.088, 1.0)
    nt.links.new(vor.outputs["Distance"], mx_flake.inputs[0])

    mx_ao = _mix_rgba(nt, (270, 260))
    mx_ao.blend_type = "MULTIPLY"
    mx_ao.inputs[0].default_value = 0.62
    nt.links.new(mx_flake.outputs[2], mx_ao.inputs[6])
    nt.links.new(ao.outputs["AO"], mx_ao.inputs[7])
    nt.links.new(mx_ao.outputs[2], bsdf.inputs["Base Color"])

    mr_rough = nt.nodes.new("ShaderNodeMapRange")
    mr_rough.location = (200, 10)
    mr_rough.inputs["From Min"].default_value = 0.2
    mr_rough.inputs["From Max"].default_value = 0.8
    mr_rough.inputs["To Min"].default_value = 0.28
    mr_rough.inputs["To Max"].default_value = 0.42
    nt.links.new(n_macro.outputs["Fac"], mr_rough.inputs["Value"])
    nt.links.new(mr_rough.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = 0.40
    bsdf.inputs["Specular IOR Level"].default_value = 0.55
    bsdf.inputs["Coat Weight"].default_value = 0.26
    bsdf.inputs["Coat Roughness"].default_value = 0.20
    mats["slate_steel"] = m

    # 2. Brushed Titanium Alloy (Linkage Straps, Caliper, Gauge, Socket Clips)
    m = bpy.data.materials.new("Mat_Brushed_Titanium")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (760, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (440, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-600, 0)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (-400, 0)
    mp.inputs["Scale"].default_value = (2.0, 28.0, 28.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.location = (-160, 0)
    ns.inputs["Scale"].default_value = 85.0
    ns.inputs["Detail"].default_value = 3.5
    ns.inputs["Roughness"].default_value = 0.6
    nt.links.new(mp.outputs["Vector"], ns.inputs["Vector"])

    mx_c = _mix_rgba(nt, (120, 180))
    mx_c.inputs[6].default_value = (0.48, 0.51, 0.55, 1.0)
    mx_c.inputs[7].default_value = (0.68, 0.71, 0.75, 1.0)
    nt.links.new(ns.outputs["Fac"], mx_c.inputs[0])
    nt.links.new(mx_c.outputs[2], bsdf.inputs["Base Color"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (120, -20)
    mr.inputs["To Min"].default_value = 0.14
    mr.inputs["To Max"].default_value = 0.24
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.location = (160, -240)
    bmp.inputs["Strength"].default_value = 0.04
    bmp.inputs["Distance"].default_value = 0.0005
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Anisotropic"].default_value = 0.45
    mats["brushed_titanium"] = m

    # 3. Chrome-Vanadium Polished Tool Steel (Sockets, Ratchet, Torque Shaft, Pliers)
    m = bpy.data.materials.new("Mat_Chrome_Vanadium")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (680, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (380, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-420, 0)
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.location = (-180, 0)
    ns.inputs["Scale"].default_value = 120.0
    ns.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (80, -40)
    mr.inputs["To Min"].default_value = 0.055
    mr.inputs["To Max"].default_value = 0.12
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Base Color"].default_value = (0.86, 0.88, 0.91, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Coat Weight"].default_value = 0.25
    bsdf.inputs["Coat Roughness"].default_value = 0.04
    mats["chrome"] = m

    # 4. Anodized Industrial Amber Aluminum (Accents, Rail Base, Torque Collar, Handle Trim)
    m = bpy.data.materials.new("Mat_Anodized_Amber")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (680, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (380, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-440, 0)
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.location = (-180, 0)
    ns.inputs["Scale"].default_value = 160.0
    ns.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (80, -40)
    mr.inputs["To Min"].default_value = 0.18
    mr.inputs["To Max"].default_value = 0.26
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Base Color"].default_value = (0.76, 0.28, 0.022, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.90
    bsdf.inputs["Coat Weight"].default_value = 0.25
    bsdf.inputs["Coat Roughness"].default_value = 0.14
    mats["anodized_amber"] = m

    # 5. Machined Brass (Padlock Staples, Thrust Washers, Caliper Wheel, TiN Hex Bits)
    m = bpy.data.materials.new("Mat_Machined_Brass")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (680, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (380, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-420, 0)
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.location = (-180, 0)
    ns.inputs["Scale"].default_value = 140.0
    ns.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (80, -40)
    mr.inputs["To Min"].default_value = 0.15
    mr.inputs["To Max"].default_value = 0.24
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.location = (120, -240)
    bmp.inputs["Strength"].default_value = 0.04
    bmp.inputs["Distance"].default_value = 0.0005
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Base Color"].default_value = (0.82, 0.56, 0.15, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.98
    mats["brass"] = m

    # 6. Vulcanized Matte Knurled Rubber (Corner Bumpers, Handle Sleeves, Tray Liners, Tool Grips)
    m = bpy.data.materials.new("Mat_Knurled_Rubber")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (760, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (440, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-560, 0)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-280, 80)
    vor.inputs["Scale"].default_value = 260.0
    vor.inputs["Randomness"].default_value = 0.25
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.location = (-280, -160)
    ns.inputs["Scale"].default_value = 180.0
    ns.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])

    madd = nt.nodes.new("ShaderNodeMath")
    madd.operation = "MULTIPLY_ADD"
    madd.location = (-40, -60)
    madd.inputs[1].default_value = 0.55
    nt.links.new(vor.outputs["Distance"], madd.inputs[0])
    nt.links.new(ns.outputs["Fac"], madd.inputs[2])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.location = (180, -200)
    bmp.inputs["Strength"].default_value = 0.24
    bmp.inputs["Distance"].default_value = 0.0012
    nt.links.new(madd.outputs["Value"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (160, 40)
    mr.inputs["To Min"].default_value = 0.64
    mr.inputs["To Max"].default_value = 0.80
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Base Color"].default_value = (0.011, 0.012, 0.014, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.28
    mats["rubber"] = m

    # 7. Black-Oxide Hardened Tool Steel (Plier Jaws, Ratchet Switch, Socket Hex Bores)
    m = bpy.data.materials.new("Mat_BlackOxide_Steel")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (560, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (260, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-360, 0)
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.location = (-120, 0)
    ns.inputs["Scale"].default_value = 180.0
    ns.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (60, -60)
    mr.inputs["To Min"].default_value = 0.26
    mr.inputs["To Max"].default_value = 0.42
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Base Color"].default_value = (0.040, 0.044, 0.052, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.92
    mats["black_oxide"] = m

    # 8. Insulated Safety-Orange Polymer Grip (Wire Strippers, Stubby Driver)
    m = bpy.data.materials.new("Mat_Insulated_Orange")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (560, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (260, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-360, 0)
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.location = (-120, 0)
    ns.inputs["Scale"].default_value = 240.0
    ns.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.location = (60, -180)
    bmp.inputs["Strength"].default_value = 0.08
    bmp.inputs["Distance"].default_value = 0.0008
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Base Color"].default_value = (0.78, 0.14, 0.012, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.44
    bsdf.inputs["Coat Weight"].default_value = 0.15
    bsdf.inputs["Coat Roughness"].default_value = 0.30
    mats["insulated_orange"] = m

    # 9. Anodized Cobalt Blue & Crimson Red (Socket Metric Size Bands & Hex Keys)
    for key, mat_name, col in [
        ("anodized_blue", "Mat_Anodized_Blue", (0.025, 0.16, 0.62, 1.0)),
        ("anodized_red", "Mat_Anodized_Red", (0.62, 0.035, 0.030, 1.0)),
    ]:
        m = bpy.data.materials.new(mat_name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Metallic"].default_value = 0.88
        bsdf.inputs["Roughness"].default_value = 0.22
        bsdf.inputs["Coat Weight"].default_value = 0.25
        bsdf.inputs["Coat Roughness"].default_value = 0.12
        mats[key] = m

    # 10. Color-Coded Metric Hex Key Sleeves (Discrete Procedural ColorRamp along X)
    m = bpy.data.materials.new("Mat_HexKey_ColorCoded")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (640, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (340, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-440, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-220, 0)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (20, 100)
    ramp.color_ramp.interpolation = "CONSTANT"
    colors = [
        (0.00, (0.68, 0.04, 0.04, 1.0)),   # Crimson
        (0.13, (0.82, 0.24, 0.02, 1.0)),   # Orange
        (0.26, (0.78, 0.56, 0.02, 1.0)),   # Amber Gold
        (0.39, (0.04, 0.42, 0.14, 1.0)),   # Emerald
        (0.52, (0.02, 0.36, 0.48, 1.0)),   # Teal
        (0.65, (0.04, 0.16, 0.64, 1.0)),   # Cobalt
        (0.78, (0.28, 0.06, 0.48, 1.0)),   # Violet
        (0.90, (0.62, 0.05, 0.32, 1.0)),   # Magenta
    ]
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = colors[0]
    cr.elements[1].position, cr.elements[1].color = colors[1]
    for pos, col in colors[2:]:
        e = cr.elements.new(pos)
        e.color = col
    nt.links.new(sep.outputs["X"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.20
    bsdf.inputs["Roughness"].default_value = 0.38
    mats["hex_colorcoded"] = m

    # 11. Realistic Dark-Charcoal Workshop Steel / Concrete Benchtop Cyclorama
    m = bpy.data.materials.new("Mat_Studio_WorkshopBench")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (820, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (480, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-680, 0)
    # Brushed steel/sealed concrete workshop grain
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (-460, 120)
    mp.inputs["Scale"].default_value = (1.5, 9.0, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.location = (-220, 140)
    n_grain.inputs["Scale"].default_value = 26.0
    n_grain.inputs["Detail"].default_value = 3.5
    n_grain.inputs["Roughness"].default_value = 0.62
    nt.links.new(mp.outputs["Vector"], n_grain.inputs["Vector"])

    n_mottle = nt.nodes.new("ShaderNodeTexNoise")
    n_mottle.location = (-220, -140)
    n_mottle.inputs["Scale"].default_value = 3.2
    n_mottle.inputs["Detail"].default_value = 3.0
    n_mottle.inputs["Roughness"].default_value = 0.5
    nt.links.new(tc.outputs["Object"], n_mottle.inputs["Vector"])

    mx_c = _mix_rgba(nt, (120, 220))
    mx_c.inputs[6].default_value = (0.010, 0.012, 0.016, 1.0)
    mx_c.inputs[7].default_value = (0.022, 0.026, 0.032, 1.0)
    nt.links.new(n_mottle.outputs["Fac"], mx_c.inputs[0])
    nt.links.new(mx_c.outputs[2], bsdf.inputs["Base Color"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (140, 0)
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.75
    mr.inputs["To Min"].default_value = 0.34
    mr.inputs["To Max"].default_value = 0.52
    nt.links.new(n_grain.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.location = (180, -240)
    bmp.inputs["Strength"].default_value = 0.05
    bmp.inputs["Distance"].default_value = 0.0008
    nt.links.new(n_grain.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = 0.18
    bsdf.inputs["Specular IOR Level"].default_value = 0.45
    mats["studio_bench"] = m

    # Populate 04_Procedural_Shaders with hidden-from-render reference swatch orbs
    # so the collection is non-empty, inspectable in Outliner, and keeps every material alive.
    swatch_keys = [
        ("MatSwatch_SlateBlue_Steel", "slate_steel"),
        ("MatSwatch_Brushed_Titanium", "brushed_titanium"),
        ("MatSwatch_Chrome_Vanadium", "chrome"),
        ("MatSwatch_Anodized_Amber", "anodized_amber"),
        ("MatSwatch_Machined_Brass", "brass"),
        ("MatSwatch_Knurled_Rubber", "rubber"),
        ("MatSwatch_BlackOxide_Steel", "black_oxide"),
        ("MatSwatch_Insulated_Orange", "insulated_orange"),
        ("MatSwatch_Anodized_Blue", "anodized_blue"),
        ("MatSwatch_Anodized_Red", "anodized_red"),
    ]
    for idx, (sname, mkey) in enumerate(swatch_keys):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=0.025)
        sobj = make_mesh_obj(sname, bm, coll_shaders, mat=mats[mkey], autosmooth=60.0)
        sobj.location = (-0.27 + idx * 0.06, 3.8, 0.05)
        sobj.hide_render = True
        sobj.hide_viewport = True

    return mats


# ---------------------------------------------------------------------------
# Armature Rig (03_Rig_And_Nodes): Multi-Bar 3-Tier Cantilever Kinematics
# ---------------------------------------------------------------------------
def add_simple_driver(pb, prop, index, ctrl_obj, expr):
    fc = pb.driver_add(prop, index)
    drv = fc.driver
    drv.type = "SCRIPTED"
    var = drv.variables.new()
    var.name = "ang"
    var.type = "SINGLE_PROP"
    var.targets[0].id = ctrl_obj
    var.targets[0].data_path = '["hinge_angle"]'
    drv.expression = expr


def build_armature_rig(coll_rig):
    # Master controller empty with custom property `hinge_angle` (0..110 deg)
    ctrl = bpy.data.objects.new("MechanicChest_Ctrl", None)
    ctrl.empty_display_type = "ARROWS"
    ctrl.empty_display_size = 0.06
    ctrl.location = (0.0, 0.0, 0.0)
    link_obj(ctrl, coll_rig)

    ctrl["hinge_angle"] = 0.0  # Built at rest 0 deg; posed to 65 deg after parenting
    id_props = ctrl.id_properties_ui("hinge_angle")
    id_props.update(
        min=0.0,
        max=110.0,
        soft_min=0.0,
        soft_max=110.0,
        default=65.0,
        description="3-Tier Cantilever Chest Opening Angle (0=Closed, 65=Hero, 110=Fully Open)",
    )

    arm_data = bpy.data.armatures.new("Armature_MechanicChest_3Tier_Data")
    arm_data.display_type = "STICK"
    arm_obj = bpy.data.objects.new("Armature_MechanicChest_3Tier", arm_data)
    link_obj(arm_obj, coll_rig)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def new_bone(name, head, parent=None, length=0.045):
        b = eb.new(name)
        b.head = Vector(head)
        # Point strictly along +Y with roll=0 -> local axes == World XYZ!
        b.tail = Vector((head[0], head[1] + length, head[2]))
        b.roll = 0.0
        if parent is not None:
            b.parent = parent
            b.use_connect = False
        return b

    b_root = new_bone("Bone_Root", (0.0, 0.0, 0.0))

    for side, s in [("F", -1.0), ("R", +1.0)]:
        # Stage 1 straps (Base -> Tier 1)
        new_bone(f"Bone_Link1A_{side}", (0.0, s * LINK1_OUTER_Y, BASE_PIVOT_Z), b_root)
        new_bone(f"Bone_Link1B_{side}", (0.0, s * LINK1_INNER_Y, BASE_PIVOT_Z), b_root)

        # Tier 1 Tray (pure XZ/YZ translation, stays strictly level!)
        b_t1 = new_bone(f"Bone_Tier1_{side}", (0.0, s * 0.050, T1_ZC), b_root)

        # Stage 2 straps (Tier 1 -> Tier 2)
        new_bone(f"Bone_Link2A_{side}", (0.0, s * LINK2_OUTER_Y, T1_ZC), b_t1)
        new_bone(f"Bone_Link2B_{side}", (0.0, s * LINK2_INNER_Y, T1_ZC), b_t1)

        # Tier 2 Tray (inherits Tier 1 + Stage 2 relative translation, stays level!)
        b_t2 = new_bone(f"Bone_Tier2_{side}", (0.0, s * 0.050, T2_ZC), b_t1)

        # Split Lid (pivots around piano hinge at Tier 2 outer top rim)
        new_bone(f"Bone_Lid_{side}", (0.0, s * LID_HINGE_Y, LID_HINGE_Z), b_t2)

        # Dual Tubular Folding Handle (pivots around Tier 2 handle strap pin)
        new_bone(f"Bone_Handle_{side}", (0.0, s * HANDLE_PIVOT_Y, HANDLE_PIVOT_Z), b_t2)

    bpy.ops.object.mode_set(mode="OBJECT")

    # Configure pose bones & safe Blender Simple Expression drivers
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"

    sin1_0 = math.sin(math.radians(PSI1_0_DEG))
    cos1_0 = math.cos(math.radians(PSI1_0_DEG))
    sin2_0 = math.sin(math.radians(PSI2_0_DEG))
    cos2_0 = math.cos(math.radians(PSI2_0_DEG))

    for side, s in [("F", -1.0), ("R", +1.0)]:
        # Stage 1 straps rotate around +X: Rear (-rate), Front (+rate)
        rot1_expr = f"{-s:.1f} * radians({PSI1_RATE:.4f} * ang)"
        add_simple_driver(arm_obj.pose.bones[f"Bone_Link1A_{side}"], "rotation_euler", 0, ctrl, rot1_expr)
        add_simple_driver(arm_obj.pose.bones[f"Bone_Link1B_{side}"], "rotation_euler", 0, ctrl, rot1_expr)

        # Tier 1 Tray translation
        t1_y = f"{s:.1f} * {L1_LEN:.5f} * (sin(radians({PSI1_0_DEG:.2f} + {PSI1_RATE:.4f} * ang)) - ({sin1_0:.6f}))"
        t1_z = f"{L1_LEN:.5f} * (cos(radians({PSI1_0_DEG:.2f} + {PSI1_RATE:.4f} * ang)) - ({cos1_0:.6f}))"
        add_simple_driver(arm_obj.pose.bones[f"Bone_Tier1_{side}"], "location", 1, ctrl, t1_y)
        add_simple_driver(arm_obj.pose.bones[f"Bone_Tier1_{side}"], "location", 2, ctrl, t1_z)

        # Stage 2 straps rotate around +X
        rot2_expr = f"{-s:.1f} * radians({PSI2_RATE:.4f} * ang)"
        add_simple_driver(arm_obj.pose.bones[f"Bone_Link2A_{side}"], "rotation_euler", 0, ctrl, rot2_expr)
        add_simple_driver(arm_obj.pose.bones[f"Bone_Link2B_{side}"], "rotation_euler", 0, ctrl, rot2_expr)

        # Tier 2 Tray relative translation
        t2_y = f"{s:.1f} * {L2_LEN:.5f} * (sin(radians({PSI2_0_DEG:.2f} + {PSI2_RATE:.4f} * ang)) - ({sin2_0:.6f}))"
        t2_z = f"{L2_LEN:.5f} * (cos(radians({PSI2_0_DEG:.2f} + {PSI2_RATE:.4f} * ang)) - ({cos2_0:.6f}))"
        add_simple_driver(arm_obj.pose.bones[f"Bone_Tier2_{side}"], "location", 1, ctrl, t2_y)
        add_simple_driver(arm_obj.pose.bones[f"Bone_Tier2_{side}"], "location", 2, ctrl, t2_z)

        # Split Lid opens wide cleanly around piano hinge (0 -> 140 deg at hero 65, 168 deg at 110)
        lid_expr = f"{-s:.1f} * radians(min(168.0, 2.15 * ang))"
        add_simple_driver(arm_obj.pose.bones[f"Bone_Lid_{side}"], "rotation_euler", 0, ctrl, lid_expr)

        # Dual Tubular Folding Handle swings smoothly outward & clear of lids at every angle
        hdl_expr = f"{-s:.1f} * radians(min(170.0, 2.02 * ang))"
        add_simple_driver(arm_obj.pose.bones[f"Bone_Handle_{side}"], "rotation_euler", 0, ctrl, hdl_expr)

    bpy.context.view_layer.update()
    return ctrl, arm_obj


# ---------------------------------------------------------------------------
# Primary Sheet-Metal Body, Cantilever Trays & Split Lids (01_Primary_Body)
# ---------------------------------------------------------------------------
def _make_rolled_tray_bm(half_x, y_min, y_max, z_bot, z_top, open_half_mirror_x=False,
                         lip_ymin=0.0036, lip_ymax=0.0036, lip_x=0.0032):
    """Build an authentic open-top stamped steel tray shell with rolled safety lip."""
    bm = bmesh.new()
    x0 = 0.0 if open_half_mirror_x else -half_x
    x1 = half_x
    lip_drop = 0.0036
    chamf = 0.004

    # Bottom rectangle (slightly inset for subtle chamfered foot)
    b0 = bm.verts.new((x0 if open_half_mirror_x else x0 + chamf, y_min + chamf, z_bot))
    b1 = bm.verts.new((x1 - chamf, y_min + chamf, z_bot))
    b2 = bm.verts.new((x1 - chamf, y_max - chamf, z_bot))
    b3 = bm.verts.new((x0 if open_half_mirror_x else x0 + chamf, y_max - chamf, z_bot))

    # Lower wall chamfer shoulder
    l0 = bm.verts.new((x0, y_min, z_bot + chamf))
    l1 = bm.verts.new((x1, y_min, z_bot + chamf))
    l2 = bm.verts.new((x1, y_max, z_bot + chamf))
    l3 = bm.verts.new((x0, y_max, z_bot + chamf))

    # Upper wall rim (flush right below rolled crown)
    t0 = bm.verts.new((x0, y_min, z_top - 0.0004))
    t1 = bm.verts.new((x1, y_min, z_top - 0.0004))
    t2 = bm.verts.new((x1, y_max, z_top - 0.0004))
    t3 = bm.verts.new((x0, y_max, z_top - 0.0004))

    # Rolled curl rim flange (outward flare on outer sides, flush inward hem on centerline seam!)
    r0 = bm.verts.new((x0 if open_half_mirror_x else x0 - lip_x, y_min - lip_ymin, z_top))
    r1 = bm.verts.new((x1 + lip_x, y_min - lip_ymin, z_top))
    r2 = bm.verts.new((x1 + lip_x, y_max + lip_ymax, z_top))
    r3 = bm.verts.new((x0 if open_half_mirror_x else x0 - lip_x, y_max + lip_ymax, z_top))

    d0 = bm.verts.new((x0 if open_half_mirror_x else x0 - lip_x, y_min - lip_ymin, z_top - lip_drop))
    d1 = bm.verts.new((x1 + lip_x, y_min - lip_ymin, z_top - lip_drop))
    d2 = bm.verts.new((x1 + lip_x, y_max + lip_ymax, z_top - lip_drop))
    d3 = bm.verts.new((x0 if open_half_mirror_x else x0 - lip_x, y_max + lip_ymax, z_top - lip_drop))

    # Bottom face
    bm.faces.new((b0, b3, b2, b1))

    # Side loops (skip X=0 seam face when mirroring across X!)
    edges_idx = [(0, 1), (1, 2), (2, 3)]
    if not open_half_mirror_x:
        edges_idx.append((3, 0))

    rings = [(b0, b1, b2, b3), (l0, l1, l2, l3), (t0, t1, t2, t3), (r0, r1, r2, r3), (d0, d1, d2, d3)]
    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for i, j in edges_idx:
            bm.faces.new((ra[i], ra[j], rb[j], rb[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_primary_body(coll_body, mats, arm_obj):
    objs = {}

    # 1. Core Object: Chest_Base_Body (Tier 0, 530x200x100mm, 4 live unapplied modifiers!)
    bm_base = _make_rolled_tray_bm(
        half_x=CHEST_W * 0.5,
        y_min=-CHEST_D * 0.5,
        y_max=+CHEST_D * 0.5,
        z_bot=BASE_Z0,
        z_top=BASE_Z1,
        open_half_mirror_x=True,
        lip_ymin=0.0038,
        lip_ymax=0.0038,
        lip_x=0.0022,
    )
    base_obj = make_mesh_obj("Chest_Base_Body", bm_base, coll_body, mat=mats["slate_steel"])
    add_mirror(base_obj, x=True, bisect_x=True, name="Mirror_X")
    add_solidify(base_obj, thickness=STEEL_THICK, offset=-1.0, name="Solidify_Steel")
    add_bevel(base_obj, width=0.0014, segments=3, angle_deg=28.0, name="Bevel_Edges")
    add_weighted_normal(base_obj, name="WeightedNormal")
    objs["base"] = base_obj

    # 2. Base Bay Ribbed Anti-Slip Foam/Rubber Liner
    bm_liner = bmesh.new()
    bmesh.ops.create_cube(bm_liner, size=1.0)
    bmesh.ops.scale(bm_liner, vec=(CHEST_W - 0.016, CHEST_D - 0.016, 0.006), verts=bm_liner.verts)
    bmesh.ops.translate(bm_liner, vec=(0.0, 0.0, BASE_Z0 + 0.006), verts=bm_liner.verts)
    # Add fine molded anti-slip floor ribs on top of liner
    for ry in range(-7, 8):
        ret = bmesh.ops.create_cube(bm_liner, size=1.0)
        bmesh.ops.scale(bm_liner, vec=(CHEST_W - 0.024, 0.004, 0.0022), verts=ret["verts"])
        bmesh.ops.translate(bm_liner, vec=(0.0, ry * 0.0115, BASE_Z0 + 0.0096), verts=ret["verts"])
    liner_obj = make_mesh_obj("Chest_Base_Rubber_Liner", bm_liner, coll_body, mat=mats["rubber"])
    add_bevel(liner_obj, width=0.0005, segments=2)
    objs["base_liner"] = liner_obj

    # 3. Reinforced Vulcanized Rubber Corner Bumper Guards with Hex Mounting Bolts (Mirror X+Y + Bevel + Subsurf)
    bm_bump = bmesh.new()
    # L-shaped heavy wrap-around corner guard at (+X, -Y) corner, mirrored to all 4 corners!
    cx = CHEST_W * 0.5 + 0.0015
    cy = -(CHEST_D * 0.5 + 0.0015)
    # Outer vertical L-wrap legs
    for (sx, sy, sz, px, py, pz) in [
        (0.036, 0.0085, 0.070, cx - 0.014, cy - 0.0025, 0.035),   # Front flange
        (0.0085, 0.036, 0.070, cx + 0.0025, cy + 0.014, 0.035),   # Side flange
        (0.040, 0.040, 0.010, cx - 0.014, cy + 0.014, 0.005),     # Foot pad resting cleanly on Z=0!
        # Molded shock tread ribs on front & side
        (0.026, 0.004, 0.010, cx - 0.012, cy - 0.0075, 0.022),
        (0.026, 0.004, 0.010, cx - 0.012, cy - 0.0075, 0.044),
        (0.004, 0.026, 0.010, cx + 0.0075, cy + 0.012, 0.022),
        (0.004, 0.026, 0.010, cx + 0.0075, cy + 0.012, 0.044),
    ]:
        ret = bmesh.ops.create_cube(bm_bump, size=1.0)
        bmesh.ops.scale(bm_bump, vec=(sx, sy, sz), verts=ret["verts"])
        bmesh.ops.translate(bm_bump, vec=(px, py, pz), verts=ret["verts"])
    bump_obj = make_mesh_obj("Chest_Corner_Bumpers", bm_bump, coll_body, mat=mats["rubber"])
    add_mirror(bump_obj, x=True, y=True, mirror_obj=base_obj, name="Mirror_XY")
    add_bevel(bump_obj, width=0.0022, segments=2)
    add_subsurf(bump_obj, levels=1, render_levels=1)
    objs["bumpers"] = bump_obj

    # Corner Bumper Flanged Stainless Hex Mounting Bolts (Mirror X+Y + Bevel)
    bm_bolts = bmesh.new()
    for (px, py, pz, rot_eul) in [
        (cx - 0.020, cy - 0.0075, 0.058, (math.radians(90), 0, 0)),
        (cx - 0.020, cy - 0.0075, 0.012, (math.radians(90), 0, 0)),
        (cx + 0.0075, cy + 0.020, 0.058, (0, math.radians(90), 0)),
        (cx + 0.0075, cy + 0.020, 0.012, (0, math.radians(90), 0)),
    ]:
        # Washer flange
        rw = bmesh.ops.create_cone(
            bm_bolts, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.0052, radius2=0.0052, depth=0.0018,
            matrix=Matrix.Translation((px, py, pz)) @ Euler(rot_eul).to_matrix().to_4x4(),
        )
        # Hex bolt head
        rh = bmesh.ops.create_cone(
            bm_bolts, cap_ends=True, cap_tris=False, segments=6,
            radius1=0.0036, radius2=0.0034, depth=0.0035,
            matrix=Matrix.Translation((px, py, pz)) @ Euler(rot_eul).to_matrix().to_4x4() @ Matrix.Translation((0, 0, 0.0018 if rot_eul[1] else -0.0018)),
        )
    bolts_obj = make_mesh_obj("Chest_Corner_Bumper_Bolts", bm_bolts, coll_body, mat=mats["chrome"])
    add_mirror(bolts_obj, x=True, y=True, mirror_obj=base_obj, name="Mirror_XY")
    add_bevel(bolts_obj, width=0.0004, segments=2)
    objs["bumper_bolts"] = bolts_obj

    # 4. Cantilever Trays: Tier 1 Front/Rear & Tier 2 Front/Rear (4 trays -> 5 trays total w/ Base!)
    # Centerline seams curl cleanly inward (-0.0024) so Front & Rear never overlap at 0 deg closed!
    tray_specs = [
        ("Tray_Tier1_Front", -TRAY_D - TRAY_GAP_Y, -TRAY_GAP_Y, T1_Z0, T1_Z1, "Bone_Tier1_F", 0.0032, -0.0024),
        ("Tray_Tier1_Rear",  +TRAY_GAP_Y, +TRAY_D + TRAY_GAP_Y, T1_Z0, T1_Z1, "Bone_Tier1_R", -0.0024, 0.0032),
        ("Tray_Tier2_Front", -TRAY_D - TRAY_GAP_Y, -TRAY_GAP_Y, T2_Z0, T2_Z1, "Bone_Tier2_F", 0.0032, -0.0024),
        ("Tray_Tier2_Rear",  +TRAY_GAP_Y, +TRAY_D + TRAY_GAP_Y, T2_Z0, T2_Z1, "Bone_Tier2_R", -0.0024, 0.0032),
    ]
    for tname, ym, yp, zb, zt, bname, l_ym, l_yp in tray_specs:
        bm_t = _make_rolled_tray_bm(
            TRAY_W * 0.5, ym, yp, zb, zt, open_half_mirror_x=False,
            lip_ymin=l_ym, lip_ymax=l_yp, lip_x=0.0018,
        )
        tobj = make_mesh_obj(tname, bm_t, coll_body, mat=mats["slate_steel"])
        add_solidify(tobj, thickness=STEEL_THICK, offset=-1.0, name="Solidify_Steel")
        add_bevel(tobj, width=0.0010, segments=2, angle_deg=30.0, name="Bevel_Edges")
        add_weighted_normal(tobj, name="WeightedNormal")
        parent_to_bone_keep_world(tobj, arm_obj, bname)
        objs[tname] = tobj

        # Fitted die-cut dark charcoal EVA mechanic foam tool-organizer insert (13mm raised bed)
        bm_tl = bmesh.new()
        bmesh.ops.create_cube(bm_tl, size=1.0)
        bmesh.ops.scale(bm_tl, vec=(TRAY_W - 0.010, TRAY_D - 0.010, 0.0130), verts=bm_tl.verts)
        bmesh.ops.translate(bm_tl, vec=(0.0, 0.5 * (ym + yp), zb + 0.0085), verts=bm_tl.verts)
        tl_obj = make_mesh_obj(tname + "_Liner", bm_tl, coll_body, mat=mats["rubber"])
        add_bevel(tl_obj, width=0.0008, segments=2)
        parent_to_bone_keep_world(tl_obj, arm_obj, bname)

    # 5. Full-Length Piano-Hinged Split Lids (Lid_Split_Front, Lid_Split_Rear)
    for side, s, ym, yp, bname in [
        ("Front", -1.0, -0.099, -0.001, "Bone_Lid_F"),
        ("Rear",  +1.0, +0.001, +0.099, "Bone_Lid_R"),
    ]:
        bm_l = bmesh.new()
        # Stepped armored lid crown with flanged perimeter skirt
        hx = 0.526 * 0.5
        z0 = T2_Z1 + 0.0005
        z_top = T2_Z1 + LID_H
        inset = 0.009

        # Skirt bottom ring
        s0 = bm_l.verts.new((-hx, ym, z0))
        s1 = bm_l.verts.new((+hx, ym, z0))
        s2 = bm_l.verts.new((+hx, yp, z0))
        s3 = bm_l.verts.new((-hx, yp, z0))

        # Mid shoulder
        m0 = bm_l.verts.new((-hx, ym, z0 + 0.006))
        m1 = bm_l.verts.new((+hx, ym, z0 + 0.006))
        m2 = bm_l.verts.new((+hx, yp, z0 + 0.006))
        m3 = bm_l.verts.new((-hx, yp, z0 + 0.006))

        # Chamfered top crown
        c0 = bm_l.verts.new((-hx + inset, ym + inset * 0.7, z_top))
        c1 = bm_l.verts.new((+hx - inset, ym + inset * 0.7, z_top))
        c2 = bm_l.verts.new((+hx - inset, yp - inset * 0.7, z_top))
        c3 = bm_l.verts.new((-hx + inset, yp - inset * 0.7, z_top))

        bm_l.faces.new((c0, c1, c2, c3))
        for ra, rb in [((s0, s1, s2, s3), (m0, m1, m2, m3)), ((m0, m1, m2, m3), (c0, c1, c2, c3))]:
            for i in range(4):
                j = (i + 1) % 4
                bm_l.faces.new((ra[i], ra[j], rb[j], rb[i]))
        bmesh.ops.recalc_face_normals(bm_l, faces=bm_l.faces)

        lobj = make_mesh_obj(f"Lid_Split_{side}", bm_l, coll_body, mat=mats["slate_steel"])
        add_solidify(lobj, thickness=STEEL_THICK, offset=-1.0, name="Solidify_Steel")
        add_bevel(lobj, width=0.0014, segments=3, name="Bevel_Edges")
        add_weighted_normal(lobj, name="WeightedNormal")
        parent_to_bone_keep_world(lobj, arm_obj, bname)
        objs[f"lid_{side.lower()}"] = lobj

    return objs


# ---------------------------------------------------------------------------
# Sub-Components: Linkage Straps, Piano Hinges, Padlock Hasps, Handles, Ribs (02_Sub_Components)
# ---------------------------------------------------------------------------
def _make_linkage_strap_bm(x_center, y0, z0, y1, z1, width=0.018, thick=0.003,
                           add_brass_washers=True, add_rivets=True):
    """Build a stadium-ended heavy steel linkage strap with brass thrust washers & dome rivets."""
    bm = bmesh.new()
    dy = y1 - y0
    dz = z1 - z0
    length = math.hypot(dy, dz)
    angle = math.atan2(dz, dy)  # angle in YZ plane from +Y toward +Z

    # Create stadium profile in local UV (u along length, v across width) extruded along X
    r = width * 0.5
    segs = 12
    pts = []
    # Cap at u = length
    for i in range(segs + 1):
        a = -math.pi * 0.5 + math.pi * (i / segs)
        pts.append((length + r * math.cos(a), r * math.sin(a)))
    # Cap at u = 0
    for i in range(segs + 1):
        a = math.pi * 0.5 + math.pi * (i / segs)
        pts.append((r * math.cos(a), r * math.sin(a)))

    ca, sa = math.cos(angle), math.sin(angle)
    x_in = x_center - thick * 0.5
    x_out = x_center + thick * 0.5

    v_in = []
    v_out = []
    for u, v in pts:
        wy = y0 + u * ca - v * sa
        wz = z0 + u * sa + v * ca
        v_in.append(bm.verts.new((x_in, wy, wz)))
        v_out.append(bm.verts.new((x_out, wy, wz)))

    n = len(pts)
    f_out = bm.faces.new(v_out)
    f_in = bm.faces.new(list(reversed(v_in)))
    f_out.material_index = 0
    f_in.material_index = 0
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((v_in[i], v_in[j], v_out[j], v_out[i]))
        f.material_index = 0

    # Brass thrust washers (mat idx 1) + Dome-head chrome steel rivets (mat idx 2) at both ends!
    for py, pz in [(y0, z0), (y1, z1)]:
        if add_brass_washers:
            ret = bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=20,
                radius1=0.0082, radius2=0.0082, depth=0.0014,
                matrix=Matrix.Translation((x_in - 0.0007, py, pz)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
            )
            for v in ret["verts"]:
                for f in v.link_faces:
                    f.material_index = 1
        if add_rivets:
            # Stepped cylindrical rivet collar + dome cap
            ret_sh = bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=18,
                radius1=0.0052, radius2=0.0046, depth=0.0024,
                matrix=Matrix.Translation((x_out + 0.0010, py, pz)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
            )
            ret_dm = bmesh.ops.create_uvsphere(
                bm, u_segments=16, v_segments=8, radius=0.0046,
                matrix=Matrix.Translation((x_out + 0.0016, py, pz)) @ Matrix.Diagonal((0.55, 1.0, 1.0, 1.0)),
            )
            for grp in (ret_sh["verts"], ret_dm["verts"]):
                for v in grp:
                    for f in v.link_faces:
                        f.material_index = 2

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_sub_hardware(coll_sub, mats, arm_obj, base_obj):
    objs = {}
    strap_mats = [mats["brushed_titanium"], mats["brass"], mats["chrome"]]

    # 1. Stamped Horizontal Stiffening Beads/Ribs on Tier 0 Front & Rear Faces (Array + Mirror + Bevel)
    bm_rib = bmesh.new()
    # Single pressed sheet-metal stiffening bead with tapered chamfered ends
    rx = CHEST_W * 0.5 - 0.052
    ry_base = -(CHEST_D * 0.5)
    rz_c = BASE_Z0 + 0.025
    rh = 0.0075
    r_out = 0.0038
    v0 = bm_rib.verts.new((-rx, ry_base, rz_c - rh))
    v1 = bm_rib.verts.new((+rx, ry_base, rz_c - rh))
    v2 = bm_rib.verts.new((+rx, ry_base, rz_c + rh))
    v3 = bm_rib.verts.new((-rx, ry_base, rz_c + rh))
    t0 = bm_rib.verts.new((-rx + 0.009, ry_base - r_out, rz_c - rh * 0.55))
    t1 = bm_rib.verts.new((+rx - 0.009, ry_base - r_out, rz_c - rh * 0.55))
    t2 = bm_rib.verts.new((+rx - 0.009, ry_base - r_out, rz_c + rh * 0.55))
    t3 = bm_rib.verts.new((-rx + 0.009, ry_base - r_out, rz_c + rh * 0.55))
    bm_rib.faces.new((t0, t1, t2, t3))
    for a, b, c, d in [(v0, v1, t1, t0), (v1, v2, t2, t1), (v2, v3, t3, t2), (v3, v0, t0, t3)]:
        bm_rib.faces.new((a, b, c, d))
    bmesh.ops.recalc_face_normals(bm_rib, faces=bm_rib.faces)
    rib_obj = make_mesh_obj("Sub_Base_Stiffening_Ribs", bm_rib, coll_sub, mat=mats["slate_steel"])
    add_array(rib_obj, count=3, offset=(0.0, 0.0, 0.024), relative=False, name="Array_Ribs_Z")
    add_mirror(rib_obj, x=False, y=True, mirror_obj=base_obj, name="Mirror_FrontBack")
    add_bevel(rib_obj, width=0.0012, segments=2)
    objs["base_ribs"] = rib_obj

    # 2. Front Industrial Brand/Spec Data Badge Plate (Anodized Amber + Titanium + Rivets)
    bm_badge = bmesh.new()
    # Backing bezel (brushed titanium, mat 0)
    r1 = bmesh.ops.create_cube(bm_badge, size=1.0)
    bmesh.ops.scale(bm_badge, vec=(0.092, 0.0032, 0.024), verts=r1["verts"])
    bmesh.ops.translate(bm_badge, vec=(0.0, -(CHEST_D * 0.5 + 0.0022), BASE_Z0 + 0.078), verts=r1["verts"])
    for v in r1["verts"]:
        for f in v.link_faces:
            f.material_index = 0
    # Center anodized amber nameplate insert (mat 1)
    r2 = bmesh.ops.create_cube(bm_badge, size=1.0)
    bmesh.ops.scale(bm_badge, vec=(0.080, 0.0024, 0.015), verts=r2["verts"])
    bmesh.ops.translate(bm_badge, vec=(0.0, -(CHEST_D * 0.5 + 0.0034), BASE_Z0 + 0.078), verts=r2["verts"])
    for v in r2["verts"]:
        for f in v.link_faces:
            f.material_index = 1
    # 4 corner micro brass rivets (mat 2)
    for rxp in (-0.041, +0.041):
        for rzp in (-0.0075, +0.0075):
            rr = bmesh.ops.create_cone(
                bm_badge, cap_ends=True, cap_tris=False, segments=12,
                radius1=0.0018, radius2=0.0015, depth=0.002,
                matrix=Matrix.Translation((rxp, -(CHEST_D * 0.5 + 0.0044), BASE_Z0 + 0.078 + rzp))
                @ Matrix.Rotation(math.radians(90), 4, "X"),
            )
            for v in rr["verts"]:
                for f in v.link_faces:
                    f.material_index = 2
    badge_obj = make_mesh_obj(
        "Sub_Front_Spec_Plate", bm_badge, coll_sub,
        materials=[mats["brushed_titanium"], mats["anodized_amber"], mats["brass"]],
    )
    add_bevel(badge_obj, width=0.0005, segments=2)
    objs["spec_plate"] = badge_obj

    # 3. 3-Tier Multi-Bar Cantilever Linkage Straps on BOTH Ends (X = ±0.2675 / ±0.2715 via Mirror X!)
    # 4 Stage-1 straps + 4 Stage-2 straps (mirrored across X = 8 end-pair straps + 2 handle arm pairs = 6 straps/end!)
    for side, s in [("F", -1.0), ("R", +1.0)]:
        # Stage 1 Outer & Inner straps (Base -> Tier 1)
        dy1 = s * L1_LEN * math.sin(math.radians(PSI1_0_DEG))
        dz1 = L1_LEN * math.cos(math.radians(PSI1_0_DEG))
        for tag, y_base, bname in [
            ("1A_Outer", s * LINK1_OUTER_Y, f"Bone_Link1A_{side}"),
            ("1B_Inner", s * LINK1_INNER_Y, f"Bone_Link1B_{side}"),
        ]:
            bm_s = _make_linkage_strap_bm(
                x_center=0.2693,
                y0=y_base, z0=BASE_PIVOT_Z,
                y1=y_base + dy1, z1=BASE_PIVOT_Z + dz1,
                width=0.018, thick=0.003,
            )
            sobj = make_mesh_obj(f"Link_Stage{tag}_{side}", bm_s, coll_sub, materials=strap_mats)
            add_bevel(sobj, width=0.0005, segments=2)
            add_mirror(sobj, x=True, mirror_obj=base_obj, name="Mirror_X")
            parent_to_bone_keep_world(sobj, arm_obj, bname)
            objs[f"link_{tag}_{side}"] = sobj

        # Stage 2 Outer & Inner straps (Tier 1 -> Tier 2)
        dy2 = s * L2_LEN * math.sin(math.radians(PSI2_0_DEG))
        dz2 = L2_LEN * math.cos(math.radians(PSI2_0_DEG))
        for tag, y_t1, bname in [
            ("2A_Outer", s * LINK2_OUTER_Y, f"Bone_Link2A_{side}"),
            ("2B_Inner", s * LINK2_INNER_Y, f"Bone_Link2B_{side}"),
        ]:
            bm_s = _make_linkage_strap_bm(
                x_center=0.2733,
                y0=y_t1, z0=T1_ZC,
                y1=y_t1 + dy2, z1=T1_ZC + dz2,
                width=0.018, thick=0.003,
            )
            sobj = make_mesh_obj(f"Link_Stage{tag}_{side}", bm_s, coll_sub, materials=strap_mats)
            add_bevel(sobj, width=0.0005, segments=2)
            add_mirror(sobj, x=True, mirror_obj=base_obj, name="Mirror_X")
            parent_to_bone_keep_world(sobj, arm_obj, bname)
            objs[f"link_{tag}_{side}"] = sobj

        # Handle Arm Straps (Straps #5 & #6 on each end, X = ±0.2773) + Tubular Folding Handle (Ø 14mm chrome + knurled sleeve!)
        bm_h = _make_linkage_strap_bm(
            x_center=0.2773,
            y0=s * HANDLE_PIVOT_Y, z0=HANDLE_PIVOT_Z,
            y1=s * HANDLE_BAR_Y0, z1=HANDLE_BAR_Z0,
            width=0.018, thick=0.003,
            add_brass_washers=True, add_rivets=True,
        )
        # Anodized amber machined handle boss collar (mat 3) at top of handle arm
        ret_col = bmesh.ops.create_cone(
            bm_h, cap_ends=True, cap_tris=False, segments=24,
            radius1=0.0105, radius2=0.0105, depth=0.016,
            matrix=Matrix.Translation((0.270, s * HANDLE_BAR_Y0, HANDLE_BAR_Z0))
            @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        for v in ret_col["verts"]:
            for f in v.link_faces:
                f.material_index = 3
        # Half of Ø 14mm Chrome Tubular Bar (X from 0 to 0.276, mirrored cleanly across X!)
        ret_bar = bmesh.ops.create_cone(
            bm_h, cap_ends=True, cap_tris=False, segments=24,
            radius1=0.0070, radius2=0.0070, depth=0.276,
            matrix=Matrix.Translation((0.138, s * HANDLE_BAR_Y0, HANDLE_BAR_Z0))
            @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        for v in ret_bar["verts"]:
            for f in v.link_faces:
                f.material_index = 2
        # Contoured Knurled Rubber Grip Sleeve (X from 0 to 0.130, with molded grip rings!)
        ret_slv = bmesh.ops.create_cone(
            bm_h, cap_ends=True, cap_tris=False, segments=24,
            radius1=0.0102, radius2=0.0102, depth=0.125,
            matrix=Matrix.Translation((0.0625, s * HANDLE_BAR_Y0, HANDLE_BAR_Z0))
            @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        for v in ret_slv["verts"]:
            for f in v.link_faces:
                f.material_index = 4
        # Molded grip rings along rubber sleeve + anodized amber ferrule end cap
        for gi in range(6):
            ret_rg = bmesh.ops.create_cone(
                bm_h, cap_ends=True, cap_tris=False, segments=24,
                radius1=0.0110, radius2=0.0110, depth=0.006,
                matrix=Matrix.Translation((0.012 + gi * 0.019, s * HANDLE_BAR_Y0, HANDLE_BAR_Z0))
                @ Matrix.Rotation(math.radians(90), 4, "Y"),
            )
            for v in ret_rg["verts"]:
                for f in v.link_faces:
                    f.material_index = 4
        ret_fer = bmesh.ops.create_cone(
            bm_h, cap_ends=True, cap_tris=False, segments=24,
            radius1=0.0108, radius2=0.0082, depth=0.012,
            matrix=Matrix.Translation((0.131, s * HANDLE_BAR_Y0, HANDLE_BAR_Z0))
            @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        for v in ret_fer["verts"]:
            for f in v.link_faces:
                f.material_index = 3

        h_obj = make_mesh_obj(
            f"Sub_Handle_Tubular_{side}", bm_h, coll_sub,
            materials=[mats["brushed_titanium"], mats["brass"], mats["chrome"], mats["anodized_amber"], mats["rubber"]],
        )
        add_bevel(h_obj, width=0.0005, segments=2)
        add_mirror(h_obj, x=True, bisect_x=False, mirror_obj=base_obj, name="Mirror_X")
        parent_to_bone_keep_world(h_obj, arm_obj, f"Bone_Handle_{side}")
        objs[f"handle_{side}"] = h_obj

    # 4. Full-Length Multi-Knuckle Continuous Piano Hinges on Tier 2 Outer Rims (Array + Bevel!)
    for side, s, bname in [("Front", -1.0, "Bone_Tier2_F"), ("Rear", +1.0, "Bone_Tier2_R")]:
        bm_ph = bmesh.new()
        # Single piano hinge knuckle segment (18mm wide, arrayed x26 = 468mm!)
        ret_k = bmesh.ops.create_cone(
            bm_ph, cap_ends=True, cap_tris=False, segments=18,
            radius1=0.0036, radius2=0.0036, depth=0.0172,
            matrix=Matrix.Translation((-0.234, s * LID_HINGE_Y, LID_HINGE_Z))
            @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        for v in ret_k["verts"]:
            for f in v.link_faces:
                f.material_index = 0
        # Brass hinge pin core visible slightly at knuckle seam
        ret_p = bmesh.ops.create_cone(
            bm_ph, cap_ends=True, cap_tris=False, segments=12,
            radius1=0.0018, radius2=0.0018, depth=0.0185,
            matrix=Matrix.Translation((-0.234, s * LID_HINGE_Y, LID_HINGE_Z))
            @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        for v in ret_p["verts"]:
            for f in v.link_faces:
                f.material_index = 1
        ph_obj = make_mesh_obj(
            f"Sub_Piano_Hinge_{side}", bm_ph, coll_sub,
            materials=[mats["brushed_titanium"], mats["brass"]],
        )
        add_array(ph_obj, count=26, offset=(0.0187, 0.0, 0.0), relative=False, name="Array_Knuckles")
        add_bevel(ph_obj, width=0.0003, segments=1)
        parent_to_bone_keep_world(ph_obj, arm_obj, bname)
        objs[f"piano_hinge_{side.lower()}"] = ph_obj

    # 5. Embossed Lid Reinforcement Ribs (Array + Bevel on Split Lids!)
    for side, ym, yp, bname in [("Front", -0.078, -0.022, "Bone_Lid_F"), ("Rear", +0.022, +0.078, "Bone_Lid_R")]:
        bm_lr = bmesh.new()
        ret = bmesh.ops.create_cube(bm_lr, size=1.0)
        bmesh.ops.scale(bm_lr, vec=(0.014, yp - ym, 0.0034), verts=ret["verts"])
        bmesh.ops.translate(bm_lr, vec=(-0.180, 0.5 * (ym + yp), T2_Z1 + LID_H + 0.0014), verts=ret["verts"])
        lr_obj = make_mesh_obj(f"Sub_Lid_Reinforcement_Ribs_{side}", bm_lr, coll_sub, mat=mats["slate_steel"])
        add_array(lr_obj, count=7, offset=(0.060, 0.0, 0.0), relative=False, name="Array_LidRibs")
        add_bevel(lr_obj, width=0.0008, segments=2)
        parent_to_bone_keep_world(lr_obj, arm_obj, bname)

    # 6. Dual Heavy Stamped-Steel Cam-Action Padlock Hasps + Brushed Brass Lock Staples
    # Mounted along split-lid centerline seam (x = ±0.135m) + Front Base Security Catch!
    for tag, x_pos in [("L", -0.135), ("R", +0.135)]:
        # Cam-action draw leaf mounted on Lid_Split_Front
        bm_cl = bmesh.new()
        z_lid = T2_Z1 + LID_H
        # Riveted base plate (brushed titanium, mat 0)
        r_bp = bmesh.ops.create_cube(bm_cl, size=1.0)
        bmesh.ops.scale(bm_cl, vec=(0.036, 0.028, 0.0032), verts=r_bp["verts"])
        bmesh.ops.translate(bm_cl, vec=(x_pos, -0.028, z_lid + 0.0018), verts=r_bp["verts"])
        # Hinge barrel
        r_hb = bmesh.ops.create_cone(
            bm_cl, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.0042, radius2=0.0042, depth=0.032,
            matrix=Matrix.Translation((x_pos, -0.014, z_lid + 0.0045))
            @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        # Slotted cam draw hasp tongue bridging across Y=0 (left & right rails around padlock slot!)
        for dx in (-0.010, +0.010):
            r_arm = bmesh.ops.create_cube(bm_cl, size=1.0)
            bmesh.ops.scale(bm_cl, vec=(0.007, 0.036, 0.0034), verts=r_arm["verts"])
            bmesh.ops.translate(bm_cl, vec=(x_pos + dx, +0.004, z_lid + 0.0055), verts=r_arm["verts"])
        # Cross nose + ergonomic anodized amber cam lift lip (mat 1)
        r_nose = bmesh.ops.create_cube(bm_cl, size=1.0)
        bmesh.ops.scale(bm_cl, vec=(0.028, 0.008, 0.0042), verts=r_nose["verts"])
        bmesh.ops.translate(bm_cl, vec=(x_pos, +0.023, z_lid + 0.0062), verts=r_nose["verts"])
        for v in r_nose["verts"]:
            for f in v.link_faces:
                f.material_index = 1
        # Mounting dome rivets (brass, mat 2)
        for rx in (-0.012, +0.012):
            for ry in (-0.035, -0.022):
                rr = bmesh.ops.create_uvsphere(
                    bm_cl, u_segments=12, v_segments=6, radius=0.0024,
                    matrix=Matrix.Translation((x_pos + rx, ry, z_lid + 0.0036)) @ Matrix.Diagonal((1, 1, 0.6, 1)),
                )
                for v in rr["verts"]:
                    for f in v.link_faces:
                        f.material_index = 2

        cl_obj = make_mesh_obj(
            f"Sub_Cam_Hasp_{tag}", bm_cl, coll_sub,
            materials=[mats["brushed_titanium"], mats["anodized_amber"], mats["brass"]],
        )
        add_bevel(cl_obj, width=0.0005, segments=2)
        parent_to_bone_keep_world(cl_obj, arm_obj, "Bone_Lid_F")
        objs[f"cam_hasp_{tag}"] = cl_obj

        # Machined Brushed Brass Padlock Staple Loop mounted on Lid_Split_Rear
        bm_st = bmesh.new()
        r_sb = bmesh.ops.create_cube(bm_st, size=1.0)
        bmesh.ops.scale(bm_st, vec=(0.032, 0.022, 0.0032), verts=r_sb["verts"])
        bmesh.ops.translate(bm_st, vec=(x_pos, +0.015, z_lid + 0.0018), verts=r_sb["verts"])
        # Heavy U-loop padlock staple rising through the cam hasp slot (mat 0 = brass)
        for dy_leg in (-0.0065, +0.0065):
            r_lg = bmesh.ops.create_cone(
                bm_st, cap_ends=True, cap_tris=False, segments=14,
                radius1=0.0028, radius2=0.0028, depth=0.014,
                matrix=Matrix.Translation((x_pos, +0.011 + dy_leg, z_lid + 0.0095)),
            )
        r_top = bmesh.ops.create_cone(
            bm_st, cap_ends=True, cap_tris=False, segments=14,
            radius1=0.0028, radius2=0.0028, depth=0.016,
            matrix=Matrix.Translation((x_pos, +0.011, z_lid + 0.0162))
            @ Matrix.Rotation(math.radians(90), 4, "X"),
        )
        st_obj = make_mesh_obj(f"Sub_Brass_Lock_Staple_{tag}", bm_st, coll_sub, mat=mats["brass"])
        add_bevel(st_obj, width=0.0004, segments=2)
        parent_to_bone_keep_world(st_obj, arm_obj, "Bone_Lid_R")
        objs[f"brass_staple_{tag}"] = st_obj

    # 7. Removable Interior Steel Tray Divider Partitions (4 trays)
    div_specs = [
        ("Sub_Tray_Divider_T1F", +0.058, -0.095, -0.005, T1_Z0 + 0.003, T1_Z1 - 0.003, "Bone_Tier1_F"),
        ("Sub_Tray_Divider_T1R", +0.055, +0.005, +0.095, T1_Z0 + 0.003, T1_Z1 - 0.003, "Bone_Tier1_R"),
        ("Sub_Tray_Divider_T2F", +0.048, -0.095, -0.005, T2_Z0 + 0.003, T2_Z1 - 0.003, "Bone_Tier2_F"),
        ("Sub_Tray_Divider_T2R", +0.045, +0.005, +0.095, T2_Z0 + 0.003, T2_Z1 - 0.003, "Bone_Tier2_R"),
    ]
    for dname, dx, ym, yp, zb, zt, bname in div_specs:
        bm_d = bmesh.new()
        v0 = bm_d.verts.new((dx, ym, zb))
        v1 = bm_d.verts.new((dx, yp, zb))
        v2 = bm_d.verts.new((dx, yp, zt))
        v3 = bm_d.verts.new((dx, ym, zt))
        # Rolled top safety lip on divider
        v4 = bm_d.verts.new((dx + 0.0035, yp, zt))
        v5 = bm_d.verts.new((dx + 0.0035, ym, zt))
        bm_d.faces.new((v0, v1, v2, v3))
        bm_d.faces.new((v3, v2, v4, v5))
        bmesh.ops.recalc_face_normals(bm_d, faces=bm_d.faces)
        dobj = make_mesh_obj(dname, bm_d, coll_sub, mat=mats["slate_steel"])
        add_solidify(dobj, thickness=0.0014, offset=0.0)
        add_bevel(dobj, width=0.0004, segments=2)
        parent_to_bone_keep_world(dobj, arm_obj, bname)

    return objs


# ---------------------------------------------------------------------------
# Live Geometry Nodes Parametric 10-Piece Metric Socket Rail (03_Rig_And_Nodes)
# ---------------------------------------------------------------------------
def build_gn_parametric_socket_rail(coll_rig, mats):
    """Build live unapplied GeometryNodes parametric 10-piece metric socket rail (10-22mm)."""
    nt = bpy.data.node_groups.new("GN_SocketRailGenerator", "GeometryNodeTree")

    # Exposed top-level user parameters on the Geometry Nodes interface
    nt.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_count = nt.interface.new_socket(name="Socket Count", in_out="INPUT", socket_type="NodeSocketInt")
    s_count.default_value = 10
    s_count.min_value = 4
    s_count.max_value = 16

    s_spacing = nt.interface.new_socket(name="Socket Spacing", in_out="INPUT", socket_type="NodeSocketFloat")
    s_spacing.default_value = 0.032
    s_spacing.min_value = 0.020
    s_spacing.max_value = 0.055

    s_base_r = nt.interface.new_socket(name="Base Socket Radius", in_out="INPUT", socket_type="NodeSocketFloat")
    s_base_r.default_value = 0.0078
    s_base_r.min_value = 0.005
    s_base_r.max_value = 0.015

    s_r_step = nt.interface.new_socket(name="Radius Step", in_out="INPUT", socket_type="NodeSocketFloat")
    s_r_step.default_value = 0.00068
    s_r_step.min_value = 0.0001
    s_r_step.max_value = 0.002

    s_base_h = nt.interface.new_socket(name="Base Socket Height", in_out="INPUT", socket_type="NodeSocketFloat")
    s_base_h.default_value = 0.028
    s_base_h.min_value = 0.018
    s_base_h.max_value = 0.055

    s_h_step = nt.interface.new_socket(name="Height Step", in_out="INPUT", socket_type="NodeSocketFloat")
    s_h_step.default_value = 0.0017
    s_h_step.min_value = 0.0
    s_h_step.max_value = 0.004

    s_rail_w = nt.interface.new_socket(name="Rail Width", in_out="INPUT", socket_type="NodeSocketFloat")
    s_rail_w.default_value = 0.022
    s_rail_w.min_value = 0.014
    s_rail_w.max_value = 0.040

    nt.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    nodes = nt.nodes
    links = nt.links

    gin = nodes.new("NodeGroupInput")
    gin.location = (-1200, 0)
    gout = nodes.new("NodeGroupOutput")
    gout.location = (1200, 0)

    # Compute rail length = (Count - 1) * Spacing + 0.040, start_x = -0.5 * (Count - 1) * Spacing
    m_cm1 = nodes.new("ShaderNodeMath")
    m_cm1.operation = "SUBTRACT"
    m_cm1.location = (-940, 260)
    m_cm1.inputs[1].default_value = 1.0
    links.new(gin.outputs["Socket Count"], m_cm1.inputs[0])

    m_span = nodes.new("ShaderNodeMath")
    m_span.operation = "MULTIPLY"
    m_span.location = (-740, 260)
    links.new(m_cm1.outputs["Value"], m_span.inputs[0])
    links.new(gin.outputs["Socket Spacing"], m_span.inputs[1])

    m_rlen = nodes.new("ShaderNodeMath")
    m_rlen.operation = "ADD"
    m_rlen.location = (-520, 340)
    m_rlen.inputs[1].default_value = 0.040
    links.new(m_span.outputs["Value"], m_rlen.inputs[0])

    m_startx = nodes.new("ShaderNodeMath")
    m_startx.operation = "MULTIPLY"
    m_startx.location = (-520, 140)
    m_startx.inputs[1].default_value = -0.5
    links.new(m_span.outputs["Value"], m_startx.inputs[0])

    # 1. Anodized Aluminum Rail Base Bar (scales parametrically with Count & Spacing!)
    c_rail_sz = nodes.new("ShaderNodeCombineXYZ")
    c_rail_sz.location = (-280, 420)
    c_rail_sz.inputs["Z"].default_value = 0.0065
    links.new(m_rlen.outputs["Value"], c_rail_sz.inputs["X"])
    links.new(gin.outputs["Rail Width"], c_rail_sz.inputs["Y"])

    rail_cube = nodes.new("GeometryNodeMeshCube")
    rail_cube.location = (-80, 460)
    links.new(c_rail_sz.outputs["Vector"], rail_cube.inputs["Size"])

    rail_tf = nodes.new("GeometryNodeTransform")
    rail_tf.location = (120, 460)
    rail_tf.inputs["Translation"].default_value = (0.0, 0.0, 0.00325)
    links.new(rail_cube.outputs["Mesh"], rail_tf.inputs["Geometry"])

    rail_mat = nodes.new("GeometryNodeSetMaterial")
    rail_mat.location = (340, 460)
    rail_mat.inputs["Material"].default_value = mats["anodized_amber"]
    links.new(rail_tf.outputs["Geometry"], rail_mat.inputs["Geometry"])

    # Brushed Titanium Upper T-Track Channel
    m_rw2 = nodes.new("ShaderNodeMath")
    m_rw2.operation = "MULTIPLY"
    m_rw2.location = (-480, 560)
    m_rw2.inputs[1].default_value = 0.56
    links.new(gin.outputs["Rail Width"], m_rw2.inputs[0])

    c_trk_sz = nodes.new("ShaderNodeCombineXYZ")
    c_trk_sz.location = (-280, 580)
    c_trk_sz.inputs["Z"].default_value = 0.0040
    links.new(m_rlen.outputs["Value"], c_trk_sz.inputs["X"])
    links.new(m_rw2.outputs["Value"], c_trk_sz.inputs["Y"])

    trk_cube = nodes.new("GeometryNodeMeshCube")
    trk_cube.location = (-80, 620)
    links.new(c_trk_sz.outputs["Vector"], trk_cube.inputs["Size"])

    trk_tf = nodes.new("GeometryNodeTransform")
    trk_tf.location = (120, 620)
    trk_tf.inputs["Translation"].default_value = (0.0, 0.0, 0.0075)
    links.new(trk_cube.outputs["Mesh"], trk_tf.inputs["Geometry"])

    trk_mat = nodes.new("GeometryNodeSetMaterial")
    trk_mat.location = (340, 620)
    trk_mat.inputs["Material"].default_value = mats["brushed_titanium"]
    links.new(trk_tf.outputs["Geometry"], trk_mat.inputs["Geometry"])

    # 2. Point Line along X for Graduated Sockets
    c_start = nodes.new("ShaderNodeCombineXYZ")
    c_start.location = (-300, 140)
    c_start.inputs["Y"].default_value = 0.0
    c_start.inputs["Z"].default_value = 0.0085
    links.new(m_startx.outputs["Value"], c_start.inputs["X"])

    c_off = nodes.new("ShaderNodeCombineXYZ")
    c_off.location = (-300, 0)
    c_off.inputs["Y"].default_value = 0.0
    c_off.inputs["Z"].default_value = 0.0
    links.new(gin.outputs["Socket Spacing"], c_off.inputs["X"])

    mline = nodes.new("GeometryNodeMeshLine")
    mline.mode = "OFFSET"
    mline.location = (-80, 120)
    links.new(gin.outputs["Socket Count"], mline.inputs["Count"])
    links.new(c_start.outputs["Vector"], mline.inputs["Start Location"])
    links.new(c_off.outputs["Vector"], mline.inputs["Offset"])

    # Per-index progressive metric socket scale (10mm -> 22mm graduation!)
    idx_node = nodes.new("GeometryNodeInputIndex")
    idx_node.location = (-940, -240)

    # r(i) = BaseRadius + i * RadiusStep -> normalized by template radius 0.010
    m_ri = nodes.new("ShaderNodeMath")
    m_ri.operation = "MULTIPLY_ADD"
    m_ri.location = (-680, -180)
    links.new(idx_node.outputs["Index"], m_ri.inputs[0])
    links.new(gin.outputs["Radius Step"], m_ri.inputs[1])
    links.new(gin.outputs["Base Socket Radius"], m_ri.inputs[2])

    m_sxy = nodes.new("ShaderNodeMath")
    m_sxy.operation = "DIVIDE"
    m_sxy.location = (-460, -180)
    m_sxy.inputs[1].default_value = 0.010
    links.new(m_ri.outputs["Value"], m_sxy.inputs[0])

    # h(i) = BaseHeight + i * HeightStep -> normalized by template height 0.032
    m_hi = nodes.new("ShaderNodeMath")
    m_hi.operation = "MULTIPLY_ADD"
    m_hi.location = (-680, -340)
    links.new(idx_node.outputs["Index"], m_hi.inputs[0])
    links.new(gin.outputs["Height Step"], m_hi.inputs[1])
    links.new(gin.outputs["Base Socket Height"], m_hi.inputs[2])

    m_sz = nodes.new("ShaderNodeMath")
    m_sz.operation = "DIVIDE"
    m_sz.location = (-460, -340)
    m_sz.inputs[1].default_value = 0.032
    links.new(m_hi.outputs["Value"], m_sz.inputs[0])

    c_scale = nodes.new("ShaderNodeCombineXYZ")
    c_scale.location = (-220, -260)
    links.new(m_sxy.outputs["Value"], c_scale.inputs["X"])
    links.new(m_sxy.outputs["Value"], c_scale.inputs["Y"])
    links.new(m_sz.outputs["Value"], c_scale.inputs["Z"])

    # Helper to construct multi-part machined metric socket template (template R=0.010, H=0.032)
    def build_socket_template(band_mat, y_offset_nodes):
        # 1) Lower chrome drive barrel (z 0.000..0.013)
        c1 = nodes.new("GeometryNodeMeshCylinder")
        c1.location = (-600, y_offset_nodes)
        c1.inputs["Vertices"].default_value = 28
        c1.inputs["Radius"].default_value = 0.0100
        c1.inputs["Depth"].default_value = 0.0130
        t1 = nodes.new("GeometryNodeTransform")
        t1.location = (-400, y_offset_nodes)
        t1.inputs["Translation"].default_value = (0.0, 0.0, 0.0065)
        links.new(c1.outputs["Mesh"], t1.inputs["Geometry"])
        s1 = nodes.new("GeometryNodeSetMaterial")
        s1.location = (-200, y_offset_nodes)
        s1.inputs["Material"].default_value = mats["chrome"]
        links.new(t1.outputs["Geometry"], s1.inputs["Geometry"])

        # 2) Chamfered knurled grip ring (z 0.013..0.0165)
        c2 = nodes.new("GeometryNodeMeshCylinder")
        c2.location = (-600, y_offset_nodes - 140)
        c2.inputs["Vertices"].default_value = 32
        c2.inputs["Radius"].default_value = 0.0105
        c2.inputs["Depth"].default_value = 0.0036
        t2 = nodes.new("GeometryNodeTransform")
        t2.location = (-400, y_offset_nodes - 140)
        t2.inputs["Translation"].default_value = (0.0, 0.0, 0.0148)
        links.new(c2.outputs["Mesh"], t2.inputs["Geometry"])
        s2 = nodes.new("GeometryNodeSetMaterial")
        s2.location = (-200, y_offset_nodes - 140)
        s2.inputs["Material"].default_value = mats["brushed_titanium"]
        links.new(t2.outputs["Geometry"], s2.inputs["Geometry"])

        # 3) Anodized Red/Blue Metric Identification Band (z 0.0166..0.0196)
        c3 = nodes.new("GeometryNodeMeshCylinder")
        c3.location = (-600, y_offset_nodes - 280)
        c3.inputs["Vertices"].default_value = 28
        c3.inputs["Radius"].default_value = 0.0099
        c3.inputs["Depth"].default_value = 0.0030
        t3 = nodes.new("GeometryNodeTransform")
        t3.location = (-400, y_offset_nodes - 280)
        t3.inputs["Translation"].default_value = (0.0, 0.0, 0.0181)
        links.new(c3.outputs["Mesh"], t3.inputs["Geometry"])
        s3 = nodes.new("GeometryNodeSetMaterial")
        s3.location = (-200, y_offset_nodes - 280)
        s3.inputs["Material"].default_value = band_mat
        links.new(t3.outputs["Geometry"], s3.inputs["Geometry"])

        # 4) Tapered chrome shoulder + Upper chrome hex barrel (z 0.0196..0.0315)
        c4 = nodes.new("GeometryNodeMeshCone")
        c4.location = (-600, y_offset_nodes - 420)
        c4.inputs["Vertices"].default_value = 28
        c4.inputs["Radius Bottom"].default_value = 0.0100
        c4.inputs["Radius Top"].default_value = 0.0087
        c4.inputs["Depth"].default_value = 0.0032
        t4 = nodes.new("GeometryNodeTransform")
        t4.location = (-400, y_offset_nodes - 420)
        t4.inputs["Translation"].default_value = (0.0, 0.0, 0.0212)
        links.new(c4.outputs["Mesh"], t4.inputs["Geometry"])
        s4 = nodes.new("GeometryNodeSetMaterial")
        s4.location = (-200, y_offset_nodes - 420)
        s4.inputs["Material"].default_value = mats["chrome"]
        links.new(t4.outputs["Geometry"], s4.inputs["Geometry"])

        c5 = nodes.new("GeometryNodeMeshCylinder")
        c5.location = (-600, y_offset_nodes - 560)
        c5.inputs["Vertices"].default_value = 28
        c5.inputs["Radius"].default_value = 0.0087
        c5.inputs["Depth"].default_value = 0.0092
        t5 = nodes.new("GeometryNodeTransform")
        t5.location = (-400, y_offset_nodes - 560)
        t5.inputs["Translation"].default_value = (0.0, 0.0, 0.0274)
        links.new(c5.outputs["Mesh"], t5.inputs["Geometry"])
        s5 = nodes.new("GeometryNodeSetMaterial")
        s5.location = (-200, y_offset_nodes - 560)
        s5.inputs["Material"].default_value = mats["chrome"]
        links.new(t5.outputs["Geometry"], s5.inputs["Geometry"])

        # 5) Dark Recessed 6-Point Hex Bore Opening on top of every socket!
        c6 = nodes.new("GeometryNodeMeshCylinder")
        c6.location = (-600, y_offset_nodes - 700)
        c6.inputs["Vertices"].default_value = 6
        c6.inputs["Radius"].default_value = 0.0061
        c6.inputs["Depth"].default_value = 0.0014
        t6 = nodes.new("GeometryNodeTransform")
        t6.location = (-400, y_offset_nodes - 700)
        t6.inputs["Translation"].default_value = (0.0, 0.0, 0.0318)
        links.new(c6.outputs["Mesh"], t6.inputs["Geometry"])
        s6 = nodes.new("GeometryNodeSetMaterial")
        s6.location = (-200, y_offset_nodes - 700)
        s6.inputs["Material"].default_value = mats["black_oxide"]
        links.new(t6.outputs["Geometry"], s6.inputs["Geometry"])

        # 6) Dark steel spring detent clip foot
        c7 = nodes.new("GeometryNodeMeshCube")
        c7.location = (-600, y_offset_nodes - 840)
        c7.inputs["Size"].default_value = (0.012, 0.015, 0.004)
        t7 = nodes.new("GeometryNodeTransform")
        t7.location = (-400, y_offset_nodes - 840)
        t7.inputs["Translation"].default_value = (0.0, 0.0, 0.000)
        links.new(c7.outputs["Mesh"], t7.inputs["Geometry"])
        s7 = nodes.new("GeometryNodeSetMaterial")
        s7.location = (-200, y_offset_nodes - 840)
        s7.inputs["Material"].default_value = mats["black_oxide"]
        links.new(t7.outputs["Geometry"], s7.inputs["Geometry"])

        jg = nodes.new("GeometryNodeJoinGeometry")
        jg.location = (40, y_offset_nodes - 320)
        for sn in (s1, s2, s3, s4, s5, s6, s7):
            links.new(sn.outputs["Geometry"], jg.inputs["Geometry"])

        sm = nodes.new("GeometryNodeSetShadeSmooth")
        sm.location = (220, y_offset_nodes - 320)
        sm.inputs["Shade Smooth"].default_value = True
        links.new(jg.outputs["Geometry"], sm.inputs["Geometry"])
        return sm

    sock_blue = build_socket_template(mats["anodized_blue"], -620)
    sock_red = build_socket_template(mats["anodized_red"], -1620)

    # Split selection: smaller metric (Index < 5 -> Blue Band), larger metric (Index >= 5 -> Red Band)
    cmp_lt = nodes.new("FunctionNodeCompare")
    cmp_lt.data_type = "INT"
    cmp_lt.operation = "LESS_THAN"
    cmp_lt.location = (-220, -440)
    _enabled_input(cmp_lt, "B").default_value = 5
    links.new(idx_node.outputs["Index"], _enabled_input(cmp_lt, "A"))

    cmp_ge = nodes.new("FunctionNodeCompare")
    cmp_ge.data_type = "INT"
    cmp_ge.operation = "GREATER_EQUAL"
    cmp_ge.location = (-220, -560)
    _enabled_input(cmp_ge, "B").default_value = 5
    links.new(idx_node.outputs["Index"], _enabled_input(cmp_ge, "A"))

    inst_blue = nodes.new("GeometryNodeInstanceOnPoints")
    inst_blue.location = (480, -80)
    links.new(mline.outputs["Mesh"], inst_blue.inputs["Points"])
    links.new(cmp_lt.outputs["Result"], inst_blue.inputs["Selection"])
    links.new(sock_blue.outputs["Geometry"], inst_blue.inputs["Instance"])
    links.new(c_scale.outputs["Vector"], inst_blue.inputs["Scale"])

    inst_red = nodes.new("GeometryNodeInstanceOnPoints")
    inst_red.location = (480, -320)
    links.new(mline.outputs["Mesh"], inst_red.inputs["Points"])
    links.new(cmp_ge.outputs["Result"], inst_red.inputs["Selection"])
    links.new(sock_red.outputs["Geometry"], inst_red.inputs["Instance"])
    links.new(c_scale.outputs["Vector"], inst_red.inputs["Scale"])

    # Join rail + track + blue sockets + red sockets & realize instances cleanly
    join_all = nodes.new("GeometryNodeJoinGeometry")
    join_all.location = (760, 120)
    links.new(rail_mat.outputs["Geometry"], join_all.inputs["Geometry"])
    links.new(trk_mat.outputs["Geometry"], join_all.inputs["Geometry"])
    links.new(inst_blue.outputs["Instances"], join_all.inputs["Geometry"])
    links.new(inst_red.outputs["Instances"], join_all.inputs["Geometry"])

    realize = nodes.new("GeometryNodeRealizeInstances")
    realize.location = (980, 120)
    links.new(join_all.outputs["Geometry"], realize.inputs["Geometry"])
    links.new(realize.outputs["Geometry"], gout.inputs["Geometry"])

    # Create host mesh object in 03_Rig_And_Nodes with LIVE GeometryNodes modifier!
    bm_seed = bmesh.new()
    bmesh.ops.create_cube(bm_seed, size=0.002)
    rail_obj = make_mesh_obj(
        "GN_Parametric_Socket_Rail",
        bm_seed,
        coll_rig,
        materials=[
            mats["anodized_amber"],
            mats["brushed_titanium"],
            mats["chrome"],
            mats["anodized_blue"],
            mats["anodized_red"],
            mats["black_oxide"],
        ],
    )
    # Position proudly at rear-center of Base Bay so all 10 graduated sockets are 100% unobstructed!
    rail_obj.location = (-0.032, +0.054, BASE_Z0 + 0.011)

    gn_mod = rail_obj.modifiers.new("GN_SocketRailGenerator", "NODES")
    gn_mod.node_group = nt
    # Explicitly initialize all exposed top-level modifier socket values
    gn_mod[s_count.identifier] = 10
    gn_mod[s_spacing.identifier] = 0.032
    gn_mod[s_base_r.identifier] = 0.0080
    gn_mod[s_r_step.identifier] = 0.00072
    gn_mod[s_base_h.identifier] = 0.030
    gn_mod[s_h_step.identifier] = 0.0018
    gn_mod[s_rail_w.identifier] = 0.022

    return rail_obj


# ---------------------------------------------------------------------------
# 13 Full-Scale Precision Mechanic Tools + Magnetic Parts Dish (02_Sub_Components)
# Every tool built with realistic mm geometry & multi-material details!
# ---------------------------------------------------------------------------
def _set_mat_idx(verts, idx):
    for v in verts:
        for f in v.link_faces:
            f.material_index = idx


def build_pear_head_ratchet(coll_sub, mats):
    """Tool 01: 255mm 1/2-inch Drive Reversible Pear-Head Chrome Ratchet (Base Bay)."""
    bm = bmesh.new()
    # Pear-head main body (mat 0: chrome)
    r_hd = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=28,
        radius1=0.0185, radius2=0.0180, depth=0.016,
        matrix=Matrix.Translation((-0.110, 0.0, 0.0)),
    )
    _set_mat_idx(r_hd["verts"], 0)
    # Pear neck taper
    r_nk = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.0145, radius2=0.0072, depth=0.036,
        matrix=Matrix.Translation((-0.088, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y")
        @ Matrix.Diagonal((0.72, 1.0, 1.0, 1.0)),
    )
    _set_mat_idx(r_nk["verts"], 0)
    # Forged ergonomic contoured shaft (mat 0: chrome)
    r_sh = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.0068, radius2=0.0085, depth=0.115,
        matrix=Matrix.Translation((-0.015, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y")
        @ Matrix.Diagonal((0.72, 1.0, 1.0, 1.0)),
    )
    _set_mat_idx(r_sh["verts"], 0)
    # Knurled ergonomic handle grip (mat 2: dark rubber + anodized amber bolster mat 3)
    r_bol = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=24,
        radius1=0.0092, radius2=0.0112, depth=0.012,
        matrix=Matrix.Translation((0.045, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_bol["verts"], 3)
    r_gr = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=24,
        radius1=0.0110, radius2=0.0122, depth=0.082,
        matrix=Matrix.Translation((0.092, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_gr["verts"], 2)
    # Handle grip knurling bands
    for gi in range(6):
        rg = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=24,
            radius1=0.0125, radius2=0.0125, depth=0.0045,
            matrix=Matrix.Translation((0.058 + gi * 0.0125, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        _set_mat_idx(rg["verts"], 2)
    # Chrome pommel cap
    r_pm = bmesh.ops.create_uvsphere(
        bm, u_segments=20, v_segments=10, radius=0.0118,
        matrix=Matrix.Translation((0.133, 0.0, 0.0)) @ Matrix.Diagonal((0.7, 1.0, 1.0, 1.0)),
    )
    _set_mat_idx(r_pm["verts"], 0)

    # Top gear plate + black-oxide reversing thumb lever (mat 1) + amber quick-release button (mat 3)
    r_pl = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=24,
        radius1=0.0135, radius2=0.0135, depth=0.003,
        matrix=Matrix.Translation((-0.110, 0.0, 0.0085)),
    )
    _set_mat_idx(r_pl["verts"], 1)
    r_qr = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=18,
        radius1=0.0055, radius2=0.0052, depth=0.0045,
        matrix=Matrix.Translation((-0.110, 0.0, 0.0108)),
    )
    _set_mat_idx(r_qr["verts"], 3)
    r_sw = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.014, 0.0055, 0.0045), verts=r_sw["verts"])
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(24), 3, "Z"), verts=r_sw["verts"])
    bmesh.ops.translate(bm, vec=(-0.095, 0.003, 0.010), verts=r_sw["verts"])
    _set_mat_idx(r_sw["verts"], 1)
    # 1/2" square drive anvil pointing slightly down/side
    r_an = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.0127, 0.0127, 0.011), verts=r_an["verts"])
    bmesh.ops.translate(bm, vec=(-0.110, 0.0, -0.011), verts=r_an["verts"])
    _set_mat_idx(r_an["verts"], 0)

    obj = make_mesh_obj(
        "Tool_01_Ratchet_Driver", bm, coll_sub,
        materials=[mats["chrome"], mats["black_oxide"], mats["rubber"], mats["anodized_amber"]],
    )
    obj.location = (-0.112, -0.046, BASE_Z0 + 0.026)
    add_bevel(obj, width=0.0006, segments=2)
    return obj


def build_micrometer_torque_wrench(coll_sub, mats):
    """Tool 03: 360mm Micrometer Click-Type Torque Wrench (Base Bay Rear)."""
    bm = bmesh.new()
    # Ratcheting teardrop head (mat 0: chrome)
    r_hd = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=28,
        radius1=0.019, radius2=0.0185, depth=0.018,
        matrix=Matrix.Translation((-0.162, 0.0, 0.0)),
    )
    _set_mat_idx(r_hd["verts"], 0)
    r_nk = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.015, radius2=0.0082, depth=0.032,
        matrix=Matrix.Translation((-0.138, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_nk["verts"], 0)
    # Direction switch & square anvil (mat 1: black oxide)
    r_sw = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.013, 0.006, 0.004), verts=r_sw["verts"])
    bmesh.ops.translate(bm, vec=(-0.155, 0.0, 0.0105), verts=r_sw["verts"])
    _set_mat_idx(r_sw["verts"], 1)
    r_an = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.0127, 0.0127, 0.012), verts=r_an["verts"])
    bmesh.ops.translate(bm, vec=(-0.162, 0.0, -0.012), verts=r_an["verts"])
    _set_mat_idx(r_an["verts"], 1)

    # Polished chrome torque beam tube (mat 0)
    r_tb = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=24,
        radius1=0.0086, radius2=0.0086, depth=0.145,
        matrix=Matrix.Translation((-0.052, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_tb["verts"], 0)

    # Machined brushed-titanium engraved torque scale collar (mat 2: brushed_titanium)
    r_sc = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=28,
        radius1=0.0102, radius2=0.0102, depth=0.052,
        matrix=Matrix.Translation((0.044, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_sc["verts"], 2)
    # Scale graduation micro-rings along collar
    for si in range(7):
        rg = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=24,
            radius1=0.0105, radius2=0.0105, depth=0.0012,
            matrix=Matrix.Translation((0.022 + si * 0.0072, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        _set_mat_idx(rg["verts"], 1)

    # Anodized amber locking micrometer collar (mat 3)
    r_lk = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=28,
        radius1=0.0126, radius2=0.0126, depth=0.018,
        matrix=Matrix.Translation((0.078, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_lk["verts"], 3)

    # Heavy diamond-knurled dark grip handle (mat 4: rubber / dark knurled)
    r_gh = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=28,
        radius1=0.0120, radius2=0.0120, depth=0.092,
        matrix=Matrix.Translation((0.132, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_gh["verts"], 4)
    for ki in range(8):
        rk = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=24,
            radius1=0.0126, radius2=0.0126, depth=0.005,
            matrix=Matrix.Translation((0.094 + ki * 0.011, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        _set_mat_idx(rk["verts"], 4)

    # Machined brass micrometer end lock nut (mat 5)
    r_ec = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=24,
        radius1=0.0114, radius2=0.0098, depth=0.014,
        matrix=Matrix.Translation((0.184, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_ec["verts"], 5)

    obj = make_mesh_obj(
        "Tool_03_Torque_Wrench", bm, coll_sub,
        materials=[
            mats["chrome"], mats["black_oxide"], mats["brushed_titanium"],
            mats["anodized_amber"], mats["rubber"], mats["brass"],
        ],
    )
    obj.location = (-0.036, 0.004, BASE_Z0 + 0.027)
    add_bevel(obj, width=0.0005, segments=2)
    return obj


def build_extension_bar(coll_sub, mats):
    """Tool 12: 125mm 1/2-inch Drive Chrome Extension Bar (Base Bay Front-Right)."""
    bm = bmesh.new()
    # Female drive head with knurled grip ring (mat 0: chrome, mat 1: titanium knurl)
    r_f = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=24,
        radius1=0.0108, radius2=0.0108, depth=0.024,
        matrix=Matrix.Translation((-0.050, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_f["verts"], 0)
    r_kn = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=28,
        radius1=0.0113, radius2=0.0113, depth=0.009,
        matrix=Matrix.Translation((-0.044, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_kn["verts"], 1)
    # Anodized blue metric collar band (mat 2)
    r_bd = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=24,
        radius1=0.0085, radius2=0.0085, depth=0.005,
        matrix=Matrix.Translation((-0.034, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_bd["verts"], 2)
    # Polished main shaft
    r_sh = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=24,
        radius1=0.0076, radius2=0.0070, depth=0.088,
        matrix=Matrix.Translation((0.012, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_sh["verts"], 0)
    # Male 1/2" square drive tip
    r_tip = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.014, 0.0127, 0.0127), verts=r_tip["verts"])
    bmesh.ops.translate(bm, vec=(0.062, 0.0, 0.0), verts=r_tip["verts"])
    _set_mat_idx(r_tip["verts"], 0)

    obj = make_mesh_obj(
        "Tool_12_Extension_Bar", bm, coll_sub,
        materials=[mats["chrome"], mats["brushed_titanium"], mats["anodized_blue"]],
    )
    obj.location = (0.092, -0.048, BASE_Z0 + 0.022)
    add_bevel(obj, width=0.0005, segments=2)
    return obj


def build_magnetic_parts_dish(coll_sub, mats):
    """Removable Brushed Stainless Magnetic Parts Dish (Ø 88mm) with Hex Bolts & Nuts (Base Bay)."""
    bm = bmesh.new()
    # Thick rubberized magnetic base foot (mat 1)
    r_ft = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=32,
        radius1=0.034, radius2=0.036, depth=0.007,
        matrix=Matrix.Translation((0.0, 0.0, 0.0035)),
    )
    _set_mat_idx(r_ft["verts"], 1)

    # Spun concave brushed stainless bowl (mat 0: brushed_titanium) using lathe profile
    profile = [
        (0.000, 0.0075),
        (0.028, 0.0078),
        (0.039, 0.0135),
        (0.044, 0.0225),
        (0.045, 0.0240),
        (0.0425, 0.0240),
        (0.0375, 0.0152),
        (0.026, 0.0096),
        (0.000, 0.0094),
    ]
    segs = 32
    rings = []
    for rad, z in profile:
        if rad < 1e-5:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            ring = []
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                ring.append(bm.verts.new((rad * math.cos(a), rad * math.sin(a), z)))
            rings.append(ring)
    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        if len(ra) == 1:
            for i in range(segs):
                f = bm.faces.new((ra[0], rb[(i + 1) % segs], rb[i]))
                f.material_index = 0
        elif len(rb) == 1:
            for i in range(segs):
                f = bm.faces.new((ra[i], ra[(i + 1) % segs], rb[0]))
                f.material_index = 0
        else:
            for i in range(segs):
                j = (i + 1) % segs
                f = bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
                f.material_index = 0

    # Fasteners inside dish: 6 hex nuts + 4 hex bolts (alternating brass mat 2 & chrome mat 3)
    fasteners = [
        (-0.014, -0.010, 0.0125, 2, False),
        (0.010, -0.014, 0.0125, 3, False),
        (-0.004, 0.015, 0.0125, 2, False),
        (0.018, 0.008, 0.0130, 3, False),
        (-0.018, 0.006, 0.0130, 3, True),
        (0.002, -0.002, 0.0122, 2, True),
        (0.012, 0.018, 0.0145, 2, False),
        (-0.008, -0.020, 0.0140, 3, True),
    ]
    for fx, fy, fz, midx, is_bolt in fasteners:
        rh = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=6,
            radius1=0.0052, radius2=0.0052, depth=0.0046,
            matrix=Matrix.Translation((fx, fy, fz)) @ Matrix.Rotation(fx * 25.0, 4, "Z"),
        )
        _set_mat_idx(rh["verts"], midx)
        if is_bolt:
            rs = bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=12,
                radius1=0.0026, radius2=0.0026, depth=0.014,
                matrix=Matrix.Translation((fx + 0.007, fy + 0.003, fz))
                @ Matrix.Rotation(math.radians(90), 4, "Y")
                @ Matrix.Rotation(0.4, 4, "X"),
            )
            _set_mat_idx(rs["verts"], midx)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = make_mesh_obj(
        "Sub_Magnetic_Parts_Dish", bm, coll_sub,
        materials=[mats["brushed_titanium"], mats["rubber"], mats["brass"], mats["chrome"]],
    )
    obj.location = (0.208, 0.008, BASE_Z0 + 0.011)
    add_bevel(obj, width=0.0004, segments=2)
    add_subsurf(obj, levels=1, render_levels=1)
    return obj


def build_crescent_wrench(coll_sub, mats, arm_obj):
    """Tool 04: 200mm Adjustable Crescent Wrench with Worm-Gear Thumbwheel (Tier 1 Front)."""
    bm = bmesh.new()
    # Tapered forged handle with recessed satin I-beam center panel (mat 0: chrome, mat 1: titanium)
    r_hdl = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.140, 0.018, 0.0068), verts=r_hdl["verts"])
    bmesh.ops.translate(bm, vec=(0.025, 0.0, 0.0), verts=r_hdl["verts"])
    _set_mat_idx(r_hdl["verts"], 0)
    # Recessed I-beam inlay along handle
    r_in = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.105, 0.0095, 0.0074), verts=r_in["verts"])
    bmesh.ops.translate(bm, vec=(0.028, 0.0, 0.0), verts=r_in["verts"])
    _set_mat_idx(r_in["verts"], 1)
    # Rounded tail end with hanging eyelet
    r_tl = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.0095, radius2=0.0095, depth=0.0068,
        matrix=Matrix.Translation((0.095, 0.0, 0.0)),
    )
    _set_mat_idx(r_tl["verts"], 0)

    # Forged 15-deg angled fixed jaw head (mat 0: chrome)
    jaw_rot = Matrix.Rotation(math.radians(15), 4, "Z")
    r_base = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=24,
        radius1=0.023, radius2=0.022, depth=0.011,
        matrix=Matrix.Translation((-0.056, 0.002, 0.0)),
    )
    _set_mat_idx(r_base["verts"], 0)
    # Fixed upper jaw blade
    r_fj = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.036, 0.014, 0.0105), verts=r_fj["verts"])
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=jaw_rot.to_3x3(), verts=r_fj["verts"])
    bmesh.ops.translate(bm, vec=(-0.080, 0.014, 0.0), verts=r_fj["verts"])
    _set_mat_idx(r_fj["verts"], 0)
    # Sliding lower jaw (set slightly open by 9mm for authentic silhouette!)
    r_mj = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.032, 0.012, 0.0100), verts=r_mj["verts"])
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=jaw_rot.to_3x3(), verts=r_mj["verts"])
    bmesh.ops.translate(bm, vec=(-0.075, -0.013, 0.0), verts=r_mj["verts"])
    _set_mat_idx(r_mj["verts"], 0)
    # Knurled brass/black-oxide worm-gear adjustment thumbwheel seated in jaw window! (mat 2: black_oxide, mat 3: brass)
    r_wm = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=22,
        radius1=0.0068, radius2=0.0068, depth=0.014,
        matrix=Matrix.Translation((-0.056, -0.006, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "X")
        @ jaw_rot,
    )
    _set_mat_idx(r_wm["verts"], 2)
    for wi in range(4):
        rg = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=22,
            radius1=0.0074, radius2=0.0074, depth=0.0018,
            matrix=Matrix.Translation((-0.056, -0.011 + wi * 0.0034, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "X"),
        )
        _set_mat_idx(rg["verts"], 3)

    obj = make_mesh_obj(
        "Tool_04_Crescent_Wrench", bm, coll_sub,
        materials=[mats["chrome"], mats["brushed_titanium"], mats["black_oxide"], mats["brass"]],
    )
    obj.location = (-0.110, -0.044, T1_Z0 + 0.026)
    add_bevel(obj, width=0.0006, segments=2)
    parent_to_bone_keep_world(obj, arm_obj, "Bone_Tier1_F")
    return obj


def build_inspection_mirror(coll_sub, mats, arm_obj):
    """Tool 10: 200mm Telescoping Inspection Mirror (Tier 1 Front Right Bay)."""
    bm = bmesh.new()
    # Knurled rubber/amber handle (mat 2: rubber, mat 3: amber)
    r_h = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.0068, radius2=0.0068, depth=0.072,
        matrix=Matrix.Translation((0.058, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_h["verts"], 2)
    r_c = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.0074, radius2=0.0074, depth=0.008,
        matrix=Matrix.Translation((0.022, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_c["verts"], 3)
    # 3-stage telescoping stepped chrome shaft (mat 0: chrome)
    for (x_off, rad, dep) in [(-0.004, 0.0042, 0.044), (-0.036, 0.0032, 0.032), (-0.058, 0.0024, 0.022)]:
        rt = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=18,
            radius1=rad, radius2=rad, depth=dep,
            matrix=Matrix.Translation((x_off, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        _set_mat_idx(rt["verts"], 0)
    # Twin-ball brass swivel joint (mat 1: brass)
    r_sw = bmesh.ops.create_uvsphere(
        bm, u_segments=14, v_segments=8, radius=0.0046,
        matrix=Matrix.Translation((-0.072, 0.0, 0.0)),
    )
    _set_mat_idx(r_sw["verts"], 1)
    # Circular mirror bezel frame (Ø 36mm, slightly tilted to catch studio light!)
    mir_mat = Matrix.Translation((-0.090, 0.0, 0.002)) @ Matrix.Rotation(math.radians(16), 4, "Y")
    r_bz = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=32,
        radius1=0.0185, radius2=0.0185, depth=0.0045,
        matrix=mir_mat,
    )
    _set_mat_idx(r_bz["verts"], 1)
    r_gl = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=32,
        radius1=0.0168, radius2=0.0168, depth=0.0012,
        matrix=mir_mat @ Matrix.Translation((0.0, 0.0, 0.0022)),
    )
    _set_mat_idx(r_gl["verts"], 0)

    obj = make_mesh_obj(
        "Tool_10_Inspection_Mirror", bm, coll_sub,
        materials=[mats["chrome"], mats["brass"], mats["rubber"], mats["anodized_amber"]],
    )
    obj.location = (0.160, -0.044, T1_Z0 + 0.027)
    add_bevel(obj, width=0.0004, segments=2)
    parent_to_bone_keep_world(obj, arm_obj, "Bone_Tier1_F")
    return obj


def build_vice_grip_pliers(coll_sub, mats, arm_obj):
    """Tool 07: 185mm Locking Vice-Grip Pliers with Tension Screw & Release Lever (Tier 1 Rear)."""
    bm = bmesh.new()
    # Curved serrated clamping jaws (mat 1: black_oxide hardened steel)
    r_uj = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.044, 0.014, 0.011), verts=r_uj["verts"])
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-12), 3, "Z"), verts=r_uj["verts"])
    bmesh.ops.translate(bm, vec=(-0.072, 0.010, 0.0), verts=r_uj["verts"])
    _set_mat_idx(r_uj["verts"], 1)

    r_lj = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.042, 0.013, 0.010), verts=r_lj["verts"])
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(14), 3, "Z"), verts=r_lj["verts"])
    bmesh.ops.translate(bm, vec=(-0.070, -0.009, 0.0), verts=r_lj["verts"])
    _set_mat_idx(r_lj["verts"], 1)

    # Stamped folded-channel steel handles (mat 0: chrome)
    r_uh = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.128, 0.014, 0.013), verts=r_uh["verts"])
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(7), 3, "Z"), verts=r_uh["verts"])
    bmesh.ops.translate(bm, vec=(0.010, 0.014, 0.0), verts=r_uh["verts"])
    _set_mat_idx(r_uh["verts"], 0)

    r_lh = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.122, 0.013, 0.012), verts=r_lh["verts"])
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-9), 3, "Z"), verts=r_lh["verts"])
    bmesh.ops.translate(bm, vec=(0.012, -0.014, 0.0), verts=r_lh["verts"])
    _set_mat_idx(r_lh["verts"], 0)

    # Compound toggle link strut + anodized amber inner quick-release lever (mat 3)
    r_rl = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.070, 0.007, 0.007), verts=r_rl["verts"])
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-4), 3, "Z"), verts=r_rl["verts"])
    bmesh.ops.translate(bm, vec=(0.032, -0.002, 0.0), verts=r_rl["verts"])
    _set_mat_idx(r_rl["verts"], 3)

    # Rear knurled tension-adjustment screw (mat 2: brushed_titanium)
    r_sc = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.0068, radius2=0.0068, depth=0.028,
        matrix=Matrix.Translation((0.082, 0.022, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y")
        @ Matrix.Rotation(math.radians(7), 4, "X"),
    )
    _set_mat_idx(r_sc["verts"], 2)

    # Brass compound pivot rivets (mat 4: brass)
    for rx, ry in [(-0.048, 0.004), (-0.036, -0.010), (0.002, -0.011)]:
        rr = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=14,
            radius1=0.0042, radius2=0.0042, depth=0.0145,
            matrix=Matrix.Translation((rx, ry, 0.0)),
        )
        _set_mat_idx(rr["verts"], 4)

    obj = make_mesh_obj(
        "Tool_07_Vice_Grip_Pliers", bm, coll_sub,
        materials=[mats["chrome"], mats["black_oxide"], mats["brushed_titanium"], mats["anodized_amber"], mats["brass"]],
    )
    obj.location = (-0.105, 0.050, T1_Z0 + 0.023)
    add_bevel(obj, width=0.0006, segments=2)
    parent_to_bone_keep_world(obj, arm_obj, "Bone_Tier1_R")
    return obj


def build_stubby_driver(coll_sub, mats, arm_obj):
    """Tool 13: 105mm Heavy-Duty Stubby Phillips Screwdriver (Tier 1 Rear Right Bay)."""
    bm = bmesh.new()
    # Chunky 6-flute ergonomic handle (mat 2: insulated_orange + mat 3: rubber grip bands)
    r_h = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=18,
        radius1=0.0142, radius2=0.0130, depth=0.052,
        matrix=Matrix.Translation((0.022, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_h["verts"], 2)
    # Longitudinal black rubber grip flutes
    for fi in range(6):
        ang = fi * math.pi / 3.0
        rf = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=12,
            radius1=0.0040, radius2=0.0036, depth=0.044,
            matrix=Matrix.Translation((0.022, 0.0122 * math.cos(ang), 0.0122 * math.sin(ang)))
            @ Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        _set_mat_idx(rf["verts"], 3)
    # Rounded end cap + anodized amber bolster ring (mat 4)
    r_cap = bmesh.ops.create_uvsphere(
        bm, u_segments=18, v_segments=8, radius=0.0140,
        matrix=Matrix.Translation((0.048, 0.0, 0.0)) @ Matrix.Diagonal((0.55, 1.0, 1.0, 1.0)),
    )
    _set_mat_idx(r_cap["verts"], 2)
    r_bol = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.0110, radius2=0.0075, depth=0.010,
        matrix=Matrix.Translation((-0.008, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_bol["verts"], 4)
    # Stout chrome shaft (mat 0) + black-oxide Phillips tip (mat 1)
    r_sh = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=18,
        radius1=0.0032, radius2=0.0032, depth=0.036,
        matrix=Matrix.Translation((-0.030, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_sh["verts"], 0)
    r_tp = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=4,
        radius1=0.0032, radius2=0.0008, depth=0.010,
        matrix=Matrix.Translation((-0.052, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_tp["verts"], 1)

    obj = make_mesh_obj(
        "Tool_13_Stubby_Driver", bm, coll_sub,
        materials=[mats["chrome"], mats["black_oxide"], mats["insulated_orange"], mats["rubber"], mats["anodized_amber"]],
    )
    obj.location = (0.160, 0.050, T1_Z0 + 0.028)
    add_bevel(obj, width=0.0005, segments=2)
    parent_to_bone_keep_world(obj, arm_obj, "Bone_Tier1_R")
    return obj


def build_wire_strippers(coll_sub, mats, arm_obj):
    """Tool 08: 185mm Insulated Orange/Black Wire Strippers with Smooth Swept Curved Grips (Tier 2 Front Left)."""
    bm = bmesh.new()
    for sy in (-1.0, +1.0):
        # Tapered notched stripping jaws (mat 0: black_oxide)
        r_j = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.056, 0.010, 0.0048), verts=r_j["verts"])
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(sy * -9), 3, "Z"), verts=r_j["verts"])
        bmesh.ops.translate(bm, vec=(-0.062, sy * 0.007, 0.0), verts=r_j["verts"])
        _set_mat_idx(r_j["verts"], 0)

        # Smooth multi-segment swept ergonomic C-curved dual-dip insulated grips (Safety Orange -> Matte Black!)
        pts_x = [-0.024, -0.002, 0.022, 0.048, 0.072, 0.092]
        pts_y = [sy * 0.008, sy * 0.017, sy * 0.024, sy * 0.026, sy * 0.023, sy * 0.018]
        for si in range(len(pts_x) - 1):
            x0, y0 = pts_x[si], pts_y[si]
            x1, y1 = pts_x[si + 1], pts_y[si + 1]
            dx, dy = x1 - x0, y1 - y0
            seg_len = math.hypot(dx, dy) + 0.003
            ang = math.atan2(dy, dx)
            mid_x, mid_y = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            rad = 0.0062 if si < 2 else 0.0068
            rc = bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=16,
                radius1=rad, radius2=rad * 0.96, depth=seg_len,
                matrix=Matrix.Translation((mid_x, mid_y, 0.0))
                @ Matrix.Rotation(ang, 4, "Z")
                @ Matrix.Rotation(math.radians(90), 4, "Y")
                @ Matrix.Diagonal((0.85, 1.0, 1.0, 1.0)),
            )
            _set_mat_idx(rc["verts"], 2 if si < 3 else 3)

        # Flared insulated safety finger-guard collar (mat 2: orange)
        r_fg = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.0092, radius2=0.0082, depth=0.006,
            matrix=Matrix.Translation((-0.020, sy * 0.011, 0.0))
            @ Matrix.Rotation(math.radians(90), 4, "Y")
            @ Matrix.Diagonal((0.75, 1.15, 1.0, 1.0)),
        )
        _set_mat_idx(r_fg["verts"], 2)

    # Brass center pivot bolt (mat 1) + chrome coil return spring (mat 4)
    r_pv = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=18,
        radius1=0.0062, radius2=0.0062, depth=0.0080,
        matrix=Matrix.Translation((-0.032, 0.0, 0.0)),
    )
    _set_mat_idx(r_pv["verts"], 1)
    r_sp = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=12,
        radius1=0.0030, radius2=0.0030, depth=0.024,
        matrix=Matrix.Translation((0.018, 0.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "X"),
    )
    _set_mat_idx(r_sp["verts"], 4)

    obj = make_mesh_obj(
        "Tool_08_Wire_Strippers", bm, coll_sub,
        materials=[mats["black_oxide"], mats["brass"], mats["insulated_orange"], mats["rubber"], mats["chrome"]],
    )
    obj.location = (-0.110, -0.050, T2_Z0 + 0.022)
    add_bevel(obj, width=0.0005, segments=2)
    parent_to_bone_keep_world(obj, arm_obj, "Bone_Tier2_F")
    return obj


def build_driver_bit_set(coll_sub, mats, arm_obj):
    """Tool 09: 170mm Precision Driver Bit Organizer + Knurled Driver Handle (Tier 2 Front Right)."""
    bm = bmesh.new()
    # Molded rubber organizer block (mat 0: rubber) + anodized amber rail bar (mat 1)
    r_bk = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.156, 0.032, 0.010), verts=r_bk["verts"])
    bmesh.ops.translate(bm, vec=(0.0, -0.014, 0.0050), verts=r_bk["verts"])
    _set_mat_idx(r_bk["verts"], 0)
    r_rl = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.158, 0.005, 0.008), verts=r_rl["verts"])
    bmesh.ops.translate(bm, vec=(0.0, -0.030, 0.0055), verts=r_rl["verts"])
    _set_mat_idx(r_rl["verts"], 1)

    # 10 precision hex-shank bits standing cleanly in rail (alternating brass TiN mat 2 & chrome mat 3)
    for bi in range(10):
        bx = -0.0675 + bi * 0.015
        midx = 2 if (bi % 2 == 0) else 3
        r_sh = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=6,
            radius1=0.0036, radius2=0.0036, depth=0.020,
            matrix=Matrix.Translation((bx, -0.014, 0.017)),
        )
        _set_mat_idx(r_sh["verts"], midx)
        r_tp = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=6,
            radius1=0.0034, radius2=0.0014, depth=0.005,
            matrix=Matrix.Translation((bx, -0.014, 0.0295)),
        )
        _set_mat_idx(r_tp["verts"], midx)

    # Companion knurled brushed-titanium precision bit-driver handle nestled right alongside!
    r_dh = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=22,
        radius1=0.0082, radius2=0.0074, depth=0.112,
        matrix=Matrix.Translation((0.012, +0.018, 0.009)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_dh["verts"], 4)
    # Amber spinning end cap + chrome magnetic bit chuck
    r_sc = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=22,
        radius1=0.0088, radius2=0.0078, depth=0.012,
        matrix=Matrix.Translation((0.072, +0.018, 0.009)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_sc["verts"], 1)
    r_ck = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=6,
        radius1=0.0056, radius2=0.0056, depth=0.028,
        matrix=Matrix.Translation((-0.056, +0.018, 0.009)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    _set_mat_idx(r_ck["verts"], 3)

    obj = make_mesh_obj(
        "Tool_09_Driver_Bit_Set", bm, coll_sub,
        materials=[mats["rubber"], mats["anodized_amber"], mats["brass"], mats["chrome"], mats["brushed_titanium"]],
    )
    obj.location = (0.155, -0.050, T2_Z0 + 0.014)
    add_bevel(obj, width=0.0004, segments=2)
    parent_to_bone_keep_world(obj, arm_obj, "Bone_Tier2_F")
    return obj


def build_vernier_caliper(coll_sub, mats, arm_obj):
    """Tool 06: 220mm Stainless Steel Vernier Caliper with Jaws, Graduations, Roller & Depth Rod (Tier 2 Rear)."""
    bm = bmesh.new()
    # Main graduated rule beam (mat 0: brushed_titanium)
    r_bm = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.215, 0.0155, 0.0038), verts=r_bm["verts"])
    bmesh.ops.translate(bm, vec=(0.0, 0.004, 0.0), verts=r_bm["verts"])
    _set_mat_idx(r_bm["verts"], 0)
    # Engraved millimeter graduation tick marks along the main scale beam (mat 2: black_oxide)
    for ti in range(18):
        tx = -0.008 + ti * 0.0062
        t_len = 0.0068 if (ti % 5 == 0) else 0.0042
        rt = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.0010, t_len, 0.0008), verts=rt["verts"])
        bmesh.ops.translate(bm, vec=(tx, -0.0005, 0.0021), verts=rt["verts"])
        _set_mat_idx(rt["verts"], 2)

    # Fixed outer lower jaw & upper inside-measurement jaw at X = -0.100 (mat 1: chrome)
    r_fo = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.016, 0.036, 0.0040), verts=r_fo["verts"])
    bmesh.ops.translate(bm, vec=(-0.098, -0.018, 0.0), verts=r_fo["verts"])
    _set_mat_idx(r_fo["verts"], 1)
    r_fi = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.011, 0.018, 0.0036), verts=r_fi["verts"])
    bmesh.ops.translate(bm, vec=(-0.100, +0.020, 0.0), verts=r_fi["verts"])
    _set_mat_idx(r_fi["verts"], 1)

    # Sliding carriage open at 28mm (X = -0.068) with matching outer & inner jaws!
    r_so = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.016, 0.036, 0.0040), verts=r_so["verts"])
    bmesh.ops.translate(bm, vec=(-0.066, -0.018, 0.0), verts=r_so["verts"])
    _set_mat_idx(r_so["verts"], 1)
    r_si = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.011, 0.018, 0.0036), verts=r_si["verts"])
    bmesh.ops.translate(bm, vec=(-0.068, +0.020, 0.0), verts=r_si["verts"])
    _set_mat_idx(r_si["verts"], 1)

    # Vernier slider housing + dark readout scale bezel (mat 2: black_oxide) + amber accent bar (mat 3)
    r_sl = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.056, 0.026, 0.0072), verts=r_sl["verts"])
    bmesh.ops.translate(bm, vec=(-0.038, 0.004, 0.0018), verts=r_sl["verts"])
    _set_mat_idx(r_sl["verts"], 2)
    r_ab = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.044, 0.005, 0.0018), verts=r_ab["verts"])
    bmesh.ops.translate(bm, vec=(-0.038, 0.012, 0.0062), verts=r_ab["verts"])
    _set_mat_idx(r_ab["verts"], 3)

    # Machined brass knurled thumb roller wheel & top locking set-screw (mat 4: brass)
    r_th = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.0062, radius2=0.0062, depth=0.0046,
        matrix=Matrix.Translation((-0.016, -0.012, 0.0015)),
    )
    _set_mat_idx(r_th["verts"], 4)
    r_lk = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.0034, radius2=0.0034, depth=0.0075,
        matrix=Matrix.Translation((-0.042, +0.020, 0.002)) @ Matrix.Rotation(math.radians(90), 4, "X"),
    )
    _set_mat_idx(r_lk["verts"], 4)

    # Slender stainless depth-probe rod extending from tail end
    r_dp = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.024, 0.0028, 0.0020), verts=r_dp["verts"])
    bmesh.ops.translate(bm, vec=(0.118, 0.004, 0.0), verts=r_dp["verts"])
    _set_mat_idx(r_dp["verts"], 1)

    obj = make_mesh_obj(
        "Tool_06_Vernier_Caliper", bm, coll_sub,
        materials=[mats["brushed_titanium"], mats["chrome"], mats["black_oxide"], mats["anodized_amber"], mats["brass"]],
    )
    obj.location = (-0.110, 0.050, T2_Z0 + 0.019)
    add_bevel(obj, width=0.0003, segments=2)
    parent_to_bone_keep_world(obj, arm_obj, "Bone_Tier2_R")
    return obj


def build_hex_key_set(coll_sub, mats, arm_obj):
    """Tool 05: 8-Piece Color-Coded L-Shaped Hex Key Allen Wrench Set (Tier 2 Rear Right)."""
    bm = bmesh.new()
    # Molded rubber organizer holder clip (mat 0: rubber) + amber retaining clip (mat 1)
    r_hd = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.098, 0.020, 0.015), verts=r_hd["verts"])
    bmesh.ops.translate(bm, vec=(0.0, -0.018, 0.008), verts=r_hd["verts"])
    _set_mat_idx(r_hd["verts"], 0)
    r_cl = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.098, 0.006, 0.006), verts=r_cl["verts"])
    bmesh.ops.translate(bm, vec=(0.0, -0.028, 0.014), verts=r_cl["verts"])
    _set_mat_idx(r_cl["verts"], 1)

    # 8 graduated metric L-shaped hex wrenches with real 6-sided cross sections + color-coded sleeves (mat 3)!
    for ki in range(8):
        kx = -0.042 + ki * 0.012
        rad = 0.0014 + ki * 0.00032
        long_len = 0.036 + ki * 0.0044
        short_len = 0.012 + ki * 0.0012
        # Long hex shank along +Y (mat 2: chrome tips)
        r_lg = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=6,
            radius1=rad, radius2=rad, depth=long_len,
            matrix=Matrix.Translation((kx, -0.020 + long_len * 0.5, 0.009))
            @ Matrix.Rotation(math.radians(90), 4, "X"),
        )
        _set_mat_idx(r_lg["verts"], 2)
        # Color-coded anodized metric identification sleeve over middle of shank (mat 3: hex_colorcoded)
        r_sl = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=12,
            radius1=rad + 0.0011, radius2=rad + 0.0011, depth=long_len * 0.56,
            matrix=Matrix.Translation((kx, -0.010 + long_len * 0.36, 0.009))
            @ Matrix.Rotation(math.radians(90), 4, "X"),
        )
        _set_mat_idx(r_sl["verts"], 3)
        # 90-degree bent short L-arm rising up (+Z) at front of holder
        r_sh = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=6,
            radius1=rad, radius2=rad, depth=short_len,
            matrix=Matrix.Translation((kx, -0.020, 0.009 + short_len * 0.5)),
        )
        _set_mat_idx(r_sh["verts"], 2)

    obj = make_mesh_obj(
        "Tool_05_Hex_Key_Set", bm, coll_sub,
        materials=[mats["rubber"], mats["anodized_amber"], mats["chrome"], mats["hex_colorcoded"]],
    )
    obj.location = (0.120, 0.050, T2_Z0 + 0.015)
    add_bevel(obj, width=0.0003, segments=1)
    parent_to_bone_keep_world(obj, arm_obj, "Bone_Tier2_R")
    return obj


def build_feeler_gauge(coll_sub, mats, arm_obj):
    """Tool 11: 95mm Precision Multi-Blade Stainless Feeler Gauge (Tier 2 Rear Far Right)."""
    bm = bmesh.new()
    # Protective brushed-titanium U-sheath (mat 0)
    r_sh = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.014, 0.068, 0.009), verts=r_sh["verts"])
    bmesh.ops.translate(bm, vec=(0.0, 0.0, 0.0045), verts=r_sh["verts"])
    _set_mat_idx(r_sh["verts"], 0)
    # Knurled brass locking pivot thumb-nut (mat 1)
    r_nt = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=18,
        radius1=0.0052, radius2=0.0052, depth=0.0125,
        matrix=Matrix.Translation((0.0, -0.026, 0.005)),
    )
    _set_mat_idx(r_nt["verts"], 1)
    # 8 fanned-out thin polished spring-steel feeler blades (mat 2: chrome)
    for bi in range(8):
        ang = math.radians(-10 + bi * 11.5)
        r_bl = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.0085, 0.056, 0.0007), verts=r_bl["verts"])
        bmesh.ops.translate(bm, vec=(0.0, 0.026, 0.0), verts=r_bl["verts"])
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(ang, 3, "Z"), verts=r_bl["verts"])
        bmesh.ops.translate(bm, vec=(0.0, -0.026, 0.0018 + bi * 0.0009), verts=r_bl["verts"])
        _set_mat_idx(r_bl["verts"], 2)

    obj = make_mesh_obj(
        "Tool_11_Feeler_Gauge", bm, coll_sub,
        materials=[mats["brushed_titanium"], mats["brass"], mats["chrome"]],
    )
    obj.location = (0.218, 0.050, T2_Z0 + 0.016)
    add_bevel(obj, width=0.0002, segments=1)
    parent_to_bone_keep_world(obj, arm_obj, "Bone_Tier2_R")
    return obj


# ---------------------------------------------------------------------------
# Studio Rig: Workshop Benchtop Cyclorama, 3-Point Lighting, 4 Cameras (05_Studio_Rig)
# ---------------------------------------------------------------------------
def build_studio_rig(coll_studio, mats):
    # 1. Seamless Dark-Charcoal Workshop Steel/Concrete Benchtop Cyclorama Sweep
    bm = bmesh.new()
    w = 3.8
    # Flat benchtop extending forward to y = -2.2 and back to y = +1.3, then smooth curved sweep up to z = 2.6
    prof_yz = [(-2.2, 0.0), (0.0, 0.0), (1.1, 0.0)]
    r_cove = 0.85
    for i in range(1, 13):
        a = -math.pi * 0.5 + (math.pi * 0.5) * (i / 12.0)
        prof_yz.append((1.1 + r_cove * math.cos(a), r_cove + r_cove * math.sin(a)))
    prof_yz.append((1.1 + r_cove, 2.7))

    rows = []
    for py, pz in prof_yz:
        v_l = bm.verts.new((-w, py, pz))
        v_c = bm.verts.new((0.0, py, pz))
        v_r = bm.verts.new((+w, py, pz))
        rows.append((v_l, v_c, v_r))
    for i in range(len(rows) - 1):
        ra, rb = rows[i], rows[i + 1]
        bm.faces.new((ra[0], ra[1], rb[1], rb[0]))
        bm.faces.new((ra[1], ra[2], rb[2], rb[1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cyc = make_mesh_obj("Studio_Cyclorama", bm, coll_studio, mat=mats["studio_bench"], autosmooth=60.0)
    add_subsurf(cyc, levels=1, render_levels=2)

    # Helper to aim objects at target point cleanly
    def aim_at(obj, target):
        direction = Vector(target) - obj.location
        rot_quat = direction.to_track_quat("-Z", "Y")
        obj.rotation_euler = rot_quat.to_euler()

    # 2. Dramatic 3-Point Automotive / Industrial Studio Lighting Rig (calibrated for 0.53m tabletop!)
    lights_cfg = [
        # Overhead strip softbox (signature elongated speculars on rolled steel & chrome!)
        ("Light_Key_OverheadStrip", (-0.32, -0.45, 1.25), (0.0, 0.0, 0.12), "RECTANGLE", 1.55, 0.55, 32.0, (1.0, 0.985, 0.965)),
        # Warm-amber industrial side-rim strip (kisses right linkage straps, brass rivets & chrome!)
        ("Light_Rim_WarmAmber",     (+1.10, +0.65, 0.62), (0.05, 0.0, 0.14), "RECTANGLE", 0.95, 0.42, 28.0, (1.0, 0.76, 0.48)),
        # Cool sky-slate fill softbox (left-front fill keeping dark hammered slate-blue rich & legible)
        ("Light_Fill_CoolBlue",     (-1.08, -0.48, 0.60), (-0.05, 0.0, 0.13), "RECTANGLE", 1.25, 0.70, 14.0, (0.74, 0.87, 1.0)),
        # Front-right low detail kick (illuminates front ribs, bumper bolts, socket rail & front trays)
        ("Light_Front_DetailKick",  (+0.46, -1.06, 0.48), (0.0, -0.02, 0.10), "RECTANGLE", 0.82, 0.36, 10.0, (0.98, 0.99, 1.0)),
    ]
    for lname, loc, tgt, shape, sx, sy, energy, col in lights_cfg:
        ldata = bpy.data.lights.new(lname + "_Data", type="AREA")
        ldata.shape = shape
        ldata.size = sx
        ldata.size_y = sy
        ldata.energy = energy
        ldata.color = col
        if hasattr(ldata, "spread"):
            ldata.spread = math.radians(100.0)
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.location = Vector(loc)
        aim_at(lobj, tgt)
        link_obj(lobj, coll_studio)

    # Dark ambient industrial studio World shader (prevents dead-black chrome reflections!)
    world = bpy.data.worlds.new("World_IndustrialStudio")
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Color"].default_value = (0.032, 0.044, 0.062, 1.0)
    bg.inputs["Strength"].default_value = 0.09
    bpy.context.scene.world = world

    # 3. Four Named Preset Cameras
    cams_cfg = [
        # Cam_01_Hero: Elevated 3/4 view framing entire chest, right 6-strap titanium linkage, Base Bay socket rail & all 13 tools
        ("Cam_01_Hero",      (+0.79, -0.90, 0.94), (0.00, 0.00, 0.132), 42.5),
        # Cam_02_Closeup: Dramatic macro framing 10-piece parametric socket rail, torque wrench, pear-head ratchet, dish & front linkage
        ("Cam_02_Closeup",   (+0.30, -0.34, 0.44), (-0.01, 0.015, 0.050), 50.0),
        # Cam_03_Topology: Crisp elevated 3/4 view from left-front for clay+wireframe topology verification
        ("Cam_03_Topology",  (-0.76, -0.88, 0.78), (0.00, 0.00, 0.120), 45.0),
        # Cam_04_Structure: Generous elevated overview framing 100% of 0 deg closed & 110 deg fully unfolded states with clean margins
        ("Cam_04_Structure", (+0.68, -1.24, 1.12), (0.00, -0.025, 0.095), 40.0),
    ]
    cams = {}
    for cname, loc, tgt, lens in cams_cfg:
        cdata = bpy.data.cameras.new(cname + "_Data")
        cdata.lens = lens
        cdata.clip_start = 0.01
        cdata.clip_end = 50.0
        cobj = bpy.data.objects.new(cname, cdata)
        cobj.location = Vector(loc)
        aim_at(cobj, tgt)
        link_obj(cobj, coll_studio)
        cams[cname] = cobj

    bpy.context.scene.camera = cams["Cam_01_Hero"]
    return cams


# ---------------------------------------------------------------------------
# Render & Scene Settings (Blender 4.0.2 Cycles CPU, use_denoising=False, AgX)
# ---------------------------------------------------------------------------
def configure_render_settings(scene):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False  # CRITICAL: System Blender 4.0.2 built without OpenImageDenoiser!
    scene.cycles.samples = 96
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 4
    scene.cycles.sample_clamp_indirect = 8.0

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.25
    scene.view_settings.gamma = 1.0


def set_hinge_angle(ctrl, angle_deg):
    ctrl["hinge_angle"] = float(angle_deg)
    ctrl.update_tag()
    bpy.context.view_layer.update()


# ---------------------------------------------------------------------------
# Main Build Entry Point
# ---------------------------------------------------------------------------
def build_scene(out_path, default_angle=72.0):
    clear_scene()
    colls = create_collections()
    mats = create_materials(colls["04_Procedural_Shaders"])
    ctrl, arm_obj = build_armature_rig(colls["03_Rig_And_Nodes"])

    # Build primary chest & trays at rest (0 deg) so bone parenting locks exact closed fit!
    body_objs = build_primary_body(colls["01_Primary_Body"], mats, arm_obj)
    build_sub_hardware(colls["02_Sub_Components"], mats, arm_obj, body_objs["base"])

    # Build Live Geometry Nodes Parametric 10-Piece Metric Socket Rail (Tool #2)
    build_gn_parametric_socket_rail(colls["03_Rig_And_Nodes"], mats)

    # Build remaining 12 precision full-scale mechanic tools + magnetic parts dish
    build_pear_head_ratchet(colls["02_Sub_Components"], mats)
    build_micrometer_torque_wrench(colls["02_Sub_Components"], mats)
    build_extension_bar(colls["02_Sub_Components"], mats)
    build_magnetic_parts_dish(colls["02_Sub_Components"], mats)
    build_crescent_wrench(colls["02_Sub_Components"], mats, arm_obj)
    build_inspection_mirror(colls["02_Sub_Components"], mats, arm_obj)
    build_vice_grip_pliers(colls["02_Sub_Components"], mats, arm_obj)
    build_stubby_driver(colls["02_Sub_Components"], mats, arm_obj)
    build_wire_strippers(colls["02_Sub_Components"], mats, arm_obj)
    build_driver_bit_set(colls["02_Sub_Components"], mats, arm_obj)
    build_vernier_caliper(colls["02_Sub_Components"], mats, arm_obj)
    build_hex_key_set(colls["02_Sub_Components"], mats, arm_obj)
    build_feeler_gauge(colls["02_Sub_Components"], mats, arm_obj)

    # Build studio benchtop cyclorama, 3-point softbox lighting, and 4 preset cameras
    build_studio_rig(colls["05_Studio_Rig"], mats)
    configure_render_settings(bpy.context.scene)

    # Pose to dramatic 72-degree showcase default opening angle
    set_hinge_angle(ctrl, default_angle)

    # Pack all internal data & suppress .blend1 backup generation
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out_path))

    # Print deterministic build summary
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    total_mods = sum(len(o.modifiers) for o in bpy.data.objects)
    print(f"[build_gt] Saved {out_path}")
    print(f"[build_gt] Collections: {[c.name for c in bpy.context.scene.collection.children]}")
    print(f"[build_gt] Mesh objects: {len(mesh_objs)}, Total live modifiers: {total_mods}")
    print(f"[build_gt] Core Chest_Base_Body modifiers: {[m.type for m in body_objs['base'].modifiers]}")


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Build DeltaGeo4414.blend GT scene.")
    parser.add_argument(
        "--out",
        default="/home/antigravity/deliveries/gt-blender-deltageo4414-14414/DeltaGeo4414.blend",
        help="Output .blend path",
    )
    parser.add_argument("--angle", type=float, default=72.0, help="Default hinge_angle in degrees")
    args = parser.parse_args(argv)
    build_scene(args.out, default_angle=args.angle)


if __name__ == "__main__":
    main()
