"""
Old Trafford Night Matchday + High-Density Option 1 Stadium Generator (Blender 5.3)
Reuses packed Poly Haven PBR maps in the active .blend session when available.
"""
import bpy
import bmesh
import math
import json
import os
import random
from mathutils import Vector, Matrix

OUT_ASSETS = r"D:\REA-reverse-ws\3d-booking-seat\old-trafford-seat-ui\public\assets"
OUT_LM = os.path.join(OUT_ASSETS, "lightmaps")
OUT_DATA = r"D:\REA-reverse-ws\3d-booking-seat\old-trafford-seat-ui\public\data"
os.makedirs(OUT_ASSETS, exist_ok=True)
os.makedirs(OUT_LM, exist_ok=True)
os.makedirs(OUT_DATA, exist_ok=True)

# ------------------------------------------------------------------------------
# 1. CLEAN SCENE OBJECTS WHILE PRESERVING PACKED POLY HAVEN IMAGES
# ------------------------------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    if mesh.users == 0:
        bpy.data.meshes.remove(mesh)
for col_name in ("OldTrafford_Stadium", "OldTrafford_Blocks", "OldTrafford_SeatProto", "OldTrafford_SeatProto_VIP"):
    col = bpy.data.collections.get(col_name)
    if col:
        bpy.data.collections.remove(col)

def make_col(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c

col_stad = make_col("OldTrafford_Stadium")
col_blocks = make_col("OldTrafford_Blocks")
col_seat = make_col("OldTrafford_SeatProto")
col_seat_vip = make_col("OldTrafford_SeatProto_VIP")

def link_to(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj

# ------------------------------------------------------------------------------
# 2. MATERIALS (NIGHT PBR + EMISSIVE FLOODLIGHTS / ATRIUM / SIGNS / SEAT SHELLS)
# ------------------------------------------------------------------------------
def make_simple_mat(name, color, roughness=0.55, metallic=0.0, emission=None, emission_strength=0.0, alpha=1.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
    mat.diffuse_color = (*color, alpha)
    return mat

def make_textured_mat(name, img_diff_name, img_rough_name=None, img_norm_name=None, img_metal_name=None,
                      fallback_col=(0.4, 0.4, 0.4), roughness=0.65, metallic=0.0, tint=None):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*fallback_col, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic

    uv = nt.nodes.new("ShaderNodeTexCoord")
    img_d = bpy.data.images.get(img_diff_name) if img_diff_name else None
    if img_d:
        td = nt.nodes.new("ShaderNodeTexImage")
        td.image = img_d
        nt.links.new(uv.outputs["UV"], td.inputs["Vector"])
        if tint is None:
            nt.links.new(td.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = (*tint, 1.0)
            nt.links.new(td.outputs["Color"], mix.inputs[6])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])

    img_r = bpy.data.images.get(img_rough_name) if img_rough_name else None
    if img_r:
        tr = nt.nodes.new("ShaderNodeTexImage")
        tr.image = img_r
        tr.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uv.outputs["UV"], tr.inputs["Vector"])
        nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])

    img_m = bpy.data.images.get(img_metal_name) if img_metal_name else None
    if img_m:
        tm = nt.nodes.new("ShaderNodeTexImage")
        tm.image = img_m
        tm.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uv.outputs["UV"], tm.inputs["Vector"])
        nt.links.new(tm.outputs["Color"], bsdf.inputs["Metallic"])

    img_n = bpy.data.images.get(img_norm_name) if img_norm_name else None
    if img_n:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img_n
        tn.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uv.outputs["UV"], tn.inputs["Vector"])
        nrm = nt.nodes.new("ShaderNodeNormalMap")
        nrm.inputs["Strength"].default_value = 0.45
        nt.links.new(tn.outputs["Color"], nrm.inputs["Color"])
        nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    return mat

# Ground / pitch / bowl concrete / plaza
m_turf_a     = make_textured_mat("OT_Turf_A", "OT_Turf_Green_Dark", "leafy_grass_Rough", "leafy_grass_nor_gl", fallback_col=(0.08, 0.30, 0.08), roughness=0.82)
m_turf_b     = make_textured_mat("OT_Turf_B", "OT_Turf_Green_Light", "leafy_grass_Rough", "leafy_grass_nor_gl", fallback_col=(0.13, 0.41, 0.11), roughness=0.80)
m_apron      = make_simple_mat("OT_Pitch_Apron", (0.14, 0.045, 0.045), roughness=0.82)
m_line_wht   = make_simple_mat("OT_LineWhite", (0.92, 0.94, 0.94), roughness=0.68)
m_concrete   = make_textured_mat("OT_Concrete_PBR", "concrete_floor_01_Diffuse", "concrete_floor_01_Rough", "concrete_floor_01_nor_gl", fallback_col=(0.20, 0.21, 0.23), roughness=0.84, tint=(0.65, 0.66, 0.68))
m_plaza      = make_textured_mat("OT_Night_Plaza", "concrete_floor_01_Diffuse", "concrete_floor_01_Rough", "concrete_floor_01_nor_gl", fallback_col=(0.05, 0.06, 0.08), roughness=0.62, tint=(0.30, 0.32, 0.38))
m_brick      = make_textured_mat("OT_Brick_PBR", "red_bricks_04_Diffuse", "red_bricks_04_Rough", "red_bricks_04_nor_gl", fallback_col=(0.30, 0.11, 0.09), roughness=0.78)
m_roof_dark  = make_textured_mat("OT_Roof_Dark", "corrugated_iron_02_Diffuse", "corrugated_iron_02_Rough", "corrugated_iron_02_nor_gl", fallback_col=(0.18, 0.20, 0.23), roughness=0.52, metallic=0.45, tint=(0.45, 0.47, 0.52))
m_roof_glass = make_simple_mat("OT_Roof_PolyGlass", (0.52, 0.60, 0.72), roughness=0.26, metallic=0.05, emission=(0.55, 0.65, 0.80), emission_strength=0.10, alpha=0.42)
m_truss_wht  = make_simple_mat("OT_Truss_White", (0.82, 0.84, 0.87), roughness=0.38, metallic=0.25)
m_facade_red = make_simple_mat("OT_Facade_RedClad", (0.68, 0.05, 0.05), roughness=0.42, metallic=0.20)
m_facade_gry = make_simple_mat("OT_Facade_Grey", (0.28, 0.30, 0.34), roughness=0.55, metallic=0.25)
m_corner_gl  = make_simple_mat("OT_Corner_TealGlass", (0.09, 0.18, 0.20), roughness=0.16, metallic=0.35, emission=(0.14, 0.28, 0.26), emission_strength=0.22)
m_exec_dark  = make_simple_mat("OT_Exec_DarkGlass", (0.06, 0.08, 0.11), roughness=0.18, metallic=0.30, emission=(0.95, 0.72, 0.35), emission_strength=0.24)
m_east_atrium = make_simple_mat("OT_East_AtriumGlow", (0.48, 0.36, 0.20), roughness=0.16, metallic=0.18, emission=(1.0, 0.74, 0.34), emission_strength=0.58)
m_east_wing  = make_simple_mat("OT_East_Lightbox", (0.55, 0.44, 0.26), roughness=0.28, emission=(0.98, 0.80, 0.45), emission_strength=0.45)
m_sign_red   = make_simple_mat("OT_Sign_RedGlow", (0.85, 0.04, 0.03), roughness=0.22, emission=(1.0, 0.06, 0.04), emission_strength=1.45)
m_fascia_blk = make_simple_mat("OT_Fascia_Black", (0.045, 0.05, 0.06), roughness=0.5)
m_led_ad     = make_simple_mat("OT_LED_Perimeter", (0.85, 0.06, 0.05), roughness=0.25, emission=(0.95, 0.08, 0.05), emission_strength=1.25)
m_flood      = make_simple_mat("OT_Floodlight_Glow", (1.0, 0.98, 0.94), roughness=0.1, emission=(1.0, 0.98, 0.94), emission_strength=2.6)
m_lamp_warm  = make_simple_mat("OT_Plaza_LampGlow", (1.0, 0.78, 0.38), roughness=0.15, emission=(1.0, 0.76, 0.35), emission_strength=2.2)
m_aisle_yel  = make_simple_mat("OT_Aisle_Yellow", (0.86, 0.68, 0.10), roughness=0.72)
m_rail_dark  = make_simple_mat("OT_Rail_Steel", (0.14, 0.16, 0.19), roughness=0.38, metallic=0.72)
m_goal_post  = make_simple_mat("OT_Goal_White", (0.94, 0.95, 0.96), roughness=0.25, metallic=0.3)
m_goal_net   = make_simple_mat("OT_Goal_Net", (0.88, 0.90, 0.92), roughness=0.6, alpha=0.24)
m_dugout     = make_simple_mat("OT_Dugout_Dark", (0.055, 0.06, 0.07), roughness=0.35, metallic=0.4)
m_flag_red   = make_simple_mat("OT_FlagRed", (0.90, 0.08, 0.08), roughness=0.45)

# Seat prototype materials
m_seat_red   = make_simple_mat("OT_Seat_Shell", (0.78, 0.05, 0.055), roughness=0.34, metallic=0.05)
m_seat_vip   = make_simple_mat("OT_Seat_VIP", (0.42, 0.04, 0.06), roughness=0.38, metallic=0.04)
m_seat_frm   = make_simple_mat("OT_Seat_Bracket", (0.06, 0.065, 0.075), roughness=0.38, metallic=0.78)
m_seat_badge = make_simple_mat("OT_Seat_Badge", (0.92, 0.93, 0.94), roughness=0.35, metallic=0.1)

# ------------------------------------------------------------------------------
# 3. GEOMETRY HELPERS (WITH WORLD-METER BOX UV0 PROJECTION)
# ------------------------------------------------------------------------------
def apply_box_uv_bm(bm, scale=0.25):
    uv_lay = bm.loops.layers.uv.verify()
    bm.normal_update()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            p = lp.vert.co
            if az >= ax and az >= ay:
                u, v = p.x * scale, p.y * scale
            elif ax >= ay:
                u, v = p.y * scale, p.z * scale
            else:
                u, v = p.x * scale, p.z * scale
            lp[uv_lay].uv = (u, v)

