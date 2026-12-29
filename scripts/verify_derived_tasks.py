#!/usr/bin/env python3
"""
Programmatic Derived-Task Verifier for DeltaGeo4414 (Order #23427 / #14414).

Verifies BOTH promised derived tasks with explicit baseline FAIL vs target PASS assertions
and writes `reports/derived_tasks_report.json`:
  - Task A: Isolate/hide specified sub-components (13 tools + dual cam padlock hasps & brass
            staples) and assert evaluated vertex reduction, 01_Primary_Body bounding-box
            invariance, and 5-Collection hierarchy integrity.
  - Task B: Drive `MechanicChest_Ctrl["hinge_angle"]` from 0 deg (closed -> baseline FAIL)
            to 110 deg (fully unfolded -> target PASS), verify stepped 3-tier displacement,
            left/right symmetry, linkage bone kinematics, tool follow-through, and render
            Cycles comparison frames:
              * renders/task_b_closed_0deg.png
              * renders/task_b_open_110deg.png

Never overwrites `DeltaGeo4414.blend`.
"""

import argparse
import json
import math
import os
import sys
import time
import bpy
from mathutils import Vector


TASK_A_TARGETS = [
    "Tool_01_Ratchet_Driver",
    "GN_Parametric_Socket_Rail",
    "Tool_03_Torque_Wrench",
    "Tool_04_Crescent_Wrench",
    "Tool_05_Hex_Key_Set",
    "Tool_06_Vernier_Caliper",
    "Tool_07_Vice_Grip_Pliers",
    "Tool_08_Wire_Strippers",
    "Tool_09_Driver_Bit_Set",
    "Tool_10_Inspection_Mirror",
    "Tool_11_Feeler_Gauge",
    "Tool_12_Extension_Bar",
    "Tool_13_Stubby_Driver",
    "Sub_Cam_Hasp_L",
    "Sub_Cam_Hasp_R",
    "Sub_Brass_Lock_Staple_L",
    "Sub_Brass_Lock_Staple_R",
]

EXPECTED_COLLECTIONS = [
    "01_Primary_Body",
    "02_Sub_Components",
    "03_Rig_And_Nodes",
    "04_Procedural_Shaders",
    "05_Studio_Rig",
]


def set_hinge_angle(angle_deg):
    ctrl = bpy.data.objects["MechanicChest_Ctrl"]
    ctrl["hinge_angle"] = float(angle_deg)
    ctrl.update_tag()
    bpy.context.view_layer.update()


