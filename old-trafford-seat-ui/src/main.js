import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { StadiumCameraController } from "./stadium_controller.js";
import { StadiumMapUI } from "./stadium_map_ui.js";

const COLOR_AVAIL = new THREE.Color(0x22c55e);
const COLOR_VIP = new THREE.Color(0xf59e0b);
const COLOR_OCCUPIED = new THREE.Color(0x2f3540);
const COLOR_SELECTED = new THREE.Color(0x38bdf8);
const COLOR_HOVER = new THREE.Color(0xe0f2fe);
const _seatColorScratch = new THREE.Color();

function buildStadiumPMREM(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envScene = new THREE.Scene();
  envScene.add(new THREE.HemisphereLight(0x88bef0, 0x4c5842, 2.0));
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
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(window.innerWidth, window.innerHeight, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = 0.98;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x90bee6);
  scene.fog = new THREE.FogExp2(0xa5cbe8, 0.0011);

  const camera = new THREE.PerspectiveCamera(45, window.innerWidth / Math.max(1, window.innerHeight), 0.25, 650);

  // Lighting: Afternoon Daylight Rig matched to Cycles baked lightmaps
  const hemiLight = new THREE.HemisphereLight(0xb2d6ff, 0x3b4a35, 0.85);
  scene.add(hemiLight);

  const keySun = new THREE.DirectionalLight(0xfff5e2, 2.35);
  keySun.position.set(-60, 95, 75);
  keySun.castShadow = true;
  keySun.shadow.mapSize.set(2048, 2048);
  keySun.shadow.camera.near = 15;
  keySun.shadow.camera.far = 260;
  keySun.shadow.camera.left = -98;
  keySun.shadow.camera.right = 98;
  keySun.shadow.camera.top = 90;
  keySun.shadow.camera.bottom = -90;
  keySun.shadow.bias = -0.0004;
  keySun.shadow.normalBias = 0.04;
  scene.add(keySun);

  const fillLight = new THREE.DirectionalLight(0xd4e6ff, 0.55);
  fillLight.position.set(70, 55, -60);
  scene.add(fillLight);

  const envTex = buildStadiumPMREM(renderer);
  scene.environment = envTex;

  setProgress(25, "Loading 46 seating blocks & 7,650 seats...");
  const manifestRes = await fetch("/data/stadium_manifest.json");
  const manifest = await manifestRes.json();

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

  setProgress(52, "Loading Old Trafford 3D stadium, PBR textures & lightmaps...");
  const [stadiumGltf, blocksGltf, seatGltf, lmRisers, lmPitch] = await Promise.all([
    loader.loadAsync("/assets/old_trafford_stadium.glb"),
    loader.loadAsync("/assets/old_trafford_blocks.glb"),
    loader.loadAsync("/assets/stadium_seat.glb"),
    texLoader.loadAsync("/assets/lightmaps/lm_risers.jpg").then(prepLightmapTex),
    texLoader.loadAsync("/assets/lightmaps/lm_pitch.jpg").then(prepLightmapTex),
  ]);

  // Apply Cycles-baked UV1 lightmaps to concrete risers & pitch without cross-mesh contamination
  stadiumGltf.scene.traverse((obj) => {
    if (!obj.isMesh) return;
    const isRisers = obj.name.includes("OT_Risers_Baked") || obj.parent?.name?.includes("OT_Risers_Baked");
    const isPitch = obj.name.includes("OT_Pitch_Baked") || obj.parent?.name?.includes("OT_Pitch_Baked");
    const hasUv1 = Boolean(obj.geometry?.attributes?.uv1);

    obj.castShadow = !isPitch;
    obj.receiveShadow = true;

    const applyMat = (m) => {
      if (!m) return m;
      m.envMapIntensity = isRisers || isPitch ? 0.35 : 0.6;
      if ((isRisers || isPitch) && hasUv1) {
        const cloned = m.clone();
        cloned.lightMap = isRisers ? lmRisers : lmPitch;
        cloned.lightMapIntensity = isRisers ? 1.2 : 1.05;
        cloned.envMapIntensity = 0.32;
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

  // Merge seat prototype parts by material into clean InstancedMesh layers
  setProgress(82, "Building 3D InstancedMesh seat rig...");
  const seatParts = [];
  const partGeoms = { shell: [], frame: [] };
  seatGltf.scene.updateMatrixWorld(true);
  seatGltf.scene.traverse((n) => {
    if (!n.isMesh) return;
    let g = n.geometry.clone();
    g.applyMatrix4(n.matrixWorld);
    if (g.index) g = g.toNonIndexed();
    // Strip extra attributes beyond position/normal so mergeGeometries never fails on UV mismatch
    for (const attr of Object.keys(g.attributes)) {
      if (attr !== "position" && attr !== "normal") g.deleteAttribute(attr);
    }
    if (n.name.includes("Frame")) partGeoms.frame.push(g);
    else partGeoms.shell.push(g);
  });

  if (partGeoms.shell.length > 0) {
    const mergedShell = mergeGeometries(partGeoms.shell, false);
    seatParts.push({
      key: "shell",
      geometry: mergedShell,
      material: new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.42, metalness: 0.05 }),
      isRaycast: true,
    });
  }
  if (partGeoms.frame.length > 0) {
    const mergedFrame = mergeGeometries(partGeoms.frame, false);
    seatParts.push({
      key: "frame",
      geometry: mergedFrame,
      material: new THREE.MeshStandardMaterial({ color: 0x1e222a, roughness: 0.38, metalness: 0.78 }),
      isRaycast: false,
    });
  }

  // Active Block InstancedMesh state
  let activeBlock = null;
  let activeBlockSeats = [];
  let activeSeatInstLayers = []; // { mesh, isRaycast }
  let activeSeatBaseMatrices = [];
  let hoveredBlockId = null;
  let hoveredSeatIdx = -1;
  const selectedSeats = new Map(); // seatId -> { seat, block }

  const dummy = new THREE.Object3D();
  const hiddenMat = new THREE.Matrix4().makeScale(0, 0, 0);

  // UI References
  const btnBackOverview = document.getElementById("btn-back-overview");
  const btnBackBlock = document.getElementById("btn-back-block");
  const breadcrumbLabel = document.getElementById("breadcrumb-label");
  const btnModeOverview = document.getElementById("btn-mode-overview");
  const btnModeBlock = document.getElementById("btn-mode-block");
  const btnModePov = document.getElementById("btn-mode-pov");
  const hudTelemetry = document.getElementById("hud-telemetry");
  const sideDrawer = document.getElementById("side-drawer");
  const btnToggleDrawer = document.getElementById("btn-toggle-drawer");
  const standPills = Array.from(document.querySelectorAll(".stand-pill"));
  const uiModal = document.getElementById("ui-modal");
  const modalSeatsBody = document.getElementById("modal-seats-body");
  const modalTotal = document.getElementById("modal-total");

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
    const irr = THREE.MathUtils.clamp(seat.irr ?? 0.9, 0.45, 1.2);
    if (idx === hoveredSeatIdx && seat.st !== "occupied") {
      return _seatColorScratch.copy(COLOR_HOVER).multiplyScalar(0.92 + 0.08 * irr);
    }
    if (selectedSeats.has(seat.id)) {
      return _seatColorScratch.copy(COLOR_SELECTED).multiplyScalar(0.86 + 0.14 * irr);
    }
    const shade = 0.56 + 0.52 * irr;
    if (seat.st === "occupied") return _seatColorScratch.copy(COLOR_OCCUPIED).multiplyScalar(shade);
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

    for (const part of seatParts) {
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
        mesh.material.opacity = inOverview ? (isHovered ? 0.72 : 0.36) : 0.14;
        mesh.material.emissiveIntensity = isHovered ? 1.1 : 0.4;
      }
    }
  }

  function syncStandPills(standId) {
    standPills.forEach((p) => p.classList.toggle("active", p.dataset.stand === standId));
  }

  function enterOverview(standObj = null) {
    activeBlock = null;
    clearActiveSeatInstances();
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
    mapUI.syncSelectedSeats(selectedSeats);
    refreshSeatInstanceColors();
  }

  function updateUIState() {
    const m = controller.mode;
    btnModeOverview.classList.toggle("active", m === "overview");
    btnModeBlock.classList.toggle("active", m === "block");
    btnModePov.classList.toggle("active", m === "seat");

    btnModeBlock.disabled = !activeBlock;
    btnModePov.disabled = !activeBlock;

    btnBackOverview.hidden = m === "overview";
    btnBackBlock.hidden = m !== "seat";

    if (m === "overview") {
      breadcrumbLabel.textContent = "Step 1: Select a section (Block) in 3D or on the map";
      hudTelemetry.textContent = "7,650 seats · 46 blocks";
    } else if (m === "block" && activeBlock) {
      breadcrumbLabel.textContent = `Step 2: ${activeBlock.stand_name} · Block ${activeBlock.id} (£${activeBlock.price_gbp})`;
      hudTelemetry.textContent = `${activeBlock.id} · ${activeBlock.available_seats}/${activeBlock.total_seats} open`;
    } else if (m === "seat" && controller.activeSeat && activeBlock) {
      const s = controller.activeSeat;
      const dist = Math.hypot(s.x, s.y).toFixed(1);
      breadcrumbLabel.textContent = `Seat POV: ${activeBlock.id} · Row ${s.r} · Seat ${s.n}`;
      hudTelemetry.textContent = `${dist}m to pitch center · Drag to look around`;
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
    seatGridEl: document.getElementById("block-seat-grid"),
    legendBlocksEl: document.getElementById("legend-blocks"),
    legendSeatsEl: document.getElementById("legend-seats"),
    drawerBadgeEl: document.getElementById("drawer-step-badge"),
    drawerTitleEl: document.getElementById("drawer-title"),
    trayCountEl: document.getElementById("tray-count"),
    trayListEl: document.getElementById("tray-list"),
    trayTotalEl: document.getElementById("tray-total-price"),
    btnClearSeats: document.getElementById("btn-clear-seats"),
    btnPreviewUi: document.getElementById("btn-preview-ui"),
    onSelectBlock: (block) => enterBlock(block),
    onToggleSeat: (seat, block) => toggleSeatSelection(seat, block),
    onPreviewSeatPov: (seat, block) => enterSeatPov(seat, block),
  });

  mapUI.setBlocks(manifest.blocks);
  mapUI.showOverview(null);
  updateUIState();

  // Button bindings
  btnBackOverview.addEventListener("click", () => enterOverview(null));
  btnBackBlock.addEventListener("click", () => {
    if (activeBlock) enterBlock(activeBlock);
  });
  btnModeOverview.addEventListener("click", () => enterOverview(null));
  btnModeBlock.addEventListener("click", () => {
    if (activeBlock) enterBlock(activeBlock);
  });
  btnModePov.addEventListener("click", () => {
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
    btnToggleDrawer.textContent = collapsed ? "+" : "−";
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
    mapUI.syncSelectedSeats(selectedSeats);
    refreshSeatInstanceColors();
  });

  const openModal = () => {
    const items = Array.from(selectedSeats.values());
    let total = 0;
    modalSeatsBody.innerHTML = "";
    for (const { seat, block } of items) {
      total += block.price_gbp;
      const el = document.createElement("div");
      el.className = "tray-item";
      el.innerHTML = `<span><strong>${block.stand_name}</strong> · ${block.id} · Row ${seat.r}-${seat.n}</span><strong>&pound;${block.price_gbp}</strong>`;
      modalSeatsBody.appendChild(el);
    }
    modalTotal.innerHTML = `Mock Subtotal (UI): &pound;${total.toLocaleString()}`;
    uiModal.hidden = false;
  };
  document.getElementById("btn-preview-ui").addEventListener("click", openModal);
  document.getElementById("btn-close-modal").addEventListener("click", () => { uiModal.hidden = true; });
  document.getElementById("btn-modal-ok").addEventListener("click", () => { uiModal.hidden = true; });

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
        hoverPill.innerHTML = `<strong>${b.id}</strong> · ${b.stand_name} (${b.tier})<br>${b.available_seats}/${b.total_seats} open · £${b.price_gbp}`;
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
        const statusTxt = s.st === "occupied" ? "Occupied" : s.st === "vip" ? `VIP · £${activeBlock.price_gbp}` : `Available · £${activeBlock.price_gbp}`;
        hoverPill.innerHTML = `<strong>${activeBlock.id} · Row ${s.r} · Seat ${s.n}</strong><br>${statusTxt} (Click to select)`;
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
  });

  // Render first frame & dismiss loading curtain
  setProgress(100, "Ready");
  renderer.render(scene, camera);
  setTimeout(() => {
    curtain.classList.add("hidden");
  }, 180);

  let lastTime = performance.now();
  function animate(now) {
    requestAnimationFrame(animate);
    const dt = (now - lastTime) * 0.001;
    lastTime = now;
    controller.update(dt);
    renderer.render(scene, camera);
  }
  requestAnimationFrame(animate);
}

main().catch((err) => {
  console.error("[OldTraffordUI] Init error:", err);
  const statusEl = document.getElementById("loading-status");
  if (statusEl) statusEl.textContent = `Initialization error: ${err.message}`;
});
