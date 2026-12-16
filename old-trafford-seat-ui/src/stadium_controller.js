import * as THREE from "three";

const DEG2RAD = Math.PI / 180;
const RAD2DEG = 180 / Math.PI;

export function blenderToThree(bx, by, bz, out = new THREE.Vector3()) {
  return out.set(bx, bz, -by);
}

export class StadiumCameraController {
  constructor(camera, domElement, options = {}) {
    this.camera = camera;
    this.domElement = domElement;
    this.onModeChange = options.onModeChange || (() => {});
    this.onPovExit = options.onPovExit || (() => {});

    this.mode = "overview"; // "overview" | "block" | "seat"

    // Spherical orbit state (used in overview & block)
    this.target = new THREE.Vector3(0, 6, 0);
    this.radius = 152;
    this.minRadius = 24;
    this.maxRadius = 240;
    this.theta = -0.68; // azimuth
    this.phi = 1.02;    // polar from +Y

    // Seat POV state
    this.activeSeat = null;
    this._baseYawRad = 0;
    this._basePitchRad = 0;
    this.headYawDeg = 0;
    this.headPitchDeg = 0;

    // Glide animation state
    this._glide = false;
    this._glideElapsed = 0;
    this._glideDuration = 0.7;
    this._startPos = new THREE.Vector3();
    this._endPos = new THREE.Vector3();
    this._startQuat = new THREE.Quaternion();
    this._endQuat = new THREE.Quaternion();
    this._startTarget = new THREE.Vector3();
    this._endTarget = new THREE.Vector3();

    // Pointer interaction
    this._dragging = false;
    this._lastX = 0;
    this._lastY = 0;
    this._downX = 0;
    this._downY = 0;
    this.wasDragGesture = false;

    this._bindEvents();
    this._applyOrbitPose();
  }

