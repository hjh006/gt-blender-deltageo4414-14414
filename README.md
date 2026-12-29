# DeltaGeo4414 — 21-Inch Heavy-Duty 3-Tier 5-Tray Steel Cantilever Mechanic Tool Chest (Blender 4.0.2 GT)

- **Order ID**: `#23427`
- **Reference Tag**: `#14414` (`[客户代发] GT 器物/产品/静物·工具箱·专家·#14414`)
- **Project Name**: `DeltaGeo4414`
- **Master Scene**: `DeltaGeo4414.blend` (Blender 4.0.2, `pack_all()` called, zero `.blend1` backups, zero applied/collapsed modifiers)
- **Physical Scale**: 1:1 real-world meters — **530 mm (W) × 200 mm (D) × 200 mm (H)** closed body (`0.530 m × 0.200 m × 0.200 m`), expanding symmetrically to `~0.72 m` unfolded cantilever span at `110°`.

---

## 1. Design Identity & Engineering Highlights

Grounded in classic 21-inch 5-tray professional steel cantilever mechanic chests (`530 × 200 × 200 mm`), `DeltaGeo4414` features:

- **Hammered Matte Slate-Blue Powder-Coated Steel (`#23394D`)**: 1.6 mm cold-rolled sheet metal (`Solidify` + `Bevel` + `WeightedNormal`) with outward-rolled top safety rims, stamped horizontal stiffening beads (`Array` + `Mirror` + `Bevel`), and reinforced vulcanized black rubber corner shock bumpers secured by flanged stainless hex bolts (`Mirror` X+Y + `Bevel` + `Subsurf`).
- **3 Stepped Tiers / 5 Compartments + Piano-Hinged Split Lids**:
  - **Tier 0 (Deep Base Bay)**: `530 × 200 × 100 mm` with ribbed anti-slip vulcanized rubber mat, front anodized-amber/titanium riveted specification plate.
  - **Tier 1 (Front & Rear Middle Cantilever Trays)**: Two `524 × 96 × 48 mm` steel trays with 13 mm die-cut dark charcoal EVA mechanic foam beds and removable steel divider partitions.
  - **Tier 2 (Front & Rear Upper Cantilever Trays + Split Lids)**: Two `524 × 96 × 48 mm` steel trays with continuous 26-knuckle brushed-titanium & brass-pin **piano hinges** (`Array` + `Bevel`), stamped lid stiffening ribs (`Array` + `Bevel`), **dual heavy cam-action padlock hasps with machined brass lock staples**, and **dual `Ø 14 mm` tubular folding chrome carry handles** with knurled rubber grip sleeves and anodized amber collars.
- **Authentic Multi-Bar Articulated Armature Rig (`0° → 110°`)**:
  - `Armature_MechanicChest_3Tier` (17 bones, 20 headless-safe Blender Simple Expression drivers) controlled via custom property `hinge_angle` (`0.0°` closed → `72.0°` hero → `110.0°` fully unfolded) on `MechanicChest_Ctrl`.
  - 6 brushed-titanium steel linkage straps (`18 × 3 mm`, dome-head chrome rivets + machined brass thrust washers) on both ends (`X = ±0.269..0.277 m`), mechanically proven collision-free across the full `0° → 110°` travel while keeping all trays strictly level and carrying every nested tool 1:1.
- **Live Parametric Geometry Nodes 10-Piece Metric Socket Rail (`GN_SocketRailGenerator`)**:
  - Live unapplied `NODES` modifier on `GN_Parametric_Socket_Rail` generating an anodized amber & brushed-titanium rail with **10 graduated chrome-vanadium metric sockets (`10–22 mm`)**, chamfered knurled grip rings, blue/red anodized metric size bands, dark 6-point hex recessed bores, and spring detent clips.
  - Exposes 7 top-level parameters: `Socket Count`, `Socket Spacing`, `Base Socket Radius`, `Radius Step`, `Base Socket Height`, `Height Step`, `Rail Width`.
- **13 Full-Scale Precision Mechanic Tools + Magnetic Stainless Parts Dish**:
  1. `Tool_01_Ratchet_Driver` — 255 mm 1/2"-drive reversible pear-head chrome ratchet (thumb switch, amber quick-release button, knurled grip)
  2. `GN_Parametric_Socket_Rail` — 10-piece graduated metric chrome socket rail (`10–22 mm`, live Geometry Nodes)
  3. `Tool_03_Torque_Wrench` — 360 mm micrometer click-type torque wrench (engraved scale collar, amber lock ring, knurled handle, brass end-cap)
  4. `Tool_04_Crescent_Wrench` — 200 mm adjustable crescent wrench with brass/black-oxide worm-gear thumbwheel
  5. `Tool_05_Hex_Key_Set` — 8-piece color-coded L-shaped metric hex key set in molded holder
  6. `Tool_06_Vernier_Caliper` — 220 mm stainless vernier caliper with outer/inner jaws, engraved scale ticks, brass thumb roller & depth rod
  7. `Tool_07_Vice_Grip_Pliers` — 185 mm locking vice-grip pliers with curved jaws, brass rivets, tension screw & amber release lever
  8. `Tool_08_Wire_Strippers` — 185 mm insulated orange/black wire strippers with swept curved dual-dip grips & return spring
  9. `Tool_09_Driver_Bit_Set` — 170 mm precision driver bit organizer (10 brass TiN & chrome hex bits) + knurled titanium driver handle
  10. `Tool_10_Inspection_Mirror` — 200 mm telescoping chrome inspection mirror with brass swivel joint & angled mirror bezel
  11. `Tool_11_Feeler_Gauge` — 95 mm multi-blade stainless feeler gauge (8 fanned leaves + brass locking thumb-nut)
  12. `Tool_12_Extension_Bar` — 125 mm 1/2"-drive chrome extension bar with knurled collar & blue metric band
  13. `Tool_13_Stubby_Driver` — 105 mm fluted safety-orange/black stubby Phillips screwdriver
  - Plus `Sub_Magnetic_Parts_Dish` (`Ø 88 mm` spun stainless magnetic dish holding brass & chrome hex nuts and bolts).