def world_bbox(obj, deps):
    ev = obj.evaluated_get(deps)
    corners = [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    xs = [c.x for c in corners]
    ys = [c.y for c in corners]
    zs = [c.z for c in corners]
    return {
        "min": [round(min(xs), 5), round(min(ys), 5), round(min(zs), 5)],
        "max": [round(max(xs), 5), round(max(ys), 5), round(max(zs), 5)],
    }


def collection_bbox(coll_name, deps):
    coll = bpy.data.collections[coll_name]
    xs, ys, zs = [], [], []
    for o in coll.objects:
        if o.type == "MESH" and not o.hide_viewport and not o.hide_render:
            bb = world_bbox(o, deps)
            xs.extend([bb["min"][0], bb["max"][0]])
            ys.extend([bb["min"][1], bb["max"][1]])
            zs.extend([bb["min"][2], bb["max"][2]])
    return {
        "min": [round(min(xs), 5), round(min(ys), 5), round(min(zs), 5)],
        "max": [round(max(xs), 5), round(max(ys), 5), round(max(zs), 5)],
    }


def count_visible_toolbox_verts(deps):
    total_v = 0
    total_objs = 0
    for cname in ("01_Primary_Body", "02_Sub_Components", "03_Rig_And_Nodes"):
        coll = bpy.data.collections[cname]
        for o in coll.objects:
            if o.type == "MESH" and not o.hide_viewport and not o.hide_render:
                ev = o.evaluated_get(deps)
                me = ev.to_mesh()
                total_v += len(me.vertices)
                ev.to_mesh_clear()
                total_objs += 1
    return total_objs, total_v


def run_task_a():
    set_hinge_angle(65.0)
    deps = bpy.context.evaluated_depsgraph_get()

    missing = [n for n in TASK_A_TARGETS if n not in bpy.data.objects]
    assert not missing, f"Missing Task A target objects: {missing}"

    def eval_task_a_predicate(d):
        hidden_count = sum(
            1 for n in TASK_A_TARGETS
            if bpy.data.objects[n].hide_viewport and bpy.data.objects[n].hide_render
        )
        return hidden_count == len(TASK_A_TARGETS), hidden_count

    # Baseline check (must FAIL target isolation predicate)
    base_pass, base_hidden = eval_task_a_predicate(deps)
    base_objs, base_verts = count_visible_toolbox_verts(deps)
    base_body_bb = collection_bbox("01_Primary_Body", deps)

    # Apply Task A edit in memory: isolate/hide tools & cam padlock hasps
    for name in TASK_A_TARGETS:
        o = bpy.data.objects[name]
        o.hide_viewport = True
        o.hide_render = True
    bpy.context.view_layer.update()
    deps_after = bpy.context.evaluated_depsgraph_get()

    target_pass, target_hidden = eval_task_a_predicate(deps_after)
    after_objs, after_verts = count_visible_toolbox_verts(deps_after)
    after_body_bb = collection_bbox("01_Primary_Body", deps_after)
    root_colls = [c.name for c in bpy.context.scene.collection.children]

    body_bbox_max_delta = max(
        abs(base_body_bb["min"][i] - after_body_bb["min"][i])
        for i in range(3)
    )
    body_bbox_max_delta = max(
        body_bbox_max_delta,
        max(abs(base_body_bb["max"][i] - after_body_bb["max"][i]) for i in range(3)),
    )

    verts_removed = base_verts - after_verts
    assertions = {
        "baseline_fails_target_predicate": (base_pass is False and base_hidden == 0),
        "target_all_specified_hidden": (target_pass is True and target_hidden == len(TASK_A_TARGETS)),
        "visible_mesh_count_reduced_exact": (base_objs - after_objs == len(TASK_A_TARGETS)),
        "visible_vertex_count_reduced_gt_5000": (verts_removed > 5000),
        "primary_body_bbox_invariant": (body_bbox_max_delta < 1e-4),
        "collection_hierarchy_preserved": (root_colls == EXPECTED_COLLECTIONS),
    }

    # Restore visibility cleanly for Task B
    for name in TASK_A_TARGETS:
        o = bpy.data.objects[name]
        o.hide_viewport = False
        o.hide_render = False
    bpy.context.view_layer.update()

    return {
        "task": "Task_A_SubComponent_Isolation",
        "status": "PASS" if all(assertions.values()) else "FAIL",
        "baseline_status": "FAIL" if not base_pass else "UNEXPECTED_PASS",
        "target_status": "PASS" if target_pass else "FAIL",
        "target_objects_count": len(TASK_A_TARGETS),
        "target_objects": TASK_A_TARGETS,
        "metrics": {
            "baseline_hidden_count": base_hidden,
            "target_hidden_count": target_hidden,
            "baseline_visible_meshes": base_objs,
            "target_visible_meshes": after_objs,
            "baseline_visible_verts": base_verts,
            "target_visible_verts": after_verts,
            "verts_isolated": verts_removed,
            "primary_body_bbox_baseline": base_body_bb,
            "primary_body_bbox_after": after_body_bb,
            "primary_body_bbox_max_delta_m": round(body_bbox_max_delta, 6),
        },
        "assertions": assertions,
    }


def configure_cycles_for_task_b(scene, samples=64):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 3
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 6.0
    scene.cycles.time_limit = 240.0
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"


def run_task_b(renders_dir, samples=64, skip_renders=False):
    scene = bpy.context.scene
    arm = bpy.data.objects["Armature_MechanicChest_3Tier"]

    def measure_state(angle_deg):
        set_hinge_angle(angle_deg)
        deps = bpy.context.evaluated_depsgraph_get()
        ev_arm = arm.evaluated_get(deps)

        bb_base = world_bbox(bpy.data.objects["Chest_Base_Body"], deps)
        bb_t1f = world_bbox(bpy.data.objects["Tray_Tier1_Front"], deps)
        bb_t1r = world_bbox(bpy.data.objects["Tray_Tier1_Rear"], deps)
        bb_t2f = world_bbox(bpy.data.objects["Tray_Tier2_Front"], deps)
        bb_t2r = world_bbox(bpy.data.objects["Tray_Tier2_Rear"], deps)
        bb_cal = world_bbox(bpy.data.objects["Tool_06_Vernier_Caliper"], deps)
        bb_str = world_bbox(bpy.data.objects["Tool_08_Wire_Strippers"], deps)

        unfolded_y_span = round(bb_t2r["max"][1] - bb_t2f["min"][1], 5)
        t1r_center_y = round(0.5 * (bb_t1r["min"][1] + bb_t1r["max"][1]), 5)
        t2r_center_y = round(0.5 * (bb_t2r["min"][1] + bb_t2r["max"][1]), 5)
        t1f_center_y = round(0.5 * (bb_t1f["min"][1] + bb_t1f["max"][1]), 5)
        t2f_center_y = round(0.5 * (bb_t2f["min"][1] + bb_t2f["max"][1]), 5)
        cal_center_y = round(0.5 * (bb_cal["min"][1] + bb_cal["max"][1]), 5)
        str_center_y = round(0.5 * (bb_str["min"][1] + bb_str["max"][1]), 5)

        link1_rot_deg = round(math.degrees(ev_arm.pose.bones["Bone_Link1A_R"].rotation_euler[0]), 2)
        link2_rot_deg = round(math.degrees(ev_arm.pose.bones["Bone_Link2A_R"].rotation_euler[0]), 2)
        lid_rot_deg = round(math.degrees(ev_arm.pose.bones["Bone_Lid_R"].rotation_euler[0]), 2)

        return {
            "angle_deg": angle_deg,
            "unfolded_y_span_m": unfolded_y_span,
            "base_bbox": bb_base,
            "tier1_front_bbox": bb_t1f,
            "tier1_rear_bbox": bb_t1r,
            "tier2_front_bbox": bb_t2f,
            "tier2_rear_bbox": bb_t2r,
            "t1r_center_y": t1r_center_y,
            "t2r_center_y": t2r_center_y,
            "t1f_center_y": t1f_center_y,
            "t2f_center_y": t2f_center_y,
            "caliper_center_y": cal_center_y,
            "strippers_center_y": str_center_y,
            "bone_link1a_r_rot_x_deg": link1_rot_deg,
            "bone_link2a_r_rot_x_deg": link2_rot_deg,
            "bone_lid_r_rot_x_deg": lid_rot_deg,
        }

    # 1. Measure & render Baseline Closed (0 deg)
    closed = measure_state(0.0)
    closed_render_path = os.path.join(renders_dir, "task_b_closed_0deg.png")
    open_render_path = os.path.join(renders_dir, "task_b_open_110deg.png")

    if not skip_renders:
        os.makedirs(renders_dir, exist_ok=True)
        configure_cycles_for_task_b(scene, samples=samples)
        # Use Cam_04_Structure for identical framing across 0 deg and 110 deg so full unfolded wings fit cleanly!
        scene.camera = bpy.data.objects["Cam_04_Structure"]
        t0 = time.time()
        scene.render.filepath = os.path.abspath(closed_render_path)
        bpy.ops.render.render(write_still=True)
        print(f"[verify_derived_tasks] Rendered task_b_closed_0deg.png in {time.time() - t0:.1f}s")

    # 2. Measure & render Target Open (110 deg)
    opened = measure_state(110.0)
    if not skip_renders:
        t0 = time.time()
        scene.camera = bpy.data.objects["Cam_04_Structure"]
        scene.render.filepath = os.path.abspath(open_render_path)
        bpy.ops.render.render(write_still=True)
        print(f"[verify_derived_tasks] Rendered task_b_open_110deg.png in {time.time() - t0:.1f}s")

    # Compute exact stepped kinematics deltas
    dy_t1r = round(opened["t1r_center_y"] - closed["t1r_center_y"], 5)
    dy_t2r = round(opened["t2r_center_y"] - closed["t2r_center_y"], 5)
    dy_t1f = round(closed["t1f_center_y"] - opened["t1f_center_y"], 5)
    dy_t2f = round(closed["t2f_center_y"] - opened["t2f_center_y"], 5)
    dy_cal = round(opened["caliper_center_y"] - closed["caliper_center_y"], 5)
    dy_str = round(closed["strippers_center_y"] - opened["strippers_center_y"], 5)

    baseline_meets_open_predicate = (
        closed["unfolded_y_span_m"] >= 0.65
        and abs(closed["bone_link1a_r_rot_x_deg"]) >= 80.0
    )

    assertions = {
        "baseline_0deg_fails_unfolded_predicate": (baseline_meets_open_predicate is False),
        "closed_compact_y_span_lt_0_23m": (closed["unfolded_y_span_m"] < 0.23),
        "open_110deg_unfolded_y_span_ge_0_68m": (opened["unfolded_y_span_m"] >= 0.68),
        "tier1_stepped_displacement_ge_0_13m": (dy_t1r >= 0.13 and dy_t1f >= 0.13),
        "tier2_stepped_displacement_ge_0_25m": (dy_t2r >= 0.25 and dy_t2f >= 0.25),
        "front_rear_symmetry_within_1mm": (abs(dy_t1r - dy_t1f) < 0.001 and abs(dy_t2r - dy_t2f) < 0.001),
        "tier1_clears_base_y": (opened["tier1_rear_bbox"]["min"][1] > opened["base_bbox"]["max"][1] + 0.02),
        "tier2_clears_tier1_y_and_higher_z": (
            opened["tier2_rear_bbox"]["min"][1] > opened["tier1_rear_bbox"]["max"][1] + 0.005
            and opened["tier2_rear_bbox"]["min"][2] > opened["tier1_rear_bbox"]["min"][2] + 0.04
        ),
        "linkage_armature_kinematics_active": (
            abs(opened["bone_link1a_r_rot_x_deg"]) > 90.0
            and abs(opened["bone_link2a_r_rot_x_deg"]) > 95.0
            and abs(opened["bone_lid_r_rot_x_deg"]) > 140.0
        ),
        "tools_follow_trays_exact_1to1": (
            abs(dy_cal - dy_t2r) < 0.001 and abs(dy_str - dy_t2f) < 0.001
        ),
    }

    if not skip_renders:
        assertions["before_render_exists"] = os.path.exists(closed_render_path) and os.path.getsize(closed_render_path) > 10000
        assertions["after_render_exists"] = os.path.exists(open_render_path) and os.path.getsize(open_render_path) > 10000

    return {
        "task": "Task_B_Articulated_3Tier_Unfolding_0_to_110deg",
        "status": "PASS" if all(assertions.values()) else "FAIL",
        "baseline_status": "FAIL" if not baseline_meets_open_predicate else "UNEXPECTED_PASS",
        "target_status": "PASS" if all(assertions.values()) else "FAIL",
        "metrics": {
            "closed_0deg": closed,
            "open_110deg": opened,
            "tier1_rear_disp_y_m": dy_t1r,
            "tier2_rear_disp_y_m": dy_t2r,
            "tier1_front_disp_y_m": dy_t1f,
            "tier2_front_disp_y_m": dy_t2f,
            "caliper_tool_disp_y_m": dy_cal,
            "strippers_tool_disp_y_m": dy_str,
            "before_render": os.path.relpath(closed_render_path, os.path.dirname(renders_dir)),
            "after_render": os.path.relpath(open_render_path, os.path.dirname(renders_dir)),
        },
        "assertions": assertions,
    }


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Verify DeltaGeo4414 derived tasks A and B.")
    parser.add_argument(
        "--blend",
        default="/home/antigravity/deliveries/gt-blender-deltageo4414-14414/DeltaGeo4414.blend",
    )
    parser.add_argument(
        "--out",
        default="/home/antigravity/deliveries/gt-blender-deltageo4414-14414/reports/derived_tasks_report.json",
    )
    parser.add_argument(
        "--renders-dir",
        default="/home/antigravity/deliveries/gt-blender-deltageo4414-14414/renders",
    )
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--skip-renders", action="store_true")
    args = parser.parse_args(argv)

    if os.path.abspath(args.blend) != os.path.abspath(bpy.data.filepath or ""):
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.blend))

    res_a = run_task_a()
    res_b = run_task_b(args.renders_dir, samples=args.samples, skip_renders=args.skip_renders)

    overall_pass = (res_a["status"] == "PASS" and res_b["status"] == "PASS")
    report = {
        "project": "DeltaGeo4414",
        "order_id": 23427,
        "reference_tag": "#14414",
        "status": "PASS" if overall_pass else "FAIL",
        "tasks": [res_a, res_b],
    }

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"[verify_derived_tasks] Wrote {args.out}")
    print(f"[verify_derived_tasks] Task A: {res_a['status']} (baseline={res_a['baseline_status']} -> target={res_a['target_status']})")
    print(f"[verify_derived_tasks] Task B: {res_b['status']} (baseline={res_b['baseline_status']} -> target={res_b['target_status']})")
    if not overall_pass:
        for t in (res_a, res_b):
            for k, v in t["assertions"].items():
                if not v:
                    print(f"  [FAIL] {t['task']} :: {k}")
        sys.exit(1)


if __name__ == "__main__":
    main()
