const SVG_NS = "http://www.w3.org/2000/svg";

function formatTierLabel(tier) {
  if (!tier) return "";
  if (tier.includes("Lower")) return "Lower Tier";
  if (tier.includes("Middle")) return "Middle Tier";
  if (tier.includes("Upper")) return "Upper Tier";
  return tier;
}

export class StadiumMapUI {
  constructor({
    svgEl,
    tooltipEl,
    stageMapWrap,
    stageBlockWrap,
    blockMetaCard,
    seatGridEl,
    legendBlocksEl,
    legendSeatsEl,
    drawerSubtitleEl,
    drawerTitleEl,
    trayCountEl,
    trayListEl,
    trayTotalEl,
    btnClearSeats,
    btnBookSeats,
    onSelectBlock,
    onToggleSeat,
    onPreviewSeatPov,
  }) {
    this.svgEl = svgEl;
    this.tooltipEl = tooltipEl;
    this.stageMapWrap = stageMapWrap;
    this.stageBlockWrap = stageBlockWrap;
    this.blockMetaCard = blockMetaCard;
    this.seatGridEl = seatGridEl;
    this.legendBlocksEl = legendBlocksEl;
    this.legendSeatsEl = legendSeatsEl;
    this.drawerSubtitleEl = drawerSubtitleEl;
    this.drawerTitleEl = drawerTitleEl;
    this.trayCountEl = trayCountEl;
    this.trayListEl = trayListEl;
    this.trayTotalEl = trayTotalEl;
    this.btnClearSeats = btnClearSeats;
    this.btnBookSeats = btnBookSeats;

    this.onSelectBlock = onSelectBlock;
    this.onToggleSeat = onToggleSeat;
    this.onPreviewSeatPov = onPreviewSeatPov;

    this.blocks = [];
    this.standFilter = "ALL";
    this.activeBlock = null;
    this.activePovSeatId = null;
    this.selectedSeats = new Map();
    this._polyByBlockId = new Map();
    this._cellBySeatId = new Map();
  }

  setBlocks(blocks) {
    this.blocks = blocks || [];
    this.renderStadiumSVG();
  }

  setStandFilter(standId) {
    this.standFilter = standId || "ALL";
    this._syncBlockStyles();
  }

  showOverview(activeBlock = null) {
    this.activeBlock = activeBlock;
    this.stageMapWrap.hidden = false;
    this.stageBlockWrap.hidden = true;
    this.legendBlocksEl.hidden = false;
    this.legendSeatsEl.hidden = true;
    this.drawerTitleEl.textContent = "Stadium Map";
    if (this.drawerSubtitleEl) {
      this.drawerSubtitleEl.textContent = "Select a stand section to view seats";
    }
    this._syncBlockStyles();
  }

  showBlockDetail(block) {
    this.activeBlock = block;
    this.stageMapWrap.hidden = true;
    this.stageBlockWrap.hidden = false;
    this.legendBlocksEl.hidden = true;
    this.legendSeatsEl.hidden = false;
    this.drawerTitleEl.textContent = `Section ${block.id}`;
    if (this.drawerSubtitleEl) {
      this.drawerSubtitleEl.textContent = `${block.stand_name} · ${formatTierLabel(block.tier)}`;
    }

    this.blockMetaCard.innerHTML = `
      <div>
        <div class="meta-cat">${block.category}</div>
        <div class="meta-avail"><strong>${block.available_seats}</strong> of ${block.total_seats} seats available</div>
      </div>
      <div class="meta-price-pill">
        <strong>&pound;${block.price_gbp}</strong>
        <span>per ticket</span>
      </div>
    `;

    this.renderBlockSeatGrid(block);
  }

  setActivePovSeat(seatId) {
    this.activePovSeatId = seatId;
    for (const [id, btn] of this._cellBySeatId.entries()) {
      btn.classList.toggle("pov-active", id === seatId);
    }
  }

  syncSelectedSeats(selectedMap) {
    this.selectedSeats = selectedMap;
    for (const [id, btn] of this._cellBySeatId.entries()) {
      btn.classList.toggle("selected", this.selectedSeats.has(id));
    }
    this._renderTray();
  }

