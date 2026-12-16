# Old Trafford 3D Seat UI

![Blender](https://img.shields.io/badge/Blender-5.3-F5792A?style=flat-square&logo=blender&logoColor=white)
![MCP](https://img.shields.io/badge/Blender_MCP-localhost%3A9876-8A2BE2?style=flat-square)
![Cycles](https://img.shields.io/badge/Cycles-GPU_Lightmaps-2B90D9?style=flat-square)
![Three.js](https://img.shields.io/badge/Three.js-0.161-000000?style=flat-square&logo=threedotjs&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-8.3-646CFF?style=flat-square&logo=vite&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-ES_Modules-F7DF1E?style=flat-square&logo=javascript&logoColor=black)

## 1. About

**Old Trafford 3D Seat UI** is an interactive 3D matchday stadium seat-selection web application built primarily through an **AI-assisted Blender MCP workflow**. Using the Model Context Protocol (`MCP for Blender` connected on `localhost:9876`), procedural Python scripts drive **Blender 5.3** to generate a night-matchday Old Trafford stadium, bake Cycles GPU lightmaps (`UV1`), extract seat coordinates across **46 sections** and **22,160 seats**, and export optimized `.glb` assets directly into a **Three.js + Vite** web viewer.

Live preview: https://oldtrafford.vercel.app/

> **Reference Note:** The sibling folder [`gg-aistudio-piano-booking/`](./gg-aistudio-piano-booking) holds the open-source Google AI Studio *Koerner Hall* 3D piano-hall booking app (`https://aistudio.google.com/apps/bundled/koerner-hall`). It is kept here purely as the **architectural reference** studied for UV1 baked lightmaps, Three.js instanced seat picking, and synced 2D/3D seat selection patterns.

---

## 2. Screenshots

<!-- TODO(GitHub): Click Edit on GitHub, drag & drop your 3 screenshots here to upload them, then replace each placeholder line with <img src="URL" width="100%" alt="..." /> -->

| Stadium Overview | Seat View (First-Person) | Outside Stadium |
|:---:|:---:|:---:|
| *Drop overview image here*<br>`<!-- <img src="PASTE_OVERVIEW_URL" width="100%" alt="Old Trafford Night Overview" /> -->` | *Drop seat-view image here*<br>`<!-- <img src="PASTE_SEAT_VIEW_URL" width="100%" alt="Old Trafford Seat View" /> -->` | *Drop exterior stadium image here*<br>`<!-- <img src="PASTE_OUTSIDE_URL" width="100%" alt="Old Trafford Outside Night Plaza" /> -->` |

---

## 3. Features

### AI + Blender MCP 3D Authoring Pipeline
- **Live Blender Scene Control via MCP:** Connected directly to Blender 5.3 over TCP (`localhost:9876`) to run procedural geometry builders, inspect viewport renders, and iterate lighting/materials interactively.
- **Procedural Old Trafford Generator ([`build_old_trafford_night.py`](./old-trafford-seat-ui/blender/build_old_trafford_night.py)):** Builds all four stands (*Sir Alex Ferguson Stand*, *Sir Bobby Charlton Stand*, *Stretford End*, *East Stand*), cantilever roof trusses, floodlight rigs, night plaza, and custom illuminated stadium billboards while pulling packed **Poly Haven** CC0 PBR textures.
- **Automated Cycles GPU Lightmap Baking ([`bake_and_export_night.py`](./old-trafford-seat-ui/blender/bake_and_export_night.py)):** Unwraps secondary `UVLightmap` (`TEXCOORD_1`) layers and bakes night floodlight shading (`lm_risers.jpg`, `lm_pitch.jpg`, `lm_plaza.jpg`) using Cycles `OPTIX`/`CUDA` before exporting modular `.glb` files and updating [`stadium_manifest.json`](./old-trafford-seat-ui/public/data/stadium_manifest.json).

### Interactive 3D Ticket Selection UI ([`old-trafford-seat-ui/`](./old-trafford-seat-ui))
- **Connected 3-Step Flow:** Unified header stepper (**Choose Section** → **Pick Seats** → **Seat View**) with direct step back-navigation and stand filter pills.
- **Synced 3D Viewport & 2D Map / Seat Chart:** Click any section directly on the 3D bowl or the 2D SVG map (`46` sections), toggle between `Larger` and `Fit` seat chart sizes, and pick individual seats across either view.
- **First-Person Seat View:** Smooth camera glide down into any selected chair to inspect sightlines toward the pitch.
- **UI-Only Simulation Mode:** Full production-style ticket tray with live totals and a compact **Booking Simulation** alert banner on checkout (`Book Tickets`)—no real booking or payment backend is connected.

---

## 4. Tech Stack

| Layer | Stack |
|---|---|
| **3D Authoring & MCP** | Blender 5.3, `MCP for Blender` (`localhost:9876`), `bpy` / `bmesh` procedural Python scripts, Poly Haven CC0 PBR maps |
| **Baking & Asset Export** | Cycles GPU (`OPTIX` / `CUDA`), `UVLightmap` (`TEXCOORD_1`) JPG lightmaps, binary glTF (`.glb`), JSON spatial manifest |
| **3D Web Renderer** | Three.js `0.161.0` (`GLTFLoader`, `PMREMGenerator`, `InstancedMesh`, `EffectComposer` + `UnrealBloomPass` + `ACESFilmicToneMapping`) |
| **Frontend UI & Tooling** | Vanilla ES Modules, HTML5/CSS3 Glassmorphism, SVG Stadium Map, Vite `8.3` (`bun` / `npm`) |

---

## 5. Key Engineering Highlights

- **Zero Dynamic Light Overhead via Baked UV1 Night Lightmaps:** Floodlights, roof spill, and ground bounce are pre-baked in Cycles at `2048×2048` (`lm_risers.jpg`, `lm_pitch.jpg`) and `1024×1024` (`lm_plaza.jpg` with soft radial edge falloff) onto `TEXCOORD_1`, letting Three.js achieve dramatic night contrast at high framerates.
- **Two-Stage Seat Rendering LOD:** At stadium scale, all `22,160` chairs render as a single lightweight `InstancedMesh` (`OT_OverviewRedBowl`). Clicking a section hides that block's proxy slices and spawns full high-detail `stadium_seat.glb` / `stadium_seat_vip.glb` instanced layers for accurate 3D raycast seat picking.
- **Data-Driven Bridge Between Blender & Frontend:** Blender computes exact seat positions, row letters, seat yaw angles, irradiance jitter, section polygons, and camera anchors directly into `stadium_manifest.json`, keeping the 2D SVG map, 2D seat chart, and 3D scene pixel-aligned.
- **Selective Night Bloom & Tone Mapping:** Pairs `PMREMGenerator` environment lighting, `ACESFilmicToneMapping`, and `UnrealBloomPass` (`threshold: 1.08`) so stadium floodlights, glass atrium panels, and illuminated plaza signs glow without washing out the stands.

---

## 6. Running Locally

### Prerequisites
- [Bun](https://bun.sh/) or [Node.js](https://nodejs.org/) (v18+)
- *(Optional, only to rebuild 3D assets)* **Blender 5.3** with the **MCP for Blender** add-on enabled on `localhost:9876`

### Start the Web App

```bash
cd old-trafford-seat-ui
bun install        # or: npm install
bun run dev        # or: npm run dev
```

Open **http://localhost:3010/** in your browser.

### Rebuild 3D Assets in Blender *(Optional)*
1. Open [`old_trafford_night.blend`](./old-trafford-seat-ui/blender/old_trafford_night.blend) in Blender 5.3 (with `MCP for Blender` connected on `localhost:9876` if driving via AI).
2. Run [`build_old_trafford_night.py`](./old-trafford-seat-ui/blender/build_old_trafford_night.py) to regenerate stadium geometry and `stadium_manifest.json`.
3. Run [`bake_and_export_night.py`](./old-trafford-seat-ui/blender/bake_and_export_night.py) to bake UV1 lightmaps and overwrite the `.glb` / `.jpg` assets in `public/assets/`.
