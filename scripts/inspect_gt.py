#!/usr/bin/env python3
"""
Strict GT Inspector & Provenance Auditor for DeltaGeo4414 (Order #23427 / #14414).

Usage:
  blender --background DeltaGeo4414.blend --python scripts/inspect_gt.py -- \
      --out reports/gt_audit.json --check-provenance
"""

import argparse
import hashlib
import json
import os
import re
import sys
import bpy


EXPECTED_COLLECTIONS = [
    "01_Primary_Body",
    "02_Sub_Components",
    "03_Rig_And_Nodes",
    "04_Procedural_Shaders",
    "05_Studio_Rig",
]

PII_PATTERNS = [
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"(?:sk-|ghp_|AIza|AKIA)[A-Za-z0-9_\-]{12,}"),
]

PAID_ADDON_PREFIXES = (
    "hardops", "boxcutter", "mesh_machin3", "decalmachine",
    "kitops", "fluiddesigner", "botaniq", "polygoniq", "gscatter",
    "quadremesher", "zen_uv", "uvpackmaster", "octane", "redshift",
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_audit(blend_path, out_path, check_provenance=False):
    if blend_path and os.path.abspath(blend_path) != os.path.abspath(bpy.data.filepath or ""):
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend_path))

    active_blend = bpy.data.filepath
    delivery_dir = os.path.dirname(os.path.abspath(active_blend)) if active_blend else os.getcwd()

    scene = bpy.context.scene
    root_colls = [c.name for c in scene.collection.children]
    root_stray_objs = [o.name for o in scene.collection.objects]

    coll_counts = {}
    for cname in root_colls:
        c = bpy.data.collections[cname]
        coll_counts[cname] = len(c.objects)

    # Mesh & modifier counts
    all_meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    renderable_meshes = [o for o in all_meshes if not o.hide_render]
    total_modifiers = sum(len(o.modifiers) for o in bpy.data.objects)
    modifier_breakdown = {}
    for o in bpy.data.objects:
        for m in o.modifiers:
            modifier_breakdown[m.type] = modifier_breakdown.get(m.type, 0) + 1

    # Core object check
    core_obj = bpy.data.objects.get("Chest_Base_Body")
    core_mods = [m.type for m in core_obj.modifiers] if core_obj else []

    # Geometry Nodes check
    gn_obj = bpy.data.objects.get("GN_Parametric_Socket_Rail")
    gn_mods = [m for m in gn_obj.modifiers if m.type == "NODES" and m.node_group is not None] if gn_obj else []
    gn_params = []
    gn_eval_verts = 0
    gn_eval_polys = 0
    if gn_mods:
        ng = gn_mods[0].node_group
        for item in ng.interface.items_tree:
            if getattr(item, "in_out", None) == "INPUT" and item.socket_type != "NodeSocketGeometry":
                gn_params.append({
                    "name": item.name,
                    "identifier": item.identifier,
                    "socket_type": item.socket_type,
                    "value": gn_mods[0].get(item.identifier),
                })
        deps = bpy.context.evaluated_depsgraph_get()
        ev = gn_obj.evaluated_get(deps)
        em = ev.to_mesh()
        gn_eval_verts = len(em.vertices)
        gn_eval_polys = len(em.polygons)
        ev.to_mesh_clear()

    # Armature & controller check
    arm_obj = bpy.data.objects.get("Armature_MechanicChest_3Tier")
    ctrl_obj = bpy.data.objects.get("MechanicChest_Ctrl")
    arm_bone_count = len(arm_obj.data.bones) if arm_obj and arm_obj.type == "ARMATURE" else 0
    arm_driver_count = len(arm_obj.animation_data.drivers) if (arm_obj and arm_obj.animation_data) else 0
    has_hinge_prop = bool(ctrl_obj is not None and "hinge_angle" in ctrl_obj)

    # Cameras & lights
    cameras = sorted([o.name for o in bpy.data.objects if o.type == "CAMERA"])
    lights = sorted([o.name for o in bpy.data.objects if o.type == "LIGHT"])

    # External files & missing files check
    external_paths = []
    missing_files = 0
    for img in bpy.data.images:
        if img.source in {"FILE", "SEQUENCE", "MOVIE"}:
            if img.packed_file is None:
                external_paths.append(img.filepath)
                if not os.path.exists(bpy.path.abspath(img.filepath)):
                    missing_files += 1
    for lib in bpy.data.libraries:
        external_paths.append(lib.filepath)
        if not os.path.exists(bpy.path.abspath(lib.filepath)):
            missing_files += 1
    for snd in bpy.data.sounds:
        if snd.packed_file is None:
            external_paths.append(snd.filepath)
            if not os.path.exists(bpy.path.abspath(snd.filepath)):
                missing_files += 1

    # Provenance checks
    blend1_files = []
    paid_addons_detected = []
    pii_hits = []
    sha256_blend = sha256_file(active_blend) if active_blend and os.path.exists(active_blend) else None
    sha256_sums_match = None

    if check_provenance:
        for dirpath, _dirnames, filenames in os.walk(delivery_dir):
            for fn in filenames:
                if fn.endswith(".blend1") or fn.endswith(".blend2"):
                    blend1_files.append(os.path.relpath(os.path.join(dirpath, fn), delivery_dir))

        enabled_addons = [a.module for a in bpy.context.preferences.addons]
        for mod_name in enabled_addons:
            low = mod_name.lower()
            if any(p in low for p in PAID_ADDON_PREFIXES):
                paid_addons_detected.append(mod_name)

        # Scan datablock names & text blocks for PII / secrets
        names_to_scan = (
            [o.name for o in bpy.data.objects]
            + [m.name for m in bpy.data.materials]
            + [c.name for c in bpy.data.collections]
            + [t.as_string() for t in bpy.data.texts]
        )
        for text in names_to_scan:
            for pat in PII_PATTERNS:
                if pat.search(text):
                    pii_hits.append(text[:80])

        sums_file = os.path.join(delivery_dir, "SHA256SUMS")
        if os.path.exists(sums_file) and sha256_blend:
            blend_name = os.path.basename(active_blend)
            with open(sums_file, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 2 and parts[-1].lstrip("./") == blend_name:
                        sha256_sums_match = (parts[0] == sha256_blend)
                        break

    # Strict pass/fail assertions
    checks = {
        "exactly_5_collections": (root_colls == EXPECTED_COLLECTIONS),
        "all_collections_non_empty": all(coll_counts.get(c, 0) > 0 for c in EXPECTED_COLLECTIONS),
        "zero_stray_root_objects": (len(root_stray_objs) == 0),
        "missing_files_zero": (missing_files == 0),
        "zero_external_paths": (len(external_paths) == 0),
        "live_modifiers_ge_28": (total_modifiers >= 28),
        "live_modifiers_ge_24": (total_modifiers >= 24),
        "distinct_meshes_ge_28": (len(all_meshes) >= 28 and len(renderable_meshes) >= 28),
        "core_object_modifiers_ge_3": (len(core_mods) >= 3),
        "geometry_nodes_live_and_parametric": (len(gn_mods) >= 1 and len(gn_params) >= 2 and gn_eval_verts >= 500),
        "armature_and_drivers_verified": (arm_bone_count >= 12 and arm_driver_count >= 12 and has_hinge_prop),
        "cycles_cpu_no_denoising": (
            scene.render.engine == "CYCLES"
            and scene.cycles.device == "CPU"
            and scene.cycles.use_denoising is False
            and scene.render.resolution_x == 1280
            and scene.render.resolution_y == 720
        ),
        "four_preset_cameras": (
            cameras == ["Cam_01_Hero", "Cam_02_Closeup", "Cam_03_Topology", "Cam_04_Structure"]
        ),
    }

    if check_provenance:
        checks["zero_blend1_backups"] = (len(blend1_files) == 0)
        checks["zero_paid_addons"] = (len(paid_addons_detected) == 0)
        checks["zero_pii_or_secrets"] = (len(pii_hits) == 0)
        checks["sha256_computed"] = bool(sha256_blend)
        if sha256_sums_match is not None:
            checks["sha256_matches_SHA256SUMS"] = sha256_sums_match

    all_passed = all(checks.values())

    report = {
        "project": "DeltaGeo4414",
        "order_id": 23427,
        "reference_tag": "#14414",
        "blender_version": bpy.app.version_string,
        "blend_file": os.path.basename(active_blend) if active_blend else "",
        "sha256": sha256_blend,
        "status": "PASS" if all_passed else "FAIL",
        "checks": checks,
        "metrics": {
            "collections": root_colls,
            "collection_object_counts": coll_counts,
            "stray_root_objects": root_stray_objs,
            "total_mesh_objects": len(all_meshes),
            "renderable_mesh_objects": len(renderable_meshes),
            "total_live_modifiers": total_modifiers,
            "modifier_breakdown": modifier_breakdown,
            "core_object": "Chest_Base_Body",
            "core_object_modifiers": core_mods,
            "geometry_nodes_object": "GN_Parametric_Socket_Rail",
            "geometry_nodes_tree": gn_mods[0].node_group.name if gn_mods else None,
            "geometry_nodes_parameters": gn_params,
            "geometry_nodes_evaluated_verts": gn_eval_verts,
            "geometry_nodes_evaluated_polys": gn_eval_polys,
            "armature_object": "Armature_MechanicChest_3Tier",
            "armature_bones": arm_bone_count,
            "armature_drivers": arm_driver_count,
            "controller_property_hinge_angle": ctrl_obj["hinge_angle"] if has_hinge_prop else None,
            "materials_count": len(bpy.data.materials),
            "cameras": cameras,
            "lights": lights,
            "missing_files": missing_files,
            "external_paths": external_paths,
            "render_engine": scene.render.engine,
            "cycles_device": scene.cycles.device,
            "cycles_use_denoising": scene.cycles.use_denoising,
            "cycles_samples": scene.cycles.samples,
            "resolution": [scene.render.resolution_x, scene.render.resolution_y],
            "view_transform": scene.view_settings.view_transform,
            "look": scene.view_settings.look,
        },
        "provenance": {
            "checked": check_provenance,
            "blend1_files": blend1_files,
            "paid_addons_detected": paid_addons_detected,
            "pii_hits": pii_hits,
            "sha256_matches_SHA256SUMS": sha256_sums_match,
        },
    }

    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        print(f"[inspect_gt] Wrote audit report to {out_path}")

    print(f"[inspect_gt] STATUS: {report['status']}")
    for k, v in checks.items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    if not all_passed:
        sys.exit(1)


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Inspect DeltaGeo4414.blend GT quality and provenance.")
    parser.add_argument("--blend", default="", help="Optional .blend file path if not opened via CLI")
    parser.add_argument("--out", default="", help="Path to write JSON audit report")
    parser.add_argument("--check-provenance", action="store_true", help="Run provenance/PII/addon/SHA256 checks")
    args = parser.parse_args(argv)
    run_audit(args.blend, args.out, check_provenance=args.check_provenance)


if __name__ == "__main__":
    main()