  renderStadiumSVG() {
    while (this.svgEl.firstChild) this.svgEl.removeChild(this.svgEl.firstChild);
    this._polyByBlockId.clear();

    const gPitch = document.createElementNS(SVG_NS, "g");
    const pitchBg = document.createElementNS(SVG_NS, "rect");
    pitchBg.setAttribute("x", "-54");
    pitchBg.setAttribute("y", "-36");
    pitchBg.setAttribute("width", "108");
    pitchBg.setAttribute("height", "72");
    pitchBg.setAttribute("rx", "2");
    pitchBg.setAttribute("fill", "#165324");
    pitchBg.setAttribute("stroke", "rgba(255,255,255,0.45)");
    pitchBg.setAttribute("stroke-width", "0.7");
    gPitch.appendChild(pitchBg);

    const midLine = document.createElementNS(SVG_NS, "line");
    midLine.setAttribute("x1", "0");
    midLine.setAttribute("y1", "-36");
    midLine.setAttribute("x2", "0");
    midLine.setAttribute("y2", "36");
    midLine.setAttribute("stroke", "rgba(255,255,255,0.45)");
    midLine.setAttribute("stroke-width", "0.6");
    gPitch.appendChild(midLine);

    const circle = document.createElementNS(SVG_NS, "circle");
    circle.setAttribute("cx", "0");
    circle.setAttribute("cy", "0");
    circle.setAttribute("r", "9.15");
    circle.setAttribute("fill", "none");
    circle.setAttribute("stroke", "rgba(255,255,255,0.45)");
    circle.setAttribute("stroke-width", "0.6");
    gPitch.appendChild(circle);

    const pitchLbl = document.createElementNS(SVG_NS, "text");
    pitchLbl.setAttribute("x", "0");
    pitchLbl.setAttribute("y", "2");
    pitchLbl.setAttribute("text-anchor", "middle");
    pitchLbl.setAttribute("fill", "rgba(255,255,255,0.65)");
    pitchLbl.setAttribute("font-size", "6");
    pitchLbl.setAttribute("font-weight", "700");
    pitchLbl.setAttribute("letter-spacing", "1");
    pitchLbl.textContent = "OLD TRAFFORD";
    gPitch.appendChild(pitchLbl);
    this.svgEl.appendChild(gPitch);

    const labels = [
      { x: 0, y: -79, txt: "SIR ALEX FERGUSON STAND (NORTH)" },
      { x: 0, y: 65, txt: "SIR BOBBY CHARLTON STAND (SOUTH)" },
      { x: -89, y: 0, txt: "STRETFORD END", rot: -90 },
      { x: 89, y: 0, txt: "EAST STAND", rot: 90 },
    ];
    for (const l of labels) {
      const t = document.createElementNS(SVG_NS, "text");
      t.setAttribute("x", String(l.x));
      t.setAttribute("y", String(l.y));
      t.setAttribute("text-anchor", "middle");
      t.setAttribute("fill", "rgba(255,255,255,0.52)");
      t.setAttribute("font-size", "4.3");
      t.setAttribute("font-weight", "600");
      if (l.rot) t.setAttribute("transform", `rotate(${l.rot} ${l.x} ${l.y})`);
      t.textContent = l.txt;
      this.svgEl.appendChild(t);
    }

    const gBlocks = document.createElementNS(SVG_NS, "g");
    for (const block of this.blocks) {
      const poly = document.createElementNS(SVG_NS, "polygon");
      const pts = block.poly.map(([px, py]) => `${px},${-py}`).join(" ");
      poly.setAttribute("points", pts);
      poly.setAttribute("class", "block-poly");

      poly.addEventListener("pointerenter", (ev) => this._showMapTooltip(block, ev));
      poly.addEventListener("pointermove", (ev) => this._showMapTooltip(block, ev));
      poly.addEventListener("pointerleave", () => {
        this.tooltipEl.hidden = true;
      });
      poly.addEventListener("click", () => {
        this.tooltipEl.hidden = true;
        this.onSelectBlock(block);
      });

      gBlocks.appendChild(poly);
      this._polyByBlockId.set(block.id, poly);
    }
    this.svgEl.appendChild(gBlocks);
    this._syncBlockStyles();
  }

  _syncBlockStyles() {
    for (const block of this.blocks) {
      const poly = this._polyByBlockId.get(block.id);
      if (!poly) continue;
      const isVip = block.category.includes("VIP");
      const isActive = this.activeBlock?.id === block.id;
      const matchesStand = this.standFilter === "ALL" || block.stand_id === this.standFilter;

      let fill = isVip ? "rgba(245, 158, 11, 0.72)" : "rgba(218, 41, 28, 0.65)";
      if (isActive) fill = "rgba(56, 189, 248, 0.85)";
      poly.setAttribute("fill", fill);
      poly.setAttribute("stroke", isActive ? "#ffffff" : "rgba(255,255,255,0.35)");
      poly.setAttribute("stroke-width", isActive ? "0.9" : "0.4");
      poly.setAttribute("opacity", matchesStand ? "1" : "0.22");
    }
  }

