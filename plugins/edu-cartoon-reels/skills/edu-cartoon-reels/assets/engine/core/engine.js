// Движок ролика: таймлайн из scenario.json, прыжки, камера, подписи, звук, экспорт 60 fps.
// Всё детерминировано: кадр зависит только от времени t, поэтому просмотр и экспорт совпадают.
// Сцена и персонаж подключаются сборщиком под именами ./scene.js и ./character.js.
import * as THREE from 'three';
import { V3, lerp, clamp, ease, easeOut, easeOutBack, elastic, lerpAngle } from './util.js';
import { W, H, SAFE_ZONES, contentBox } from './safe-zones.js';
import { KEYS, NEUTRAL, CROUCH, AIR, TUCK, talkPose, wavePose, fallPose, mixPose, applyPose } from './rig.js';
import { createCharacter } from './character.js';
import { buildScene, SCENE_INFO } from './scene.js';

// Значения по умолчанию для таймингов (секунды). Переопределяются в scenario.timing и в stops[i].timing.
export const DEFAULT_TIMING = {
  crouch: .15,       // присед перед прыжком
  jumpTime: .75,     // время в воздухе
  jumpHeight: null,  // null = авто по дистанции
  cameraOut: null,   // за сколько камера отъезжает на общий план (null = к середине прыжка)
  cameraIn: .8,      // за сколько наезжает на крупный план после
  voiceDelay: .2,    // пауза между приземлением и началом фразы
  pad: .4,           // запас после конца фразы до следующего прыжка
  minHold: 5,        // минимальная длительность остановки (прыжок + рассказ)
  speed: 1,          // множитель скорости анимации прыжка/камеры (0.5 = замедление)
  readSpeed: 1.0,    // скорость появления слов на карточке относительно длины фразы
};

const UI_TEXT = {
  uk: { sound: 'Клікни, щоб увімкнути звук', export: '⬇ Відео 60 fps', audio: 'Готую звук…', render: 'Рендер 60 fps', enc: 'Кодую звук…', done: 'Готово! Відео завантажено', noAudio: 'Готово (без звуку)', err: 'Помилка експорту: ', noCodecs: 'Потрібен свіжий Chrome (WebCodecs).' },
  ru: { sound: 'Кликни, чтобы включить звук', export: '⬇ Видео 60 fps', audio: 'Готовлю звук…', render: 'Рендер 60 fps', enc: 'Кодирую звук…', done: 'Готово! Видео скачано', noAudio: 'Готово (без звука)', err: 'Ошибка экспорта: ', noCodecs: 'Нужен свежий Chrome (WebCodecs).' },
  en: { sound: 'Click to enable sound', export: '⬇ Video 60 fps', audio: 'Rendering audio…', render: 'Rendering 60 fps', enc: 'Encoding audio…', done: 'Done! Video downloaded', noAudio: 'Done (no audio)', err: 'Export error: ', noCodecs: 'Needs a recent Chrome (WebCodecs).' },
};

const VOWELS = /[aeiouyаеєиіїоуюяёэы]/gi;
export const syllables = s => ((s || '').match(VOWELS) || []).length;
const estDur = s => s ? syllables(s) / 4.6 + .25 : 0;   // оценка длины фразы до записи голоса

