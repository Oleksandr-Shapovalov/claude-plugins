// Ядро ролика. Проигрывает биты (beats) из window.REEL: перемещения персонажей, реплики, подписи, камеру, звук.
// Всё детерминировано: кадр зависит только от времени t, поэтому превью и экспорт совпадают.
// Модули сцены и персонажей подставляет сборщик: ./scene.js (buildScene, SCENE_INFO) и ./characters.js (BUILDERS).
import * as THREE from 'three';
import { V3, lerp, clamp, ease, easeOut, easeOutBack, elastic, lerpAngle, meanAngle } from './util.js';
import { W, H, SAFE_ZONES, contentBox } from './safe-zones.js';
import { NEUTRAL, CROUCH, AIR, TUCK, talkPose, wavePose, fallPose, idlePose, walkPose, pointPose, mixPose, applyPose } from './rig.js';
import { BUILDERS } from './characters.js';
import { buildScene, SCENE_INFO } from './scene.js';

export const DEFAULT_TIMING = {
  crouch: .15, jumpTime: .75, jumpHeight: null, cameraOut: null, cameraIn: .8,
  voiceDelay: .2, pad: .4, speed: 1, readSpeed: 1, walkSpeed: 1.6, tail: .6,
};
export const DEFAULT_THEME = {
  background: ['#ffd9e8', '#e9e4ff', '#c9ecff'],
  accent: '#7c5cff', accent2: '#ff4f86', highlight: '#ffe14d',
  text: '#2b2740', muted: '#8a86a6',
  card: { bg: '#ffffff', radius: 48, shadow: 'rgba(60,30,90,.28)' },
  pill: { bg: 'rgba(255,255,255,.9)', text: '#4b3f8f' },
  palette: ['#ff4f86', '#7c5cff', '#4f5dff', '#139fd6', '#f0408f', '#ff7a14'],
  font: { family: 'Nunito' },
  light: { sky: '#ffffff', ground: '#ffc9d9', sun: '#fff4e6', rim: '#a8d8ff' },
  sfx: 1,
};
const UI_TEXT = {
  uk: { sound: 'Клікни, щоб увімкнути звук', export: '⬇ Відео 60 fps', audio: 'Готую звук…', render: 'Рендер', enc: 'Кодую звук…', done: 'Готово! Відео завантажено', noAudio: 'Готово (без звуку)', err: 'Помилка експорту: ', noCodecs: 'Потрібен свіжий Chrome (WebCodecs).' },
  ru: { sound: 'Кликни, чтобы включить звук', export: '⬇ Видео 60 fps', audio: 'Готовлю звук…', render: 'Рендер', enc: 'Кодирую звук…', done: 'Готово! Видео скачано', noAudio: 'Готово (без звука)', err: 'Ошибка экспорта: ', noCodecs: 'Нужен свежий Chrome (WebCodecs).' },
  en: { sound: 'Click to enable sound', export: '⬇ Video 60 fps', audio: 'Rendering audio…', render: 'Rendering', enc: 'Encoding audio…', done: 'Done! Video downloaded', noAudio: 'Done (no audio)', err: 'Export error: ', noCodecs: 'Needs a recent Chrome (WebCodecs).' },
};
const VOWELS = /[aeiouyаеєиіїоуюяёэы]/gi;
export function syllables(s) {
  let n = 0;
  for (const tok of (s || '').match(/[\p{L}']+/gu) || []) n += (tok.length > 1 && tok.length <= 5 && tok === tok.toUpperCase() && tok !== tok.toLowerCase()) ? tok.length : (tok.match(VOWELS) || []).length;
  return n;
}
const estDur = s => s ? syllables(s) / 4.6 + .25 : 0;
const MOVES = new Set(['enter', 'jump', 'walk']);

export function start() {
  const R = window.REEL, VO = window.VOICE || null;
  const P = R.project || {};
  const TH = { ...DEFAULT_THEME, ...(R.theme || {}) };
  TH.card = { ...DEFAULT_THEME.card, ...(R.theme && R.theme.card) };
  TH.pill = { ...DEFAULT_THEME.pill, ...(R.theme && R.theme.pill) };
  TH.light = { ...DEFAULT_THEME.light, ...(R.theme && R.theme.light) };
  const T0 = { ...DEFAULT_TIMING, ...(R.timing || {}), ...(P.timing || {}) };   // формат задаёт умолчания, проект их переопределяет
  const OV = { topic: '', progress: false, subtitles: false, ...(R.overlay || {}), ...(P.overlay || {}) };
  const FR = { offsetY: .3, distScale: 1.12, ...(R.framing || {}), ...(P.framing || {}) };
  const L = UI_TEXT[P.lang] || UI_TEXT.uk;
  const params = new URLSearchParams(location.search);
  if (params.has('clean')) document.body.classList.add('clean');
  const B = contentBox(P.platform || 'universal');

  /* ---------- рендер ---------- */
  const stage = document.getElementById('stage');
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(1); renderer.setSize(W, H, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  stage.insertBefore(renderer.domElement, stage.firstChild);
  const scene = new THREE.Scene();
  {
    const stops = (R.theme && R.theme.background) || SCENE_INFO.background || TH.background;
    const c = document.createElement('canvas'); c.width = 4; c.height = 512;
    const g = c.getContext('2d'), gr = g.createLinearGradient(0, 0, 0, 512);
    stops.forEach((col, i) => gr.addColorStop(i / Math.max(1, stops.length - 1), col));
    g.fillStyle = gr; g.fillRect(0, 0, 4, 512);
    const tx = new THREE.CanvasTexture(c); tx.colorSpace = THREE.SRGBColorSpace; scene.background = tx;
  }
  const camera = new THREE.PerspectiveCamera(50, W / H, .1, 300);
  scene.add(new THREE.HemisphereLight(TH.light.sky, TH.light.ground, 1.6));
  const sun = new THREE.DirectionalLight(TH.light.sun, 2.4);
  sun.position.set(7, 18, 11); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -12, right: 12, top: 12, bottom: -12, near: 1, far: 60 });
  sun.shadow.bias = -.0005; sun.shadow.normalBias = .02; scene.add(sun);
  const rim = new THREE.DirectionalLight(TH.light.rim, 1.2); rim.position.set(-8, 6, -10); scene.add(rim);

  const world = buildScene(scene, { theme: TH });
  const PTS = world.points || world.stops;
  const pointPos = key => { if (!PTS[key]) throw new Error(`Сцена не знает точку "${key}". Есть: ${Object.keys(PTS).join(', ')}`); return PTS[key].stand; };

  // персонажи
  const ROLES = Object.keys(R.cast || {});
  const HERO = {};
  for (const role of ROLES) {
    const ch = R.cast[role], make = BUILDERS[ch.builder || 'humanoid'];
    if (!make) throw new Error(`Нет билдера персонажа "${ch.builder}"`);
    HERO[role] = make(ch.params || {}); HERO[role].color = ch.color || TH.accent2; HERO[role].name = ch.name || role;
    scene.add(HERO[role].root);
  }
  const puffMat = new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: .8, depthWrite: false });
  const PUFFS = [0, 1, 2].map(() => { const g = new THREE.Group(), balls = []; for (let i = 0; i < 10; i++) { const b = new THREE.Mesh(new THREE.SphereGeometry(1, 10, 8), puffMat.clone()); g.add(b); balls.push(b); } scene.add(g); return { g, balls }; });

  /* ---------- таймлайн из битов ---------- */
  const timingOf = b => {
    const o = { ...T0, ...(b.timing || {}) };
    if (o.speed && o.speed !== 1) { o.crouch /= o.speed; o.jumpTime /= o.speed; o.cameraIn /= o.speed; if (o.cameraOut != null) o.cameraOut /= o.speed; }
    if (o.cameraOut == null) o.cameraOut = o.crouch + o.jumpTime * .53;
    o.land = o.crouch + o.jumpTime;
    return o;
  };
  const BEATS = (R.beats || []).map((b, i) => ({ ...b, type: b.do || (b.say != null ? 'say' : 'wait'), text: b.text ?? b.say, idx: i }));
  let sayN = 0;
  for (const b of BEATS) if (b.type === 'say') b.sayIdx = sayN++;
  const vd = b => VO && VO[b.sayIdx] ? VO[b.sayIdx].dur : estDur(b.text);
  // позиции: пройти по битам и запомнить, кто где стоит
  const POS = {}, POINT = {};
  for (const role of ROLES) { const at = R.cast[role].at; POS[role] = at ? pointPos(at).clone() : null; POINT[role] = at || null; }
  let cursor = 0, prevStart = 0;
  for (const b of BEATS) {
    b.tm = timingOf(b);
    const defDelay = b.type === 'say' && !b.parallel ? b.tm.voiceDelay : 0;
    b.start = (b.parallel ? prevStart : cursor) + (b.delay ?? defDelay);
    if (MOVES.has(b.type)) {
      const role = b.who;
      if (!HERO[role]) throw new Error(`Бит ${b.idx}: персонажа "${role}" нет в cast`);
      b.from = POS[role] ? POS[role].clone() : null;
      b.fromPoint = POINT[role];
      const key = b.type === 'enter' ? b.at : b.to;
      b.toPoint = typeof key === 'string' ? key : null;
      b.to = typeof key === 'string' ? pointPos(key).clone() : new V3(...key);
      POS[role] = b.to.clone(); POINT[role] = b.toPoint;
      if (b.type === 'enter') { b.style = b.style || 'drop'; b.dur = b.style === 'drop' ? 1.9 : b.style === 'pop' ? .7 : 0; b.land = b.style === 'drop' ? 1.5 : 0; }
      if (b.type === 'jump') { b.dur = b.tm.land; b.land = b.tm.land; }
      if (b.type === 'walk') { const d = b.from ? b.from.distanceTo(b.to) : 0; b.walkDur = d / (b.speed || b.tm.walkSpeed); b.dur = b.walkDur + .3; b.land = null; }
    } else if (b.type === 'say') b.dur = Math.max(vd(b) + b.tm.pad, b.minDur || 0);
    else if (b.type === 'title') b.dur = b.dur ?? 2.6;
    else if (b.type === 'wait') b.dur = b.dur ?? .5;
    else b.dur = b.dur || 0;
    b.end = b.start + b.dur;
    const bg = b.background ?? (b.type === 'outro' || b.type === 'camera');
    if (!bg) cursor = Math.max(cursor, b.end);
    prevStart = b.start;
  }
  const lastEnd = Math.max(cursor, ...BEATS.filter(b => b.type !== 'outro').map(b => b.end));
  const DUR = lastEnd + T0.tail;
  const SAYS = BEATS.filter(b => b.type === 'say');
  const MOVE = {}; for (const role of ROLES) MOVE[role] = BEATS.filter(b => MOVES.has(b.type) && b.who === role);
  const LAST_MOVE = BEATS.filter(b => b.type === 'jump' || b.type === 'walk').slice(-1)[0];
  window.__timeline = { DUR, beats: BEATS.map(b => ({ i: b.idx, type: b.type, who: b.who, start: +b.start.toFixed(3), end: +b.end.toFixed(3) })), says: SAYS.map(b => +b.start.toFixed(3)) };

  // где персонаж «прописан» в момент t (цель текущего или прошлого перемещения)
  const moveAt = (role, t) => { let m = null; for (const b of MOVE[role]) if (b.start <= t) m = b; return m; };
  const anchor = (role, t) => { const m = moveAt(role, t); return m ? { pos: m.to, point: m.toPoint } : { pos: R.cast[role].at ? pointPos(R.cast[role].at) : new V3(), point: R.cast[role].at || null }; };
  const visibleAt = (role, t) => { const m = moveAt(role, t); if (m) return !(m.type === 'enter' && m.style === 'drop' && t < m.start + .9); return !!R.cast[role].at; };
  const sayAt = t => { let s = null; for (const b of SAYS) if (t >= b.start - .1 && t < b.start + vd(b) + .25) s = b; return s; };

  /* ---------- камера: ключи планов ---------- */
  const cam = (t, az, el, d, fov) => ({ t, az, el, d, fov });
  const parseShot = (s, b) => {
    if (typeof s === 'object' && s) return s;
    const str = s || (P.camera && P.camera.sayShot) || 'close';
    const [type, arg] = str.split(':');
    if (type === 'close') return { type, who: arg || (b && b.who) };
    if (type === 'two-shot') return { type, who: arg ? arg.split(',') : null, speaker: b && b.who };
    if (type === 'point') return { type, point: arg };
    return { type };
  };
  const shotKey = s => JSON.stringify(s);
  function closeCam(role, t) {
    const a = anchor(role, t), pc = a.point && PTS[a.point] && PTS[a.point].cam;
    const p = a.pos;
    if (pc) return cam(p.clone().add(new V3(0, (pc.ty || 0) + FR.offsetY, 0)), pc.az, pc.el, pc.d * FR.distScale, pc.fov || 40);
    const az = Math.hypot(p.x, p.z) > 1 ? Math.atan2(p.x, p.z) : world.cams.wide.az;
    return cam(p.clone().add(new V3(0, -.2 + FR.offsetY, 0)), az, .5, 7.8 * FR.distScale, 40);
  }
  function twoShot(shot, t) {
    let who = shot.who;
    if (!who) {
      const vis = ROLES.filter(r => visibleAt(r, t));
      const others = vis.filter(r => r !== shot.speaker);
      who = shot.speaker && others.length ? [shot.speaker, others[0]] : vis.slice(0, 2);
    }
    if (who.length < 2) return closeCam(who[0] || ROLES[0], t);
    const a = anchor(who[0], t).pos, b = anchor(who[1], t).pos;
    const mid = a.clone().add(b).multiplyScalar(.5), sep = a.distanceTo(b);
    const dx = b.x - a.x, dz = b.z - a.z; let px = -dz, pz = dx;
    const wa = world.cams.wide.az; if (Math.cos(Math.atan2(px, pz) - wa) < 0) { px = -px; pz = -pz; }
    // вертикальный кадр узкий: дистанция из горизонтального угла обзора, чтобы оба влезли с запасом
    const fov = 40, hHalf = Math.atan(Math.tan(fov * Math.PI / 360) * W / H);
    const d = Math.max(7, (sep + 2.6) / (2 * Math.tan(hHalf)));
    return cam(mid.add(new V3(0, .1 + FR.offsetY, 0)), Math.atan2(px, pz), .3, d, fov);
  }
  function shotCam(shot, t) {
    switch (shot.type) {
      case 'close': return closeCam(shot.who || ROLES[0], t);
      case 'two-shot': return twoShot(shot, t);
      case 'point': { const pp = PTS[shot.point], c = pp.cam || { az: 0, el: .5, d: 9 }; return cam(pp.stand.clone().add(new V3(0, (c.ty || 0) + FR.offsetY, 0)), c.az, c.el, c.d * FR.distScale, c.fov || 40); }
      case 'outro': if (world.cams.outro) return world.cams.outro; { const c = closeCam(ROLES[0], t); c.d = 13; return c; }
      case 'intro': return world.cams.intro || world.cams.wide;
      default: return world.cams.wide;
    }
  }
  const KEYS = [{ t: 0, shot: { type: 'intro' }, kind: 'cut', dur: 0 }];
  {
    const firstMove = BEATS.find(b => b.type === 'jump' || b.type === 'walk');
    KEYS.push({ t: 0, shot: { type: 'wide' }, kind: 'ease', dur: firstMove ? firstMove.start : 2.5 });
    const keyed = new Set();
    BEATS.forEach((b, i) => {
      if ((b.type === 'jump' || (b.type === 'walk' && b.from && b.from.distanceTo(b.to) > 2.5)) && b.camera !== false) {
        KEYS.push({ t: b.start, shot: { type: 'wide' }, kind: 'ease', dur: b.tm.cameraOut });
        let next = null;
        for (let j = i + 1; j < BEATS.length; j++) { const n = BEATS[j]; if (n.type === 'jump' || n.type === 'walk') break; if (n.type === 'say') { next = n; break; } }
        const shot = next ? parseShot(next.shot, next) : { type: 'close', who: b.who };
        const tr = (next && next.shotTransition) || {};
        KEYS.push({ t: b.start + b.tm.cameraOut, shot, kind: tr.kind || (b.type === 'jump' ? 'back' : 'ease'), dur: tr.dur || b.tm.cameraIn, shake: b.type === 'jump' ? b.start + b.land : null });
        if (next) keyed.add(next.idx);
      } else if (b.type === 'say' && !keyed.has(b.idx) && b.shot !== 'keep') {
        const shot = parseShot(b.shot, b), last = KEYS[KEYS.length - 1];
        if (shotKey(shot) !== shotKey(last.shot)) KEYS.push({ t: Math.max(last.t, b.start - .15), shot, kind: b.cut ? 'cut' : 'ease', dur: (b.shotTransition && b.shotTransition.dur) || .6 });
      } else if (b.type === 'camera') KEYS.push({ t: b.start, shot: parseShot(b.shot, b), kind: b.kind || 'ease', dur: b.dur || 1 });
    });
    KEYS.sort((a, b) => a.t - b.t);
  }
  const blendCam = (a, b, k) => cam(a.t.clone().lerp(b.t, k), lerpAngle(a.az, b.az, k), lerp(a.el, b.el, k), lerp(a.d, b.d, k), lerp(a.fov, b.fov, k));
  const camPos = c => new V3(Math.sin(c.az) * Math.cos(c.el), Math.sin(c.el), Math.cos(c.az) * Math.cos(c.el)).multiplyScalar(c.d).add(c.t);
  function camAt(t) {
    let k = 0; while (k < KEYS.length - 1 && KEYS[k + 1].t <= t) k++;
    const K = KEYS[k], prev = KEYS[Math.max(0, k - 1)], u = t - K.t;
    const f = K.kind === 'cut' || K.dur <= 0 ? 1 : K.kind === 'back' ? easeOutBack(clamp(u / K.dur), 1.3) : ease(clamp(u / K.dur));
    const c = f >= 1 && K.kind !== 'back' ? { ...shotCam(K.shot, t) } : blendCam(shotCam(prev.shot, t), shotCam(K.shot, t), f);
    if (K.shot.type !== 'wide' && K.shot.type !== 'intro' && u > K.dur) {
      const next = KEYS[k + 1] ? KEYS[k + 1].t : DUR;
      const h = clamp((u - K.dur) / Math.max(.5, next - K.t - K.dur));
      c.d *= 1 - .07 * h; c.az += .07 * Math.sin(h * 2.2);
    }
    if (K.shake != null && t > K.shake && t < K.shake + .35) { const a = .07 * (1 - (t - K.shake) / .35), w = t - K.shake; c.t = c.t.clone().add(new V3(Math.sin(w * 83) * a, Math.sin(w * 97) * a, 0)); }
    return c;
  }

  /* ---------- персонажи: состояние в момент t ---------- */
  const sqz = v => 1 - .28 * Math.exp(-v * 9) * Math.cos(v * 22);
  function facingTarget(role, t) {
    const me = anchor(role, t).pos, s = sayAt(t);
    if (s && s.who === role && s.gesture && s.gesture.startsWith('point:')) { const p = pointPos(s.gesture.slice(6)); return Math.atan2(p.x - me.x, p.z - me.z); }
    if (s && s.who !== role && HERO[s.who] && visibleAt(s.who, t) && !s.faceCamera) { const o = anchor(s.who, t).pos; if (o.distanceTo(me) > .3) return Math.atan2(o.x - me.x, o.z - me.z); }
    const cp = camPos(camAt(t)); return Math.atan2(cp.x - me.x, cp.z - me.z);
  }
  const standYaw = (role, t) => meanAngle([0, .1, .2, .3, .4].map(d => facingTarget(role, Math.max(0, t - d))));
  function basePose(role, t) {
    const s = sayAt(t);
    let pose = idlePose(t);
    const m = moveAt(role, t);
    if (m && m.type === 'enter' && m.hello) { const v = t - (m.start + m.land); if (v > 0 && v < 1.4) pose = mixPose(pose, wavePose(t), clamp(v / .2) * clamp((1.4 - v) / .3)); }
    if (s && s.who === role) {
      const w = clamp((t - s.start + .1) / .25) * clamp((s.start + vd(s) + .25 - t) / .25);
      const g = s.gesture || 'talk';
      const gp = g === 'wave' ? wavePose(t) : g.startsWith('point') ? pointPose(t) : talkPose(t);
      pose = mixPose(pose, gp, w);
    }
    return pose;
  }
  function heroAt(role, t) {
    const o = { pos: new V3(), yaw: 0, flip: 0, sy: 1, sxz: 1, drop: 0, pose: null, hidden: false };
    const m = moveAt(role, t);
    if (!m) { if (!R.cast[role].at) { o.hidden = true; return o; } o.pos.copy(pointPos(R.cast[role].at)); o.yaw = standYaw(role, t); o.pose = basePose(role, t); return o; }
    const u = t - m.start;
    if (m.type === 'enter') {
      o.pos.copy(m.to);
      if (m.style === 'drop') {
        if (u < m.land) { const p = clamp((u - .9) / (m.land - .9)); o.pos.y += 14 * (1 - p * p); o.pose = fallPose(t); o.sy = 1 + .12 * p; o.hidden = u < .9; o.yaw = standYaw(role, t); return o; }
      } else if (m.style === 'pop' && u < .7) { const s = Math.max(.001, elastic(u / .7)); o.sy = s; o.sxz = s; }
      const v = u - (m.land || 0), w = m.style === 'drop' ? ease(clamp(v / .4)) : 1;
      if (m.style === 'drop') o.sy = sqz(v);
      o.pose = mixPose(CROUCH, basePose(role, t), w); o.drop = .2 * (1 - w); o.yaw = standYaw(role, t);
      return o;
    }
    const A = m.from || m.to, Bp = m.to;
    const dx = Bp.x - A.x, dz = Bp.z - A.z, dist = Math.hypot(dx, dz);
    const travel = dist < .1 ? standYaw(role, t) : Math.atan2(dx, dz);
    if (m.type === 'walk') {
      const wd = Math.max(.01, m.walkDur);
      if (u < wd) {
        const p = ease(clamp(u / wd)); o.pos.lerpVectors(A, Bp, p);
        o.pose = walkPose(p * dist * 2.4); o.yaw = travel; o.pos.y += Math.abs(Math.sin(p * dist * 2.4)) * .04; return o;
      }
      const v = u - wd; o.pos.copy(Bp); o.yaw = lerpAngle(travel, standYaw(role, t), ease(clamp(v / .4))); o.pose = mixPose(walkPose(0), basePose(role, t), ease(clamp(v / .3))); return o;
    }
    // jump
    const tm = m.tm;
    if (u < tm.crouch) {
      const c = ease(u / tm.crouch);
      o.pos.copy(A); o.pose = mixPose(basePose(role, t), CROUCH, c); o.drop = .2 * c; o.sy = 1 - .1 * c;
      o.yaw = lerpAngle(standYaw(role, m.start), travel, c); return o;
    }
    if (u < tm.land) {
      const p = (u - tm.crouch) / tm.jumpTime;
      const h = tm.jumpHeight ?? (dist < .1 ? 1.1 : 1.4 + dist * .22 + Math.abs(Bp.y - A.y) * .3);
      o.pos.lerpVectors(A, Bp, p); o.pos.y = lerp(A.y, Bp.y, p) + h * 4 * p * (1 - p); o.yaw = travel;
      const mid = m.trick === 'flip' ? TUCK : AIR;
      o.pose = p < .2 ? mixPose(CROUCH, mid, ease(p / .2)) : p > .78 ? mixPose(mid, CROUCH, ease((p - .78) / .22) * .7) : mid;
      if (m.trick === 'flip') o.flip = Math.PI * 2 * ease(clamp((p - .1) / .75));
      if (m.trick === 'twist') o.yaw += Math.PI * 2 * ease(p);
      o.sy = p < .3 ? 1 + .2 * Math.sin(Math.PI * p / .3) : 1; return o;
    }
    const v = u - tm.land, w = ease(clamp(v / .45));
    o.pos.copy(Bp); o.sy = sqz(v);
    o.pose = mixPose(mixPose(NEUTRAL, CROUCH, .75), basePose(role, t), w); o.drop = .17 * (1 - w);
    o.yaw = lerpAngle(travel, standYaw(role, t), ease(clamp(v / .4)));
    return o;
  }
  function mouthAt(role, t) {
    for (const b of SAYS) {
      if (b.who !== role) continue;
      const u = t - b.start, d = vd(b);
      if (u < 0 || u >= d) continue;
      const v = VO && VO[b.sayIdx];
      if (v) { const e = v.env, f = u * 30, k = Math.floor(f); return clamp(lerp(e[k] || 0, e[k + 1] || 0, f - k) * 1.25); }
      return clamp(.5 + .5 * Math.sin(t * 19) * Math.sin(t * 7.3 + 1));
    }
    return 0;
  }
  const LANDINGS = BEATS.filter(b => (b.type === 'jump') || (b.type === 'enter' && b.style === 'drop')).map(b => ({ t: b.start + b.land, pos: b.to, point: b.toPoint, last: b === LAST_MOVE }));
  // подсветка объекта, о котором говорят
  const HIGHLIGHTS = SAYS.filter(b => b.card || b.highlight).map(b => ({ key: b.highlight || anchor(b.who, b.start).point, from: b.start - b.tm.voiceDelay, to: b.end }));

  /* ---------- кадр ---------- */
  function update(t) {
    for (const k in world.objects) {
      const O = world.objects[k], from = O.appearFrom ?? 0;
      let s = lerp(from, 1, elastic(clamp((t - (O.appear || 0)) / .65)));
      if (from > 0 && t < .02) s = from;
      let boing = 1;
      if (O.boing !== false) for (const l of LANDINGS) if (l.point === k) { const v = t - l.t; if (v > 0 && v < 1.2) boing *= 1 + .07 * Math.exp(-v * 6) * Math.sin(v * 28); }
      O.group.scale.setScalar(Math.max(.0001, s * boing));
      O.group.visible = s > .001;
      let ei = 0;
      for (const h of HIGHLIGHTS) if (h.key === k && t > h.from && t < h.to) ei = (.22 + .14 * Math.sin(t * 7)) * clamp((t - h.from) / .3) * clamp((h.to - t) / .3);
      for (const m of O.mats || []) { if (!m.emissive.equals(m.color)) m.emissive.copy(m.color); m.emissiveIntensity = ei; }
    }
    world.update && world.update(t);
    for (const role of ROLES) {
      const h = HERO[role], st = heroAt(role, t);
      h.root.visible = !st.hidden;
      h.root.position.copy(st.pos); h.root.rotation.y = st.yaw;
      const sxz = st.sxz / Math.sqrt(st.sy);
      h.root.scale.set(h.scale.x * sxz, h.scale.y * st.sy, h.scale.z * sxz);
      h.flip.rotation.x = st.flip; h.body.position.y = -1.0 - st.drop;
      applyPose(h.J, st.pose || idlePose(t));
      h.setBlink(((t + role.length * .7) % 2.9) < .12 ? .12 : 1);
      h.setMouth(mouthAt(role, t));
    }
    const recent = LANDINGS.filter(l => t >= l.t && t - l.t < .6).slice(-3);
    PUFFS.forEach((pf, i) => {
      const l = recent[i]; pf.g.visible = !!l; if (!l) return;
      const e = (t - l.t) / .6; pf.g.position.copy(l.pos);
      pf.balls.forEach((b, j) => { const a = j / pf.balls.length * 6.283, r = .25 + 1.1 * easeOut(e); b.position.set(Math.cos(a) * r, .08 + .25 * e, Math.sin(a) * r); b.scale.setScalar(.16 * (1 - e * .6)); b.material.opacity = .85 * (1 - e); });
    });
    const c = camAt(t);
    camera.fov = c.fov; camera.updateProjectionMatrix(); camera.position.copy(camPos(c)); camera.lookAt(c.t);
  }

  /* ---------- 2D-слой подписей (рисуется в canvas и попадает в экспорт) ---------- */
  const ov = document.getElementById('ov'); ov.width = W; ov.height = H;
  const g = ov.getContext('2d');
  const FONT = (TH.font && TH.font.family) || 'Nunito';
  const F = (w, s) => `${w} ${s}px "${FONT}", "Arial Rounded MT Bold", system-ui, sans-serif`;
  const BW = B.x1 - B.x0, cx = (B.x0 + B.x1) / 2;
  const fitSize = (txt, weight, size, maxW) => { g.font = F(weight, size); const w = g.measureText(txt).width; return w > maxW ? Math.floor(size * maxW / w) : size; };
  function layoutWords(text, maxW, font) {
    g.font = font; const words = (text || '').split(' '), lines = [[]], sp = g.measureText(' ').width; let x = 0;
    for (const w of words) { const ww = g.measureText(w).width; if (x + ww > maxW && lines[lines.length - 1].length) { lines.push([]); x = 0; } lines[lines.length - 1].push({ w, x }); x += ww + sp; }
    return lines;
  }
  const popIn = (t, a, d, inDur = .35) => { const ti = clamp((t - a) / inDur), to = d == null ? 0 : clamp((t - d) / .25); return { show: ti > 0 && to < 1, s: easeOutBack(ti, 1.8) * (1 - .12 * to), a: clamp(ti * 3) * (1 - to), to }; };
  const shadowed = fn => { g.save(); g.shadowColor = TH.card.shadow; g.shadowBlur = 40; g.shadowOffsetY = 14; fn(); g.restore(); };
  const CARDS = SAYS.filter(b => b.card);
  const cardColor = b => b.card.color || TH.palette[((b.card.index || CARDS.indexOf(b) + 1) - 1) % TH.palette.length];
  function revealWords(lines, t, a, total, REV, x0, y0, lh, bodySize, alpha) {
    let k = 0;
    lines.forEach((ln, li) => {
      const ly = y0 + bodySize * 1.05 + li * lh;
      for (const wd of ln) {
        k++;
        const age = clamp((t - a - .15 - (k - 1) / total * REV) / .18);
        if (age <= 0) return;
        g.globalAlpha = alpha * age; g.fillText(wd.w, x0 + wd.x, ly + 12 * (1 - age));
      }
    });
  }
  function drawCard(b, t) {
    const cd = b.card, col = cardColor(b), a = b.start - .15, d = b.end;
    const p = popIn(t, a, d); if (!p.show) return;
    const pad = 46, x = B.x0, w = BW;
    let bodySize = 50, bodyFont = F(800, bodySize), lines = layoutWords(cd.text, w - pad * 2, bodyFont);
    if (lines.length > 3) { bodySize = 44; bodyFont = F(800, bodySize); lines = layoutWords(cd.text, w - pad * 2, bodyFont); }
    const lh = Math.round(bodySize * 1.32), chip = cd.index != null;
    const titleSize = cd.title ? fitSize(cd.title, 900, 84, w - pad * 2) : 0;
    const h = pad + (chip ? 56 + 22 : 0) + titleSize + (cd.sub ? 44 : 0) + 14 + lines.length * lh + pad - 10;
    const y = B.y1 - h + 40 * p.to;
    g.save(); g.globalAlpha = p.a;
    g.translate(x + w / 2, y + h); g.scale(p.s, p.s); g.translate(-(x + w / 2), -(y + h));
    shadowed(() => { g.fillStyle = col; g.beginPath(); g.roundRect(x, y + 16, w, h, TH.card.radius); g.fill(); });
    g.fillStyle = TH.card.bg; g.beginPath(); g.roundRect(x, y, w, h, TH.card.radius); g.fill();
    let cy = y + pad;
    if (chip) {
      g.fillStyle = col; g.beginPath(); g.roundRect(x + pad, cy, 140, 56, 28); g.fill();
      g.fillStyle = '#fff'; g.font = F(900, 32); g.textBaseline = 'middle'; g.textAlign = 'center';
      g.fillText(cd.total ? `${cd.index} / ${cd.total}` : `${cd.index}`, x + pad + 70, cy + 30);
      cy += 56 + 22;
    }
    g.textAlign = 'left'; g.textBaseline = 'alphabetic';
    if (cd.title) { cy += titleSize * .82; g.fillStyle = col; g.font = F(900, titleSize); g.fillText(cd.title, x + pad, cy); }
    if (cd.sub) { cy += 44; g.fillStyle = TH.muted; g.font = F(800, 34); g.fillText(cd.sub, x + pad, cy); }
    cy += 14;
    g.font = bodyFont; g.fillStyle = TH.text;
    revealWords(lines, t, a, lines.reduce((s, l) => s + l.length, 0), Math.max(.6, vd(b) * .85 / b.tm.readSpeed), x + pad, cy, lh, bodySize, p.a);
    g.restore();
  }
  function drawSubtitle(b, t) {
    const a = b.start - .05, d = b.start + vd(b) + .2, p = popIn(t, a, d, .2); if (!p.show) return;
    const hero = HERO[b.who], pad = 34, bodySize = 46, font = F(800, bodySize);
    const lines = layoutWords(b.text, BW - pad * 2, font), lh = Math.round(bodySize * 1.3);
    const nameH = hero ? 50 : 0, h = pad + nameH + lines.length * lh + pad - 8, y = B.y1 - h;
    g.save(); g.globalAlpha = p.a;
    shadowed(() => { g.fillStyle = TH.card.bg; g.beginPath(); g.roundRect(B.x0, y, BW, h, 36); g.fill(); });
    if (hero) { g.fillStyle = hero.color; g.font = F(900, 36); g.textAlign = 'left'; g.fillText(hero.name, B.x0 + pad, y + pad + 32); }
    g.font = font; g.fillStyle = TH.text; g.textAlign = 'left';
    revealWords(lines, t, a, lines.reduce((s, l) => s + l.length, 0), Math.max(.5, vd(b) * .9), B.x0 + pad, y + pad + nameH - 8, lh, bodySize, p.a);
    g.restore();
  }
  function strokeText(txt, x, y, size, fill, stroke) {
    size = fitSize(txt, 900, size, BW);
    g.font = F(900, size); g.textAlign = 'center'; g.lineJoin = 'round';
    g.lineWidth = size * .2; g.strokeStyle = stroke; g.strokeText(txt, x, y);
    g.fillStyle = fill; g.fillText(txt, x, y);
  }
  const outroBeat = BEATS.find(b => b.type === 'outro');
  const topicFrom = CARDS.length ? (() => { const i = BEATS.indexOf(CARDS[0]); const pr = BEATS[i - 1]; return (pr && MOVES.has(pr.type) ? pr.start : CARDS[0].start - .3) + .1; })() : Infinity;
  const topicTo = outroBeat ? outroBeat.start - .5 : (CARDS.length ? CARDS[CARDS.length - 1].end + .4 : 0);
  function drawOverlay(t) {
    g.clearRect(0, 0, W, H);
    for (const b of BEATS) {
      if (b.type !== 'title') continue;
      const pi = popIn(t, b.start + .25, b.end - .25, .5); if (!pi.show) continue;
      const y0 = B.y0;
      g.save(); g.globalAlpha = pi.a; g.translate(cx, y0 + 220); g.scale(pi.s, pi.s); g.translate(-cx, -(y0 + 220));
      if (b.kicker) {
        g.font = F(900, 34); const kw = Math.min(BW, g.measureText(b.kicker).width + 80);
        g.fillStyle = TH.accent; g.beginPath(); g.roundRect(cx - kw / 2, y0, kw, 66, 33); g.fill();
        g.fillStyle = '#fff'; g.textAlign = 'center'; g.fillText(b.kicker, cx, y0 + 45);
      }
      shadowed(() => strokeText(b.line1 || '', cx, y0 + 196, 116, '#fff', TH.accent));
      if (b.line2) shadowed(() => strokeText(b.line2, cx, y0 + 336, 150, TH.highlight, TH.accent2));
      g.restore();
    }
    if ((OV.topic || OV.progress) && t > topicFrom && t < topicTo) {
      const a = clamp((t - topicFrom) / .3) * clamp((topicTo - t) / .3);
      g.save(); g.globalAlpha = a; g.textAlign = 'center';
      if (OV.topic) {
        g.font = F(900, 32); const pw = Math.min(BW, g.measureText(OV.topic).width + 80);
        g.fillStyle = TH.pill.bg; g.beginPath(); g.roundRect(cx - pw / 2, B.y0, pw, 62, 31); g.fill();
        g.fillStyle = TH.pill.text; g.fillText(OV.topic, cx, B.y0 + 43);
      }
      if (OV.progress && CARDS.length) {
        let cur = -1; CARDS.forEach((b, j) => { if (t >= b.start - .2) cur = j; });
        const n = CARDS.length, gap = Math.min(46, (BW - 40) / n);
        CARDS.forEach((b, j) => { g.fillStyle = j <= cur ? cardColor(b) : 'rgba(255,255,255,.75)'; g.beginPath(); g.arc(cx + (j - (n - 1) / 2) * gap, B.y0 + (OV.topic ? 92 : 30), j === cur ? 13 : 9, 0, 7); g.fill(); });
      }
      g.restore();
    }
    for (const b of BEATS) {
      if (b.type !== 'enter' || !b.hello) continue;
      const pb = popIn(t, b.start + b.land + .15, b.start + b.land + 1.25, .3); if (!pb.show) continue;
      const v = new V3(); HERO[b.who].J.head.getWorldPosition(v); v.y += .75; v.project(camera);
      const bx = clamp((v.x + 1) / 2 * W, B.x0 + 160, B.x1 - 160), by = Math.max(B.y0 + 120, (1 - v.y) / 2 * H);
      g.save(); g.globalAlpha = pb.a; g.translate(bx, by); g.scale(pb.s, pb.s);
      g.font = F(900, 54); const bw = g.measureText(b.hello).width + 80;
      shadowed(() => { g.fillStyle = TH.card.bg; g.beginPath(); g.roundRect(-bw / 2, -110, bw, 96, 48); g.fill(); g.beginPath(); g.moveTo(-20, -18); g.lineTo(10, 18); g.lineTo(26, -18); g.fill(); });
      g.fillStyle = HERO[b.who].color || TH.accent2; g.textAlign = 'center'; g.fillText(b.hello, 0, -44);
      g.restore();
    }
    for (const b of SAYS) { if (b.card) drawCard(b, t); else if (OV.subtitles && b.subtitle !== false) drawSubtitle(b, t); }
    if (outroBeat) {
      const po = popIn(t, outroBeat.start, null, .45);
      if (po.show) {
        const ob = outroBeat, lines = Array.isArray(ob.title) ? ob.title : layoutWords(ob.title || '', BW - 100, F(900, 72)).map(l => l.map(w => w.w).join(' '));
        const dots = ob.dots !== false && CARDS.length;
        const h = 110 + lines.length * 84 + (dots ? 70 : 0) + (ob.sub ? 80 : 20), y = B.y1 - h;
        g.save(); g.globalAlpha = po.a; g.translate(cx, y + h / 2); g.scale(po.s, po.s); g.translate(-cx, -(y + h / 2));
        shadowed(() => { g.fillStyle = TH.accent; g.beginPath(); g.roundRect(B.x0, y + 16, BW, h, 56); g.fill(); });
        g.fillStyle = TH.card.bg; g.beginPath(); g.roundRect(B.x0, y, BW, h, 56); g.fill();
        g.textAlign = 'center'; g.fillStyle = TH.text;
        lines.forEach((ln, i) => { g.font = F(900, fitSize(ln, 900, 72, BW - 80)); g.fillText(ln, cx, y + 110 + i * 84); });
        let dy = y + 110 + lines.length * 84 - 14;
        if (dots) { const n = CARDS.length; CARDS.forEach((b, j) => { const k = clamp((t - ob.start - .3 - j * .08) / .3); g.fillStyle = cardColor(b); g.beginPath(); g.arc(cx + (j - (n - 1) / 2) * Math.min(74, (BW - 80) / n), dy, 24 * easeOutBack(k, 2), 0, 7); g.fill(); }); dy += 70; }
        if (ob.sub) { g.fillStyle = TH.accent2; g.font = F(900, 46); g.fillText(ob.sub, cx, dy + 14); }
        g.restore();
      }
    }
    if (params.has('safe')) {
      g.save(); g.lineWidth = 4;
      const cols = { tiktok: '#00e5ff', reels: '#ff2fb3', shorts: '#ff3b30' };
      for (const [k, z] of Object.entries(SAFE_ZONES)) { if (!cols[k]) continue; g.strokeStyle = cols[k]; g.strokeRect(z.left, z.top, W - z.left - z.right, H - z.top - z.bottom); }
      g.fillStyle = 'rgba(255,0,0,.18)'; const z = B.zone;
      g.fillRect(0, 0, W, z.top); g.fillRect(0, H - z.bottom, W, z.bottom); g.fillRect(W - z.right, 0, z.right, H); g.fillRect(0, 0, z.left, H);
      g.restore();
    }
  }

  /* ---------- звук ---------- */
  const A = { sfx: .55 * (TH.sfx ?? 1), voice: 1, ...(P.audio || {}) };
  let AC = null, sfxGain = null, voiceGain = null, muted = false, prevT = -1, VBUF = null, voiceReady = Promise.resolve(), vSrc = null, vIdx = -1;
  const b64buf = b64 => { const bin = atob(b64), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u.buffer; };
  const SFX = {
    bulk: [{ f0: 170, f1: 850, dur: .17, vol: .6 }, { f0: 300, f1: 1400, dur: .12, vol: .22, at: .07 }],
    bigBulk: [{ f0: 110, f1: 620, dur: .24, vol: .7 }, { f0: 220, f1: 1100, dur: .16, vol: .3, at: .09 }, { f0: 400, f1: 1700, dur: .1, vol: .15, at: .17 }],
    jump: [{ type: 'triangle', f0: 230, f1: 700, dur: .22, vol: .18 }],
    pop: [{ f0: 700, f1: 1500, dur: .08, vol: .14 }],
    step: [{ type: 'triangle', f0: 260, f1: 180, dur: .06, vol: .06 }],
  };
  function playTone(ctx, dest, when, { type = 'sine', f0, f1, dur, vol = .5, at = 0 }) {
    const t0 = when + at, osc = ctx.createOscillator(), gn = ctx.createGain();
    osc.type = type; osc.frequency.setValueAtTime(f0, t0); osc.frequency.exponentialRampToValueAtTime(f1, t0 + dur * .7);
    gn.gain.setValueAtTime(.0001, t0); gn.gain.exponentialRampToValueAtTime(vol, t0 + .008); gn.gain.exponentialRampToValueAtTime(.0001, t0 + dur);
    osc.connect(gn).connect(dest); osc.start(t0); osc.stop(t0 + dur + .03);
  }
  const playSfxAt = (ctx, dest, when, name) => SFX[name].forEach(p => playTone(ctx, dest, when, p));
  const EVENTS = [];
  Object.values(world.objects).forEach(o => { if ((o.appear || 0) > .2) EVENTS.push([o.appear, 'pop']); });
  for (const b of BEATS) {
    if (b.type === 'title') EVENTS.push([b.start + .25, 'pop']);
    if (b.type === 'enter') { if (b.style === 'drop') EVENTS.push([b.start + b.land, 'bigBulk']); if (b.style === 'pop') EVENTS.push([b.start, 'pop']); if (b.hello) EVENTS.push([b.start + b.land + .15, 'pop']); }
    if (b.type === 'jump') { EVENTS.push([b.start + b.tm.crouch, 'jump']); EVENTS.push([b.start + b.land, b === LAST_MOVE ? 'bigBulk' : 'bulk']); }
    if (b.type === 'walk') for (let s = .2; s < b.walkDur; s += .32) EVENTS.push([b.start + s, 'step']);
    if (b.type === 'outro') EVENTS.push([b.start, 'pop']);
    if (b.type === 'say' && b.card) { const pr = BEATS[BEATS.indexOf(b) - 1]; if (!pr || pr.type !== 'jump') EVENTS.push([b.start - .15, 'pop']); }
    if (b.sfx) EVENTS.push([b.start, b.sfx]);
  }
  EVENTS.sort((a, b) => a[0] - b[0]);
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
    for (const b of SAYS) if (VBUF[b.sayIdx] && t >= b.start && t < b.start + VO[b.sayIdx].dur) { k = b.sayIdx; break; }
    if (k !== vIdx) {
      stopVoice();
      if (k >= 0) { const b = SAYS.find(s => s.sayIdx === k), s = AC.createBufferSource(); s.buffer = VBUF[k]; s.connect(voiceGain); s.start(0, t - b.start); vSrc = s; }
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
  const EX = { fps: 60, bitrate: 20e6, ...(P.export || {}) };
  async function renderAudioOffline(limit) {
    const sr = 48000, ctx = new OfflineAudioContext(1, Math.ceil((limit + .2) * sr), sr);
    const m = ctx.createGain(); m.gain.value = .95; m.connect(ctx.destination);
    const sg = ctx.createGain(); sg.gain.value = A.sfx; sg.connect(m);
    const vg = ctx.createGain(); vg.gain.value = A.voice; vg.connect(m);
    for (const [et, name] of EVENTS) if (et < limit) playSfxAt(ctx, sg, et, name);
    if (VO) {
      const bufs = await Promise.all(VO.map(v => v ? ctx.decodeAudioData(b64buf(v.b64)) : null));
      for (const b of SAYS) { const buf = bufs[b.sayIdx]; if (!buf) continue; const s = ctx.createBufferSource(); s.buffer = buf; s.connect(vg); s.start(b.start); }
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
          badge.textContent = `${L.render} ${FPS} fps: ${Math.round(f / N * 100)}%`;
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
      a.download = `${P.slug || 'video'}-${FPS}fps.mp4`; a.click();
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
    renderAt(DUR * .5); renderAt(DUR - .3); renderAt(0);   // прогрев шейдеров
    last = performance.now(); requestAnimationFrame(frame); window.__ready = true;
  });
}
