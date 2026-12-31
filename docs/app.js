(() => {
  let pyodide = null;
  const TEAM_NAMES = {
    ferrari: "Ferrari",
    mercedes: "Mercedes",
    red_bull: "Red Bull Racing",
    mclaren: "McLaren",
    racing_bulls: "Racing Bulls",
  };

  let currentState = null;
  let pendingGrid = null;
  let selectedMode = "short"; // "short" | "real"
  let selectedRealPreset = "silverstone";
  let selectedTeams = ["ferrari", "mercedes", "red_bull"];
  let selectedUserTeam = "ferrari";
  let selectedStartingSet = "S1";
  let selectedPitSet = null; // null = STAY OUT
  let selectedPace = "NORMAL";
  let confettiAnimId = null;

  function stopConfetti() {
    if (confettiAnimId !== null) {
      cancelAnimationFrame(confettiAnimId);
      confettiAnimId = null;
    }
    const canvas = $("confetti-canvas");
    if (canvas) {
      const ctx = canvas.getContext("2d");
      if (ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
      canvas.classList.add("hidden");
    }
  }

  function launchConfetti() {
    stopConfetti();
    const canvas = $("confetti-canvas");
    if (!canvas) return;
    canvas.classList.remove("hidden");
    const ctx = canvas.getContext("2d");
    const w = (canvas.width = window.innerWidth);
    const h = (canvas.height = window.innerHeight);
    const colors = ["#e10600", "#f59e0b", "#22c55e", "#3b82f6", "#f8fafc", "#eab308"];
    const pieces = Array.from({ length: 140 }, () => ({
      x: Math.random() * w,
      y: -20 - Math.random() * h * 0.6,
      vx: (Math.random() - 0.5) * 4.5,
      vy: 2.8 + Math.random() * 4.2,
      size: 6 + Math.random() * 7,
      rot: Math.random() * Math.PI * 2,
      vrot: (Math.random() - 0.5) * 0.22,
      color: colors[Math.floor(Math.random() * colors.length)],
      kind: "confetti",
    }));

    // Champagne foam spray erupting from bottom-left and bottom-right corners
    const bubbles = [];
    for (let i = 0; i < 95; i++) {
      const fromLeft = i % 2 === 0;
      bubbles.push({
        x: fromLeft ? 24 : w - 24,
        y: h - 24,
        vx: (fromLeft ? 1 : -1) * (4.5 + Math.random() * 7.5),
        vy: -(8 + Math.random() * 8.5),
        size: 3 + Math.random() * 5,
        color: Math.random() < 0.6 ? "#fef9c3" : "#fde68a",
        delay: Math.random() * 1400,
        kind: "bubble",
      });
    }

    const startAt = performance.now();
    const endAt = startAt + 5000;
    function frame(now) {
      ctx.clearRect(0, 0, w, h);
      const fade = now > endAt - 1000 ? Math.max(0, (endAt - now) / 1000) : 1;
      ctx.globalAlpha = fade;
      for (const p of pieces) {
        p.x += p.vx;
        p.y += p.vy;
        p.rot += p.vrot;
        p.vy += 0.03;
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rot);
        ctx.fillStyle = p.color;
        ctx.fillRect(-p.size / 2, -p.size / 4, p.size, p.size * 0.55);
        ctx.restore();
      }
      for (const b of bubbles) {
        if (now - startAt < b.delay) continue;
        b.x += b.vx;
        b.y += b.vy;
        b.vy += 0.22;
        ctx.beginPath();
        ctx.arc(b.x, b.y, b.size, 0, Math.PI * 2);
        ctx.fillStyle = b.color;
        ctx.fill();
      }
      ctx.globalAlpha = 1;
      if (now < endAt) {
        confettiAnimId = requestAnimationFrame(frame);
      } else {
        stopConfetti();
      }
    }
    confettiAnimId = requestAnimationFrame(frame);
  }

  function launchRain() {
    stopConfetti();
    const canvas = $("confetti-canvas");
    if (!canvas) return;
    canvas.classList.remove("hidden");
    const ctx = canvas.getContext("2d");
    const w = (canvas.width = window.innerWidth);
    const h = (canvas.height = window.innerHeight);
    const drops = Array.from({ length: 85 }, () => ({
      x: Math.random() * w,
      y: -Math.random() * h,
      vy: 6 + Math.random() * 5,
      len: 12 + Math.random() * 14,
    }));
    const endAt = performance.now() + 3800;
    function frame(now) {
      ctx.clearRect(0, 0, w, h);
      const fade = now > endAt - 900 ? Math.max(0, (endAt - now) / 900) : 0.7;
      ctx.globalAlpha = fade;
      ctx.strokeStyle = "#60a5fa";
      ctx.lineWidth = 2;
      for (const d of drops) {
        d.y += d.vy;
        if (d.y > h) {
          d.y = -20;
          d.x = Math.random() * w;
        }
        ctx.beginPath();
        ctx.moveTo(d.x, d.y);
        ctx.lineTo(d.x - 2, d.y + d.len);
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
      if (now < endAt) {
        confettiAnimId = requestAnimationFrame(frame);
      } else {
        stopConfetti();
      }
    }
    confettiAnimId = requestAnimationFrame(frame);
  }

  const $ = (id) => document.getElementById(id);

  function setError(msg) {
    const el = $("error-banner");
    if (!msg) {
      el.classList.add("hidden");
      el.textContent = "";
      return;
    }
    el.textContent = msg;
    el.classList.remove("hidden");
  }

  function compoundLetter(compound) {
    const c = String(compound || "").toUpperCase();
    if (c === "SOFT") return "S";
    if (c === "MEDIUM") return "M";
    if (c === "HARD") return "H";
    return "?";
  }

  async function initPyodide() {
    try {
      $("loading-detail").textContent = "Downloading Pyodide runtime…";
      pyodide = await loadPyodide();

      $("loading-detail").textContent = "Loading F1 race simulator modules…";
      const resp = await fetch("./py_bundle.zip?v=21", { cache: "no-store" });
      if (!resp.ok) throw new Error(`Failed to fetch py_bundle.zip (${resp.status})`);
      const buf = await resp.arrayBuffer();
      pyodide.unpackArchive(buf, "zip", { extractDir: "/sim" });

      await pyodide.runPythonAsync(`
import sys, json
if "/sim" not in sys.path:
    sys.path.insert(0, "/sim")
from full_race.web_simulator import WebRaceSession
_session = WebRaceSession()
      `);

      $("loading-overlay").classList.add("hidden");
      $("btn-start").disabled = false;
      $("setup-status").textContent = "Ready — pure Python simulator loaded in your browser.";
    } catch (err) {
      console.error(err);
      $("loading-title").textContent = "Failed to Load Simulator";
      $("loading-detail").textContent = String(err);
      $("setup-status").textContent = "Error loading Python runtime.";
    }
  }

  async function prepareGrid() {
    setError("");
    const preset = selectedMode === "real" ? selectedRealPreset : "synthetic";
    if (selectedMode === "real" && selectedTeams.length !== 3) {
      setError("Please select exactly 3 teams from the 2026 Top 5.");
      return;
    }
    const laps = parseInt($("setup-laps").value, 10);
    const startPos = parseInt($("setup-start-pos").value, 10) || 1;
    const opp2 = $("setup-opp2").value;
    const opp3 = $("setup-opp3").value;
    const rcMode = $("setup-rc").value;
    const seed = rcMode === "markov" ? (parseInt($("setup-seed").value, 10) || 0) : 0;

    $("btn-start").disabled = true;
    $("setup-status").textContent = "Calculating pre-race Fixed Plan tyre suggestions…";
    await new Promise((r) => setTimeout(r, 16));

    try {
      const t0 = performance.now();
      const teamsArg = selectedMode === "real" ? JSON.stringify(selectedTeams) : "None";
      const userTeamArg = selectedMode === "real" ? JSON.stringify(selectedUserTeam) : "None";
      const jsonText = await pyodide.runPythonAsync(`
json.dumps(_session.prepare_grid(
    laps=${laps},
    starting_position=${startPos},
    opponent2_strategy=${JSON.stringify(opp2)},
    opponent3_strategy=${JSON.stringify(opp3)},
    race_control_mode=${JSON.stringify(rcMode)},
    seed=${seed},
    race_preset=${JSON.stringify(preset)},
    selected_teams=${teamsArg},
    user_team_id=${userTeamArg},
))
      `);
      pendingGrid = JSON.parse(jsonText);
      const elapsed = ((performance.now() - t0) / 1000).toFixed(2);
      console.log(`Grid prepared in ${elapsed}s`);
      selectedStartingSet = pendingGrid.fixed_suggestion.set_id;
      renderStartingTyrePicker(pendingGrid);
      $("setup-panel").classList.add("hidden");
      $("starting-tyre-panel").classList.remove("hidden");
      $("launch-status").textContent = "";
    } catch (err) {
      console.error(err);
      setError(`Could not prepare grid: ${err.message || err}`);
      $("setup-status").textContent = "Setup failed — see console.";
    } finally {
      $("btn-start").disabled = false;
    }
  }

  function renderStartingTyrePicker(grid) {
    $("grid-pos-badge").textContent = `Starting P${grid.starting_position}`;
    const fs = grid.fixed_suggestion;
    const raceTitle = grid.race_name ? `${grid.race_name} (${grid.laps} laps)` : `${grid.laps}-lap race`;
    const teamLine = grid.user_team
      ? `<br/>Driving for <strong>${grid.user_team.name}</strong> (${grid.user_team.driver} &bull; Pace ${grid.user_team.pace_offset >= 0 ? "+" : ""}${grid.user_team.pace_offset.toFixed(2)}s, Deg ${grid.user_team.deg_multiplier.toFixed(2)}x` +
        `${grid.user_team.original_strategy ? ` &bull; Real 2026: ${grid.user_team.original_strategy}` : ""}).`
      : "";
    $("fixed-tyre-hint").innerHTML =
      `<strong>${raceTitle}</strong> &bull; Fixed Plan suggests starting on <strong>${fs.compound.toUpperCase()} (${fs.set_id})</strong> — ` +
      `${fs.sequence} (${fs.stops} stop${fs.stops === 1 ? "" : "s"}, predicted ${fs.predicted_total_time.toFixed(2)}s). ` +
      `Pick any compound below to start the race.${teamLine}`;

    const box = $("starting-tyre-options");
    box.innerHTML = "";
    for (const opt of grid.tyre_options) {
      const compUpper = String(opt.compound).toUpperCase();
      const card = document.createElement("button");
      card.type = "button";
      card.className = `start-tyre-card ${opt.is_fixed_pick ? "fixed-pick" : ""} ${selectedStartingSet === opt.set_id ? "selected" : ""}`;
      card.innerHTML = `
        <div class="start-tyre-top">
          <span class="tyre-chip ${compUpper}">${compoundLetter(opt.compound)} ${compUpper} (${opt.set_id})</span>
          ${opt.is_fixed_pick ? `<span class="fixed-pick-badge">FIXED PLAN PICK</span>` : ""}
        </div>
        <div class="start-tyre-seq">${opt.sequence}</div>
        <div class="start-tyre-meta">${opt.stops} stop${opt.stops === 1 ? "" : "s"} &bull; Est. ${opt.predicted_total_time.toFixed(2)}s</div>
      `;
      card.addEventListener("click", () => {
        selectedStartingSet = opt.set_id;
        renderStartingTyrePicker(pendingGrid);
      });
      box.appendChild(card);
    }
  }

  async function launchRace() {
    if (!pendingGrid) return;
    setError("");
    $("btn-launch").disabled = true;
    $("launch-status").textContent = "Launching Lap 1 & initial strategy suggestions…";
    await new Promise((r) => setTimeout(r, 16));

    try {
      const t0 = performance.now();
      const jsonText = await pyodide.runPythonAsync(`
json.dumps(_session.launch(starting_set_id=${JSON.stringify(selectedStartingSet)}))
      `);
      currentState = JSON.parse(jsonText);
      const elapsed = ((performance.now() - t0) / 1000).toFixed(2);
      console.log(`Race launched in ${elapsed}s`);
      selectedPitSet = null;
      selectedPace = "NORMAL";
      $("btn-next-lap").disabled = false;
      $("btn-next-lap").textContent = "Advance to Next Lap →";
      $("starting-tyre-panel").classList.add("hidden");
      $("race-view").classList.remove("hidden");
      $("btn-new-race").classList.remove("hidden");
      $("lap-badge").classList.remove("hidden");
      $("rc-badge").classList.remove("hidden");
      renderState(currentState);
    } catch (err) {
      console.error(err);
      setError(`Could not launch race: ${err.message || err}`);
      $("launch-status").textContent = "Launch failed — see console.";
    } finally {
      $("btn-launch").disabled = false;
    }
  }

  async function advanceLap() {
    if (!currentState || currentState.finished) return;
    setError("");
    const btn = $("btn-next-lap");
    btn.disabled = true;
    btn.textContent = "Simulating lap…";

    try {
      const t0 = performance.now();
      const pitArg = selectedPitSet ? JSON.stringify(selectedPitSet) : "None";
      const paceArg = JSON.stringify(selectedPace);
      const jsonText = await pyodide.runPythonAsync(`
json.dumps(_session.step(pit_set_id=${pitArg}, pace_mode=${paceArg}))
      `);
      currentState = JSON.parse(jsonText);
      const elapsed = ((performance.now() - t0) / 1000).toFixed(2);
      console.log(`Lap advanced in ${elapsed}s`);
      selectedPitSet = null; // reset to Stay Out after each lap
      renderState(currentState);
    } catch (err) {
      console.error(err);
      setError(err.message || String(err));
    } finally {
      btn.disabled = currentState && currentState.finished;
      btn.textContent = "Advance to Next Lap →";
    }
  }

  function showSetup() {
    stopConfetti();
    setError("");
    $("race-view").classList.add("hidden");
    $("starting-tyre-panel").classList.add("hidden");
    $("setup-panel").classList.remove("hidden");
    $("btn-new-race").classList.add("hidden");
    $("lap-badge").classList.add("hidden");
    $("rc-badge").classList.add("hidden");
    $("setup-status").textContent = "Ready — configure and start a new race.";
  }

  function updateSelectionSummary() {
    const pitLabel = selectedPitSet ? `PIT → ${selectedPitSet}` : "STAY OUT";
    $("selection-summary").textContent = `Selected: ${pitLabel} • ${selectedPace}`;
  }

  function renderTiming(state) {
    const body = $("timing-body");
    body.innerHTML = "";
    for (const car of state.cars) {
      const tr = document.createElement("tr");
      if (car.is_user) tr.classList.add("user-row");

      const deltaHtml =
        car.position_change > 0
          ? `<span class="delta-up">▲${car.position_change}</span>`
          : car.position_change < 0
          ? `<span class="delta-down">▼${Math.abs(car.position_change)}</span>`
          : "";

      const gap = car.position === 1 ? "LEADER" : `+${car.gap_to_leader.toFixed(3)}s`;
      const interval = car.gap_to_ahead === null ? "—" : `+${car.gap_to_ahead.toFixed(3)}s`;
      const wear = car.wear_laps !== null ? `${car.wear_laps.toFixed(2)} laps` : "Private";
      const lastLap = car.last_lap_time !== null ? `${car.last_lap_time.toFixed(3)}s` : "—";
      const status = car.retired ? "DNF" : car.last_was_pit ? "PIT" : "TRACK";

      tr.innerHTML = `
        <td><span class="pos-pill">P${car.position}</span>${deltaHtml}</td>
        <td><strong>${car.display_name}</strong></td>
        <td>${gap}</td>
        <td>${interval}</td>
        <td><span class="tyre-chip ${String(car.compound).toUpperCase()}">${compoundLetter(car.compound)} ${String(car.compound).toUpperCase()}</span></td>
        <td>${car.stint_laps}L</td>
        <td>${car.stops}</td>
        <td>${wear}</td>
        <td>${lastLap}</td>
        <td>${status}</td>
      `;
      body.appendChild(tr);
    }
  }

  function renderSuggestions(state) {
    const list = $("suggestions-list");
    list.innerHTML = "";
    for (const s of state.suggestions) {
      const card = document.createElement("div");
      card.className = "suggestion-card";
      const badgeText = s.recommendation === "PIT" ? "SUGGESTS PIT" : "STAY OUT";
      const expParts = [];
      if (s.expected_position !== null) expParts.push(`E[Pos]=${s.expected_position.toFixed(2)}`);
      if (s.expected_time !== null) expParts.push(`E[Time]=${s.expected_time.toFixed(1)}s`);

      card.innerHTML = `
        <div class="suggestion-top">
          <span class="strategy-name">${s.label}</span>
          <span class="rec-badge ${s.recommendation}">${badgeText}</span>
        </div>
        <div class="suggestion-meta">
          <span>Pace: <strong>${s.suggested_pace}</strong></span>
          ${expParts.length ? `<span>${expParts.join(" • ")}</span>` : ""}
        </div>
        <p class="suggestion-reason">${s.reason}</p>
        ${s.note ? `<div class="suggestion-note">${s.note}</div>` : ""}
      `;
      list.appendChild(card);
    }
  }

  function renderControls(state) {
    const ctrl = state.own_controls;
    $("ctrl-lap").textContent = state.lap;
    $("rules-hint").textContent =
      `Compounds used: ${ctrl.used_compounds.join(", ")} (min ${ctrl.min_distinct_compounds}) • Stops: ${ctrl.stops_completed}/${ctrl.max_stops}`;

    const warnEl = $("mandatory-pit-warning");
    if (warnEl) {
      if (ctrl.mandatory_final_pit) {
        warnEl.textContent = "Last lap to pit: you haven't used 2 compounds yet — pit for a different compound now!";
        warnEl.classList.remove("hidden");
      } else {
        warnEl.classList.add("hidden");
      }
    }

    const pitBox = $("pit-options");
    pitBox.innerHTML = "";

    const legalIds = new Set(ctrl.pit_options.map((o) => o.set_id));
    if (selectedPitSet !== null && !legalIds.has(selectedPitSet)) {
      selectedPitSet = null;
    }
    if (!ctrl.can_stay_out && selectedPitSet === null && ctrl.pit_options.length > 0) {
      selectedPitSet = ctrl.pit_options[0].set_id;
    }

    if (ctrl.can_stay_out) {
      const stayBtn = document.createElement("button");
      stayBtn.type = "button";
      stayBtn.className = `pill ${selectedPitSet === null ? "selected" : ""}`;
      stayBtn.textContent = "STAY OUT";
      stayBtn.addEventListener("click", () => {
        selectedPitSet = null;
        renderControls(currentState);
      });
      pitBox.appendChild(stayBtn);
    }

    for (const opt of ctrl.pit_options) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `pill pit-pill ${selectedPitSet === opt.set_id ? "selected" : ""}`;
      btn.textContent = `PIT → ${opt.compound.toUpperCase()} (${opt.set_id})`;
      btn.addEventListener("click", () => {
        selectedPitSet = opt.set_id;
        renderControls(currentState);
      });
      pitBox.appendChild(btn);
    }

    document.querySelectorAll("#pace-options .pill").forEach((pill) => {
      pill.classList.toggle("selected", pill.dataset.pace === selectedPace);
    });

    updateSelectionSummary();
  }

  function renderHistory(state) {
    const box = $("history-list");
    if (!state.history || state.history.length === 0) {
      box.innerHTML = `<p class="muted">No laps completed yet. Make your Lap 1 call and click <strong>Advance to Next Lap</strong>.</p>`;
      return;
    }
    box.innerHTML = "";
    const reversed = [...state.history].reverse();
    for (const entry of reversed) {
      const item = document.createElement("div");
      item.className = "history-item";
      const orderedCars = [...entry.cars].sort((a, b) => a.position - b.position);
      const carsHtml = orderedCars
        .map((c) => {
          const act = c.action === "PIT" ? `PIT → ${c.set_id}` : "STAY OUT";
          const showPace = state.finished || c.is_user;
          const paceText = showPace ? ` (${c.pace})` : "";
          const cls = c.is_user ? "history-car user-car" : "history-car";
          return `<div class="${cls}"><strong>P${c.position} ${c.display_name}</strong>: ${act}${paceText} • ${c.lap_time.toFixed(3)}s</div>`;
        })
        .join("");
      const eventsHtml = entry.events.length
        ? `<div class="history-events">${entry.events.join(" • ")}</div>`
        : "";
      item.innerHTML = `
        <div class="history-head">
          <span>Lap ${entry.lap}</span>
          <span class="rc-badge ${rcKeyOf(entry.race_control)}">${rcKeyOf(entry.race_control) === "sc" ? "SC" : entry.race_control}</span>
        </div>
        <div class="history-cars">${carsHtml}</div>
        ${eventsHtml}
      `;
      box.appendChild(item);
    }
  }

  function rcKeyOf(rcState) {
    const s = String(rcState || "GREEN").toUpperCase();
    if (s === "VSC") return "vsc";
    if (s === "SC" || s === "SAFETY_CAR") return "sc";
    return "green";
  }

  function rcLabel(rcState) {
    const key = rcKeyOf(rcState);
    if (key === "vsc") return "VIRTUAL SAFETY CAR (VSC)";
    if (key === "sc") return "SAFETY CAR (SC)";
    return "GREEN FLAG";
  }

  function renderTrackMap(state) {
    const layer = $("track-cars-layer");
    const legend = $("track-gap-legend");
    const ribbon = $("track-ribbon");
    const scaleLabel = $("track-scale-label");
    if (!layer || !legend || !ribbon) return;

    const rcKey = rcKeyOf(state.race_control);
    ribbon.className = `track-ribbon ${rcKey}`;
    const isGreen = rcKey === "green";
    const drsNote = $("drs-note");
    if (drsNote) {
      drsNote.textContent = isGreen
        ? "DRS / Overtake mode active when within 1.0s of car ahead (GREEN flag)."
        : "DRS / Overtake mode disabled under VSC / Safety Car.";
    }

    const activeCars = state.cars.filter((c) => !c.retired);
    const maxGap = Math.max(5.0, ...activeCars.map((c) => c.gap_to_leader));
    scaleLabel.textContent = `Scale: 0–${maxGap.toFixed(1)}s`;

    layer.innerHTML = "";
    // Vertical lanes so cars with very small gaps never overlap labels
    const lanes = [26, 52, 76];
    state.cars.forEach((car, idx) => {
      const ratio = car.retired ? 1 : Math.min(1, car.gap_to_leader / maxGap);
      // Leader sits at right (96%), trailing cars shift left proportionally to gap
      const leftPct = 96 - ratio * 88;
      const topPct = lanes[idx % lanes.length];
      const compUpper = String(car.compound).toUpperCase();
      const shortName = car.short_name || (car.is_user ? "YOU" : `C${car.car_id}`);
      const hasDrs = isGreen && !car.retired && car.gap_to_ahead !== null && car.gap_to_ahead <= 1.0;

      const el = document.createElement("div");
      el.className = `track-car ${car.is_user ? "user" : ""} ${car.last_was_pit ? "pitted" : ""} ${car.retired ? "retired" : ""}`;
      el.style.left = `${leftPct.toFixed(2)}%`;
      el.style.top = `${topPct}%`;
      el.title = `P${car.position} ${car.display_name} • ${car.position === 1 ? "LEADER" : `+${car.gap_to_leader.toFixed(3)}s`} • ${compUpper}${hasDrs ? " • DRS / OVERTAKE" : ""}`;
      el.innerHTML = `
        <span class="track-car-dot ${compUpper}">P${car.position}</span>
        <span class="track-car-label">${shortName}${hasDrs ? `<span class="drs-badge">DRS</span>` : ""}</span>
      `;
      layer.appendChild(el);
    });

    legend.innerHTML = "";
    for (const car of state.cars) {
      const compUpper = String(car.compound).toUpperCase();
      const hasDrs = isGreen && !car.retired && car.gap_to_ahead !== null && car.gap_to_ahead <= 1.0;
      const row = document.createElement("div");
      row.className = "track-gap-row";
      const gapText = car.retired ? "DNF" : car.position === 1 ? "LEADER" : `+${car.gap_to_leader.toFixed(3)}s`;
      row.innerHTML = `
        <span class="track-gap-left"><i class="key-dot ${compUpper}"></i><strong>P${car.position} ${car.is_user ? "YOU" : `Car ${car.car_id}`}</strong>${hasDrs ? `<span class="drs-badge">DRS</span>` : ""}</span>
        <span>${gapText}</span>
      `;
      legend.appendChild(row);
    }
  }

  function renderState(state) {
    const shownLap = state.finished ? state.race_laps : state.lap;
    const rcKey = rcKeyOf(state.race_control);

    $("lap-num").textContent = shownLap;
    $("lap-total").textContent = state.race_laps;
    $("tower-lap-num").textContent = shownLap;
    $("tower-lap-total").textContent = state.race_laps;

    const rc = $("rc-badge");
    rc.textContent = rcKey === "sc" ? "SC" : state.race_control;
    rc.className = `rc-badge ${rcKey}`;

    const banner = $("tower-rc-banner");
    banner.className = `tower-rc-banner ${rcKey}`;
    $("tower-rc-text").textContent = state.finished ? "CHECKERED FLAG" : rcLabel(state.race_control);

    if (state.pit_loss) {
      $("pit-loss-hint").textContent =
        `Pit loss: Green ${state.pit_loss.green.toFixed(1)}s • VSC ${state.pit_loss.vsc.toFixed(1)}s • SC ${state.pit_loss.sc.toFixed(1)}s`;
    }

    renderTiming(state);
    renderTrackMap(state);
    renderHistory(state);

    if (state.finished) {
      $("decision-grid").classList.add("hidden");
      const panel = $("finished-panel");
      panel.classList.remove("hidden", "p1-victory", "gained-pos", "lost-pos");
      const userCar = state.cars.find((c) => c.is_user);
      const startPos = pendingGrid ? pendingGrid.starting_position : userCar ? userCar.position : 1;
      const finishPos = userCar ? userCar.position : 1;
      const delta = startPos - finishPos; // positive = gained positions
      const wonP1 = Boolean(userCar && finishPos === 1 && userCar.legal_finish);
      const gained = !wonP1 && delta > 0;
      const lost = delta < 0;
      const emojiEl = $("winner-trophy");
      const legalText = userCar && userCar.legal_finish ? "Legal finish ✓" : "Rule violation (2 compounds / stops)";
      const posMove = `Started P${startPos} → Finished P${finishPos}`;

      if (wonP1) {
        panel.classList.add("p1-victory");
        emojiEl.textContent = "🏆🍾";
        emojiEl.classList.remove("hidden");
        $("finished-title").textContent = "P1 VICTORY! Champagne Time!";
        $("finished-summary").textContent = `${posMove} • Won in ${userCar.total_time.toFixed(3)}s with ${userCar.stops} stop(s)! (${legalText})`;
        launchConfetti();
      } else if (gained) {
        panel.classList.add("gained-pos");
        emojiEl.textContent = "👏👏";
        emojiEl.classList.remove("hidden");
        $("finished-title").textContent = `Great Drive! (+${delta} Position${delta === 1 ? "" : "s"})`;
        $("finished-summary").textContent = userCar
          ? `${posMove} • ${userCar.total_time.toFixed(3)}s with ${userCar.stops} stop(s). (${legalText})`
          : "Race complete.";
      } else if (lost) {
        panel.classList.add("lost-pos");
        emojiEl.textContent = "😩📉";
        emojiEl.classList.remove("hidden");
        $("finished-title").textContent = `Tough Finish (${delta} Position${delta === -1 ? "" : "s"})`;
        $("finished-summary").textContent = userCar
          ? `${posMove} • ${userCar.total_time.toFixed(3)}s with ${userCar.stops} stop(s). (${legalText})`
          : "Race complete.";
        launchRain();
      } else {
        emojiEl.textContent = "🏁";
        emojiEl.classList.remove("hidden");
        $("finished-title").textContent = "Checkered Flag!";
        $("finished-summary").textContent = userCar
          ? `${posMove} • ${userCar.total_time.toFixed(3)}s with ${userCar.stops} stop(s). (${legalText})`
          : "Race complete.";
      }
    } else {
      stopConfetti();
      $("decision-grid").classList.remove("hidden");
      $("finished-panel").classList.add("hidden");
      renderSuggestions(state);
      renderControls(state);
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    $("btn-start").addEventListener("click", prepareGrid);
    $("btn-launch").addEventListener("click", launchRace);
    $("btn-back-setup").addEventListener("click", showSetup);
    $("btn-next-lap").addEventListener("click", advanceLap);

    function syncTeamUI() {
      $("team-count-badge").textContent = `${selectedTeams.length} / 3 selected`;
      document.querySelectorAll("#team-chips .team-chip").forEach((btn) => {
        btn.classList.toggle("selected", selectedTeams.includes(btn.dataset.team));
      });
      const userSel = $("setup-user-team");
      if (!selectedTeams.includes(selectedUserTeam) && selectedTeams.length > 0) {
        selectedUserTeam = selectedTeams[0];
      }
      userSel.innerHTML = "";
      for (const tid of selectedTeams) {
        const opt = document.createElement("option");
        opt.value = tid;
        opt.textContent = TEAM_NAMES[tid] || tid;
        if (tid === selectedUserTeam) opt.selected = true;
        userSel.appendChild(opt);
      }
      const oppTeams = selectedTeams.filter((t) => t !== selectedUserTeam);
      if (selectedMode === "real" && oppTeams.length === 2) {
        $("opp2-label").textContent = `${TEAM_NAMES[oppTeams[0]]} Strategy`;
        $("opp3-label").textContent = `${TEAM_NAMES[oppTeams[1]]} Strategy`;
      } else {
        $("opp2-label").textContent = "Car 2 Strategy";
        $("opp3-label").textContent = "Car 3 Strategy";
      }
      $("btn-start").disabled = !pyodide || (selectedMode === "real" && selectedTeams.length !== 3);
    }

    function setMode(mode) {
      selectedMode = mode;
      const isReal = mode === "real";
      $("mode-real").classList.toggle("active", isReal);
      $("mode-short").classList.toggle("active", !isReal);
      $("setup-laps").disabled = isReal;
      document.querySelectorAll(".real-only-opt").forEach((opt) => {
        opt.classList.toggle("hidden", !isReal);
        opt.disabled = !isReal;
      });
      if (!isReal) {
        if ($("setup-opp2").value === "original") $("setup-opp2").value = "game";
        if ($("setup-opp3").value === "original") $("setup-opp3").value = "baseline_adaptive";
      } else {
        $("setup-opp2").value = "original";
        $("setup-opp3").value = "original";
      }
      $("rc-scripted-opt").textContent = isReal
        ? "Real 2026 Events (L22 & L39 VSC, L48–52 SC)"
        : "Scripted VSC (mid-race)";
      $("setup-status").textContent = isReal
        ? "Real-World Grand Prix selected — 2026 British GP (Silverstone, 52 laps)."
        : "Custom Short Race selected — choose 6, 8, 12, or 15 laps.";
      syncTeamUI();
    }

    function syncSeedControl() {
      const isMarkov = $("setup-rc").value === "markov";
      $("setup-seed").disabled = !isMarkov;
      $("seed-field").style.opacity = isMarkov ? "1" : "0.5";
      $("seed-label").textContent = isMarkov ? "Random Seed" : "Random Seed (Markov only)";
    }

    $("setup-rc").addEventListener("change", syncSeedControl);
    syncSeedControl();

    $("setup-user-team").addEventListener("change", (e) => {
      e.stopPropagation();
      selectedUserTeam = $("setup-user-team").value;
      syncTeamUI();
    });

    $("setup-user-team").addEventListener("click", (e) => e.stopPropagation());

    document.querySelectorAll("#team-chips .team-chip").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const tid = btn.dataset.team;
        if (selectedTeams.includes(tid)) {
          if (selectedTeams.length > 1) {
            selectedTeams = selectedTeams.filter((t) => t !== tid);
          }
        } else if (selectedTeams.length < 3) {
          selectedTeams = [...selectedTeams, tid];
        } else {
          // Replace the last non-user team for quick toggling
          const idx = selectedTeams.findIndex((t) => t !== selectedUserTeam);
          const replaceIdx = idx >= 0 ? idx : 2;
          selectedTeams = selectedTeams.map((t, i) => (i === replaceIdx ? tid : t));
        }
        if (selectedMode !== "real") {
          setMode("real");
        } else {
          syncTeamUI();
        }
      });
    });

    syncTeamUI();

    $("mode-real").addEventListener("click", () => setMode("real"));
    $("mode-short").addEventListener("click", () => setMode("short"));
    document.querySelectorAll(".real-race-card").forEach((card) => {
      card.addEventListener("click", (e) => {
        e.stopPropagation();
        selectedRealPreset = card.dataset.preset;
        document.querySelectorAll(".real-race-card").forEach((c) => {
          c.classList.toggle("selected", c === card);
        });
        setMode("real");
      });
    });
    $("btn-new-race").addEventListener("click", showSetup);
    $("btn-restart").addEventListener("click", showSetup);

    document.querySelectorAll("#pace-options .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        selectedPace = pill.dataset.pace;
        document.querySelectorAll("#pace-options .pill").forEach((p) => {
          p.classList.toggle("selected", p.dataset.pace === selectedPace);
        });
        updateSelectionSummary();
      });
    });

    initPyodide();
  });
})();
