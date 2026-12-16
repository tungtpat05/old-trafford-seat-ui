import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { StadiumCameraController } from "./stadium_controller.js";
import { StadiumMapUI } from "./stadium_map_ui.js";

const COLOR_AVAIL = new THREE.Color(0xc8141e);
const COLOR_WHITE_LETTER = new THREE.Color(0xf1f5f9);
const COLOR_VIP = new THREE.Color(0x7c1229);
const COLOR_OCCUPIED = new THREE.Color(0x282d38);
const COLOR_SELECTED = new THREE.Color(0x38bdf8);
const COLOR_HOVER = new THREE.Color(0xffe4e6);
const _seatColorScratch = new THREE.Color();

function buildStadiumPMREM(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envScene = new THREE.Scene();
  envScene.add(new THREE.HemisphereLight(0x162442, 0x0a0d14, 1.15));
  const tex = pmrem.fromScene(envScene, 0.04).texture;
  pmrem.dispose();
  return tex;
}

async function main() {
  const canvas = document.getElementById("webgl-canvas");
  const hoverPill = document.getElementById("hover-pill");
  const curtain = document.getElementById("loading-curtain");
  const loadingStatus = document.getElementById("loading-status");
  const loadingBar = document.getElementById("loading-bar");

  const setProgress = (pct, text) => {
    if (loadingBar) loadingBar.style.width = `${pct}%`;
    if (loadingStatus && text) loadingStatus.textContent = text;
  };

  // WebGL2 Renderer
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
  renderer.setPixelRatio(dpr);
  renderer.setSize(window.innerWidth, window.innerHeight, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.96;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x04070e);
  scene.fog = new THREE.FogExp2(0x04070e, 0.0044);

  const camera = new THREE.PerspectiveCamera(45, window.innerWidth / Math.max(1, window.innerHeight), 0.25, 720);

  // Night Matchday Floodlight Rig + Subtle Zenith Contact Shadows
  const hemiLight = new THREE.HemisphereLight(0x4b6a9c, 0x10141c, 0.55);
  scene.add(hemiLight);

  const keySun = new THREE.DirectionalLight(0xeef4ff, 0.85);
  keySun.position.set(12, 135, 18);
  keySun.castShadow = true;
  keySun.shadow.mapSize.set(2048, 2048);
  keySun.shadow.camera.near = 25;
  keySun.shadow.camera.far = 260;
  keySun.shadow.camera.left = -98;
  keySun.shadow.camera.right = 98;
  keySun.shadow.camera.top = 90;
  keySun.shadow.camera.bottom = -90;
  keySun.shadow.bias = -0.0005;
  keySun.shadow.normalBias = 0.04;
  scene.add(keySun);

  const pitchFlood = new THREE.PointLight(0xf6f9ff, 2200, 175, 1.4);
  pitchFlood.position.set(0, 38, 0);
  scene.add(pitchFlood);

  const envTex = buildStadiumPMREM(renderer);
  scene.environment = envTex;

  // Postprocessing: HDR RenderPass + Crisp Selective UnrealBloomPass + OutputPass
  const composerTarget = new THREE.WebGLRenderTarget(
    Math.floor(window.innerWidth * dpr),
    Math.floor(window.innerHeight * dpr),
    { type: THREE.HalfFloatType, samples: 2 }
  );
  const composer = new EffectComposer(renderer, composerTarget);
  composer.setPixelRatio(dpr);
  composer.setSize(window.innerWidth, window.innerHeight);
  composer.addPass(new RenderPass(scene, camera));
  const bloomPass = new UnrealBloomPass(new THREE.Vector2(window.innerWidth, window.innerHeight), 0.24, 0.40, 1.08);
  composer.addPass(bloomPass);
  composer.addPass(new OutputPass());

  setProgress(25, "Loading stadium sections...");
  const manifestRes = await fetch("/data/stadium_manifest.json");
  const manifest = await manifestRes.json();
  const totalSeatsCount = manifest.blocks.reduce((acc, b) => acc + (b.total_seats || 0), 0);

  const blockById = new Map();
  const standById = new Map();
  for (const s of manifest.stands) standById.set(s.id, s);
  for (const b of manifest.blocks) blockById.set(b.id, b);

  const loader = new GLTFLoader();
  const texLoader = new THREE.TextureLoader();
  const prepLightmapTex = (tex) => {
    tex.flipY = false;
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.channel = 1;
    tex.wrapS = THREE.ClampToEdgeWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
    tex.needsUpdate = true;
    return tex;
  };

  setProgress(52, "Loading Old Trafford 3D stadium...");
  const [stadiumGltf, blocksGltf, seatGltf, seatVipGltf, lmRisers, lmPitch, lmPlaza] = await Promise.all([
    loader.loadAsync("/assets/old_trafford_stadium.glb"),
    loader.loadAsync("/assets/old_trafford_blocks.glb"),
    loader.loadAsync("/assets/stadium_seat.glb"),
    loader.loadAsync("/assets/stadium_seat_vip.glb"),
    texLoader.loadAsync("/assets/lightmaps/lm_risers.jpg").then(prepLightmapTex),
    texLoader.loadAsync("/assets/lightmaps/lm_pitch.jpg").then(prepLightmapTex),
    texLoader.loadAsync("/assets/lightmaps/lm_plaza.jpg").then(prepLightmapTex),
  ]);

  // Apply Cycles-baked UV1 night lightmaps (risers, pitch, outer forecourt plaza)
  stadiumGltf.scene.traverse((obj) => {
    if (!obj.isMesh) return;
    const nodeName = obj.name + " " + (obj.parent?.name || "");
    const isRisers = nodeName.includes("OT_Risers_Baked");
    const isPitch = nodeName.includes("OT_Pitch_Baked");
    const isPlaza = nodeName.includes("OT_Plaza_Baked");
    const hasUv1 = Boolean(obj.geometry?.attributes?.uv1);

    const hasTransparentMat = Array.isArray(obj.material)
      ? obj.material.some((m) => m?.transparent)
      : Boolean(obj.material?.transparent);
    obj.castShadow = !(isPitch || isPlaza || hasTransparentMat);
    obj.receiveShadow = true;

    const applyMat = (m) => {
      if (!m) return m;
      m.envMapIntensity = isRisers || isPitch || isPlaza ? 0.22 : 0.45;
      if ((isRisers || isPitch || isPlaza) && hasUv1) {
        const cloned = m.clone();
        cloned.lightMap = isRisers ? lmRisers : isPitch ? lmPitch : lmPlaza;
        cloned.lightMapIntensity = isRisers ? 1.15 : isPitch ? 1.25 : 1.55;
        cloned.envMapIntensity = 0.18;
        cloned.needsUpdate = true;
        return cloned;
      }
      return m;
    };

    if (Array.isArray(obj.material)) {
      obj.material = obj.material.map(applyMat);
    } else {
      obj.material = applyMat(obj.material);
    }
  });

  scene.add(stadiumGltf.scene);

  // Extract & prepare clickable Block overlay meshes
  const blockMeshes = [];
  const blockMeshById = new Map();
  const blockGroup = blocksGltf.scene;
  blockGroup.traverse((obj) => {
    if (!obj.isMesh) return;
    const match = obj.name.match(/^Block_(.+)$/);
    if (!match) return;
    const blockId = match[1];
    const blockMeta = blockById.get(blockId);
    const isVip = blockMeta?.category?.includes("VIP");

    obj.material = new THREE.MeshStandardMaterial({
      color: isVip ? 0xf59e0b : 0xda291c,
      emissive: isVip ? 0x78350f : 0x450a0a,
      emissiveIntensity: 0.45,
      roughness: 0.4,
      transparent: true,
      opacity: 0.36,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    obj.userData.blockId = blockId;
    obj.userData.baseColor = isVip ? 0xf59e0b : 0xda291c;
    obj.userData.baseEmissive = isVip ? 0x78350f : 0x450a0a;
    blockMeshes.push(obj);
    blockMeshById.set(blockId, obj);
  });
  scene.add(blockGroup);

  // Merge Colosseum Standard & VIP Seat Prototypes into InstancedMesh layer packs
  setProgress(82, "Building 22,160-seat red stadium bowl...");
  function buildSeatPartLayers(gltfScene) {
    const layers = [];
    const bucket = { shell: [], badge: [], frame: [] };
    gltfScene.updateMatrixWorld(true);
    gltfScene.traverse((n) => {
      if (!n.isMesh) return;
      let g = n.geometry.clone();
      g.applyMatrix4(n.matrixWorld);
      if (g.index) g = g.toNonIndexed();
      for (const attr of Object.keys(g.attributes)) {
        if (attr !== "position" && attr !== "normal") g.deleteAttribute(attr);
      }
      if (n.name.includes("Frame")) bucket.frame.push(g);
      else if (n.name.includes("NumberDisc")) bucket.badge.push(g);
      else bucket.shell.push(g);
    });
    if (bucket.shell.length > 0) {
      layers.push({
        key: "shell",
        geometry: mergeGeometries(bucket.shell, false),
        material: new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.36, metalness: 0.06 }),
        isRaycast: true,
      });
    }
    if (bucket.badge.length > 0) {
      layers.push({
        key: "badge",
        geometry: mergeGeometries(bucket.badge, false),
        material: new THREE.MeshStandardMaterial({ color: 0xf1f5f9, roughness: 0.35, metalness: 0.08 }),
        isRaycast: false,
      });
    }
    if (bucket.frame.length > 0) {
      layers.push({
        key: "frame",
        geometry: mergeGeometries(bucket.frame, false),
        material: new THREE.MeshStandardMaterial({ color: 0x16191f, roughness: 0.38, metalness: 0.78 }),
        isRaycast: false,
      });
    }
    return layers;
  }

  const stdSeatParts = buildSeatPartLayers(seatGltf.scene);
  const vipSeatParts = buildSeatPartLayers(seatVipGltf.scene);

  // Full-Stadium Overview Red Bowl InstancedMesh (low-poly proxy for all ~22k seats + white lettering)
  const proxyPan = new THREE.BoxGeometry(0.42, 0.055, 0.34);
  proxyPan.translate(0, 0.44, 0.02);
  const proxyBack = new THREE.BoxGeometry(0.42, 0.38, 0.055);
  proxyBack.rotateX(THREE.MathUtils.degToRad(10));
  proxyBack.translate(0, 0.62, -0.17);
  const overviewSeatGeo = mergeGeometries([proxyPan, proxyBack], false);
  const overviewSeatMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.42, metalness: 0.05 });

  const overviewBowlMesh = new THREE.InstancedMesh(overviewSeatGeo, overviewSeatMat, Math.max(1, totalSeatsCount));
  overviewBowlMesh.name = "OT_OverviewRedBowl";
  overviewBowlMesh.castShadow = false;
  overviewBowlMesh.receiveShadow = true;

  const overviewBlockSlices = new Map(); // blockId -> { start, count }
  const overviewSeatMatrices = new Array(totalSeatsCount);
  const dummy = new THREE.Object3D();
  const hiddenMat = new THREE.Matrix4().makeScale(0, 0, 0);

  let ovCursor = 0;
  for (const b of manifest.blocks) {
    const start = ovCursor;
    const seats = b.seats || [];
    for (let i = 0; i < seats.length; i++) {
      const s = seats[i];
      dummy.position.set(s.x, s.z, -s.y);
      dummy.rotation.set(0, THREE.MathUtils.degToRad(s.yaw), 0);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      overviewSeatMatrices[ovCursor] = dummy.matrix.clone();
      overviewBowlMesh.setMatrixAt(ovCursor, overviewSeatMatrices[ovCursor]);

      const irr = THREE.MathUtils.clamp(s.irr ?? 0.85, 0.45, 1.15);
      const shade = 0.44 + 0.66 * irr;
      const baseC = s.wt === 1 ? COLOR_WHITE_LETTER : (s.st === "vip" ? COLOR_VIP : COLOR_AVAIL);
      _seatColorScratch.copy(baseC).multiplyScalar(shade);
      overviewBowlMesh.setColorAt(ovCursor, _seatColorScratch);
      ovCursor++;
    }
    overviewBlockSlices.set(b.id, { start, count: seats.length });
  }
  overviewBowlMesh.instanceMatrix.needsUpdate = true;
  if (overviewBowlMesh.instanceColor) overviewBowlMesh.instanceColor.needsUpdate = true;
  overviewBowlMesh.computeBoundingSphere();
  scene.add(overviewBowlMesh);

  let hiddenOverviewBlockId = null;
  function setHiddenOverviewBlock(blockId) {
    if (hiddenOverviewBlockId && overviewBlockSlices.has(hiddenOverviewBlockId)) {
      const prev = overviewBlockSlices.get(hiddenOverviewBlockId);
      for (let i = prev.start; i < prev.start + prev.count; i++) {
        overviewBowlMesh.setMatrixAt(i, overviewSeatMatrices[i]);
      }
    }
    hiddenOverviewBlockId = blockId;
    if (blockId && overviewBlockSlices.has(blockId)) {
      const cur = overviewBlockSlices.get(blockId);
      for (let i = cur.start; i < cur.start + cur.count; i++) {
        overviewBowlMesh.setMatrixAt(i, hiddenMat);
      }
    }
    overviewBowlMesh.instanceMatrix.needsUpdate = true;
  }

  // Active Block InstancedMesh state
  let activeBlock = null;
  let activeBlockSeats = [];
  let activeSeatInstLayers = []; // { mesh, isRaycast }
  let activeSeatBaseMatrices = [];
  let hoveredBlockId = null;
  let hoveredSeatIdx = -1;
  const selectedSeats = new Map(); // seatId -> { seat, block }

  // UI References
  const stepBtn1 = document.getElementById("step-btn-1");
  const stepBtn2 = document.getElementById("step-btn-2");
  const stepBtn3 = document.getElementById("step-btn-3");
  const stepConn1 = document.getElementById("step-conn-1");
  const stepConn2 = document.getElementById("step-conn-2");
  const contextHint = document.getElementById("context-hint");
  const sideDrawer = document.getElementById("side-drawer");
  const btnToggleDrawer = document.getElementById("btn-toggle-drawer");
  const btnSeatZoom = document.getElementById("btn-seat-zoom");
  const seatZoomLabel = document.getElementById("seat-zoom-label");
  const seatGridEl = document.getElementById("block-seat-grid");
  const standPills = Array.from(document.querySelectorAll(".stand-pill"));
  const bookingAlert = document.getElementById("booking-alert");
  const bookingAlertDesc = document.getElementById("booking-alert-desc");
  const bookingAlertSeats = document.getElementById("booking-alert-seats");
  const btnCloseAlert = document.getElementById("btn-close-alert");
  const btnAlertOk = document.getElementById("btn-alert-ok");
  const btnBookSeats = document.getElementById("btn-book-seats");

  function formatTierLabel(tier) {
    if (!tier) return "";
    if (tier.includes("Lower")) return "Lower Tier";
    if (tier.includes("Middle")) return "Middle Tier";
    if (tier.includes("Upper")) return "Upper Tier";
    return tier;
  }

  let controller = null;
  let mapUI = null;

  function clearActiveSeatInstances() {
    for (const layer of activeSeatInstLayers) {
      scene.remove(layer.mesh);
      layer.mesh.dispose();
    }
    activeSeatInstLayers = [];
    activeSeatBaseMatrices = [];
    hoveredSeatIdx = -1;
  }

  function getSeatDisplayColor(seat, idx) {
    const irr = THREE.MathUtils.clamp(seat.irr ?? 0.85, 0.45, 1.15);
    if (idx === hoveredSeatIdx && seat.st !== "occupied") {
      return _seatColorScratch.copy(COLOR_HOVER).multiplyScalar(0.95 + 0.05 * irr);
    }
    if (selectedSeats.has(seat.id)) {
      return _seatColorScratch.copy(COLOR_SELECTED).multiplyScalar(0.88 + 0.12 * irr);
    }
    const shade = 0.50 + 0.58 * irr;
    if (seat.st === "occupied") return _seatColorScratch.copy(COLOR_OCCUPIED).multiplyScalar(shade);
    if (seat.wt === 1) return _seatColorScratch.copy(COLOR_WHITE_LETTER).multiplyScalar(shade);
    if (seat.st === "vip") return _seatColorScratch.copy(COLOR_VIP).multiplyScalar(shade);
    return _seatColorScratch.copy(COLOR_AVAIL).multiplyScalar(shade);
  }

  function refreshSeatInstanceColors() {
    const shellLayer = activeSeatInstLayers.find((l) => l.key === "shell");
    if (!shellLayer) return;
    for (let i = 0; i < activeBlockSeats.length; i++) {
      shellLayer.mesh.setColorAt(i, getSeatDisplayColor(activeBlockSeats[i], i));
    }
    if (shellLayer.mesh.instanceColor) shellLayer.mesh.instanceColor.needsUpdate = true;
  }

  function syncActivePovChairVisibility() {
    const povId = controller.mode === "seat" ? controller.activeSeat?.id : null;
    for (const layer of activeSeatInstLayers) {
      for (let i = 0; i < activeBlockSeats.length; i++) {
        const hide = povId && activeBlockSeats[i].id === povId;
        layer.mesh.setMatrixAt(i, hide ? hiddenMat : activeSeatBaseMatrices[i]);
      }
      layer.mesh.instanceMatrix.needsUpdate = true;
    }
  }

  function spawnBlockSeats3D(block) {
    clearActiveSeatInstances();
    activeBlockSeats = block.seats || [];
    const count = activeBlockSeats.length;
    if (count === 0) return;

    activeSeatBaseMatrices = new Array(count);
    for (let i = 0; i < count; i++) {
      const s = activeBlockSeats[i];
      dummy.position.set(s.x, s.z, -s.y);
      dummy.rotation.set(0, THREE.MathUtils.degToRad(s.yaw), 0);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      activeSeatBaseMatrices[i] = dummy.matrix.clone();
    }

    const partsToUse = block.is_vip || block.category?.includes("VIP") ? vipSeatParts : stdSeatParts;
    for (const part of partsToUse) {
      const inst = new THREE.InstancedMesh(part.geometry, part.material, count);
      inst.name = `BlockSeats_${block.id}_${part.key}`;
      inst.castShadow = true;
      inst.receiveShadow = true;
      for (let i = 0; i < count; i++) {
        inst.setMatrixAt(i, activeSeatBaseMatrices[i]);
        if (part.key === "shell") {
          inst.setColorAt(i, getSeatDisplayColor(activeBlockSeats[i], i));
        }
      }
      inst.instanceMatrix.needsUpdate = true;
      if (inst.instanceColor) inst.instanceColor.needsUpdate = true;
      inst.computeBoundingSphere();
      scene.add(inst);
      activeSeatInstLayers.push({ key: part.key, mesh: inst, isRaycast: part.isRaycast });
    }
    renderer.shadowMap.needsUpdate = true;
  }

  function syncBlockOverlaysVisibility() {
    const inOverview = controller.mode === "overview";
    for (const [bId, mesh] of blockMeshById.entries()) {
      // Hide active block overlay in Stage 2 so the 3D chairs sit cleanly on concrete risers
      if (!inOverview && activeBlock && bId === activeBlock.id) {
        mesh.visible = false;
      } else {
        mesh.visible = true;
        const isHovered = bId === hoveredBlockId;
        mesh.material.opacity = inOverview ? (isHovered ? 0.58 : 0.13) : 0.08;
        mesh.material.emissiveIntensity = isHovered ? 1.15 : 0.25;
      }
    }
  }

  function syncStandPills(standId) {
    standPills.forEach((p) => p.classList.toggle("active", p.dataset.stand === standId));
  }

  function enterOverview(standObj = null) {
    activeBlock = null;
    clearActiveSeatInstances();
    setHiddenOverviewBlock(null);
    renderer.shadowMap.needsUpdate = true;
    controller.focusOverview(standObj);
    mapUI.showOverview(null);
    mapUI.setActivePovSeat(null);
    syncStandPills(standObj ? standObj.id : "ALL");
    mapUI.setStandFilter(standObj ? standObj.id : "ALL");
    syncBlockOverlaysVisibility();
  }

  function enterBlock(block) {
    if (!block) return;
    activeBlock = block;
    setHiddenOverviewBlock(block.id);
    spawnBlockSeats3D(block);
    controller.focusBlock(block);
    mapUI.showBlockDetail(block);
    mapUI.setActivePovSeat(null);
    syncStandPills(block.stand_id);
    mapUI.setStandFilter(block.stand_id);
    syncBlockOverlaysVisibility();
  }

  function enterSeatPov(seat, block = activeBlock) {
    if (!seat) return;
    if (block && (!activeBlock || activeBlock.id !== block.id)) {
      activeBlock = block;
      setHiddenOverviewBlock(block.id);
      spawnBlockSeats3D(block);
      mapUI.showBlockDetail(block);
    }
    controller.sitInSeat(seat);
    mapUI.setActivePovSeat(seat.id);
    syncBlockOverlaysVisibility();
    syncActivePovChairVisibility();
  }

  function toggleSeatSelection(seat, block = activeBlock) {
    if (!seat || seat.st === "occupied" || !block) return;
    if (selectedSeats.has(seat.id)) {
      selectedSeats.delete(seat.id);
    } else {
      selectedSeats.set(seat.id, { seat, block });
    }
    bookingAlert.hidden = true;
    mapUI.syncSelectedSeats(selectedSeats);
    refreshSeatInstanceColors();
  }

  function updateUIState() {
    const m = controller.mode;
    const stepNum = m === "overview" ? 1 : m === "block" ? 2 : 3;

    stepBtn1.classList.toggle("active", stepNum === 1);
    stepBtn1.classList.toggle("done", stepNum > 1);
    stepBtn1.setAttribute("aria-current", stepNum === 1 ? "step" : "false");

    stepBtn2.classList.toggle("active", stepNum === 2);
    stepBtn2.classList.toggle("done", stepNum > 2);
    stepBtn2.disabled = !activeBlock;
    stepBtn2.setAttribute("aria-current", stepNum === 2 ? "step" : "false");

    stepBtn3.classList.toggle("active", stepNum === 3);
    stepBtn3.disabled = !activeBlock;
    stepBtn3.setAttribute("aria-current", stepNum === 3 ? "step" : "false");

    stepConn1.classList.toggle("filled", stepNum >= 2);
    stepConn2.classList.toggle("filled", stepNum >= 3);

    if (m === "overview") {
      contextHint.textContent = "Click any section on the stadium or map";
    } else if (m === "block" && activeBlock) {
      contextHint.textContent = `Section ${activeBlock.id} · ${activeBlock.stand_name} · Click seats to select`;
    } else if (m === "seat" && controller.activeSeat && activeBlock) {
      const s = controller.activeSeat;
      contextHint.textContent = `Viewing from Section ${activeBlock.id} · Row ${s.r}, Seat ${s.n} · Drag to look around`;
    }
  }

  controller = new StadiumCameraController(camera, canvas, {
    onModeChange: () => {
      syncBlockOverlaysVisibility();
      syncActivePovChairVisibility();
      updateUIState();
    },
  });

  mapUI = new StadiumMapUI({
    svgEl: document.getElementById("stadium-map-svg"),
    tooltipEl: document.getElementById("map-tooltip"),
    stageMapWrap: document.getElementById("stage-map-wrap"),
    stageBlockWrap: document.getElementById("stage-block-wrap"),
    blockMetaCard: document.getElementById("block-meta-card"),
    seatGridEl,
    legendBlocksEl: document.getElementById("legend-blocks"),
    legendSeatsEl: document.getElementById("legend-seats"),
    drawerSubtitleEl: document.getElementById("drawer-subtitle"),
    drawerTitleEl: document.getElementById("drawer-title"),
    trayCountEl: document.getElementById("tray-count"),
    trayListEl: document.getElementById("tray-list"),
    trayTotalEl: document.getElementById("tray-total-price"),
    btnClearSeats: document.getElementById("btn-clear-seats"),
    btnBookSeats,
    onSelectBlock: (block) => enterBlock(block),
    onToggleSeat: (seat, block) => toggleSeatSelection(seat, block),
    onPreviewSeatPov: (seat, block) => enterSeatPov(seat, block),
  });

  mapUI.setBlocks(manifest.blocks);
  mapUI.showOverview(null);
  updateUIState();

  // Unified Stepper & Control Bindings
  stepBtn1.addEventListener("click", () => enterOverview(null));
  stepBtn2.addEventListener("click", () => {
    if (activeBlock) enterBlock(activeBlock);
  });
  stepBtn3.addEventListener("click", () => {
    const firstSel = Array.from(selectedSeats.values()).find((x) => x.block.id === activeBlock?.id);
    if (firstSel) {
      enterSeatPov(firstSel.seat, firstSel.block);
      return;
    }
    if (activeBlock && activeBlock.seats.length > 0) {
      const midIdx = Math.floor(activeBlock.seats.length * 0.45);
      enterSeatPov(activeBlock.seats[midIdx], activeBlock);
    }
  });

  btnToggleDrawer.addEventListener("click", () => {
    const collapsed = sideDrawer.classList.toggle("collapsed");
    btnToggleDrawer.setAttribute("aria-expanded", String(!collapsed));
    btnToggleDrawer.setAttribute(
      "aria-label",
      collapsed ? "Expand seat selection panel" : "Collapse seat selection panel"
    );
  });

  btnSeatZoom.addEventListener("click", () => {
    const isLarge = seatGridEl.classList.toggle("grid-large");
    btnSeatZoom.setAttribute("aria-pressed", String(isLarge));
    seatZoomLabel.textContent = isLarge ? "Fit" : "Larger";
  });

  standPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      standPills.forEach((p) => p.classList.toggle("active", p === pill));
      const sid = pill.dataset.stand;
      mapUI.setStandFilter(sid);
      if (sid === "ALL") {
        enterOverview(null);
      } else {
        enterOverview(standById.get(sid) || null);
      }
    });
  });

  document.getElementById("btn-clear-seats").addEventListener("click", () => {
    selectedSeats.clear();
    bookingAlert.hidden = true;
    mapUI.syncSelectedSeats(selectedSeats);
    refreshSeatInstanceColors();
  });

  let alertAutoHideTimer = null;
  const hideBookingAlert = () => {
    bookingAlert.hidden = true;
    if (alertAutoHideTimer) {
      clearTimeout(alertAutoHideTimer);
      alertAutoHideTimer = null;
    }
  };

  const showBookingAlert = () => {
    const items = Array.from(selectedSeats.values());
    if (items.length === 0) return;
    let total = 0;
    for (const { block } of items) total += block.price_gbp;

    const unit = items.length === 1 ? "ticket" : "tickets";
    bookingAlertDesc.textContent = `This is a booking simulation — ${items.length} ${unit} (£${total.toLocaleString()}) shown below for preview only, with no real reservation or payment processed.`;

    bookingAlertSeats.innerHTML = "";
    const maxChips = 6;
    for (const { seat, block } of items.slice(0, maxChips)) {
      const chip = document.createElement("span");
      chip.className = "alert-seat-chip";
      chip.textContent = `${block.id} · Row ${seat.r}-${seat.n}`;
      bookingAlertSeats.appendChild(chip);
    }
    if (items.length > maxChips) {
      const moreChip = document.createElement("span");
      moreChip.className = "alert-seat-chip";
      moreChip.textContent = `+${items.length - maxChips} more`;
      bookingAlertSeats.appendChild(moreChip);
    }

    bookingAlert.hidden = false;
    if (alertAutoHideTimer) clearTimeout(alertAutoHideTimer);
    alertAutoHideTimer = setTimeout(hideBookingAlert, 9000);
  };

  btnBookSeats.addEventListener("click", showBookingAlert);
  btnCloseAlert.addEventListener("click", hideBookingAlert);
  btnAlertOk.addEventListener("click", hideBookingAlert);
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !bookingAlert.hidden) hideBookingAlert();
  });

  // ============================================================================
  // 3D RAYCAST PICKING (Stage 1: Blocks -> Stage 2: InstancedMesh Seats)
  // ============================================================================
  const raycaster = new THREE.Raycaster();
  const pointerNdc = new THREE.Vector2();

  function updateRayFromEvent(e) {
    const rect = canvas.getBoundingClientRect();
    pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointerNdc, camera);
  }

  canvas.addEventListener("pointermove", (e) => {
    if (controller._dragging) {
      hoverPill.hidden = true;
      return;
    }
    updateRayFromEvent(e);

    if (controller.mode === "overview") {
      const hits = raycaster.intersectObjects(blockMeshes, false);
      const nextBlockId = hits.length > 0 ? hits[0].object.userData.blockId : null;
      if (nextBlockId !== hoveredBlockId) {
        hoveredBlockId = nextBlockId;
        syncBlockOverlaysVisibility();
      }
      if (nextBlockId) {
        const b = blockById.get(nextBlockId);
        hoverPill.innerHTML = `<strong>Section ${b.id}</strong> · ${b.stand_name}<br>${formatTierLabel(b.tier)} · ${b.available_seats} left · <strong>£${b.price_gbp}</strong>`;
        hoverPill.style.left = `${e.clientX}px`;
        hoverPill.style.top = `${e.clientY}px`;
        hoverPill.hidden = false;
        canvas.classList.add("pick-hover");
      } else {
        hoverPill.hidden = true;
        canvas.classList.remove("pick-hover");
      }
      return;
    }

    if (controller.mode === "block" && activeSeatInstLayers.length > 0) {
      const rayTargets = activeSeatInstLayers.filter((l) => l.isRaycast).map((l) => l.mesh);
      const hits = raycaster.intersectObjects(rayTargets, false);
      const nextIdx = hits.length > 0 && hits[0].instanceId !== undefined ? hits[0].instanceId : -1;
      if (nextIdx !== hoveredSeatIdx) {
        hoveredSeatIdx = nextIdx;
        refreshSeatInstanceColors();
      }
      if (nextIdx >= 0 && activeBlockSeats[nextIdx]) {
        const s = activeBlockSeats[nextIdx];
        const statusTxt =
          s.st === "occupied"
            ? "Unavailable"
            : selectedSeats.has(s.id)
              ? "Selected · Click to remove"
              : s.st === "vip"
                ? `VIP · £${activeBlock.price_gbp} · Click to select`
                : `Available · £${activeBlock.price_gbp} · Click to select`;
        hoverPill.innerHTML = `<strong>Section ${activeBlock.id} · Row ${s.r} · Seat ${s.n}</strong><br>${statusTxt}`;
        hoverPill.style.left = `${e.clientX}px`;
        hoverPill.style.top = `${e.clientY}px`;
        hoverPill.hidden = false;
        canvas.classList.add("pick-hover");
      } else {
        hoverPill.hidden = true;
        canvas.classList.remove("pick-hover");
      }
      return;
    }

    hoverPill.hidden = true;
    canvas.classList.remove("pick-hover");
  });

  canvas.addEventListener("pointerleave", () => {
    hoverPill.hidden = true;
    if (hoveredBlockId) {
      hoveredBlockId = null;
      syncBlockOverlaysVisibility();
    }
    if (hoveredSeatIdx >= 0) {
      hoveredSeatIdx = -1;
      refreshSeatInstanceColors();
    }
  });

  canvas.addEventListener("click", (e) => {
    if (controller.wasDragGesture) return;
    updateRayFromEvent(e);

    if (controller.mode === "overview") {
      const hits = raycaster.intersectObjects(blockMeshes, false);
      if (hits.length > 0) {
        const b = blockById.get(hits[0].object.userData.blockId);
        if (b) {
          hoverPill.hidden = true;
          enterBlock(b);
        }
      }
    } else if (controller.mode === "block" && activeSeatInstLayers.length > 0) {
      const rayTargets = activeSeatInstLayers.filter((l) => l.isRaycast).map((l) => l.mesh);
      const hits = raycaster.intersectObjects(rayTargets, false);
      if (hits.length > 0 && hits[0].instanceId !== undefined) {
        const seat = activeBlockSeats[hits[0].instanceId];
        if (seat && seat.st !== "occupied") {
          toggleSeatSelection(seat, activeBlock);
        }
      }
    }
  });

  window.addEventListener("resize", () => {
    camera.aspect = window.innerWidth / Math.max(1, window.innerHeight);
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight, false);
    composer.setSize(window.innerWidth, window.innerHeight);
  });

  // Render first frame & dismiss loading curtain
  setProgress(100, "Ready");
  composer.render();
  setTimeout(() => {
    curtain.classList.add("hidden");
  }, 180);

  let lastTime = performance.now();
  function animate(now) {
    requestAnimationFrame(animate);
    const dt = (now - lastTime) * 0.001;
    lastTime = now;
    controller.update(dt);
    composer.render();
  }
  requestAnimationFrame(animate);
}

main().catch((err) => {
  console.error("[OldTraffordUI] Init error:", err);
  const statusEl = document.getElementById("loading-status");
  if (statusEl) statusEl.textContent = `Initialization error: ${err.message}`;
});
