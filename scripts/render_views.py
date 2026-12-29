#!/usr/bin/env python3
"""
Render 4 high-resolution 1280x720 Cycles views for DeltaGeo4414:
  - renders/01_hero_main.png         (dramatic 3/4 view opened at 65 deg)
  - renders/02_detail_closeup.png    (macro detail: socket rail, ratchet, torque wrench, cam hasp & linkage)
  - renders/03_wireframe_topology.png (in-memory studio clay + true-quad wireframe overlay; never saves .blend!)
  - renders/04_structure_open.png    (fully unfolded 110 deg elevated structural overview)

CRITICAL Blender 4.0.2 note:
System Blender 4.0.2 is compiled without OpenImageDenoiser -> `scene.cycles.use_denoising = False`.
"""

import argparse
import os
import sys
import time
import bpy


def configure_cycles(scene, samples=64, adaptive_threshold=0.02, res_pct=100):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = adaptive_threshold
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 3
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 6.0
    scene.cycles.time_limit = 460.0
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = res_pct
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"


def set_hinge_angle(angle_deg):
    ctrl = bpy.data.objects["MechanicChest_Ctrl"]
    ctrl["hinge_angle"] = float(angle_deg)
    ctrl.update_tag()
    bpy.context.view_layer.update()


def render_camera(scene, cam_name, filepath):
    t0 = time.time()
    scene.camera = bpy.data.objects[cam_name]
    scene.render.filepath = os.path.abspath(filepath)
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t0
    print(f"[render_views] Rendered {os.path.basename(filepath)} ({cam_name}) in {dt:.1f}s")


def apply_in_memory_clay_wireframe(scene):
    """Apply studio clay + crisp quad wireframe overlay strictly in memory (never saved to .blend)."""
    # Clay matte material with subtle AO crevice darkening
    clay = bpy.data.materials.new("_Tmp_StudioClay")
    clay.use_nodes = True
    nt = clay.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 1
    ao.inputs["Distance"].default_value = 0.04
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs[0].default_value = 0.65
    mx.inputs[6].default_value = (0.36, 0.40, 0.46, 1.0)
    nt.links.new(ao.outputs["AO"], mx.inputs[7])
    nt.links.new(mx.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.56
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Dark ink wireframe line material
    wire = bpy.data.materials.new("_Tmp_WireInk")
    wire.use_nodes = True
    nt_w = wire.node_tree
    bsdf_w = nt_w.nodes["Principled BSDF"]
    bsdf_w.inputs["Base Color"].default_value = (0.008, 0.014, 0.028, 1.0)
    bsdf_w.inputs["Roughness"].default_value = 0.85
    bsdf_w.inputs["Metallic"].default_value = 0.0

    # Replace GN SetMaterial nodes in memory so GN sockets also show clean clay+wireframe
    for ng in bpy.data.node_groups:
        if ng.type == "GEOMETRY":
            for node in ng.nodes:
                if node.type == "SET_MATERIAL":
                    node.inputs["Material"].default_value = clay

    target_colls = {"01_Primary_Body", "02_Sub_Components", "03_Rig_And_Nodes"}
    for cname in target_colls:
        coll = bpy.data.collections.get(cname)
        if not coll:
            continue
        for obj in coll.objects:
            if obj.type != "MESH" or obj.hide_render:
                continue
            obj.data.materials.clear()
            obj.data.materials.append(clay)
            obj.data.materials.append(wire)
            wf = obj.modifiers.new("_Tmp_QuadWireframe", "WIREFRAME")
            wf.thickness = 0.00062
            wf.offset = 0.30
            wf.use_replace = False
            wf.use_even_offset = True
            wf.material_offset = 1

    # Subtle neutral slate backdrop for crisp clay topology contrast
    cyc = bpy.data.objects.get("Studio_Cyclorama")
    if cyc:
        bg_clay = bpy.data.materials.new("_Tmp_BackdropClay")
        bg_clay.use_nodes = True
        b = bg_clay.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.055, 0.064, 0.078, 1.0)
        b.inputs["Roughness"].default_value = 0.72
        cyc.data.materials.clear()
        cyc.data.materials.append(bg_clay)


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Render 4 DeltaGeo4414 studio views.")
    parser.add_argument(
        "--blend",
        default="/home/antigravity/deliveries/gt-blender-deltageo4414-14414/DeltaGeo4414.blend",
    )
    parser.add_argument(
        "--out-dir",
        default="/home/antigravity/deliveries/gt-blender-deltageo4414-14414/renders",
    )
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--res-pct", type=int, default=100)
    parser.add_argument("--views", default="hero,closeup,structure,topology", help="Comma-separated subset")
    args = parser.parse_args(argv)

    os.makedirs(args.out_dir, exist_ok=True)
    wanted = {v.strip() for v in args.views.split(",") if v.strip()}

    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.blend))
    scene = bpy.context.scene
    configure_cycles(scene, samples=args.samples, res_pct=args.res_pct)

    if "hero" in wanted:
        set_hinge_angle(72.0)
        render_camera(scene, "Cam_01_Hero", os.path.join(args.out_dir, "01_hero_main.png"))

    if "closeup" in wanted:
        set_hinge_angle(105.0)
        render_camera(scene, "Cam_02_Closeup", os.path.join(args.out_dir, "02_detail_closeup.png"))

    if "structure" in wanted:
        set_hinge_angle(110.0)
        render_camera(scene, "Cam_04_Structure", os.path.join(args.out_dir, "04_structure_open.png"))

    if "topology" in wanted:
        # Render topology LAST since it applies in-memory clay+wireframe overrides (never saves .blend!)
        set_hinge_angle(72.0)
        apply_in_memory_clay_wireframe(scene)
        render_camera(scene, "Cam_03_Topology", os.path.join(args.out_dir, "03_wireframe_topology.png"))


if __name__ == "__main__":
    main()