  _showMapTooltip(block, ev) {
    const rect = this.stageMapWrap.getBoundingClientRect();
    this.tooltipEl.innerHTML = `<strong>Section ${block.id}</strong> &middot; ${formatTierLabel(block.tier)} &middot; <strong>&pound;${block.price_gbp}</strong> (${block.available_seats} left)`;
    this.tooltipEl.style.left = `${ev.clientX - rect.left}px`;
    this.tooltipEl.style.top = `${ev.clientY - rect.top}px`;
    this.tooltipEl.hidden = false;
  }

  renderBlockSeatGrid(block) {
    this.seatGridEl.innerHTML = "";
    this.seatGridEl.scrollLeft = 0;
    this.seatGridEl.scrollTop = 0;
    this._cellBySeatId.clear();

    const rowsMap = new Map();
    for (const seat of block.seats) {
      if (!rowsMap.has(seat.r)) rowsMap.set(seat.r, []);
      rowsMap.get(seat.r).push(seat);
    }

    for (const [rowName, rowSeats] of rowsMap.entries()) {
      const rowDiv = document.createElement("div");
      rowDiv.className = "seat-row";

      const lbl = document.createElement("span");
      lbl.className = "seat-row-lbl";
      lbl.textContent = rowName;
      rowDiv.appendChild(lbl);

      const cellsWrap = document.createElement("div");
      cellsWrap.className = "seat-row-cells";

      for (const seat of rowSeats) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `seat-cell ${seat.st}`;
        if (this.selectedSeats.has(seat.id)) btn.classList.add("selected");
        if (this.activePovSeatId === seat.id) btn.classList.add("pov-active");
        btn.disabled = seat.st === "occupied";
        const seatLabel = `Section ${block.id}, Row ${seat.r}, Seat ${seat.n} (${seat.st === "occupied" ? "Unavailable" : "£" + block.price_gbp})`;
        btn.title = seatLabel;
        btn.setAttribute("aria-label", seatLabel);

        btn.addEventListener("click", () => {
          this.onToggleSeat(seat, block);
        });

        cellsWrap.appendChild(btn);
        this._cellBySeatId.set(seat.id, btn);
      }

      rowDiv.appendChild(cellsWrap);
      this.seatGridEl.appendChild(rowDiv);
    }
  }

  _renderTray() {
    const items = Array.from(this.selectedSeats.values());
    this.trayCountEl.textContent = `Selected Seats (${items.length})`;
    this.btnClearSeats.hidden = items.length === 0;
    this.btnBookSeats.disabled = items.length === 0;

    if (items.length === 0) {
      this.trayListEl.innerHTML = `<div class="tray-empty">Pick a section, then click any seat in 3D or on the seat chart.</div>`;
      this.trayTotalEl.innerHTML = "&pound;0";
      return;
    }

    let total = 0;
    this.trayListEl.innerHTML = "";
    for (const { seat, block } of items) {
      total += block.price_gbp;
      const row = document.createElement("div");
      row.className = "tray-item";
      row.innerHTML = `
        <span class="tray-item-info"><strong>${block.id}</strong> &middot; Row ${seat.r} &middot; Seat ${seat.n} &middot; &pound;${block.price_gbp}</span>
        <div class="tray-item-actions">
          <button type="button" class="mini-btn" title="View pitch from this seat">
            <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M1.5 8s2.5-4.5 6.5-4.5S14.5 8 14.5 8s-2.5 4.5-6.5 4.5S1.5 8 1.5 8z"/>
              <circle cx="8" cy="8" r="2"/>
            </svg>
            <span>View</span>
          </button>
          <button type="button" class="mini-del" title="Remove seat" aria-label="Remove seat ${block.id} Row ${seat.r} Seat ${seat.n}">
            <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">
              <path d="M4 4l8 8M12 4l-8 8"/>
            </svg>
          </button>
        </div>
      `;
      row.querySelector(".mini-btn").addEventListener("click", () => this.onPreviewSeatPov(seat, block));
      row.querySelector(".mini-del").addEventListener("click", () => this.onToggleSeat(seat, block));
      this.trayListEl.appendChild(row);
    }
    this.trayTotalEl.innerHTML = `&pound;${total.toLocaleString()}`;
  }
}