def add_box(name, size, loc, mat, rot=(0, 0, 0), col=col_stad, uv_scale=0.25):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    apply_box_uv_bm(bm, scale=uv_scale)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    link_to(obj, col)
    return obj

def add_strut(name, p1, p2, r, mat, segs=6, col=col_stad):
    v1, v2 = Vector(p1), Vector(p2)
    d = v2 - v1
    if d.length < 1e-4:
        return None
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=d.length)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (v1 + v2) * 0.5
    obj.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    obj.data.materials.append(mat)
    link_to(obj, col)
    return obj

# ------------------------------------------------------------------------------
# 4. PITCH, FORECOURT PLAZA, NIGHT LIGHTS, GOALS, CORNER FLAGS & TUNNEL
# ------------------------------------------------------------------------------
# Wide night plaza ground (760m x 760m, radial fade into midnight fog prevents visible square edges)
plaza_mesh = bpy.data.meshes.new("OT_Plaza_Baked")
bm_p = bmesh.new()
bmesh.ops.create_grid(bm_p, x_segments=32, y_segments=32, size=380.0)
for v in bm_p.verts:
    v.co.z = -0.35
apply_box_uv_bm(bm_p, scale=0.05)
bm_p.to_mesh(plaza_mesh)
bm_p.free()
plaza_obj = bpy.data.objects.new("OT_Plaza_Baked", plaza_mesh)
plaza_obj.data.materials.append(m_plaza)
link_to(plaza_obj, col_stad)

# Raised stadium plinth / inner surround pad
add_box("OT_StadiumBase", (186.0, 174.0, 0.32), (0.0, 4.0, -0.20), m_concrete, uv_scale=0.18)

# Pitch apron + mowed 18-stripe turf
pitch_objs = []
pitch_objs.append(add_box("OT_PitchApron", (118.0, 78.0, 0.08), (0.0, 0.0, -0.05), m_apron, uv_scale=0.25))
n_stripes = 18
pitch_w, pitch_h = 105.0, 68.0
sw = pitch_w / n_stripes
for i in range(n_stripes):
    sx = -pitch_w * 0.5 + (i + 0.5) * sw
    mat = m_turf_a if i % 2 == 0 else m_turf_b
    pitch_objs.append(add_box(f"OT_TurfStrip_{i}", (sw + 0.01, pitch_h + 4.0, 0.05), (sx, 0.0, -0.025), mat, uv_scale=0.35))

# Merge pitch + apron + concrete stadium base (wait: keep Plaza separate for lm_plaza, Pitch for lm_pitch)
def join_list(objs, target_name):
    valid = [o for o in objs if o is not None]
    if not valid:
        return None
    if len(valid) == 1:
        valid[0].name = target_name
        valid[0].data.name = target_name
        return valid[0]
    win = bpy.context.window_manager.windows[0]
    scr = win.screen
    area_3d = next((a for a in scr.areas if a.type == 'VIEW_3D'), scr.areas[0])
    reg_3d = next((r for r in area_3d.regions if r.type == 'WINDOW'), area_3d.regions[0])
    bpy.ops.object.select_all(action='DESELECT')
    for o in valid:
        o.hide_set(False)
        o.select_set(True)
    active = valid[0]
    bpy.context.view_layer.objects.active = active
    with bpy.context.temp_override(window=win, area=area_3d, region=reg_3d, active_object=active, selected_objects=valid):
        bpy.ops.object.join()
    active.name = target_name
    active.data.name = target_name
    return active

pitch_baked = join_list(pitch_objs, "OT_Pitch_Baked")

# Chalk lines + penalty spots/arcs + goals + flags
line_objs = []
lw, z_l = 0.16, 0.014
line_objs.append(add_box("Line_Touch_N", (pitch_w + lw, lw, 0.01), (0, pitch_h * 0.5, z_l), m_line_wht))
line_objs.append(add_box("Line_Touch_S", (pitch_w + lw, lw, 0.01), (0, -pitch_h * 0.5, z_l), m_line_wht))
line_objs.append(add_box("Line_Goal_W", (lw, pitch_h, 0.01), (-pitch_w * 0.5, 0, z_l), m_line_wht))
line_objs.append(add_box("Line_Goal_E", (lw, pitch_h, 0.01), (pitch_w * 0.5, 0, z_l), m_line_wht))
line_objs.append(add_box("Line_Halfway", (lw, pitch_h, 0.01), (0, 0, z_l), m_line_wht))

def add_arc_ring(name, cx, cy, radius, ang_a, ang_b, segs=48):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    r_in, r_out = radius - lw * 0.5, radius + lw * 0.5
    angs = [ang_a + (ang_b - ang_a) * i / segs for i in range(segs + 1)]
    vi = [bm.verts.new((cx + math.cos(a) * r_in, cy + math.sin(a) * r_in, z_l)) for a in angs]
    vo = [bm.verts.new((cx + math.cos(a) * r_out, cy + math.sin(a) * r_out, z_l)) for a in angs]
    for i in range(segs):
        if abs((ang_b - ang_a) - math.tau) < 1e-4 and i == segs - 1:
            bm.faces.new((vi[i], vo[i], vo[0], vi[0]))
        else:
            bm.faces.new((vi[i], vo[i], vo[i + 1], vi[i + 1]))
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(m_line_wht)
    link_to(obj, col_stad)
    return obj

line_objs.append(add_arc_ring("Line_CenterCircle", 0, 0, 9.15, 0, math.tau, 56))
line_objs.append(add_box("Line_CenterSpot", (0.45, 0.45, 0.01), (0, 0, z_l), m_line_wht))

for sgn in (-1.0, 1.0):
    gx = sgn * pitch_w * 0.5
    line_objs.append(add_box(f"Line_PenFront_{int(sgn)}", (lw, 40.32, 0.01), (gx - sgn * 16.5, 0, z_l), m_line_wht))
    line_objs.append(add_box(f"Line_PenSideN_{int(sgn)}", (16.5, lw, 0.01), (gx - sgn * 8.25, 20.16, z_l), m_line_wht))
    line_objs.append(add_box(f"Line_PenSideS_{int(sgn)}", (16.5, lw, 0.01), (gx - sgn * 8.25, -20.16, z_l), m_line_wht))
    line_objs.append(add_box(f"Line_SixFront_{int(sgn)}", (lw, 18.32, 0.01), (gx - sgn * 5.5, 0, z_l), m_line_wht))
    line_objs.append(add_box(f"Line_SixSideN_{int(sgn)}", (5.5, lw, 0.01), (gx - sgn * 2.75, 9.16, z_l), m_line_wht))
    line_objs.append(add_box(f"Line_SixSideS_{int(sgn)}", (5.5, lw, 0.01), (gx - sgn * 2.75, -9.16, z_l), m_line_wht))
    line_objs.append(add_box(f"Line_PenSpot_{int(sgn)}", (0.36, 0.36, 0.01), (gx - sgn * 11.0, 0, z_l), m_line_wht))
    arc_ang = 0.92
    base_a = 0.0 if sgn < 0 else math.pi
    line_objs.append(add_arc_ring(f"Line_PenArc_{int(sgn)}", gx - sgn * 11.0, 0, 9.15, base_a - arc_ang, base_a + arc_ang, 20))

    line_objs.append(add_strut(f"Goal_PostN_{int(sgn)}", (gx, 3.66, 0), (gx, 3.66, 2.44), 0.075, m_goal_post))
    line_objs.append(add_strut(f"Goal_PostS_{int(sgn)}", (gx, -3.66, 0), (gx, -3.66, 2.44), 0.075, m_goal_post))
    line_objs.append(add_strut(f"Goal_Crossbar_{int(sgn)}", (gx, -3.72, 2.44), (gx, 3.72, 2.44), 0.075, m_goal_post))
    line_objs.append(add_strut(f"Goal_BackN_{int(sgn)}", (gx, 3.66, 2.44), (gx + sgn * 2.0, 3.66, 0.0), 0.055, m_goal_post))
    line_objs.append(add_strut(f"Goal_BackS_{int(sgn)}", (gx, -3.66, 2.44), (gx + sgn * 2.0, -3.66, 0.0), 0.055, m_goal_post))
    line_objs.append(add_box(f"Goal_NetBack_{int(sgn)}", (0.04, 7.32, 2.40), (gx + sgn * 1.6, 0, 1.2), m_goal_net))

# 4 Double-sided red corner flags
bm_f = bmesh.new()
for sx in (-1, 1):
    for sy in (-1, 1):
        cx, cy = sx * 52.5, sy * 34.0
        bmesh.ops.create_cone(bm_f, cap_ends=True, segments=6, radius1=0.05, radius2=0.04, depth=1.70, matrix=Matrix.Translation((cx, cy, 0.85)))
        dx, dy = -sx * 0.58, -sy * 0.16
        nx, ny = -dy * 0.025, dx * 0.025
        v0 = bm_f.verts.new((cx - nx, cy - ny, 1.68))
        v1 = bm_f.verts.new((cx - nx, cy - ny, 1.22))
        v2 = bm_f.verts.new((cx + dx - nx, cy + dy - ny, 1.45))
        v3 = bm_f.verts.new((cx + nx, cy + ny, 1.68))
        v4 = bm_f.verts.new((cx + nx, cy + ny, 1.22))
        v5 = bm_f.verts.new((cx + dx + nx, cy + dy + ny, 1.45))
        for vs in [(v0, v1, v2), (v5, v4, v3), (v0, v2, v5, v3), (v1, v4, v5, v2)]:
            f = bm_f.faces.new(vs)
            f.material_index = 1
fm = bpy.data.meshes.new("OT_CornerFlags")
bm_f.to_mesh(fm); bm_f.free()
fm.materials.append(m_goal_post)
fm.materials.append(m_flag_red)
line_objs.append(link_to(bpy.data.objects.new("OT_CornerFlags", fm), col_stad))
pitch_lines_obj = join_list(line_objs, "OT_PitchLines")