---

## 2. Scene Hierarchy (5 Semantic Collections)

| Collection | Objects | Contents |
|---|---:|---|
| `01_Primary_Body` | 14 | `Chest_Base_Body` (4 live modifiers), `Chest_Corner_Bumpers`, `Chest_Corner_Bumper_Bolts`, 4 cantilever trays (`Tray_Tier1/2_Front/Rear`), 2 piano-hinged split lids (`Lid_Split_Front/Rear`), fitted dark EVA foam/rubber liners |
| `02_Sub_Components` | 37 | 8 multi-bar linkage strap pairs (`Link_Stage1/2`), 2 tubular folding carry handles, 2 continuous piano hinges, dual cam-action padlock hasps & brass lock staples, stamped base/lid stiffening ribs, front spec plate, 4 tray dividers, magnetic parts dish, and 12 precision mechanic tools |
| `03_Rig_And_Nodes` | 3 | `Armature_MechanicChest_3Tier` (17 bones, 20 drivers), `MechanicChest_Ctrl` (`hinge_angle` custom property), `GN_Parametric_Socket_Rail` (live `GN_SocketRailGenerator`) |
| `04_Procedural_Shaders` | 10 | Hidden-from-render reference swatch spheres showcasing the 100% procedural PBR Principled BSDF material library (`12` total procedural materials) |
| `05_Studio_Rig` | 9 | `Studio_Cyclorama` dark-charcoal brushed workshop benchtop, 4 studio softbox Area lights (`Light_Key_OverheadStrip`, `Light_Rim_WarmAmber`, `Light_Fill_CoolBlue`, `Light_Front_DetailKick`), and 4 preset cameras (`Cam_01_Hero`, `Cam_02_Closeup`, `Cam_03_Topology`, `Cam_04_Structure`) |

**Audited Technical Counts**: `63` mesh objects (`53` renderable), `92` live unapplied modifiers (`BEVEL: 51`, `MIRROR: 14`, `SOLIDIFY: 11`, `WEIGHTED_NORMAL: 7`, `ARRAY: 5`, `SUBSURF: 3`, `NODES: 1`), `missing_files == 0`, zero external paths, zero paid addons.

---

## 3. Reproducible Verification & Render Commands

All commands run deterministically using stock headless **Blender 4.0.2** (`CYCLES`, `CPU`, `use_denoising = False`, **AgX** color management, `1280×720`):

```bash
# 1. Deterministically rebuild DeltaGeo4414.blend from scratch
blender --background --python scripts/build_gt.py

# 2. Run strict GT structural & provenance audit (exits 0 on PASS)
blender --background DeltaGeo4414.blend --python scripts/inspect_gt.py -- \
  --out reports/gt_audit.json --check-provenance

# 3. Verify derived Tasks A & B (baseline FAIL -> target PASS) + Cycles comparison renders
blender --background DeltaGeo4414.blend --python scripts/verify_derived_tasks.py -- \
  --out reports/derived_tasks_report.json --samples 64

# 4. Render 4 full-resolution 1280x720 Cycles showcase views (96 samples, in-memory clay+wireframe)
blender --background --python scripts/render_views.py -- --samples 96

# 5. Verify SHA-256 integrity of all deliverables
sha256sum -c SHA256SUMS
```

---

## 4. Visual Showcase Renders (`renders/`)

- `renders/01_hero_main.png` — Dramatic 3/4 hero product shot (`72°` stepped cantilever pose, 1280×720, 96 samples, AgX)
- `renders/02_detail_closeup.png` — Macro close-up of the live Geometry Nodes 10-piece metric socket rail, micrometer torque wrench, reversible pear-head chrome ratchet, extension bar & magnetic stainless dish
- `renders/03_wireframe_topology.png` — In-memory studio clay + true-quad wireframe topology verification (zero `.blend` mutation)
- `renders/04_structure_open.png` — Elevated full structural overview unfolded to `110°`
- `renders/task_b_closed_0deg.png` & `renders/task_b_open_110deg.png` — Task B locked-camera kinematic comparison (`0°` closed vs `110°` fully unfolded)
