/* Wichtel-Maschine: kleine Effekte und Überraschungen. */
(function () {
  "use strict";

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const storage = {
    get(key) { try { return localStorage.getItem(key); } catch (e) { return null; } },
    set(key, value) { try { localStorage.setItem(key, value); } catch (e) { /* privat-Modus */ } },
  };
  const pick = (list) => list[Math.floor(Math.random() * list.length)];
  const rand = (min, max) => min + Math.random() * (max - min);

  /* --- Sicherheitsabfragen für Formulare mit data-confirm ------------------- */

  document.addEventListener("submit", function (event) {
    const message = event.target.dataset.confirm;
    if (message && !window.confirm(message)) event.preventDefault();
  });

  /* --- Toast ---------------------------------------------------------------- */

  const toastEl = document.getElementById("toast");
  let toastTimer = null;
  function toast(text, ms) {
    if (!toastEl) return;
    toastEl.textContent = text;
    toastEl.hidden = false;
    toastEl.classList.remove("show");
    void toastEl.offsetWidth; // Animation neu starten
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toastEl.classList.remove("show");
      setTimeout(function () { toastEl.hidden = true; }, 300);
    }, ms || 6000);
  }

  /* --- Konfetti & Emoji-Regen ----------------------------------------------- */

  const CONFETTI_COLORS = ["#e63946", "#f4c430", "#2a9d8f", "#4d7cff", "#ffffff", "#ff8fab"];

  function confetti(x, y, count) {
    if (reduceMotion || !document.body.animate) return;
    for (let i = 0; i < (count || 90); i++) {
      const piece = document.createElement("div");
      piece.className = "confetti";
      piece.style.left = x + "px";
      piece.style.top = y + "px";
      piece.style.background = pick(CONFETTI_COLORS);
      piece.style.width = rand(6, 10) + "px";
      piece.style.height = rand(8, 14) + "px";
      document.body.appendChild(piece);
      const angle = rand(0, Math.PI * 2);
      const speed = rand(120, 380);
      const dx = Math.cos(angle) * speed;
      const dy = Math.sin(angle) * speed - 180;
      const spin = rand(-720, 720);
      piece.animate(
        [
          { transform: "translate(0, 0) rotate(0deg)", opacity: 1 },
          { transform: `translate(${dx}px, ${dy}px) rotate(${spin / 2}deg)`, opacity: 1, offset: 0.4 },
          { transform: `translate(${dx * 1.3}px, ${dy + 520}px) rotate(${spin}deg)`, opacity: 0 },
        ],
        { duration: rand(1600, 2500), easing: "cubic-bezier(.2,.8,.4,1)" }
      ).onfinish = () => piece.remove();
    }
  }

  function emojiRain(emojis, count) {
    if (reduceMotion || !emojis.length || !document.body.animate) return;
    for (let i = 0; i < (count || 40); i++) {
      const drop = document.createElement("span");
      drop.className = "rain-drop";
      drop.textContent = pick(emojis);
      drop.style.left = rand(0, 100) + "vw";
      drop.style.fontSize = rand(20, 42) + "px";
      document.body.appendChild(drop);
      drop.animate(
        [
          { transform: "translateY(-12vh) rotate(0deg)" },
          { transform: `translate(${rand(-60, 60)}px, 112vh) rotate(${rand(-360, 360)}deg)` },
        ],
        { duration: rand(2600, 4600), delay: rand(0, 1400), easing: "ease-in", fill: "backwards" }
      ).onfinish = () => drop.remove();
    }
  }

  document.querySelectorAll(".flash-egg[data-rain]").forEach(function (el) {
    emojiRain(el.dataset.rain.split(/\s+/).filter(Boolean));
  });

  /* --- Wichtelkind aufdecken ------------------------------------------------ */

  const reveal = document.getElementById("reveal");
  if (reveal) {
    const summary = reveal.querySelector("summary");
    let busy = false;
    summary.addEventListener("click", function (event) {
      if (reveal.open || reduceMotion) return;
      event.preventDefault();
      if (busy) return;
      busy = true;
      summary.classList.add("unwrapping");
      setTimeout(function () {
        const rect = summary.getBoundingClientRect();
        reveal.open = true;
        reveal.classList.add("revealed");
        confetti(rect.left + rect.width / 2, rect.top + rect.height / 2, 120);
      }, 1200);
    });
  }

  /* --- Geheimnis: 7x aufs Logo-Geschenk tippen ------------------------------ */

  const FACTS = [
    "Wichtel sind kleine Hausgeister, die heimlich Gutes tun – genau wie du gerade. 🧝",
    "Rentiere sind die einzigen Hirsche, bei denen auch die Weibchen ein Geweih tragen. 🦌",
    "Lametta wurde früher aus echtem Silber hergestellt. ✨",
    "Was sagt ein Schneemann zum anderen? „Riechst du auch Karotten?“ ⛄",
    "Warum können Weihnachtsbäume nicht stricken? Sie lassen immer die Nadeln fallen. 🎄",
    "Achtung: Wer 7-mal aufs Geschenk tippt, bekommt trotzdem nur ein Geschenk. 🎁",
    "Die Lötlurche lassen ausrichten: Sie waren das nicht. 🦎",
    "Ein Rentier kann bis zu 80 km/h schnell rennen. Lieferung garantiert pünktlich. 🛷",
    "Was ist das Lieblingsessen von Wichteln? Wichtelbeeren-Kompott. Nicht nachprüfen. 🫐",
    "Geheimtipp: Ein liebevoll geschriebener Wunschzettel macht deinem Wichtel das Leben leichter. 📝",
    "Was macht ein Keks unterm Baum? Krümel. 🍪",
  ];
  const brandGift = document.getElementById("brand-gift");
  if (brandGift) {
    let taps = [];
    let lastFact = -1;
    brandGift.addEventListener("click", function () {
      const now = Date.now();
      taps = taps.filter((t) => now - t < 4000);
      taps.push(now);
      brandGift.classList.remove("wiggle", "jump");
      void brandGift.offsetWidth;
      if (taps.length >= 7) {
        taps = [];
        brandGift.classList.add("jump");
        const rect = brandGift.getBoundingClientRect();
        confetti(rect.left + rect.width / 2, rect.top + rect.height / 2, 60);
        let index;
        do { index = Math.floor(Math.random() * FACTS.length); } while (index === lastFact && FACTS.length > 1);
        lastFact = index;
        toast(FACTS[index]);
      } else {
        brandGift.classList.add("wiggle");
      }
    });
  }

  /* --- Schnee --------------------------------------------------------------- */

  const snowButton = document.getElementById("snow-toggle");
  const canvas = document.getElementById("snow-canvas");
  if (snowButton && canvas && canvas.getContext) {
    const ctx = canvas.getContext("2d");
    let flakes = [];
    let frame = null;
    let width = 0;
    let height = 0;

    function resize() {
      const dpr = window.devicePixelRatio || 1;
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function flake(anywhere) {
      return {
        x: Math.random() * width,
        y: anywhere ? Math.random() * height : -6,
        r: rand(1.2, 3.6),
        speed: rand(0.35, 1.3),
        phase: rand(0, Math.PI * 2),
        sway: rand(0.2, 0.8),
      };
    }

    function tick() {
      const color = getComputedStyle(document.documentElement).getPropertyValue("--snow").trim() || "#fff";
      ctx.clearRect(0, 0, width, height);
      ctx.fillStyle = color;
      ctx.beginPath();
      for (const f of flakes) {
        f.y += f.speed;
        f.phase += 0.012;
        f.x += Math.sin(f.phase) * f.sway;
        if (f.y > height + 6) Object.assign(f, flake(false));
        ctx.moveTo(f.x + f.r, f.y);
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
      }
      ctx.fill();
      frame = requestAnimationFrame(tick);
    }

    function setSnow(on) {
      storage.set("wichtel-snow", on ? "1" : "0");
      snowButton.setAttribute("aria-pressed", on ? "true" : "false");
      canvas.classList.toggle("on", on);
      cancelAnimationFrame(frame);
      if (on) {
        resize();
        const count = Math.min(140, Math.round((width * height) / 11000));
        flakes = Array.from({ length: count }, () => flake(true));
        tick();
      } else {
        ctx.clearRect(0, 0, width, height);
      }
    }

    snowButton.addEventListener("click", function () {
      setSnow(snowButton.getAttribute("aria-pressed") !== "true");
    });
    window.addEventListener("resize", function () {
      if (snowButton.getAttribute("aria-pressed") === "true") resize();
    });
    if (storage.get("wichtel-snow") === "1") setSnow(true);
  }

  /* --- Hintergrundmusik ------------------------------------------------------ */

  const musicButton = document.getElementById("music-toggle");
  const tracksEl = document.getElementById("music-tracks");
  if (musicButton && tracksEl) {
    const tracks = JSON.parse(tracksEl.textContent);
    const audio = new Audio();
    audio.volume = 0.3;
    audio.preload = "auto";

    let state = null;
    try { state = JSON.parse(storage.get("wichtel-music")); } catch (e) { state = null; }
    if (!state || typeof state !== "object") {
      state = { on: true, track: Math.floor(Math.random() * tracks.length), time: 0 };
    }
    if (!(state.track >= 0 && state.track < tracks.length)) state.track = 0;

    function save() {
      state.time = audio.currentTime || 0;
      storage.set("wichtel-music", JSON.stringify(state));
    }

    function render() {
      musicButton.textContent = state.on ? "🎵" : "🔇";
      musicButton.setAttribute("aria-pressed", state.on ? "true" : "false");
      musicButton.classList.toggle("playing", state.on && !audio.paused);
      musicButton.classList.toggle("waiting", state.on && audio.paused);
      musicButton.title = state.on ? (audio.paused ? "Musik startet beim nächsten Tippen" : "Musik aus") : "Musik an";
    }

    function load(index, time) {
      state.track = index;
      audio.src = tracks[index];
      if (time) {
        audio.addEventListener("loadedmetadata", function seek() {
          if (time < audio.duration) audio.currentTime = time;
        }, { once: true });
      }
    }

    // Browser erlauben Musik erst nach der ersten Berührung der Seite. Welches Ereignis als
    // "Berührung" zählt, ist unterschiedlich (am Handy z. B. erst touchend/click, nicht
    // pointerdown) – darum auf alle hören und erst aufhören, wenn die Musik wirklich läuft.
    const GESTURES = ["pointerdown", "pointerup", "mousedown", "touchend", "click", "keydown"];
    function onGesture(event) {
      if (event.target.closest && event.target.closest("#music-toggle")) return;
      if (state.on && audio.paused) play();
    }
    function waitForGesture() {
      GESTURES.forEach(function (type) { document.addEventListener(type, onGesture, true); });
    }
    function stopWaiting() {
      GESTURES.forEach(function (type) { document.removeEventListener(type, onGesture, true); });
    }
    audio.addEventListener("playing", stopWaiting);

    function play() {
      const result = audio.play();
      if (result && result.catch) result.catch(waitForGesture);
    }

    audio.addEventListener("ended", function () {
      load((state.track + 1) % tracks.length, 0);
      play();
    });
    audio.addEventListener("play", render);
    audio.addEventListener("pause", render);
    audio.addEventListener("error", function () {
      if (tracks.length > 1) { load((state.track + 1) % tracks.length, 0); if (state.on) play(); }
    });

    musicButton.addEventListener("click", function () {
      if (state.on && audio.paused) {
        // Musik ist an, wartet aber noch auf eine Berührung -> jetzt starten statt ausschalten.
        play();
        return;
      }
      state.on = !state.on;
      if (state.on) {
        play();
      } else {
        stopWaiting();
        audio.pause();
      }
      save();
      render();
    });

    load(state.track, state.time);
    render();
    if (state.on) play();
    setInterval(save, 2000);
    window.addEventListener("pagehide", save);
  }
})();