# Pitchside perimeter LED + Munich tunnel + dugouts
wall_objs = []
wall_objs.append(add_box("LED_North", (112.0, 0.4, 1.05), (0, 38.2, 0.52), m_led_ad))
wall_objs.append(add_box("LED_South", (112.0, 0.4, 1.05), (0, -38.2, 0.52), m_led_ad))
wall_objs.append(add_box("LED_West",  (0.4, 75.0, 1.05), (-57.2, 0, 0.52), m_led_ad))
wall_objs.append(add_box("LED_East",  (0.4, 75.0, 1.05), (57.2, 0, 0.52), m_led_ad))
wall_objs.append(add_box("Munich_Tunnel_Arch", (6.4, 5.0, 3.0), (0, -40.2, 1.5), m_concrete))
wall_objs.append(add_box("Munich_Tunnel_Void", (4.6, 4.8, 2.4), (0, -39.9, 1.2), m_dugout))
wall_objs.append(add_box("Dugout_Home", (8.5, 1.8, 1.7), (-14.0, -39.6, 0.85), m_dugout))
wall_objs.append(add_box("Dugout_Away", (8.5, 1.8, 1.7), (14.0, -39.6, 0.85), m_dugout))

# ------------------------------------------------------------------------------
# 5. WHITE LETTERING BITMAP ("MANCHESTER", "UNITED", "STRETFORD END")
# ------------------------------------------------------------------------------
FONT_5X7 = {
    'A': ["01110","10001","10001","11111","10001","10001","10001"],
    'C': ["01111","10000","10000","10000","10000","10000","01111"],
    'D': ["11110","10001","10001","10001","10001","10001","11110"],
    'E': ["11111","10000","10000","11110","10000","10000","11111"],
    'F': ["11111","10000","10000","11110","10000","10000","10000"],
    'H': ["10001","10001","10001","11111","10001","10001","10001"],
    'I': ["11111","00100","00100","00100","00100","00100","11111"],
    'M': ["10001","11011","10101","10001","10001","10001","10001"],
    'N': ["10001","11001","10101","10011","10001","10001","10001"],
    'O': ["01110","10001","10001","10001","10001","10001","01110"],
    'R': ["11110","10001","10001","11110","10100","10010","10001"],
    'S': ["01111","10000","10000","01110","00001","00001","11110"],
    'T': ["11111","00100","00100","00100","00100","00100","00100"],
    'U': ["10001","10001","10001","10001","10001","10001","01110"],
    ' ': ["000","000","000","000","000","000","000"],
}

def rasterize_text(text, scale_x=2, scale_y=1):
    # Returns set of (row_offset, col_idx)
    grid_cols = []
    for ch in text:
        pat = FONT_5X7.get(ch, FONT_5X7[' '])
        cw = len(pat[0])
        for c in range(cw):
            for _ in range(scale_x):
                grid_cols.append([pat[r][c] == '1' for r in range(7)])
        for _ in range(scale_x):
            grid_cols.append([False] * 7)
    return grid_cols  # list of columns, each 7 bools top-to-bottom

# ------------------------------------------------------------------------------
# 6. TIER & BLOCK GENERATORS (REAL OPTION 1 TIGHT DENSITY)
# ------------------------------------------------------------------------------
manifest = {
    "venue": {
        "name": "Old Trafford",
        "club": "Manchester United",
        "city": "Manchester, UK",
        "pitch_m": [105.0, 68.0],
        "mode": "UI_PROTOTYPE_MOCK"
    },
    "stands": [],
    "blocks": []
}

riser_objs = []
aisle_objs = []
rail_objs = []

ROW_LABELS = "ABCDEFGHJKLMNPQRSTUVWXYZ"