export function start() {
  const S = window.SCENARIO, VO = window.VOICE || null;
  const T0 = { ...DEFAULT_TIMING, ...(S.timing || {}) };
  const L = UI_TEXT[S.lang] || UI_TEXT.uk;
  const params = new URLSearchParams(location.search);
  if (params.has('clean')) document.body.classList.add('clean');
  const B = contentBox(S.platform || 'universal');
  const n = S.stops.length;

  /* ---------- renderer / scene ---------- */
  const stage = document.getElementById('stage');
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(1); renderer.setSize(W, H, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  stage.insertBefore(renderer.domElement, stage.firstChild);
  const scene = new THREE.Scene();
  {
    const stops = S.background || SCENE_INFO.background || ['#ffd9e8', '#e9e4ff', '#c9ecff'];
    const c = document.createElement('canvas'); c.width = 4; c.height = 512;
    const g = c.getContext('2d'), gr = g.createLinearGradient(0, 0, 0, 512);
    stops.forEach((col, i) => gr.addColorStop(i / Math.max(1, stops.length - 1), col));
    g.fillStyle = gr; g.fillRect(0, 0, 4, 512);
    const tx = new THREE.CanvasTexture(c); tx.colorSpace = THREE.SRGBColorSpace; scene.background = tx;
  }
  const camera = new THREE.PerspectiveCamera(50, W / H, .1, 200);
  scene.add(new THREE.HemisphereLight(0xffffff, 0xffc9d9, 1.6));
  const sun = new THREE.DirectionalLight(0xfff4e6, 2.4);
  sun.position.set(7, 18, 11); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -11, right: 11, top: 11, bottom: -11, near: 1, far: 50 });
  sun.shadow.bias = -.0005; sun.shadow.normalBias = .02; scene.add(sun);
  const rim = new THREE.DirectionalLight(0xa8d8ff, 1.2); rim.position.set(-8, 6, -10); scene.add(rim);

  const world = buildScene(scene);
  const hero = createCharacter(S.character || {});
  scene.add(hero.root);

  // облачко пыли при приземлении
  const puffMat = new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: .8, depthWrite: false });
  const puff = new THREE.Group(), puffBalls = [];
  for (let i = 0; i < 10; i++) { const b = new THREE.Mesh(new THREE.SphereGeometry(1, 10, 8), puffMat); puff.add(b); puffBalls.push(b); }
  scene.add(puff);

  /* ---------- таймлайн ---------- */
  const timingFor = j => {
    const own = j < n ? S.stops[j].timing : (S.outro && S.outro.timing);
    const o = { ...T0, ...(own || {}) };
    if (o.speed && o.speed !== 1) { o.crouch /= o.speed; o.jumpTime /= o.speed; o.cameraIn /= o.speed; if (o.cameraOut != null) o.cameraOut /= o.speed; }
    if (o.cameraOut == null) o.cameraOut = o.crouch + o.jumpTime * .53;
    o.land = o.crouch + o.jumpTime;
    return o;
  };
  // индекс фраз: 0 = вступление, 1..n = остановки, n+1 = финал
  const voiceText = i => i === 0 ? S.intro.voice : i <= n ? S.stops[i - 1].voice : S.outro.voice;
  const vd = i => VO && VO[i] ? VO[i].dur : estDur(voiceText(i));
  const intro = { voiceAt: .4, duration: 2.6, dropAt: .9, landAt: 1.5, ...(S.intro || {}) };
  const TIM = [], VSTART = [intro.voiceAt];
  const JT = [Math.max(intro.duration, intro.voiceAt + vd(0) + .15)];
  for (let j = 0; j < n; j++) {
    const o = timingFor(j); TIM.push(o);
    VSTART.push(JT[j] + o.land + o.voiceDelay);
    o.hold = Math.max(o.minHold, o.land + o.voiceDelay + vd(j + 1) + o.pad);
    JT.push(JT[j] + o.hold);
  }
  const OT = timingFor(n); TIM.push(OT);
  const outro = { duration: 3.4, voiceDelay: .3, trick: 'flip', stand: S.stops[0].key, ...(S.outro || {}) };
  VSTART.push(JT[n] + OT.land + outro.voiceDelay);
  const DUR = Math.max(JT[n] + outro.duration, VSTART[n + 1] + vd(n + 1) + .7);
  window.__timeline = { JT, VSTART, DUR };

  const keyOf = j => j < n ? S.stops[j].key : outro.stand;
  const STAND = [...Array(n + 1)].map((_, j) => {
    const st = world.stops[keyOf(j)];
    if (!st) throw new Error(`Сцена не знает точку "${keyOf(j)}". Есть: ${Object.keys(world.stops).join(', ')}`);
    return st.stand;
  });
  const TRICK = [...S.stops.map(s => s.trick || 'none'), outro.trick];

  /* ---------- камера ---------- */
  const fr = { offsetY: .3, distScale: 1.12, ...(S.framing || {}) };
  const cam = (t, az, el, d, fov) => ({ t, az, el, d, fov });
  const WIDE = world.cams.wide, INTRO = world.cams.intro || world.cams.wide;
  const CLOSE = [...Array(n)].map((_, j) => {
    const c = world.stops[keyOf(j)].cam;
    return cam(STAND[j].clone().add(new V3(0, (c.ty || 0) + fr.offsetY, 0)), c.az, c.el, c.d * fr.distScale, c.fov || 40);
  });
  CLOSE.push(world.cams.outro || cam(STAND[n].clone().add(new V3(0, 1, 0)), .6, .55, 15, 44));
  const camPos = c => new V3(Math.sin(c.az) * Math.cos(c.el), Math.sin(c.el), Math.cos(c.az) * Math.cos(c.el)).multiplyScalar(c.d).add(c.t);
  const blendCam = (a, b, k) => cam(a.t.clone().lerp(b.t, k), lerpAngle(a.az, b.az, k), lerp(a.el, b.el, k), lerp(a.d, b.d, k), lerp(a.fov, b.fov, k));
  const yawTo = (from, c) => { const p = camPos(c); return Math.atan2(p.x - from.x, p.z - from.z); };
  const TALKYAW = CLOSE.map((c, j) => yawTo(STAND[j], c));
  const INTROYAW = yawTo(STAND[0], WIDE);

  const segAt = t => { let j = 0; while (j < n && t >= JT[j + 1]) j++; return j; };
  function camAt(t) {
    if (t < JT[0]) return blendCam(INTRO, WIDE, ease(t / JT[0]));
    const j = segAt(t), u = t - JT[j], o = TIM[j];
    const prev = j === 0 ? WIDE : CLOSE[j - 1];
    let c;
    if (u < o.cameraOut) c = blendCam(prev, WIDE, ease(u / o.cameraOut));
    else if (j === n) c = blendCam(WIDE, CLOSE[n], ease(clamp((u - o.cameraOut) / 2.6)));
    else {
      const k = (u - o.cameraOut) / o.cameraIn;
      c = blendCam(WIDE, CLOSE[j], easeOutBack(clamp(k), 1.3));
      if (k > 1) { const h = clamp((u - o.cameraOut - o.cameraIn) / Math.max(.5, o.hold - o.cameraOut - o.cameraIn)); c.d *= 1 - .07 * h; c.az += .07 * Math.sin(h * 2.2); }
    }
    if (u > o.land && u < o.land + .35) { const a = .07 * (1 - (u - o.land) / .35); c.t = c.t.clone().add(new V3(Math.sin(u * 83) * a, Math.sin(u * 97) * a, 0)); }
    return c;
  }

  /* ---------- персонаж ---------- */
  const sqz = v => 1 - .28 * Math.exp(-v * 9) * Math.cos(v * 22);
  function heroAt(t) {
    const o = { pos: new V3(), yaw: 0, flip: 0, sy: 1, drop: 0, pose: null, hidden: false };
    if (t < JT[0]) {
      o.yaw = INTROYAW; o.pos.copy(STAND[0]);
      if (t < intro.landAt) { const p = clamp((t - intro.dropAt) / (intro.landAt - intro.dropAt)); o.pos.y += 14 * (1 - p * p); o.pose = fallPose(t); o.sy = 1 + .12 * p; o.hidden = t < intro.dropAt; }
      else { const v = t - intro.landAt, w = ease(clamp(v / .4)); o.sy = sqz(v); o.pose = mixPose(CROUCH, wavePose(t), w); o.drop = .2 * (1 - w); }
      return o;
    }
    const j = segAt(t), u = t - JT[j], tm = TIM[j];
    const A = j === 0 ? STAND[0] : STAND[j - 1], Bp = STAND[j];
    const yawA = j === 0 ? INTROYAW : TALKYAW[j - 1], yawB = TALKYAW[j];
    const dx = Bp.x - A.x, dz = Bp.z - A.z, dist = Math.hypot(dx, dz);
    const travel = dist < .1 ? yawB : Math.atan2(dx, dz);
    const prevPose = j === 0 ? wavePose(t) : talkPose(t), endPose = j === n ? wavePose(t) : talkPose(t);
    const trick = TRICK[j];
    if (u < tm.crouch) {
      const c = ease(u / tm.crouch);
      o.pos.copy(A); o.pose = mixPose(prevPose, CROUCH, c); o.drop = .2 * c; o.sy = 1 - .1 * c; o.yaw = lerpAngle(yawA, travel, c);
    } else if (u < tm.land) {
      const p = (u - tm.crouch) / tm.jumpTime;
      const h = tm.jumpHeight ?? (dist < .1 ? 1.1 : 1.4 + dist * .22 + Math.abs(Bp.y - A.y) * .3);
      o.pos.lerpVectors(A, Bp, p); o.pos.y = lerp(A.y, Bp.y, p) + h * 4 * p * (1 - p);
      o.yaw = travel;
      const mid = trick === 'flip' ? TUCK : AIR;
      o.pose = p < .2 ? mixPose(CROUCH, mid, ease(p / .2)) : p > .78 ? mixPose(mid, CROUCH, ease((p - .78) / .22) * .7) : mid;
      if (trick === 'flip') o.flip = Math.PI * 2 * ease(clamp((p - .1) / .75));
      if (trick === 'twist') o.yaw += Math.PI * 2 * ease(p);
      o.sy = p < .3 ? 1 + .2 * Math.sin(Math.PI * p / .3) : 1;
    } else {
      const v = u - tm.land, w = ease(clamp(v / .45));
      o.pos.copy(Bp); o.sy = sqz(v);
      o.pose = mixPose(mixPose(NEUTRAL, CROUCH, .75), endPose, w); o.drop = .17 * (1 - w);
      o.yaw = lerpAngle(travel, yawB, ease(clamp(v / .4)));
    }
    return o;
  }
  // рот: по огибающей записанного голоса, без записи — процедурно в окнах фраз
  function mouthAt(t) {
    for (let i = 0; i < VSTART.length; i++) {
      const u = t - VSTART[i], d = vd(i);
      if (u < 0 || u >= d) continue;
      if (VO && VO[i]) { const e = VO[i].env, f = u * 30, k = Math.floor(f); return clamp(lerp(e[k] || 0, e[k + 1] || 0, f - k) * 1.25); }
      return clamp(.5 + .5 * Math.sin(t * 19) * Math.sin(t * 7.3 + 1));
    }
    return 0;
  }
  const LANDINGS = [[intro.landAt, STAND[0]], ...JT.map((s, j) => [s + TIM[j].land, STAND[j]])];

  /* ---------- кадр ---------- */
  function update(t) {
    for (const k in world.objects) {
      const O = world.objects[k], from = O.appearFrom ?? 0;
      let s = lerp(from, 1, elastic(clamp((t - (O.appear || 0)) / .65)));
      if (from > 0 && t < .02) s = from;
      let boing = 1;
      if (O.boing !== false) for (let j = 1; j <= n; j++) if (keyOf(j) === k) { const v = t - (JT[j] + TIM[j].land); if (v > 0 && v < 1.2) boing *= 1 + .07 * Math.exp(-v * 6) * Math.sin(v * 28); }
      O.group.scale.setScalar(Math.max(.0001, s * boing));
      O.group.visible = s > .001;
      let ei = 0;
      for (let j = 0; j < n; j++) if (S.stops[j].key === k) { const u = t - JT[j], tm = TIM[j]; if (u > tm.land && u < tm.hold) ei = (.22 + .14 * Math.sin(t * 7)) * clamp((u - tm.land) / .3) * clamp((tm.hold - u) / .3); }
      for (const m of O.mats || []) { if (!m.emissive.equals(m.color)) m.emissive.copy(m.color); m.emissiveIntensity = ei; }
    }
    world.update && world.update(t);
    const st = heroAt(t);
    hero.root.visible = !st.hidden;
    hero.root.position.copy(st.pos); hero.root.rotation.y = st.yaw;
    const sxz = 1 / Math.sqrt(st.sy);
    hero.root.scale.set(hero.scale * sxz, hero.scale * st.sy, hero.scale * sxz);
    hero.flip.rotation.x = st.flip; hero.body.position.y = -1.0 - st.drop;
    applyPose(hero.J, st.pose || talkPose(t));
    hero.setBlink((t % 2.9) < .12 ? .12 : 1);
    hero.setMouth(mouthAt(t));
    let Lnd = null; for (const l of LANDINGS) if (t >= l[0] && t - l[0] < .6) Lnd = l;
    puff.visible = !!Lnd;
    if (Lnd) {
      const e = (t - Lnd[0]) / .6; puff.position.copy(Lnd[1]); puffMat.opacity = .85 * (1 - e);
      puffBalls.forEach((b, i) => { const a = i / puffBalls.length * 6.283, r = .25 + 1.1 * easeOut(e); b.position.set(Math.cos(a) * r, .08 + .25 * e, Math.sin(a) * r); b.scale.setScalar(.16 * (1 - e * .6)); });
    }
    const c = camAt(t);
    camera.fov = c.fov; camera.updateProjectionMatrix(); camera.position.copy(camPos(c)); camera.lookAt(c.t);
  }

  /* ---------- 2D-слой: подписи (рисуются в canvas, попадают в экспорт) ---------- */
  const ov = document.getElementById('ov'); ov.width = W; ov.height = H;
  const g = ov.getContext('2d');
  const FONT = S.font || 'Nunito';
  const F = (w, s) => `${w} ${s}px ${FONT}, "Arial Rounded MT Bold", system-ui, sans-serif`;
  const BW = B.x1 - B.x0;
  const fitSize = (txt, weight, size, maxW) => { g.font = F(weight, size); const w = g.measureText(txt).width; return w > maxW ? Math.floor(size * maxW / w) : size; };
  function layoutWords(text, maxW, font) {
    g.font = font; const words = text.split(' '), lines = [[]], sp = g.measureText(' ').width; let x = 0;
    for (const w of words) { const ww = g.measureText(w).width; if (x + ww > maxW && lines[lines.length - 1].length) { lines.push([]); x = 0; } lines[lines.length - 1].push({ w, x }); x += ww + sp; }
    return lines;
  }
  const popIn = (t, a, d, inDur = .35) => { const ti = clamp((t - a) / inDur), to = d == null ? 0 : clamp((t - d) / .25); return { show: ti > 0 && to < 1, s: easeOutBack(ti, 1.8) * (1 - .12 * to), a: clamp(ti * 3) * (1 - to), to }; };
  const shadowed = fn => { g.save(); g.shadowColor = 'rgba(60,30,90,.28)'; g.shadowBlur = 40; g.shadowOffsetY = 14; fn(); g.restore(); };
  const accent = S.accent || '#7c5cff';

  function drawCard(i, t) {
    const st = S.stops[i], tm = TIM[i], a = JT[i] + tm.land + .05, d = JT[i + 1];
    const p = popIn(t, a, d); if (!p.show) return;
    const pad = 46, x = B.x0, w = BW;
    let bodySize = 50, bodyFont = F(800, bodySize), lines = layoutWords(st.text, w - pad * 2, bodyFont);
    if (lines.length > 3) { bodySize = 44; bodyFont = F(800, bodySize); lines = layoutWords(st.text, w - pad * 2, bodyFont); }
    const lh = Math.round(bodySize * 1.32);
    const titleSize = fitSize(st.title, 900, 84, w - pad * 2);
    const h = pad + 56 + 22 + titleSize + (st.sub ? 44 : 0) + 14 + lines.length * lh + pad - 10;
    const y = B.y1 - h + 40 * p.to;
    g.save(); g.globalAlpha = p.a;
    g.translate(x + w / 2, y + h); g.scale(p.s, p.s); g.translate(-(x + w / 2), -(y + h));
    shadowed(() => { g.fillStyle = st.color; g.beginPath(); g.roundRect(x, y + 16, w, h, 48); g.fill(); });
    g.fillStyle = '#ffffff'; g.beginPath(); g.roundRect(x, y, w, h, 48); g.fill();
    g.fillStyle = st.color; g.beginPath(); g.roundRect(x + pad, y + pad, 140, 56, 28); g.fill();
    g.fillStyle = '#fff'; g.font = F(900, 32); g.textBaseline = 'middle'; g.textAlign = 'center';
    g.fillText(`${i + 1} / ${n}`, x + pad + 70, y + pad + 30);
    g.textAlign = 'left'; g.textBaseline = 'alphabetic';
    let cy = y + pad + 56 + 22 + titleSize * .82;
    g.fillStyle = st.color; g.font = F(900, titleSize); g.fillText(st.title, x + pad, cy);
    if (st.sub) { cy += 44; g.fillStyle = '#8a86a6'; g.font = F(800, 34); g.fillText(st.sub, x + pad, cy); }
    cy += 14;
    g.font = bodyFont; g.fillStyle = '#2b2740';
    const total = lines.reduce((s, l) => s + l.length, 0);
    const REV = Math.max(.6, vd(i + 1) * .85 / tm.readSpeed);
    const shown = Math.ceil(clamp((t - a - .15) / REV) * total); let k = 0;
    lines.forEach((ln, li) => {
      const ly = cy + bodySize * 1.05 + li * lh;
      for (const wd of ln) {
        if (k++ >= shown) break;
        const age = clamp((t - a - .15 - (k - 1) / total * REV) / .18);
        g.globalAlpha = p.a * age; g.fillText(wd.w, x + pad + wd.x, ly + 12 * (1 - age));
      }
    });
    g.restore();
  }
  function strokeText(txt, x, y, size, fill, stroke) {
    size = fitSize(txt, 900, size, BW);
    g.font = F(900, size); g.textAlign = 'center'; g.lineJoin = 'round';
    g.lineWidth = size * .2; g.strokeStyle = stroke; g.strokeText(txt, x, y);
    g.fillStyle = fill; g.fillText(txt, x, y);
  }
  const cx = (B.x0 + B.x1) / 2;
  function drawOverlay(t) {
    g.clearRect(0, 0, W, H);
    // вступление
    const ti = S.title || {};
    const pi = popIn(t, .25, JT[0] - .25, .5);
    if (pi.show) {
      const y0 = B.y0;
      g.save(); g.globalAlpha = pi.a; g.translate(cx, y0 + 220); g.scale(pi.s, pi.s); g.translate(-cx, -(y0 + 220));
      if (ti.kicker) {
        g.font = F(900, 34); const kw = Math.min(BW, g.measureText(ti.kicker).width + 80);
        g.fillStyle = accent; g.beginPath(); g.roundRect(cx - kw / 2, y0, kw, 66, 33); g.fill();
        g.fillStyle = '#fff'; g.textAlign = 'center'; g.fillText(ti.kicker, cx, y0 + 45);
      }
      shadowed(() => strokeText(ti.line1 || '', cx, y0 + 196, 116, '#fff', accent));
      shadowed(() => strokeText(ti.line2 || '', cx, y0 + 336, 150, ti.color2 || '#ffe14d', ti.stroke2 || '#ff4f86'));
      g.restore();
    }
    // плашка темы + прогресс
    if (t > JT[0] + .1 && t < JT[n] + .4) {
      const a = clamp((t - JT[0] - .1) / .3) * clamp((JT[n] + .4 - t) / .3);
      g.save(); g.globalAlpha = a; g.textAlign = 'center';
      const pill = S.topic || '';
      if (pill) {
        g.font = F(900, 32); const pw = Math.min(BW, g.measureText(pill).width + 80);
        g.fillStyle = 'rgba(255,255,255,.9)'; g.beginPath(); g.roundRect(cx - pw / 2, B.y0, pw, 62, 31); g.fill();
        g.fillStyle = '#4b3f8f'; g.fillText(pill, cx, B.y0 + 43);
      }
      let cur = -1; for (let j = 0; j < n; j++) if (t >= JT[j] + TIM[j].land) cur = j;
      const gap = Math.min(46, (BW - 40) / n);
      for (let j = 0; j < n; j++) {
        const on = j <= cur, x = cx + (j - (n - 1) / 2) * gap;
        g.fillStyle = on ? S.stops[j].color : 'rgba(255,255,255,.75)';
        g.beginPath(); g.arc(x, B.y0 + 92, j === cur ? 13 : 9, 0, 7); g.fill();
      }
      g.restore();
    }
    // приветствие над головой
    if (intro.hello) {
      const pb = popIn(t, intro.landAt + .15, JT[0] - .05, .3);
      if (pb.show) {
        const v = new V3(); hero.J.head.getWorldPosition(v); v.y += .75; v.project(camera);
        const bx = clamp((v.x + 1) / 2 * W, B.x0 + 160, B.x1 - 160), by = Math.max(B.y0 + 120, (1 - v.y) / 2 * H);
        g.save(); g.globalAlpha = pb.a; g.translate(bx, by); g.scale(pb.s, pb.s);
        g.font = F(900, 54); const bw = g.measureText(intro.hello).width + 80;
        shadowed(() => { g.fillStyle = '#fff'; g.beginPath(); g.roundRect(-bw / 2, -110, bw, 96, 48); g.fill(); g.beginPath(); g.moveTo(-20, -18); g.lineTo(10, 18); g.lineTo(26, -18); g.fill(); });
        g.fillStyle = '#ff4f86'; g.textAlign = 'center'; g.fillText(intro.hello, 0, -44);
        g.restore();
      }
    }
    for (let i = 0; i < n; i++) drawCard(i, t);
    // финал
    const po = popIn(t, JT[n] + OT.land + .1, null, .45);
    if (po.show) {
      const lines = Array.isArray(outro.title) ? outro.title : layoutWords(outro.title || '', BW - 100, F(900, 72)).map(l => l.map(w => w.w).join(' '));
      const h = 110 + lines.length * 84 + 150, y = B.y1 - h;
      g.save(); g.globalAlpha = po.a; g.translate(cx, y + h / 2); g.scale(po.s, po.s); g.translate(-cx, -(y + h / 2));
      shadowed(() => { g.fillStyle = accent; g.beginPath(); g.roundRect(B.x0, y + 16, BW, h, 56); g.fill(); });
      g.fillStyle = '#fff'; g.beginPath(); g.roundRect(B.x0, y, BW, h, 56); g.fill();
      g.textAlign = 'center'; g.fillStyle = '#2b2740';
      lines.forEach((ln, i) => { g.font = F(900, fitSize(ln, 900, 72, BW - 80)); g.fillText(ln, cx, y + 110 + i * 84); });
      const dy = y + 110 + lines.length * 84 - 14;
      S.stops.forEach((s, j) => { const k = clamp((t - JT[n] - OT.land - .4 - j * .08) / .3); g.fillStyle = s.color; g.beginPath(); g.arc(cx + (j - (n - 1) / 2) * Math.min(74, (BW - 80) / n), dy, 24 * easeOutBack(k, 2), 0, 7); g.fill(); });
      if (outro.sub) { g.fillStyle = '#ff4f86'; g.font = F(900, 46); g.fillText(outro.sub, cx, dy + 84); }
      g.restore();
    }
    // отладка безопасных зон: ?safe
    if (params.has('safe')) {
      g.save(); g.lineWidth = 4;
      const cols = { tiktok: '#00e5ff', reels: '#ff2fb3', shorts: '#ff3b30' };
      for (const [k, z] of Object.entries(SAFE_ZONES)) { if (!cols[k]) continue; g.strokeStyle = cols[k]; g.strokeRect(z.left, z.top, W - z.left - z.right, H - z.top - z.bottom); }
      g.fillStyle = 'rgba(255,0,0,.18)'; const z = B.zone;
      g.fillRect(0, 0, W, z.top); g.fillRect(0, H - z.bottom, W, z.bottom); g.fillRect(W - z.right, 0, z.right, H); g.fillRect(0, 0, z.left, H);
      g.restore();
    }
  }

  /* ---------- звук: синтез эффектов + озвучка ---------- */
  const A = { sfx: .55, voice: 1, ...(S.audio || {}) };
  let AC = null, sfxGain = null, voiceGain = null, muted = false, prevT = -1, VBUF = null, voiceReady = Promise.resolve(), vSrc = null, vIdx = -1;
  const b64buf = b64 => { const bin = atob(b64), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u.buffer; };
  const SFX = {
    bulk: [{ f0: 170, f1: 850, dur: .17, vol: .6 }, { f0: 300, f1: 1400, dur: .12, vol: .22, at: .07 }],
    bigBulk: [{ f0: 110, f1: 620, dur: .24, vol: .7 }, { f0: 220, f1: 1100, dur: .16, vol: .3, at: .09 }, { f0: 400, f1: 1700, dur: .1, vol: .15, at: .17 }],
    jump: [{ type: 'triangle', f0: 230, f1: 700, dur: .22, vol: .18 }],
    pop: [{ f0: 700, f1: 1500, dur: .08, vol: .14 }],
  };
  function playTone(ctx, dest, when, { type = 'sine', f0, f1, dur, vol = .5, at = 0 }) {
    const t0 = when + at, osc = ctx.createOscillator(), gn = ctx.createGain();
    osc.type = type; osc.frequency.setValueAtTime(f0, t0); osc.frequency.exponentialRampToValueAtTime(f1, t0 + dur * .7);
    gn.gain.setValueAtTime(.0001, t0); gn.gain.exponentialRampToValueAtTime(vol, t0 + .008); gn.gain.exponentialRampToValueAtTime(.0001, t0 + dur);
    osc.connect(gn).connect(dest); osc.start(t0); osc.stop(t0 + dur + .03);
  }
  const playSfxAt = (ctx, dest, when, name) => SFX[name].forEach(p => playTone(ctx, dest, when, p));
  const EVENTS = [
    [.25, 'pop'], ...Object.values(world.objects).filter(o => (o.appear || 0) > .2).map(o => [o.appear, 'pop']),
    [intro.landAt, 'bigBulk'], ...(intro.hello ? [[intro.landAt + .15, 'pop']] : []),
    ...JT.flatMap((s, j) => [[s + TIM[j].crouch, 'jump'], [s + TIM[j].land, j === n ? 'bigBulk' : 'bulk']]),
    [JT[n] + OT.land + .1, 'pop'],
  ].sort((a, b) => a[0] - b[0]);

  function initAudio() {
    if (!AC) {
      AC = new (window.AudioContext || window.webkitAudioContext)();
      const master = AC.createGain(); master.gain.value = .95; master.connect(AC.destination);
      sfxGain = AC.createGain(); sfxGain.gain.value = A.sfx; sfxGain.connect(master);
      voiceGain = AC.createGain(); voiceGain.gain.value = A.voice; voiceGain.connect(master);
      voiceReady = VO ? Promise.all(VO.map(v => v ? AC.decodeAudioData(b64buf(v.b64)) : null)).then(b => { VBUF = b; }) : Promise.resolve();
      if (tNow < 3) { tNow = 0; prevT = -1; }
    }
    if (AC.state !== 'running') AC.resume();
    document.getElementById('snd').style.display = 'none';
    return voiceReady;
  }
  function playSfx(a, b) {
    if (!AC || AC.state !== 'running' || muted || b <= a || b - a > .2) return;
    for (const [et, name] of EVENTS) if (et > a && et <= b) playSfxAt(AC, sfxGain, AC.currentTime, name);
  }
  const stopVoice = () => { if (vSrc) { try { vSrc.stop(); } catch (e) {} vSrc = null; } vIdx = -1; };
  function syncVoice(t) {
    if (!VBUF || AC.state !== 'running' || !playing || muted || exporting) { stopVoice(); return; }
    let k = -1;
    for (let i = 0; i < VSTART.length; i++) if (VBUF[i] && t >= VSTART[i] && t < VSTART[i] + VO[i].dur) { k = i; break; }
    if (k !== vIdx) {
      stopVoice();
      if (k >= 0) { const s = AC.createBufferSource(); s.buffer = VBUF[k]; s.connect(voiceGain); s.start(0, t - VSTART[k]); vSrc = s; }
      vIdx = k;
    }
  }

  /* ---------- управление ---------- */
  let tNow = 0, playing = true, last = performance.now(), exporting = false;
  const $ = id => document.getElementById(id);
  const seek = $('seek'), timeEl = $('time'), playBtn = $('play');
  $('snd').textContent = L.sound; $('rec').textContent = L.export;
  addEventListener('pointerdown', e => { if (!e.target.closest('#ui')) initAudio(); });
  addEventListener('keydown', initAudio);
  $('snd').onclick = initAudio;
  const setPlaying = p => { playing = p; playBtn.textContent = p ? '❚❚' : '▶'; };
  playBtn.onclick = () => setPlaying(!playing);
  $('restart').onclick = () => { tNow = 0; prevT = -1; setPlaying(true); };
  $('mute').onclick = () => { muted = !muted; $('mute').textContent = muted ? '🔇' : '🔊'; };
  seek.max = DUR;
  seek.oninput = () => { tNow = +seek.value; prevT = tNow; setPlaying(false); };
  addEventListener('keydown', e => { if (e.code === 'Space') { e.preventDefault(); setPlaying(!playing); } if (e.key === 'r') { tNow = 0; prevT = -1; setPlaying(true); } });
  const renderAt = t => { update(t); renderer.render(scene, camera); drawOverlay(t); };

  /* ---------- экспорт: покадрово, ровно FPS кадров в секунду ---------- */
  const EX = { fps: 60, bitrate: 20e6, ...(S.export || {}) };
  async function renderAudioOffline(limit) {
    const sr = 48000, ctx = new OfflineAudioContext(1, Math.ceil((limit + .2) * sr), sr);
    const m = ctx.createGain(); m.gain.value = .95; m.connect(ctx.destination);
    const sg = ctx.createGain(); sg.gain.value = A.sfx; sg.connect(m);
    const vg = ctx.createGain(); vg.gain.value = A.voice; vg.connect(m);
    for (const [et, name] of EVENTS) if (et < limit) playSfxAt(ctx, sg, et, name);
    if (VO) {
      const bufs = await Promise.all(VO.map(v => v ? ctx.decodeAudioData(b64buf(v.b64)) : null));
      bufs.forEach((b, i) => { if (!b) return; const s = ctx.createBufferSource(); s.buffer = b; s.connect(vg); s.start(VSTART[i]); });
    }
    return ctx.startRendering();
  }
  async function pickConfig(list, Cls) {
    for (const c of list) { try { if ((await Cls.isConfigSupported(c)).supported) return c; } catch (e) {} }
    return null;
  }
  async function exportVideo() {
    if (exporting) return;
    const badge = $('recbadge');
    if (!window.VideoEncoder) { alert(L.noCodecs); return; }
    exporting = true; setPlaying(false); stopVoice();
    badge.style.display = 'block'; badge.textContent = L.audio;
    try {
      const { Muxer, ArrayBufferTarget } = await import('https://cdn.jsdelivr.net/npm/mp4-muxer@5.2.1/build/mp4-muxer.mjs');
      const FPS = EX.fps, LIM = Math.min(DUR, +params.get('exportsec') || DUR);
      const vcfg = await pickConfig(['avc1.640033', 'avc1.4d0033', 'avc1.42e033', 'avc1.640034'].map(codec => ({ codec, width: W, height: H, bitrate: EX.bitrate, framerate: FPS, avc: { format: 'avc' } })), VideoEncoder);
      if (!vcfg) throw new Error('H.264 encoder unavailable');
      const audio = await renderAudioOffline(LIM), sr = audio.sampleRate;
      const acfg = window.AudioEncoder ? await pickConfig([
        { codec: 'mp4a.40.2', sampleRate: sr, numberOfChannels: 1, bitrate: 192000 },
        { codec: 'opus', sampleRate: sr, numberOfChannels: 1, bitrate: 160000 },
      ], AudioEncoder) : null;
      const target = new ArrayBufferTarget();
      const muxer = new Muxer({
        target, fastStart: 'in-memory', firstTimestampBehavior: 'offset',
        video: { codec: 'avc', width: W, height: H, frameRate: FPS },
        ...(acfg ? { audio: { codec: acfg.codec === 'opus' ? 'opus' : 'aac', sampleRate: sr, numberOfChannels: 1 } } : {}),
      });
      let encErr = null;
      const venc = new VideoEncoder({ output: (c, m) => muxer.addVideoChunk(c, m), error: e => { encErr = e; } });
      venc.configure(vcfg);
      const comp = document.createElement('canvas'); comp.width = W; comp.height = H;
      const cg = comp.getContext('2d'), N = Math.round(LIM * FPS);
      for (let f = 0; f < N; f++) {
        if (encErr) throw encErr;
        renderAt(f / FPS);
        cg.drawImage(renderer.domElement, 0, 0); cg.drawImage(ov, 0, 0);
        const vf = new VideoFrame(comp, { timestamp: Math.round(f * 1e6 / FPS), duration: Math.round(1e6 / FPS) });
        venc.encode(vf, { keyFrame: f % (FPS * 2) === 0 }); vf.close();
        if (venc.encodeQueueSize > 6 || f % 15 === 0) {
          badge.textContent = `${L.render}: ${Math.round(f / N * 100)}%`;
          await new Promise(r => setTimeout(r, 0));
          while (venc.encodeQueueSize > 6) await new Promise(r => setTimeout(r, 4));
        }
      }
      await venc.flush();
      if (acfg) {
        badge.textContent = L.enc;
        const aenc = new AudioEncoder({ output: (c, m) => muxer.addAudioChunk(c, m), error: e => { encErr = e; } });
        aenc.configure(acfg);
        const data = audio.getChannelData(0), total = Math.min(data.length, Math.round(LIM * sr)), CH = 4800;
        for (let p = 0; p < total; p += CH) {
          const k = Math.min(CH, total - p);
          const ad = new AudioData({ format: 'f32-planar', sampleRate: sr, numberOfFrames: k, numberOfChannels: 1, timestamp: Math.round(p / sr * 1e6), data: data.slice(p, p + k) });
          aenc.encode(ad); ad.close();
        }
        await aenc.flush();
        if (encErr) throw encErr;
      }
      muxer.finalize();
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([target.buffer], { type: 'video/mp4' }));
      a.download = `${S.slug || 'video'}-${FPS}fps.mp4`; a.click();
      badge.textContent = acfg ? L.done : L.noAudio;
      setTimeout(() => { badge.style.display = 'none'; }, 3500);
    } catch (e) {
      console.error(e); badge.textContent = L.err + e.message;
      setTimeout(() => { badge.style.display = 'none'; }, 6000);
    } finally { exporting = false; tNow = 0; prevT = -1; }
  }
  $('rec').onclick = exportVideo;
  window.__export = exportVideo;
  window.__seek = t => { setPlaying(false); tNow = t; prevT = t; };

  function frame(now) {
    requestAnimationFrame(frame);
    if (exporting) return;
    const dt = Math.min(.1, (now - last) / 1000); last = now;
    if (playing) { tNow += dt; if (tNow > DUR + .8) tNow = 0; }
    const t = Math.min(tNow, DUR);
    if (playing) playSfx(prevT, t);
    if (AC) syncVoice(t);
    prevT = t;
    renderAt(t);
    seek.value = t; timeEl.textContent = t.toFixed(1);
  }
  const fontReady = document.fonts ? Promise.race([document.fonts.load(F(900, 40)), new Promise(r => setTimeout(r, 1500))]) : Promise.resolve();
  fontReady.then(() => {
    // прогрев шейдеров, чтобы первые секунды не дёргались
    renderAt(JT[Math.min(3, n)] + 2); renderAt(DUR - .5); renderAt(0);
    last = performance.now(); requestAnimationFrame(frame); window.__ready = true;
  });
}
