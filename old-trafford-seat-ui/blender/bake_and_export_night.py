"""
Bake UV1 Cycles GPU Night Lightmaps (lm_risers, lm_pitch, lm_plaza),
export stadium/blocks/seat GLBs, and save old_trafford_night.blend.
"""
import bpy
import os
import math
import json
import struct
import numpy as np

OUT_ASSETS = r"D:\REA-reverse-ws\3d-booking-seat\old-trafford-seat-ui\public\assets"
OUT_LM = os.path.join(OUT_ASSETS, "lightmaps")
BLEND_PATH = r"D:\REA-reverse-ws\3d-booking-seat\old-trafford-seat-ui\blender\old_trafford_night.blend"
os.makedirs(OUT_LM, exist_ok=True)

scene = bpy.context.scene
win = bpy.context.window_manager.windows[0]
scr = win.screen
area_3d = next((a for a in scr.areas if a.type == 'VIEW_3D'), scr.areas[0])
reg_3d = next((r for r in area_3d.regions if r.type == 'WINDOW'), area_3d.regions[0])

def ensure_col_vis(col_name, hide_r=False):
    col = bpy.data.collections.get(col_name)
    if col:
        col.hide_viewport = False
        col.hide_render = hide_r
    def walk_lc(lc):
        if lc.collection.name == col_name:
            lc.exclude = False
            lc.hide_viewport = False
        for ch in lc.children:
            walk_lc(ch)
    walk_lc(bpy.context.view_layer.layer_collection)
    return col

col_stad = ensure_col_vis("OldTrafford_Stadium", hide_r=False)
col_blocks = ensure_col_vis("OldTrafford_Blocks", hide_r=True)
col_seat = ensure_col_vis("OldTrafford_SeatProto", hide_r=True)
col_vip = ensure_col_vis("OldTrafford_SeatProto_VIP", hide_r=True)

for c, hr in [(col_stad, False), (col_blocks, True), (col_seat, True), (col_vip, True)]:
    if c:
        for o in c.all_objects:
            if o:
                o.hide_render = hr
                o.hide_viewport = False
                o.hide_set(hr)

# Cycles GPU setup
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons.get('cycles')
device_set = 'CPU'
if prefs:
    cp = prefs.preferences
    for dt in ('OPTIX', 'CUDA'):
        try:
            cp.compute_device_type = dt
            cp.get_devices()
            devs = [d for d in cp.devices if d.type == dt]
            if devs:
                for d in cp.devices:
                    d.use = (d.type == dt or d.type == 'CPU')
                scene.cycles.device = 'GPU'
                device_set = dt
                break
        except Exception:
            pass

scene.cycles.samples = 48
scene.cycles.use_adaptive_sampling = True
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 1
scene.cycles.transparent_max_bounces = 6
scene.render.bake.use_pass_direct = True
scene.render.bake.use_pass_indirect = True
scene.render.bake.use_pass_color = False
scene.render.bake.use_clear = True
scene.render.bake.margin = 16
scene.render.bake.margin_type = 'EXTEND'
scene.render.bake.target = 'IMAGE_TEXTURES'

def unwrap_uv1(obj):
    mesh = obj.data
    while len(mesh.uv_layers) > 1:
        mesh.uv_layers.remove(mesh.uv_layers[-1])
    if len(mesh.uv_layers) == 0:
        mesh.uv_layers.new(name="UVMap")
    else:
        mesh.uv_layers[0].name = "UVMap"
    lm_uv = mesh.uv_layers.new(name="UVLightmap")
    uv1_name = lm_uv.name
    mesh.uv_layers.active = lm_uv
    mesh.uv_layers[0].active_render = True

    bpy.ops.object.select_all(action='DESELECT')
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    with bpy.context.temp_override(window=win, area=area_3d, region=reg_3d, active_object=obj, selected_objects=[obj]):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(66.0),
            margin_method='SCALED',
            island_margin=0.008,
            area_weight=0.75,
            correct_aspect=True,
            scale_to_bounds=True,
        )
        bpy.ops.object.mode_set(mode='OBJECT')
    return uv1_name