def build_straight_tier(
    stand_id, stand_name, tier_name, category, price_gbp,
    axis, side_sgn, span_min, span_max, num_blocks, block_prefix,
    d_front, d_back, z_front, z_back, num_rows, seat_pitch=0.54,
    vip_block_indices=None, banner_text=None, fascia_label_mat=m_fascia_blk
):
    vip_set = set(vip_block_indices or [])
    span_len = span_max - span_min
    block_w = span_len / num_blocks
    d_step = (d_back - d_front) / num_rows
    z_step = (z_back - z_front) / num_rows

    def to_world(u, d, z):
        return (u, side_sgn * d, z) if axis == 'Y' else (side_sgn * d, u, z)

    # Stepped concrete riser mesh
    mesh = bpy.data.meshes.new(f"Riser_{stand_id}_{tier_name.replace(' ','_')}")
    bm = bmesh.new()
    fl_b = bm.verts.new(to_world(span_min, d_front, max(0.0, z_front - 1.8)))
    fr_b = bm.verts.new(to_world(span_max, d_front, max(0.0, z_front - 1.8)))
    fl_t = bm.verts.new(to_world(span_min, d_front, z_front))
    fr_t = bm.verts.new(to_world(span_max, d_front, z_front))
    bm.faces.new((fl_b, fr_b, fr_t, fl_t))

    prev_l, prev_r = fl_t, fr_t
    for r in range(num_rows):
        d1 = d_front + (r + 1) * d_step
        zr = z_front + r * z_step
        zn = z_front + (r + 1) * z_step
        tl = bm.verts.new(to_world(span_min, d1, zr))
        tr = bm.verts.new(to_world(span_max, d1, zr))
        bm.faces.new((prev_l, prev_r, tr, tl))
        nl = bm.verts.new(to_world(span_min, d1, zn))
        nr = bm.verts.new(to_world(span_max, d1, zn))
        bm.faces.new((tl, tr, nr, nl))
        prev_l, prev_r = nl, nr

    bl_b = bm.verts.new(to_world(span_min, d_back + 0.9, max(0.0, z_front - 1.8)))
    br_b = bm.verts.new(to_world(span_max, d_back + 0.9, max(0.0, z_front - 1.8)))
    bl_t = bm.verts.new(to_world(span_min, d_back + 0.9, z_back))
    br_t = bm.verts.new(to_world(span_max, d_back + 0.9, z_back))
    bm.faces.new((prev_l, prev_r, br_t, bl_t))
    bm.faces.new((bl_t, br_t, br_b, bl_b))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    apply_box_uv_bm(bm, scale=0.32)
    bm.to_mesh(mesh); bm.free()
    ro = bpy.data.objects.new(mesh.name, mesh)
    ro.data.materials.append(m_concrete)
    link_to(ro, col_stad)
    riser_objs.append(ro)

    # Tier front dark fascia + subtle red/LED divider band + steel handrail
    if axis == 'Y':
        wall_objs.append(add_box(f"Fascia_{stand_id}_{tier_name}", (span_len, 0.35, 0.85), (0.0, side_sgn * (d_front - 0.14), max(0.45, z_front - 0.42)), fascia_label_mat))
        rail_objs.append(add_box(f"RailTop_{stand_id}_{tier_name}", (span_len, 0.05, 0.05), (0.0, side_sgn * (d_front + 0.04), z_front + 0.98), m_rail_dark))
        rail_objs.append(add_box(f"RailMid_{stand_id}_{tier_name}", (span_len, 0.04, 0.04), (0.0, side_sgn * (d_front + 0.04), z_front + 0.55), m_rail_dark))
    else:
        wall_objs.append(add_box(f"Fascia_{stand_id}_{tier_name}", (0.35, span_len, 0.85), (side_sgn * (d_front - 0.14), 0.0, max(0.45, z_front - 0.42)), fascia_label_mat))
        rail_objs.append(add_box(f"RailTop_{stand_id}_{tier_name}", (0.05, span_len, 0.05), (side_sgn * (d_front + 0.04), 0.0, z_front + 0.98), m_rail_dark))
        rail_objs.append(add_box(f"RailMid_{stand_id}_{tier_name}", (0.04, span_len, 0.04), (side_sgn * (d_front + 0.04), 0.0, z_front + 0.55), m_rail_dark))

    # Yellow painted concrete stair nosings along block aisles
    aisle_us = [span_min + i * block_w for i in range(num_blocks + 1)]
    for ai, au in enumerate(aisle_us):
        for r in range(num_rows):
            dr = d_front + (r + 0.18) * d_step
            zr = z_front + r * z_step + 0.012
            sx, sy = (0.72, 0.24) if axis == 'Y' else (0.24, 0.72)
            ax, ay, az = to_world(au, dr, zr)
            aisle_objs.append(add_box(f"Aisle_{block_prefix}_{ai}_{r}", (sx, sy, 0.025), (ax, ay, az), m_aisle_yel))

    # Perpendicular yaw toward pitch
    if axis == 'Y':
        fixed_yaw_deg = 0.0 if side_sgn > 0 else 180.0
    else:
        fixed_yaw_deg = 90.0 if side_sgn < 0 else -90.0

    # Precompute white seat lettering grid across whole tier width if requested
    letter_cols = rasterize_text(banner_text, scale_x=2, scale_y=1) if banner_text else None
    total_tier_cols = num_blocks * max(8, int((block_w - 0.95) / seat_pitch))
    seats_per_row = max(8, int((block_w - 0.95) / seat_pitch))
    l_col_start = max(0, (total_tier_cols - len(letter_cols)) // 2) if letter_cols else 0
    l_row_start = max(1, (num_rows - 7) // 2)

    for b_idx in range(num_blocks):
        u0 = span_min + b_idx * block_w + 0.42
        u1 = span_min + (b_idx + 1) * block_w - 0.42
        block_id = f"{block_prefix}{b_idx + 1:02d}"
        is_vip = b_idx in vip_set
        b_cat = "VIP / Hospitality" if is_vip else category
        b_price = price_gbp + (120 if is_vip else 0)
        eff_pitch = seat_pitch * 1.12 if is_vip else seat_pitch
        b_cols = max(8, int((u1 - u0 - 0.2) / eff_pitch))

        # Block overlay plane
        ov_mesh = bpy.data.meshes.new(f"Block_{block_id}")
        bm_b = bmesh.new()
        v0 = bm_b.verts.new(to_world(u0, d_front + 0.1, z_front + 0.28))
        v1 = bm_b.verts.new(to_world(u1, d_front + 0.1, z_front + 0.28))
        v2 = bm_b.verts.new(to_world(u1, d_back - 0.1, z_back + 0.28))
        v3 = bm_b.verts.new(to_world(u0, d_back - 0.1, z_back + 0.28))
        bm_b.faces.new((v0, v1, v2, v3))
        bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
        bm_b.to_mesh(ov_mesh); bm_b.free()
        b_obj = bpy.data.objects.new(f"Block_{block_id}", ov_mesh)
        b_obj.data.materials.append(make_simple_mat(f"BlockMat_{block_id}", (0.85, 0.12, 0.12) if not is_vip else (0.92, 0.72, 0.12), roughness=0.4, alpha=0.42))
        link_to(b_obj, col_blocks)

        u_mid = (u0 + u1) * 0.5
        d_mid = (d_front + d_back) * 0.5
        z_mid = (z_front + z_back) * 0.5
        target_w = to_world(u_mid, d_mid, z_mid + 0.45)
        eye_w = to_world(u_mid * 0.75, max(12.0, d_front - 18.5), z_mid + 6.5)

        seats = []
        seat_us = [u0 + 0.28 + ((u1 - u0 - 0.56) * s / max(1, b_cols - 1)) for s in range(b_cols)]
        for r in range(num_rows):
            d_seat = d_front + (r + 0.56) * d_step
            z_seat = z_front + r * z_step
            row_name = ROW_LABELS[r % len(ROW_LABELS)]
            # Note: top of text = upper row (higher r), so invert r offset inside 7 rows
            lr = 6 - (r - l_row_start)
            for s_idx, su in enumerate(seat_us):
                wx, wy, wz = to_world(su, d_seat, z_seat)
                pitch_deg = round(-math.degrees(math.atan2(wz + 1.08, max(1.0, math.hypot(wx, wy)))), 2)
                g_col = b_idx * seats_per_row + s_idx
                # Match left-to-right reading direction when viewed FROM THE PITCH
                if (axis == 'Y' and side_sgn > 0) or (axis == 'X' and side_sgn < 0):
                    lc = g_col - l_col_start
                else:
                    lc = (total_tier_cols - 1 - g_col) - l_col_start
                is_white = False
                if letter_cols and 0 <= lr < 7 and 0 <= lc < len(letter_cols):
                    is_white = letter_cols[lc][lr]

                st = "vip" if is_vip else "available"
                item = {
                    "id": f"{block_id}-{row_name}-{s_idx + 1}",
                    "r": row_name, "n": s_idx + 1,
                    "x": round(wx, 3), "y": round(wy, 3), "z": round(wz, 3),
                    "ze": round(wz + 1.12, 3), "yaw": fixed_yaw_deg, "pitch": pitch_deg, "st": st
                }
                if is_white:
                    item["wt"] = 1
                seats.append(item)

        poly_corners = [
            to_world(u0, d_front, 0),
            to_world(u1, d_front, 0),
            to_world(u1, d_back, 0),
            to_world(u0, d_back, 0),
        ]
        manifest["blocks"].append({
            "id": block_id, "stand_id": stand_id, "stand_name": stand_name,
            "tier": tier_name, "category": b_cat, "price_gbp": b_price,
            "total_seats": len(seats), "available_seats": len(seats),
            "is_vip": is_vip,
            "poly": [[round(p[0], 2), round(p[1], 2)] for p in poly_corners],
            "cam_eye": [round(eye_w[0], 2), round(eye_w[1], 2), round(eye_w[2], 2)],
            "cam_target": [round(target_w[0], 2), round(target_w[1], 2), round(target_w[2], 2)],
            "seats": seats
        })

def build_corner_quadrant(
    block_id, stand_id, stand_name, tier_name, category, price_gbp,
    cx, cy, ang_start_deg, ang_end_deg, r_front, r_back, z_front, z_back, num_rows, arc_segs=10
):
    r_step = (r_back - r_front) / num_rows
    z_step = (z_back - z_front) / num_rows
    angs = [math.radians(ang_start_deg + (ang_end_deg - ang_start_deg) * i / arc_segs) for i in range(arc_segs + 1)]

    mesh = bpy.data.meshes.new(f"Riser_{block_id}")
    bm = bmesh.new()
    prev_ring = [bm.verts.new((cx + math.cos(a) * r_front, cy + math.sin(a) * r_front, z_front)) for a in angs]
    bot_ring = [bm.verts.new((cx + math.cos(a) * r_front, cy + math.sin(a) * r_front, max(0.0, z_front - 1.8))) for a in angs]
    for i in range(arc_segs):
        bm.faces.new((bot_ring[i], bot_ring[i + 1], prev_ring[i + 1], prev_ring[i]))
    for r in range(num_rows):
        r1 = r_front + (r + 1) * r_step
        zr = z_front + r * z_step
        zn = z_front + (r + 1) * z_step
        rt = [bm.verts.new((cx + math.cos(a) * r1, cy + math.sin(a) * r1, zr)) for a in angs]
        rn = [bm.verts.new((cx + math.cos(a) * r1, cy + math.sin(a) * r1, zn)) for a in angs]
        for i in range(arc_segs):
            bm.faces.new((prev_ring[i], prev_ring[i + 1], rt[i + 1], rt[i]))
            bm.faces.new((rt[i], rt[i + 1], rn[i + 1], rn[i]))
        prev_ring = rn
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    apply_box_uv_bm(bm, scale=0.32)
    bm.to_mesh(mesh); bm.free()
    ro = bpy.data.objects.new(mesh.name, mesh)
    ro.data.materials.append(m_concrete)
    link_to(ro, col_stad)
    riser_objs.append(ro)

    ov_mesh = bpy.data.meshes.new(f"Block_{block_id}")
    bm_o = bmesh.new()
    vf = [bm_o.verts.new((cx + math.cos(a) * (r_front + 0.15), cy + math.sin(a) * (r_front + 0.15), z_front + 0.28)) for a in angs]
    vb = [bm_o.verts.new((cx + math.cos(a) * (r_back - 0.15), cy + math.sin(a) * (r_back - 0.15), z_back + 0.28)) for a in angs]
    for i in range(arc_segs):
        bm_o.faces.new((vf[i], vf[i + 1], vb[i + 1], vb[i]))
    bmesh.ops.recalc_face_normals(bm_o, faces=bm_o.faces)
    bm_o.to_mesh(ov_mesh); bm_o.free()
    b_obj = bpy.data.objects.new(f"Block_{block_id}", ov_mesh)
    b_obj.data.materials.append(make_simple_mat(f"BlockMat_{block_id}", (0.85, 0.12, 0.12), roughness=0.4, alpha=0.42))
    link_to(b_obj, col_blocks)

    seats = []
    for r in range(num_rows):
        rr = r_front + (r + 0.54) * r_step
        zz = z_front + r * z_step
        arc_len = rr * abs(math.radians(ang_end_deg - ang_start_deg))
        n_seats = max(8, int(arc_len / 0.56))
        row_name = ROW_LABELS[r % len(ROW_LABELS)]
        for si in range(n_seats):
            t = (si + 0.5) / n_seats
            a = math.radians(ang_start_deg + (ang_end_deg - ang_start_deg) * (0.04 + 0.92 * t))
            wx, wy = cx + math.cos(a) * rr, cy + math.sin(a) * rr
            yaw_deg = round(math.degrees(math.atan2(-math.cos(a), math.sin(a))), 2)
            pitch_deg = round(-math.degrees(math.atan2(zz + 1.08, max(1.0, math.hypot(wx, wy)))), 2)
            seats.append({
                "id": f"{block_id}-{row_name}-{si + 1}",
                "r": row_name, "n": si + 1,
                "x": round(wx, 3), "y": round(wy, 3), "z": round(zz, 3),
                "ze": round(zz + 1.12, 3), "yaw": yaw_deg, "pitch": pitch_deg, "st": "available"
            })

    mid_a = math.radians((ang_start_deg + ang_end_deg) * 0.5)
    r_mid, z_mid = (r_front + r_back) * 0.5, (z_front + z_back) * 0.5
    tx, ty = cx + math.cos(mid_a) * r_mid, cy + math.sin(mid_a) * r_mid
    ex, ey = tx * 0.56, ty * 0.56
    poly = [[round(cx + math.cos(a) * r_front, 2), round(cy + math.sin(a) * r_front, 2)] for a in angs] + \
           [[round(cx + math.cos(a) * r_back, 2), round(cy + math.sin(a) * r_back, 2)] for a in reversed(angs)]
    manifest["blocks"].append({
        "id": block_id, "stand_id": stand_id, "stand_name": stand_name,
        "tier": tier_name, "category": category, "price_gbp": price_gbp,
        "total_seats": len(seats), "available_seats": len(seats),
        "is_vip": False,
        "poly": poly,
        "cam_eye": [round(ex, 2), round(ey, 2), round(z_mid + 6.5, 2)],
        "cam_target": [round(tx, 2), round(ty, 2), round(z_mid + 0.5, 2)],
        "seats": seats
    })

# ------------------------------------------------------------------------------
# 7. FOUR STANDS + WHITE TRUSSES + TRANSLUCENT CANOPIES + FACADES + CORNERS
# ------------------------------------------------------------------------------
roof_objs = []
truss_objs = []

# --- NORTH STAND (Sir Alex Ferguson Stand) ---
manifest["stands"].append({"id": "NORTH", "name": "Sir Alex Ferguson Stand", "side": "North (3 Tiers)", "cam_eye": [0.0, -76.0, 36.0], "cam_target": [0.0, 54.0, 14.0]})
build_straight_tier("NORTH", "Sir Alex Ferguson Stand", "Tier 1 (Lower)", "North Lower", 65, 'Y', +1, -54.0, 54.0, 6, "N14", 41.0, 52.0, 1.5, 7.3, 14, 0.54, banner_text="UNITED")
build_straight_tier("NORTH", "Sir Alex Ferguson Stand", "Tier 2 (Middle)", "North Middle", 85, 'Y', +1, -54.0, 54.0, 6, "N24", 53.0, 62.5, 9.2, 14.8, 12, 0.54, banner_text="MANCHESTER")
build_straight_tier("NORTH", "Sir Alex Ferguson Stand", "Tier 3 (Upper)", "North Upper", 55, 'Y', +1, -54.0, 54.0, 6, "N34", 63.0, 77.5, 18.0, 29.2, 18, 0.54)
wall_objs.append(add_box("North_ExecBoxes", (108.0, 3.0, 2.8), (0.0, 63.2, 16.4), m_exec_dark))
wall_objs.append(add_box("North_BrickLower", (112.0, 2.6, 16.0), (0.0, 79.2, 8.0), m_brick, uv_scale=0.22))
wall_objs.append(add_box("North_CladRed", (112.0, 2.8, 15.0), (0.0, 79.3, 23.5), m_facade_red, uv_scale=0.20))
# 3 iconic North semi-cylindrical grey piers with red upper drums
for nx in (-36.0, 0.0, 36.0):
    wall_objs.append(add_box(f"North_Tower_{nx}", (7.0, 5.0, 32.0), (nx, 81.0, 16.0), m_facade_gry))
    wall_objs.append(add_box(f"North_TowerRed_{nx}", (7.2, 5.2, 9.0), (nx, 81.1, 25.5), m_facade_red))
wall_objs.append(add_box("North_GlassPortal", (28.0, 1.5, 22.0), (0.0, 81.2, 11.5), m_east_atrium))
# Split North Roof: opaque outer + translucent polycarbonate inner glow strip + white space trusses
roof_objs.append(add_box("North_Roof_Outer", (118.0, 24.0, 0.65), (0.0, 69.0, 35.0), m_roof_dark, rot=(math.radians(4.5), 0, 0), uv_scale=0.18))
roof_objs.append(add_box("North_Roof_InnerGlass", (118.0, 22.0, 0.45), (0.0, 46.8, 36.8), m_roof_glass, rot=(math.radians(4.5), 0, 0), uv_scale=0.20))
for ti in range(11):
    tx = -54.0 + ti * 10.8
    truss_objs.append(add_strut(f"North_Truss_Top_{ti}", (tx, 81.0, 34.5), (tx, 36.5, 38.6), 0.34, m_truss_wht))
    truss_objs.append(add_strut(f"North_Truss_Bot_{ti}", (tx, 80.0, 32.2), (tx, 37.5, 36.8), 0.26, m_truss_wht))
    truss_objs.append(add_strut(f"North_Truss_Post_{ti}", (tx, 80.5, 0.0), (tx, 80.5, 35.0), 0.42, m_truss_wht))
    for k in range(6):
        ya = 79.0 - k * 6.8
        truss_objs.append(add_strut(f"North_Truss_Diag_{ti}_{k}", (tx, ya, 32.4 + k * 0.68), (tx, ya - 6.8, 35.0 + k * 0.68), 0.16, m_truss_wht))
truss_objs.append(add_strut("North_Truss_EdgeBeam", (-56.0, 36.8, 37.6), (56.0, 36.8, 37.6), 0.32, m_truss_wht))
wall_objs.append(add_box("North_FloodStrip", (108.0, 0.9, 0.65), (0.0, 37.4, 37.1), m_flood))

# --- SOUTH STAND (Sir Bobby Charlton Stand) ---
manifest["stands"].append({"id": "SOUTH", "name": "Sir Bobby Charlton Stand", "side": "South (Main)", "cam_eye": [0.0, 74.0, 30.0], "cam_target": [0.0, -45.0, 7.0]})
build_straight_tier("SOUTH", "Sir Bobby Charlton Stand", "Main Stand", "South Main", 95, 'Y', -1, -54.0, 54.0, 6, "S12", 41.0, 57.0, 1.5, 11.5, 20, 0.54, vip_block_indices=[2, 3])
wall_objs.append(add_box("South_ExecGallery", (108.0, 2.8, 2.8), (0.0, -58.2, 13.0), m_exec_dark))
wall_objs.append(add_box("South_ExteriorWall", (112.0, 2.6, 16.5), (0.0, -60.5, 8.25), m_brick, uv_scale=0.22))
roof_objs.append(add_box("South_Roof_Outer", (116.0, 13.0, 0.6), (0.0, -55.0, 18.2), m_roof_dark, rot=(math.radians(-5.0), 0, 0), uv_scale=0.18))
roof_objs.append(add_box("South_Roof_InnerGlass", (116.0, 12.0, 0.42), (0.0, -42.8, 19.3), m_roof_glass, rot=(math.radians(-5.0), 0, 0), uv_scale=0.20))
for ti in range(11):
    tx = -54.0 + ti * 10.8
    truss_objs.append(add_strut(f"South_Truss_Top_{ti}", (tx, -60.5, 18.0), (tx, -37.2, 20.1), 0.25, m_truss_wht))
truss_objs.append(add_strut("South_Truss_EdgeBeam", (-56.0, -37.6, 19.6), (56.0, -37.6, 19.6), 0.28, m_truss_wht))
wall_objs.append(add_box("South_FloodStrip", (108.0, 0.85, 0.60), (0.0, -38.1, 19.2), m_flood))

# --- WEST STAND (Stretford End) ---
manifest["stands"].append({"id": "WEST", "name": "Stretford End", "side": "West (2 Tiers)", "cam_eye": [74.0, 0.0, 30.0], "cam_target": [-66.0, 0.0, 10.0]})
build_straight_tier("WEST", "Stretford End", "Tier 1 (Lower)", "Stretford Lower", 60, 'X', -1, -34.0, 34.0, 4, "W11", 60.0, 70.0, 1.5, 7.2, 13, 0.54, banner_text="END")
build_straight_tier("WEST", "Stretford End", "Tier 2 (Upper)", "Stretford Upper", 52, 'X', -1, -34.0, 34.0, 4, "W21", 71.0, 83.0, 9.5, 17.5, 15, 0.54, banner_text="STRETFORD")
wall_objs.append(add_box("West_BrickBase", (2.6, 72.0, 13.0), (-84.5, 0.0, 6.5), m_brick, uv_scale=0.22))
wall_objs.append(add_box("West_CladRed", (2.8, 72.0, 9.2), (-84.6, 0.0, 17.6), m_facade_red, uv_scale=0.20))
for wy in (-22.0, 0.0, 22.0):
    wall_objs.append(add_box(f"West_AnchorPier_{wy}", (4.5, 5.2, 23.0), (-86.2, wy, 11.5), m_facade_gry))
    truss_objs.append(add_strut(f"West_TowerL_{wy}", (-86.5, wy - 2.2, 22.5), (-86.5, wy - 2.2, 31.0), 0.30, m_truss_wht))
    truss_objs.append(add_strut(f"West_TowerR_{wy}", (-86.5, wy + 2.2, 22.5), (-86.5, wy + 2.2, 31.0), 0.30, m_truss_wht))
    truss_objs.append(add_strut(f"West_TowerBrace_{wy}", (-86.5, wy, 31.0), (-57.5, wy, 25.0), 0.25, m_truss_wht))
roof_objs.append(add_box("West_Roof_Outer", (16.0, 74.0, 0.6), (-77.5, 0.0, 23.2), m_roof_dark, rot=(0, math.radians(-5.0), 0), uv_scale=0.18))
roof_objs.append(add_box("West_Roof_InnerGlass", (15.0, 74.0, 0.42), (-62.5, 0.0, 24.5), m_roof_glass, rot=(0, math.radians(-5.0), 0), uv_scale=0.20))
for ti in range(7):
    ty = -33.0 + ti * 11.0
    truss_objs.append(add_strut(f"West_Truss_{ti}", (-85.0, ty, 22.8), (-55.8, ty, 25.3), 0.26, m_truss_wht))
truss_objs.append(add_strut("West_Truss_EdgeBeam", (-56.2, -35.0, 25.1), (-56.2, 35.0, 25.1), 0.30, m_truss_wht))
wall_objs.append(add_box("West_FloodStrip", (0.85, 68.0, 0.60), (-56.6, 0.0, 24.6), m_flood))

# --- EAST STAND (East Stand + Iconic Night Glass Atrium & Glowing Letter Sign) ---
manifest["stands"].append({"id": "EAST", "name": "East Stand", "side": "East (2 Tiers)", "cam_eye": [-74.0, 0.0, 30.0], "cam_target": [66.0, 0.0, 10.0]})
build_straight_tier("EAST", "East Stand", "Tier 1 (Lower)", "East Lower", 60, 'X', +1, -34.0, 34.0, 4, "E13", 60.0, 70.0, 1.5, 7.2, 13, 0.54)
build_straight_tier("EAST", "East Stand", "Tier 2 (Upper)", "East Upper", 52, 'X', +1, -34.0, 34.0, 4, "E23", 71.0, 83.0, 9.5, 17.5, 15, 0.54)
wall_objs.append(add_box("East_AtriumCenter", (3.2, 42.0, 20.0), (85.2, 0.0, 10.0), m_east_atrium))
wall_objs.append(add_box("East_Lightbox_N", (2.6, 13.0, 19.5), (84.8, 28.0, 9.75), m_east_wing))
wall_objs.append(add_box("East_Lightbox_S", (2.6, 13.0, 19.5), (84.8, -28.0, 9.75), m_east_wing))
# Vertical dark mullions slightly proud of East glass so glass ribs read cleanly without bloom blowout
for my in range(-20, 21, 5):
    wall_objs.append(add_box(f"East_Mullion_{my}", (0.7, 0.45, 20.5), (87.0, float(my), 10.2), m_rail_dark))
for mz in (5.0, 10.0, 15.0):
    wall_objs.append(add_box(f"East_Transom_{mz}", (0.55, 68.0, 0.35), (86.85, 0.0, mz), m_rail_dark))
# Glowing red "MANCHESTER UNITED" roof fascia sign strip on dark backing board
wall_objs.append(add_box("East_MU_SignBack", (0.7, 36.0, 2.6), (86.6, 0.0, 21.4), m_fascia_blk))
wall_objs.append(add_box("East_MU_SignGlow", (0.85, 33.5, 1.8), (86.85, 0.0, 21.4), m_sign_red))
for ey in (-24.0, 0.0, 24.0):
    truss_objs.append(add_strut(f"East_TowerL_{ey}", (86.5, ey - 2.4, 22.0), (86.5, ey - 2.4, 32.0), 0.32, m_truss_wht))
    truss_objs.append(add_strut(f"East_TowerR_{ey}", (86.5, ey + 2.4, 22.0), (86.5, ey + 2.4, 32.0), 0.32, m_truss_wht))
    truss_objs.append(add_strut(f"East_TowerBrace_{ey}", (86.5, ey, 32.0), (57.5, ey, 25.0), 0.25, m_truss_wht))
roof_objs.append(add_box("East_Roof_Outer", (16.0, 74.0, 0.6), (77.5, 0.0, 23.2), m_roof_dark, rot=(0, math.radians(5.0), 0), uv_scale=0.18))
roof_objs.append(add_box("East_Roof_InnerGlass", (15.0, 74.0, 0.42), (62.5, 0.0, 24.5), m_roof_glass, rot=(0, math.radians(5.0), 0), uv_scale=0.20))
for ti in range(7):
    ty = -33.0 + ti * 11.0
    truss_objs.append(add_strut(f"East_Truss_{ti}", (85.0, ty, 22.8), (55.8, ty, 25.3), 0.26, m_truss_wht))
truss_objs.append(add_strut("East_Truss_EdgeBeam", (56.2, -35.0, 25.1), (56.2, 35.0, 25.1), 0.30, m_truss_wht))
wall_objs.append(add_box("East_FloodStrip", (0.85, 68.0, 0.60), (56.6, 0.0, 24.6), m_flood))

# --- CLOSED 4 CORNERS (6 Quadrant Seating Blocks + Teal Glass NW/NE & Closed Brick SW/SE + Radial Corner Roofs) ---
build_corner_quadrant("QNW1", "NORTH", "NW Quadrant", "Tier 1 (Lower)", "Corner Lower", 58, -54.0, 34.0, 90, 180, 6.5, 16.5, 1.5, 7.2, 13)
build_corner_quadrant("QNW2", "NORTH", "NW Quadrant", "Tier 2 (Upper)", "Corner Upper", 48, -54.0, 34.0, 90, 180, 17.5, 29.0, 9.2, 17.5, 15)
build_corner_quadrant("QNE1", "NORTH", "NE Quadrant", "Tier 1 (Lower)", "Corner Lower", 58,  54.0, 34.0,  0,  90, 6.5, 16.5, 1.5, 7.2, 13)
build_corner_quadrant("QNE2", "NORTH", "NE Quadrant", "Tier 2 (Upper)", "Corner Upper", 48,  54.0, 34.0,  0,  90, 17.5, 29.0, 9.2, 17.5, 15)
build_corner_quadrant("QSW1", "SOUTH", "SW Quadrant", "Tier 1 (Lower)", "Corner Lower", 55, -54.0, -34.0, 180, 270, 6.5, 18.5, 1.5, 9.2, 16)
build_corner_quadrant("QSE1", "SOUTH", "SE Quadrant", "Tier 1 (Lower)", "Corner Lower", 55,  54.0, -34.0, 270, 360, 6.5, 18.5, 1.5, 9.2, 16)

for qname, cx, cy, a0, a1, rh_x, rh_y, rx_out, ry_out, w_mat, is_north_c in [
    ("Corner_NW", -54.0,  34.0,  90, 180, 34.8, 23.2, 30.5, 45.2, m_corner_gl, True),
    ("Corner_NE",  54.0,  34.0,   0,  90, 23.2, 34.8, 30.5, 45.2, m_corner_gl, True),
    ("Corner_SW", -54.0, -34.0, 180, 270, 23.2, 18.2, 30.5, 26.5, m_brick, False),
    ("Corner_SE",  54.0, -34.0, 270, 360, 18.2, 23.2, 30.5, 26.5, m_brick, False),
]:
    cm = bpy.data.meshes.new(qname)
    bm_c = bmesh.new()
    segs_c = 14
    angs = [math.radians(a0 + (a1 - a0) * i / segs_c) for i in range(segs_c + 1)]
    def c_pt(a, scale_r, z_off=0.0):
        t = (a - math.radians(a0)) / math.radians(a1 - a0)
        rh = rh_x + (rh_y - rh_x) * (0.5 - 0.5 * math.cos(t * math.pi))
        return (cx + math.cos(a) * rx_out * scale_r, cy + math.sin(a) * ry_out * scale_r, rh + z_off)

    vb = [bm_c.verts.new((cx + math.cos(a) * rx_out, cy + math.sin(a) * ry_out, 0.0)) for a in angs]
    vt = [bm_c.verts.new(c_pt(a, 1.0, 0.0)) for a in angs]
    vm = [bm_c.verts.new(c_pt(a, 0.48, 1.1)) for a in angs]
    vi = [bm_c.verts.new((cx + math.cos(a) * 2.8, cy + math.sin(a) * 2.8, c_pt(a, 1.0, 2.2)[2])) for a in angs]
    for i in range(segs_c):
        f_wall = bm_c.faces.new((vb[i], vb[i + 1], vt[i + 1], vt[i]))
        f_wall.material_index = 0
        f_ro = bm_c.faces.new((vt[i], vt[i + 1], vm[i + 1], vm[i]))
        f_ro.material_index = 1
        f_ri = bm_c.faces.new((vm[i], vm[i + 1], vi[i + 1], vi[i]))
        f_ri.material_index = 2
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    apply_box_uv_bm(bm_c, scale=0.22)
    bm_c.to_mesh(cm); bm_c.free()
    cm.materials.append(w_mat)
    cm.materials.append(m_roof_dark)
    cm.materials.append(m_roof_glass)
    co = bpy.data.objects.new(qname, cm)
    link_to(co, col_stad)
    wall_objs.append(co)

    # Radial white steel roof trusses on every corner quadrant
    for ri in range(1, segs_c, 2):
        aa = angs[ri]
        p_out = c_pt(aa, 1.0, 0.1)
        p_in = (cx + math.cos(aa) * 2.8, cy + math.sin(aa) * 2.8, c_pt(aa, 1.0, 2.3)[2])
        truss_objs.append(add_strut(f"{qname}_Truss_{ri}", p_out, p_in, 0.22, m_truss_wht))

    # Add iconic twin grey vertical cladding fins on NW/NE glass corners
    if is_north_c:
        for fi in (0.35, 0.65):
            fa = math.radians(a0 + (a1 - a0) * fi)
            px, py, pz = c_pt(fa, 1.0, 0.0)
            norm_ang = math.atan2(math.sin(fa) * rx_out, math.cos(fa) * ry_out)
            wall_objs.append(add_box(f"{qname}_Fin_{fi:.2f}", (1.3, 2.4, pz + 0.4), (px + math.cos(fa) * 0.4, py + math.sin(fa) * 0.4, pz * 0.5), m_facade_gry, rot=(0, 0, norm_ang)))

# Night street/forecourt bollard & avenue streetlamps radiating outward like city perimeter
lamp_coords = []
for ly in range(-65, 72, 11):
    lamp_coords.append((96.0, float(ly), 3.4, True))
    lamp_coords.append((114.0, float(ly), 4.8, True))
for lx in range(-105, 110, 14):
    lamp_coords.append((float(lx), 92.0, 4.2, True))
    lamp_coords.append((float(lx), -70.0, 4.2, True))
for ly in range(-60, 68, 14):
    lamp_coords.append((-96.0, float(ly), 4.2, True))
# Outer boulevard / Sir Matt Busby Way avenue & radial ring lamps (fading naturally into fog)
for ax in (132.0, 152.0, 174.0):
    lamp_coords.append((ax, -14.0, 6.2, True))
    lamp_coords.append((ax,  14.0, 6.2, True))
for ring_i in range(24):
    ang = ring_i * math.tau / 24.0
    rx_l, ry_l = math.cos(ang) * 145.0, math.sin(ang) * 125.0 + 4.0
    lamp_coords.append((rx_l, ry_l, 6.0, ring_i % 2 == 0))

for li, (lx, ly, lz, warm) in enumerate(lamp_coords):
    l_mat = m_lamp_warm if warm else m_flood
    wall_objs.append(add_box(f"PlazaLampHead_{li}", (0.55, 0.55, 0.35), (lx, ly, lz), l_mat))
    rail_objs.append(add_strut(f"PlazaLampPost_{li}", (lx, ly, -0.35), (lx, ly, lz - 0.15), 0.08, m_rail_dark))

# Join stadium batches to minimize WebGL draw calls
risers_baked = join_list(riser_objs, "OT_Risers_Baked")
join_list(aisle_objs, "OT_AisleSteps")
join_list(rail_objs, "OT_Rails")
join_list(roof_objs, "OT_Roofs")
join_list(truss_objs, "OT_Trusses")
join_list(wall_objs, "OT_Walls")

# ------------------------------------------------------------------------------
# 7B. STANDING BACKLIT PHOTO LIGHTBOXES AT NORTH FORECOURT (3:4 PORTRAIT, 2x)
# ------------------------------------------------------------------------------
def build_photo_lightbox(obj_name, mat_prefix, photo_path, cx, cy=86.2, z_ground=-0.35, bottom_up_crop_frac=None):
    import numpy as np
    pw, ph = 5.40, 7.20        # exact 3:4 portrait matching Spa-Nail frame 2x scale
    box_depth = 0.56
    frame_t = 0.14
    leg_h = 1.25
    z_box_bot = z_ground + leg_h
    z_box_mid = z_box_bot + frame_t + ph * 0.5
    z_box_top = z_box_bot + ph + 2.0 * frame_t

    m_lb_alu = make_simple_mat("OT_Lightbox_Alu", (0.72, 0.75, 0.79), roughness=0.28, metallic=0.82)

    raw_name = f"{mat_prefix}_Raw"
    if raw_name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[raw_name])
    raw_img = bpy.data.images.load(photo_path, check_existing=False)
    raw_img.name = raw_name

    rw, rh = raw_img.size
    arr = np.array(raw_img.pixels[:], dtype=np.float32).reshape((rh, rw, 4))

    # Optional center/weighted crop to exact 3:4 aspect so taller 9:16 portraits keep 1:1 proportions
    target_h = int(round(rw * (ph / pw)))
    if rh > target_h + 4:
        offset_frac = 0.72 if bottom_up_crop_frac is None else bottom_up_crop_frac
        y0 = int(round((rh - target_h) * offset_frac))
        y0 = max(0, min(rh - target_h, y0))
        arr = arr[y0:y0 + target_h, :, :]
        rh = target_h
        bpy.data.images.remove(raw_img)
        src_img = bpy.data.images.new(f"{mat_prefix}_Base", width=rw, height=rh, alpha=False, float_buffer=False)
        out_base = np.ones((rh, rw, 4), dtype=np.float32)
        out_base[:, :, :3] = arr[:, :, :3]
        src_img.pixels.foreach_set(out_base.ravel())
    else:
        src_img = raw_img
        src_img.name = f"{mat_prefix}_Base"
    src_img.pack()

    # Build subdued internal tube-lamp illumination map (4 soft horizontal bands, peak < 1.0 to avoid blowout)
    yy, xx = np.mgrid[0:rh, 0:rw]
    nx = (xx / float(max(1, rw - 1))) * 2.0 - 1.0
    ny = (yy / float(max(1, rh - 1))) * 2.0 - 1.0
    tubes = 0.5 + 0.5 * np.cos(ny * math.pi * 4.0)
    center_glow = np.exp(-0.45 * (nx * nx + 0.75 * ny * ny))
    edge_soft = np.clip(1.0 - 0.14 * (np.maximum(np.abs(nx), np.abs(ny)) ** 4), 0.78, 1.0)
    lamp_field = (0.72 + 0.14 * tubes + 0.12 * center_glow) * edge_soft

    em_name = f"{mat_prefix}_Emissive"
    if em_name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[em_name])
    em_img = bpy.data.images.new(em_name, width=rw, height=rh, alpha=False, float_buffer=False)
    em_arr = np.ones((rh, rw, 4), dtype=np.float32)
    em_arr[:, :, :3] = np.clip(arr[:, :, :3] * lamp_field[:, :, None], 0.0, 1.0)
    em_img.pixels.foreach_set(em_arr.ravel())
    em_img.pack()

    m_lb_face = bpy.data.materials.get(mat_prefix) or bpy.data.materials.new(mat_prefix)
    m_lb_face.use_nodes = True
    nt = m_lb_face.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = 0.20
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Emission Strength"].default_value = 0.76

    uv_node = nt.nodes.new("ShaderNodeTexCoord")
    tex_base = nt.nodes.new("ShaderNodeTexImage")
    tex_base.image = src_img
    tex_base.extension = "EXTEND"
    nt.links.new(uv_node.outputs["UV"], tex_base.inputs["Vector"])
    nt.links.new(tex_base.outputs["Color"], bsdf.inputs["Base Color"])

    tex_em = nt.nodes.new("ShaderNodeTexImage")
    tex_em.image = em_img
    tex_em.extension = "EXTEND"
    nt.links.new(uv_node.outputs["UV"], tex_em.inputs["Vector"])
    nt.links.new(tex_em.outputs["Color"], bsdf.inputs["Emission Color"])

    lb_mesh = bpy.data.meshes.new(obj_name)
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.verify()

    def add_local_box(sx, sy, sz, lx, ly, lz, mat_idx=0):
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res["verts"]
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
        for v in verts:
            v.co.x += cx + lx
            v.co.y += cy + ly
            v.co.z += lz
        vset = set(verts)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = mat_idx

    cab_w = pw + 2.0 * frame_t
    add_local_box(cab_w, box_depth, frame_t, 0.0, 0.0, z_box_top - frame_t * 0.5, 0)
    add_local_box(cab_w, box_depth, frame_t, 0.0, 0.0, z_box_bot + frame_t * 0.5, 0)
    add_local_box(frame_t, box_depth, ph, -pw * 0.5 - frame_t * 0.5, 0.0, z_box_mid, 0)
    add_local_box(frame_t, box_depth, ph,  pw * 0.5 + frame_t * 0.5, 0.0, z_box_mid, 0)
    add_local_box(pw, box_depth - 0.04, ph, 0.0, 0.0, z_box_mid, 0)

    skid_len = 2.80
    leg_span = pw * 0.40
    for sx_sign in (-1.0, 1.0):
        lx_leg = sx_sign * leg_span
        add_local_box(0.14, skid_len, 0.10, lx_leg, 0.0, z_ground + 0.05, 0)
        for ly_post in (-0.18, 0.18):
            add_local_box(0.11, 0.11, leg_h + 0.10, lx_leg, ly_post, z_ground + (leg_h + 0.10) * 0.5, 0)
        for fy in (-1.0, 1.0):
            p1 = Vector((cx + lx_leg, cy + fy * 0.20, z_ground + leg_h * 0.70))
            p2 = Vector((cx + lx_leg, cy + fy * (skid_len * 0.44), z_ground + 0.08))
            d = p2 - p1
            g_res = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.048, radius2=0.048, depth=d.length)
            rot_m = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
            mid_p = (p1 + p2) * 0.5
            for v in g_res["verts"]:
                v.co = rot_m @ v.co + mid_p

    z0, z1 = z_box_mid - ph * 0.5, z_box_mid + ph * 0.5
    yf = cy + box_depth * 0.5 + 0.008
    yb = cy - box_depth * 0.5 - 0.008
    vf0 = bm.verts.new((cx + pw * 0.5, yf, z0))
    vf1 = bm.verts.new((cx - pw * 0.5, yf, z0))
    vf2 = bm.verts.new((cx - pw * 0.5, yf, z1))
    vf3 = bm.verts.new((cx + pw * 0.5, yf, z1))
    ff = bm.faces.new((vf0, vf1, vf2, vf3))
    ff.material_index = 1
    for lp, uv in zip(ff.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uv_lay].uv = uv

    vb0 = bm.verts.new((cx - pw * 0.5, yb, z0))
    vb1 = bm.verts.new((cx + pw * 0.5, yb, z0))
    vb2 = bm.verts.new((cx + pw * 0.5, yb, z1))
    vb3 = bm.verts.new((cx - pw * 0.5, yb, z1))
    fb = bm.faces.new((vb0, vb1, vb2, vb3))
    fb.material_index = 1
    for lp, uv in zip(fb.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uv_lay].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(lb_mesh)
    bm.free()
    lb_mesh.materials.append(m_lb_alu)
    lb_mesh.materials.append(m_lb_face)
    lb_obj = bpy.data.objects.new(obj_name, lb_mesh)
    link_to(lb_obj, col_stad)
    return lb_obj