  _bindEvents() {
    this.domElement.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      this._dragging = true;
      this._lastX = e.clientX;
      this._lastY = e.clientY;
      this._downX = e.clientX;
      this._downY = e.clientY;
      this.wasDragGesture = false;
    });

    window.addEventListener("pointermove", (e) => {
      if (!this._dragging) return;
      const dx = e.clientX - this._lastX;
      const dy = e.clientY - this._lastY;
      this._lastX = e.clientX;
      this._lastY = e.clientY;

      if (Math.hypot(e.clientX - this._downX, e.clientY - this._downY) > 5) {
        this.wasDragGesture = true;
      }

      if (this._glide) return;

      if (this.mode === "seat") {
        this.headYawDeg = THREE.MathUtils.clamp(this.headYawDeg - dx * 0.22, -135, 135);
        this.headPitchDeg = THREE.MathUtils.clamp(this.headPitchDeg - dy * 0.18, -55, 65);
        this._applySeatPose();
      } else {
        this.theta -= dx * 0.0055;
        this.phi = THREE.MathUtils.clamp(this.phi - dy * 0.0048, 0.22, 1.48);
        this._applyOrbitPose();
      }
    });

    window.addEventListener("pointerup", () => {
      this._dragging = false;
    });

    this.domElement.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        if (this.mode === "seat") {
          this.camera.fov = THREE.MathUtils.clamp(this.camera.fov + e.deltaY * 0.03, 28, 76);
          this.camera.updateProjectionMatrix();
          return;
        }
        const factor = 1 + Math.sign(e.deltaY) * 0.11;
        this.radius = THREE.MathUtils.clamp(this.radius * factor, this.minRadius, this.maxRadius);
        if (!this._glide) this._applyOrbitPose();
      },
      { passive: false }
    );
  }

  _applyOrbitPose() {
    const sinP = Math.sin(this.phi);
    const px = this.target.x + this.radius * sinP * Math.sin(this.theta);
    const py = Math.max(2.0, this.target.y + this.radius * Math.cos(this.phi));
    const pz = this.target.z + this.radius * sinP * Math.cos(this.theta);
    this.camera.position.set(px, py, pz);
    this.camera.lookAt(this.target);
    this.camera.updateMatrixWorld(true);
  }

  _applySeatPose() {
    if (!this.activeSeat) return;
    const euler = new THREE.Euler(
      this._basePitchRad + this.headPitchDeg * DEG2RAD,
      this._baseYawRad + this.headYawDeg * DEG2RAD,
      0,
      "YXZ"
    );
    this.camera.quaternion.setFromEuler(euler);
    this.camera.updateMatrixWorld(true);
  }

  _glideToOrbit(eyeThree, targetThree, duration = 0.72) {
    const offset = new THREE.Vector3().subVectors(eyeThree, targetThree);
    this.radius = THREE.MathUtils.clamp(offset.length(), this.minRadius, this.maxRadius);
    this.phi = THREE.MathUtils.clamp(Math.acos(THREE.MathUtils.clamp(offset.y / Math.max(0.01, this.radius), -1, 1)), 0.22, 1.48);
    this.theta = Math.atan2(offset.x, offset.z);

    this._startPos.copy(this.camera.position);
    this._startQuat.copy(this.camera.quaternion);
    this._startTarget.copy(this.target);

    this._endPos.copy(eyeThree);
    this._endTarget.copy(targetThree);

    const tmpCam = this.camera.clone();
    tmpCam.position.copy(eyeThree);
    tmpCam.lookAt(targetThree);
    this._endQuat.copy(tmpCam.quaternion);

    this.target.copy(targetThree);
    this._glide = true;
    this._glideElapsed = 0;
    this._glideDuration = duration;
  }

  focusOverview(stand = null) {
    this.mode = "overview";
    this.activeSeat = null;
    this.minRadius = 42;
    this.maxRadius = 240;
    this.camera.fov = 45;
    this.camera.updateProjectionMatrix();

    if (stand && stand.cam_eye && stand.cam_target) {
      const eye = blenderToThree(...stand.cam_eye);
      const tgt = blenderToThree(...stand.cam_target);
      this._glideToOrbit(eye, tgt, 0.75);
    } else {
      this._glideToOrbit(new THREE.Vector3(-92, 68, 92), new THREE.Vector3(0, 6, 0), 0.75);
    }
    this.onModeChange(this.mode);
  }

  focusBlock(block) {
    if (!block) return;
    this.mode = "block";
    this.activeSeat = null;
    this.minRadius = 10;
    this.maxRadius = 95;
    this.camera.fov = 45;
    this.camera.updateProjectionMatrix();

    const eye = blenderToThree(...block.cam_eye);
    const tgt = blenderToThree(...block.cam_target);
    this._glideToOrbit(eye, tgt, 0.68);
    this.onModeChange(this.mode);
  }

  sitInSeat(seat) {
    if (!seat) return;
    this.mode = "seat";
    this.activeSeat = seat;
    this.headYawDeg = 0;
    this.headPitchDeg = 0;
    this.camera.fov = 52;
    this.camera.updateProjectionMatrix();

    const eye = new THREE.Vector3(seat.x, seat.ze, -seat.y);
    const pitchLookTarget = new THREE.Vector3(0, 0.8, 0);

    const tmpCam = this.camera.clone();
    tmpCam.position.copy(eye);
    tmpCam.lookAt(pitchLookTarget);
    const baseEuler = new THREE.Euler().setFromQuaternion(tmpCam.quaternion, "YXZ");
    this._baseYawRad = baseEuler.y;
    this._basePitchRad = baseEuler.x;

    this._startPos.copy(this.camera.position);
    this._startQuat.copy(this.camera.quaternion);
    this._endPos.copy(eye);
    this._endQuat.copy(tmpCam.quaternion);

    this._glide = true;
    this._glideElapsed = 0;
    this._glideDuration = 0.72;
    this.onModeChange(this.mode);
  }

  update(dt) {
    if (!this._glide) return false;
    this._glideElapsed += Math.min(0.05, Math.max(0.0, dt));
    const rawT = Math.min(1, this._glideElapsed / this._glideDuration);
    const ease = 1 - Math.pow(1 - rawT, 4);

    this.camera.position.lerpVectors(this._startPos, this._endPos, ease);
    this.camera.quaternion.slerpQuaternions(this._startQuat, this._endQuat, ease);
    this.camera.updateMatrixWorld(true);

    if (rawT >= 1) {
      this._glide = false;
      if (this.mode === "seat") {
        this._applySeatPose();
      } else {
        this._applyOrbitPose();
      }
    }
    return true;
  }
}