def bake_night_lm(obj, img_name, out_jpg, size=2048, gain=1.0, floor=0.04, gutter=0.25):
    uv1 = unwrap_uv1(obj)
    mesh = obj.data
    mesh.uv_layers.active_index = 1
    mesh.uv_layers[uv1].active = True
    mesh.uv_layers["UVMap"].active_render = True

    if img_name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[img_name])
    img = bpy.data.images.new(img_name, width=size, height=size, alpha=True, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'

    temp = []
    for mat in mesh.materials:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        for n in nt.nodes:
            n.select = False
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = img
        t.select = True
        nt.nodes.active = t
        temp.append((nt, t))

    bpy.ops.object.select_all(action='DESELECT')
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.object.bake(type='DIFFUSE', uv_layer=uv1)

    for nt, t in temp:
        nt.nodes.remove(t)
    mesh.uv_layers.active_index = 0
    mesh.uv_layers["UVMap"].active = True
    mesh.uv_layers["UVMap"].active_render = True

    arr = np.array(img.pixels[:], dtype=np.float32).reshape((size, size, 4))
    rgb = np.maximum(arr[:, :, :3], 0.0) * gain
    alpha = arr[:, :, 3:4]
    # Reinhard soft tone compression + subtle shadow floor
    rgb = floor + (1.0 - floor) * (rgb / (1.0 + 0.35 * rgb))
    if img_name == "lm_plaza":
        # Smooth radial vignette fading to pitch black beyond r~0.42 in UV space so outer edge never shows
        yy, xx = np.mgrid[0:size, 0:size]
        u = xx / float(size - 1) - 0.5
        v = yy / float(size - 1) - 0.5
        dist = np.sqrt(u * u + v * v)
        fade = np.clip((0.46 - dist) / 0.18, 0.0, 1.0)[:, :, None]
        rgb = rgb * (fade * fade * (3.0 - 2.0 * fade))
    rgb = np.clip(rgb, 0.0, 1.0)
    srgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(rgb, 1.0 / 2.4) - 0.055)
    srgb = np.clip(srgb, 0.0, 1.0)
    srgb = np.where(alpha > 0.1, srgb, gutter)

    out_img = bpy.data.images.new(img_name + "_srgb", width=size, height=size, alpha=False, float_buffer=False)
    out_arr = np.ones((size, size, 4), dtype=np.float32)
    out_arr[:, :, :3] = srgb
    out_img.pixels.foreach_set(out_arr.ravel())
    out_img.filepath_raw = out_jpg
    out_img.file_format = 'JPEG'
    scene.render.image_settings.quality = 92
    out_img.save()
    bpy.data.images.remove(out_img)
    bpy.data.images.remove(img)

    valid = srgb[alpha[:, :, 0] > 0.5]
    return (round(float(valid.min()), 3), round(float(valid.mean()), 3), round(float(valid.max()), 3))

risers_obj = bpy.data.objects["OT_Risers_Baked"]
pitch_obj = bpy.data.objects["OT_Pitch_Baked"]
plaza_obj = bpy.data.objects["OT_Plaza_Baked"]

st_risers = bake_night_lm(risers_obj, "lm_risers", os.path.join(OUT_LM, "lm_risers.jpg"), size=2048, gain=1.6, floor=0.05, gutter=0.22)
st_pitch = bake_night_lm(pitch_obj, "lm_pitch", os.path.join(OUT_LM, "lm_pitch.jpg"), size=2048, gain=1.25, floor=0.04, gutter=0.25)
st_plaza = bake_night_lm(plaza_obj, "lm_plaza", os.path.join(OUT_LM, "lm_plaza.jpg"), size=1024, gain=2.0, floor=0.004, gutter=0.0)

def export_col_glb(col_obj, filepath, image_fmt='JPEG'):
    objs = [o for o in col_obj.all_objects if o is not None and o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_set(False)
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    with bpy.context.temp_override(window=win, area=area_3d, region=reg_3d, active_object=objs[0], selected_objects=objs):
        bpy.ops.export_scene.gltf(
            filepath=filepath,
            export_format='GLB',
            use_selection=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_materials='EXPORT',
            export_image_format=image_fmt,
            export_image_quality=88,
            export_lights=False,
            export_cameras=False,
        )
    return len(objs), os.path.getsize(filepath)

stad_info = export_col_glb(col_stad, os.path.join(OUT_ASSETS, "old_trafford_stadium.glb"), image_fmt='JPEG')
blk_info = export_col_glb(col_blocks, os.path.join(OUT_ASSETS, "old_trafford_blocks.glb"), image_fmt='NONE')
seat_info = export_col_glb(col_seat, os.path.join(OUT_ASSETS, "stadium_seat.glb"), image_fmt='NONE')
vip_info = export_col_glb(col_vip, os.path.join(OUT_ASSETS, "stadium_seat_vip.glb"), image_fmt='NONE')

# Re-hide blocks & seat protos cleanly in viewport render
for c in (col_blocks, col_seat, col_vip):
    for o in c.all_objects:
        if o:
            o.hide_render = True
            o.hide_set(c != col_blocks)

bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH, compress=True)

# Verify TEXCOORD_1 in exported stadium GLB
with open(os.path.join(OUT_ASSETS, "old_trafford_stadium.glb"), "rb") as f:
    f.read(12)
    clen, _ = struct.unpack("<II", f.read(8))
    gjson = json.loads(f.read(clen).decode("utf-8"))
uv1_chk = {m.get("name"): [list(p.get("attributes", {}).keys()) for p in m.get("primitives", [])] for m in gjson.get("meshes", []) if "Baked" in str(m.get("name"))}

print(f"NIGHT_BAKE_DONE | device={device_set} | risers={st_risers} | pitch={st_pitch} | plaza={st_plaza}")
print(f"GLB_EXPORTS | stad={stad_info} | blocks={blk_info} | seat={seat_info} | vip={vip_info}")
print(f"BLEND_MB={round(os.path.getsize(BLEND_PATH)/(1024*1024), 2)} | UV1={json.dumps(uv1_chk)}")