lightbox_obj_1 = build_photo_lightbox(
    "OT_PhotoLightbox_1", "OT_Lightbox_Photo_1",
    r"C:\Users\nguye\Desktop\1735886641530.jpg", cx=26.5, cy=86.2, z_ground=-0.35
)
lightbox_obj_2 = build_photo_lightbox(
    "OT_PhotoLightbox_2", "OT_Lightbox_Photo_2",
    r"C:\Users\nguye\Desktop\truong-con.jpg", cx=19.2, cy=86.2, z_ground=-0.35, bottom_up_crop_frac=0.78
)

# ------------------------------------------------------------------------------
# 8. SEAT PROTOTYPES: COLOSSEUM RED TIP-UP + VIP SIT&HEAT MAROON (GROUNDED Z=0)
# ------------------------------------------------------------------------------
def build_colosseum_seat_proto(col_target, mat_shell, is_vip=False):
    # Arena Colosseum specs (0.46m pitch, 0.79m total height, 0.44m depth) / VIP wider
    sw = 0.49 if is_vip else 0.44
    back_h = 0.83 if is_vip else 0.79
    pan_y_front = -0.21 if is_vip else -0.19
    pan_y_back = 0.14
    pan_z = 0.44
    beam_w = 0.58 if is_vip else 0.54

    # Continuous horizontal square steel mounting beam running row-wide (z = 0.24..0.28) + anchored legs to z=0
    add_box("Seat_Frame_Beam", (beam_w, 0.045, 0.045), (0.0, 0.16, 0.25), m_seat_frm, col=col_target)
    for sx in (-sw * 0.36, sw * 0.36):
        add_box(f"Seat_Frame_Post_{sx:.2f}", (0.032, 0.036, 0.26), (sx, 0.16, 0.13), m_seat_frm, col=col_target)
        add_box(f"Seat_Frame_Foot_{sx:.2f}", (0.055, 0.095, 0.018), (sx, 0.16, 0.009), m_seat_frm, col=col_target)
        add_box(f"Seat_Frame_ArmPivot_{sx:.2f}", (0.025, 0.14, 0.04), (sx, 0.09, 0.39), m_seat_frm, col=col_target)

    # Welded steel U-ring under seat pan
    add_box("Seat_Frame_URingF", (sw * 0.82, 0.02, 0.02), (0.0, pan_y_front + 0.025, pan_z - 0.025), m_seat_frm, col=col_target)
    add_box("Seat_Frame_URingL", (0.02, pan_y_back - pan_y_front - 0.03, 0.02), (-sw * 0.40, (pan_y_front + pan_y_back) * 0.5, pan_z - 0.025), m_seat_frm, col=col_target)
    add_box("Seat_Frame_URingR", (0.02, pan_y_back - pan_y_front - 0.03, 0.02), ( sw * 0.40, (pan_y_front + pan_y_back) * 0.5, pan_z - 0.025), m_seat_frm, col=col_target)

    # Contoured cushioned Seat_Pan (beveled rounded profile)
    pm = bpy.data.meshes.new("Seat_Pan")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sw * 0.94, pan_y_back - pan_y_front, 0.068 if is_vip else 0.052), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.014, segments=2, affect='EDGES', clamp_overlap=True)
    for v in bm.verts:
        v.co.y += (pan_y_front + pan_y_back) * 0.5
        v.co.z += pan_z + 0.02 * (v.co.y / 0.20) * -0.35
    apply_box_uv_bm(bm, scale=1.0)
    bm.to_mesh(pm); bm.free()
    po = bpy.data.objects.new("Seat_Pan", pm)
    po.data.materials.append(mat_shell)
    link_to(po, col_target)

    # Curved rounded-top Colosseum Backrest (concave wrap + bevel)
    bm2 = bmesh.new()
    segs_x, segs_z = 8, 6
    z_bot, z_top = pan_z + 0.02, back_h
    thick = 0.062 if is_vip else 0.044
    pts_f, pts_b = [], []
    for ix in range(segs_x + 1):
        u = -1.0 + 2.0 * ix / segs_x
        px = u * (sw * 0.49)
        curve_y = 0.165 + 0.028 * (u * u)
        col_f, col_b = [], []
        for iz in range(segs_z + 1):
            t = iz / segs_z
            pz = z_bot + t * (z_top - z_bot)
            # Rounded top corners taper cleanly
            taper_x = 1.0 - 0.12 * max(0.0, (t - 0.75) / 0.25) ** 2
            lean_y = t * 0.075
            col_f.append(bm2.verts.new((px * taper_x, curve_y + lean_y, pz)))
            col_b.append(bm2.verts.new((px * taper_x, curve_y + lean_y + thick, pz)))
        pts_f.append(col_f); pts_b.append(col_b)
    for ix in range(segs_x):
        for iz in range(segs_z):
            bm2.faces.new((pts_f[ix][iz], pts_f[ix + 1][iz], pts_f[ix + 1][iz + 1], pts_f[ix][iz + 1]))
            bm2.faces.new((pts_b[ix + 1][iz], pts_b[ix][iz], pts_b[ix][iz + 1], pts_b[ix + 1][iz + 1]))
        bm2.faces.new((pts_f[ix][segs_z], pts_f[ix + 1][segs_z], pts_b[ix + 1][segs_z], pts_b[ix][segs_z]))
        bm2.faces.new((pts_b[ix][0], pts_b[ix + 1][0], pts_f[ix + 1][0], pts_f[ix][0]))
    for iz in range(segs_z):
        bm2.faces.new((pts_b[0][iz], pts_f[0][iz], pts_f[0][iz + 1], pts_b[0][iz + 1]))
        bm2.faces.new((pts_f[segs_x][iz], pts_b[segs_x][iz], pts_b[segs_x][iz + 1], pts_f[segs_x][iz + 1]))
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    apply_box_uv_bm(bm2, scale=1.0)
    bmesh_back = bpy.data.meshes.new("Seat_Back")
    bm2.to_mesh(bmesh_back); bm2.free()
    bo = bpy.data.objects.new("Seat_Back", bmesh_back)
    bo.data.materials.append(mat_shell)
    link_to(bo, col_target)

    # Small recessed white circular seat number disc on backrest top center (Colosseum trademark)
    add_box("Seat_NumberDisc", (0.042, 0.012, 0.042), (0.0, 0.222, back_h - 0.068), m_seat_badge, col=col_target)

    if is_vip:
        # Twin plush solid armrests on VIP Sit & Heat seats
        for sx in (-sw * 0.48, sw * 0.48):
            add_box(f"Seat_VIP_Arm_{sx:.2f}", (0.055, 0.34, 0.16), (sx, -0.02, pan_z + 0.08), mat_shell, col=col_target)

