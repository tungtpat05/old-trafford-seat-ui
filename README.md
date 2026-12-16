
# Old Trafford 3D Seat UI

![Blender](https://img.shields.io/badge/Blender-5.3-F5792A?style=flat-square&logo=blender&logoColor=white)
![Blender MCP](https://img.shields.io/badge/AI--Assisted-Blender_MCP-8A2BE2?style=flat-square)
![Cycles](https://img.shields.io/badge/Cycles-Baked_Lightmaps-2B90D9?style=flat-square)
![Three.js](https://img.shields.io/badge/Three.js-0.161-000000?style=flat-square&logo=threedotjs&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-8.3-646CFF?style=flat-square&logo=vite&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-ES_Modules-F7DF1E?style=flat-square&logo=javascript&logoColor=black)

An interactive 3D stadium exploration and ticket-selection experience inspired by **Old Trafford**, built with Blender and Three.js.

**Live Demo:** https://oldtrafford.vercel.app/

---

## 1. About

**Old Trafford 3D Seat UI** brings stadium exploration and ticket selection into an immersive browser-based 3D experience.

Built through an **AI-assisted Blender MCP workflow**, the project combines procedural stadium generation, Cycles lightmap baking, and Three.js rendering to create a detailed night-matchday environment.

The stadium features **46 seating sections and 22,160 seats**, with synchronized 2D and 3D seat selection.

> **Reference:** Inspired by the open-source [Koerner Hall 3D Booking App](https://aistudio.google.com/apps/bundled/koerner-hall), particularly its baked lighting, instanced seat rendering, and synchronized 2D/3D interaction patterns.

---

## 2. Screenshots

| Stadium Overview | Seat View (First-Person) | Outside Stadium |
|:---:|:---:|:---:|
| <img src="https://github.com/user-attachments/assets/615eae22-c02b-4b4a-8da3-cb79ba20560d" width="100%" alt="Stadium Overview" /> | <img src="https://github.com/user-attachments/assets/1f62b613-cda8-4c0a-8bc3-bf58df622ca8" width="100%" alt="First-Person Seat View" /> | <img src="https://github.com/user-attachments/assets/af3dfb9e-6bbe-4526-9c8e-c2e461006985" width="100%" alt="Outside Stadium" /> |

---

## 3. Features

- **3D Stadium Exploration:** Detailed Old Trafford-inspired environment featuring four main stands, roof structures, floodlights, and an illuminated exterior plaza.
- **3-Step Ticket Selection:** Unified flow — Choose Section → Pick Seats → Seat View.
- **Synchronized 2D / 3D Selection:** Select sections and individual seats through either the 3D stadium or the 2D SVG map and seat chart.
- **First-Person Seat View:** Smooth camera transition into a selected seat to inspect the viewing angle toward the pitch.
- **Interactive Booking UI:** Ticket selection, live price totals, and checkout simulation. No real booking or payment backend is connected.

---

## 4. Tech Stack

| Layer | Technologies |
|---|---|
| **3D Authoring** | Blender 5.3, Python, Blender MCP |
| **Lighting & Assets** | Cycles GPU, UV1 Lightmaps, GLB / glTF |
| **3D Rendering** | Three.js 0.161, InstancedMesh, GLTFLoader |
| **Frontend** | Vanilla JavaScript, HTML5, CSS3, SVG |
| **Build Tooling** | Vite 8.3, Bun / npm |

---

## 5. Engineering Highlights

- **Baked Lighting:** Precomputed Cycles GPU lightmaps on secondary UV coordinates (`TEXCOORD_1`) to achieve detailed night-time lighting while reducing runtime lighting overhead.
- **Two-Stage Seat Rendering:** Uses `InstancedMesh` for all 22,160 seats at stadium scale, switching to detailed seat instances for section-level interaction and raycasting.
- **Data-Driven Seat Mapping:** Exports seat positions, row identifiers, orientations, section boundaries, and camera anchors from Blender into a shared JSON manifest.
- **Optimized Rendering:** Combines environment reflections, ACES Filmic Tone Mapping, and selective bloom to preserve stadium lighting contrast and visual clarity.

---

## 6. Running Locally

**Prerequisites:** [Bun](https://bun.sh/) or [Node.js](https://nodejs.org/) (v18+).

```bash
cd old-trafford-seat-ui

bun install        # or npm install
bun run dev        # or npm run dev
```

Open the local URL displayed by Vite.

**Optional – Rebuild 3D Assets:** Blender 5.3 and the Blender MCP integration are required to regenerate the stadium scene, bake lightmaps, and export GLB assets.

---

**Built with Blender, Three.js, and an AI-assisted 3D development workflow.**