build_colosseum_seat_proto(col_seat, m_seat_red, is_vip=False)
build_colosseum_seat_proto(col_seat_vip, m_seat_vip, is_vip=True)

# ------------------------------------------------------------------------------
# 9. NIGHT LIGHTING RIG FOR CYCLES BAKE + REAL-TIME PER-SEAT IRRADIANCE (IRR)
# ------------------------------------------------------------------------------
scene = bpy.context.scene
if not scene.world:
    scene.world = bpy.data.worlds.new("OT_NightWorld")
scene.world.use_nodes = True
wt = scene.world.node_tree
wt.nodes.clear()
w_out = wt.nodes.new("ShaderNodeOutputWorld")
w_bg = wt.nodes.new("ShaderNodeBackground")
w_bg.inputs["Color"].default_value = (0.012, 0.018, 0.036, 1.0)
w_bg.inputs["Strength"].default_value = 0.55
wt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# Matchday floodlights aiming smoothly across pitch + lower stands without blowing out turf
def add_spot(name, loc, target_pt, energy, size=4.5, spot_deg=92.0, spot_blend=0.88, col=(0.95, 0.97, 1.0)):
    ld = bpy.data.lights.new(name, type='SPOT')
    ld.energy = energy
    ld.color = col
    ld.shadow_soft_size = size
    ld.spot_size = math.radians(spot_deg)
    ld.spot_blend = spot_blend
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    lo.rotation_euler = (Vector(target_pt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(lo)
    return lo

# 6 stadium floodlight rigs smoothly lighting whole emerald pitch + lower bowl
add_spot("Flood_N_W", (-28.0, 38.0, 36.2), (-10.0, -2.0, 0.0), 210000, size=6.0, spot_deg=100, spot_blend=0.9)
add_spot("Flood_N_E", ( 28.0, 38.0, 36.2), ( 10.0, -2.0, 0.0), 210000, size=6.0, spot_deg=100, spot_blend=0.9)
add_spot("Flood_S_W", (-28.0, -38.0, 18.8), (-10.0, 4.0, 0.0), 175000, size=5.0, spot_deg=102, spot_blend=0.9)
add_spot("Flood_S_E", ( 28.0, -38.0, 18.8), ( 10.0, 4.0, 0.0), 175000, size=5.0, spot_deg=102, spot_blend=0.9)
add_spot("Flood_W",   (-56.0, 0.0, 24.0), (0.0, 0.0, 0.0), 185000, size=6.0, spot_deg=104, spot_blend=0.9)
add_spot("Flood_E",   ( 56.0, 0.0, 24.0), (0.0, 0.0, 0.0), 185000, size=6.0, spot_deg=104, spot_blend=0.9)

# Soft interior bowl bounce fill so dark upper tiers stay readable under roof
pitch_bounce = bpy.data.lights.new("Pitch_NightBounce", type='POINT')
pitch_bounce.energy = 70000
pitch_bounce.color = (0.85, 0.92, 0.88)
pitch_bounce.shadow_soft_size = 18.0
pb_obj = bpy.data.objects.new("Pitch_NightBounce", pitch_bounce)
pb_obj.location = (0.0, 0.0, 14.0)
scene.collection.objects.link(pb_obj)

# Warm exterior plaza pools around East Forecourt, avenue, and perimeter ring roads
plaza_spots = [
    (102, -36, 34000), (102, 0, 38000), (102, 36, 34000),
    (138, -14, 42000), (138, 14, 42000), (168, 0, 48000),
    (0, 94, 34000), (-54, 94, 30000), (54, 94, 30000),
    (-102, 0, 30000), (-102, 36, 26000), (-102, -36, 26000),
    (0, -72, 32000), (-52, -72, 28000), (52, -72, 28000),
]
for ring_i in range(12):
    ang = ring_i * math.tau / 12.0
    plaza_spots.append((math.cos(ang) * 145.0, math.sin(ang) * 125.0 + 4.0, 38000))
for pl_idx, (px, py, p_energy) in enumerate(plaza_spots):
    add_spot(f"PlazaPool_{pl_idx}", (px, py, 11.5), (px * 0.98, py * 0.98, -0.35), p_energy, size=3.0, spot_deg=115, spot_blend=0.85, col=(1.0, 0.72, 0.34))
# Soft ground light spill directly around the pair of standing backlit photo lightboxes
add_spot("Lightbox_GroundSpill", (22.8, 86.8, 4.8), (22.8, 89.2, -0.35), 14000, size=2.2, spot_deg=118, spot_blend=0.92, col=(0.92, 0.96, 1.0))

# Raycast night irradiance per seat so roof-shadowed & lower-tier seats match floodlight contrast
bpy.context.view_layer.update()
for c in (col_blocks, col_seat, col_seat_vip):
    for o in c.all_objects:
        if o:
            o.hide_set(True)
            o.hide_render = True

flood_srcs = [Vector((-28, 38, 36)), Vector((28, 38, 36)), Vector((-28, -38, 18.5)), Vector((28, -38, 18.5)), Vector((-56, 0, 24)), Vector((56, 0, 24)), Vector((0, 0, 20))]
depsgraph = bpy.context.evaluated_depsgraph_get()
for b in manifest["blocks"]:
    for s in b["seats"]:
        p = Vector((s["x"], s["y"], s["z"] + 0.55))
        hits_clear = 0
        for fs in flood_srcs:
            d = fs - p
            dist = d.length
            hit, _, _, _, _, _ = scene.ray_cast(depsgraph, p + d.normalized() * 0.25, d.normalized(), distance=max(0.5, dist - 1.5))
            if not hit:
                hits_clear += 1
        # Contrast curve between bright lower floodlit seats (~1.12) and moody upper-roof tiers (~0.52)
        s["irr"] = round(0.48 + 0.64 * (hits_clear / len(flood_srcs)), 2)

manifest_path = os.path.join(OUT_DATA, "stadium_manifest.json")
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(manifest, f, separators=(",", ":"))

total_seats = sum(b["total_seats"] for b in manifest["blocks"])
print(f"NIGHT_GEOM_OK | blocks={len(manifest['blocks'])} | seats={total_seats} | json_kb={os.path.getsize(manifest_path)//1024}")
