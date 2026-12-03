// Сцена «Клетка». Образец модуля сцены (контракт: references/scenes.md в reels-core).
// Цвета переопределяются темой: theme.scene.<ключ> (ключи в объекте P ниже).
import * as THREE from 'three';
import { V3, M, mat, rng } from './util.js';

export const SCENE_INFO = {
  name: 'cell',
  points: ['membrane', 'nucleus', 'ribo', 'er', 'golgi', 'mito'],
  background: ['#ffd9e8', '#e9e4ff', '#c9ecff'],
};

export function buildScene(scene, ctx = {}) {
  const R = rng(7);
  const P = {
    floor: '#c9f2e6', granule: '#9fdcca', membrane: '#ff8fab', bead: '#ffb8cb', channel: '#a98bff',
    ribo: '#5c6bff', riboSmall: '#a3adff', nucleus: '#8f6bff', envelope: '#d8c9ff', pore: '#5a3fd1', dna: '#ff7ad9',
    mrna: '#ffc93c', er: '#5cc8ff', erDot: '#3f4bd6', golgi: '#ff5fa8', golgiLight: '#ffb0d6', vesicle: '#ff8cc6',
    mito: '#ff9a3c', mitoOuter: '#ffcf99', cristae: '#e0661b',
    ...((ctx.theme && ctx.theme.scene) || {}),
  };
  const objects = {};
  const add = (key, group, mats, appear, extra = {}) => { objects[key] = { group, mats, appear, ...extra }; scene.add(group); };

  // ---------- пол-цитоплазма + мембрана ----------
  const cellG = new THREE.Group();
  const floor = M(new THREE.CylinderGeometry(7.7, 7.6, .3, 96), P.floor, { r: .6 });
  floor.position.y = -.15; floor.castShadow = false; cellG.add(floor);
  {
    const n = 260, im = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 8, 6), mat(P.granule), n), o = new THREE.Object3D();
    for (let i = 0; i < n; i++) { const a = R() * 6.283, r = Math.sqrt(R()) * 7.2; o.position.set(Math.cos(a) * r, 0, Math.sin(a) * r); o.scale.setScalar(.04 + R() * .07); o.updateMatrix(); im.setMatrixAt(i, o.matrix); }
    cellG.add(im);
  }
  const memMat = mat(P.membrane, { r: .4 });
  const torus = M(new THREE.TorusGeometry(8, .5, 24, 180), memMat); torus.rotation.x = Math.PI / 2; torus.position.y = .1; cellG.add(torus);
  const beadMat = mat(P.bead, { r: .35 });
  {
    const betas = [.35, .95, 1.57, 2.2, 2.8], N = 200;
    const im = new THREE.InstancedMesh(new THREE.SphereGeometry(.15, 10, 8), beadMat, betas.length * N), o = new THREE.Object3D(); let k = 0;
    for (let i = 0; i < N; i++) for (const b of betas) {
      const phi = (i + (b * 3 % 1) * .5) / N * 6.283, n = new V3(Math.cos(phi), 0, Math.sin(phi));
      o.position.set(n.x * 8, .1, n.z * 8).addScaledVector(n, Math.cos(b) * .5).add(new V3(0, Math.sin(b) * .5, 0));
      o.updateMatrix(); im.setMatrixAt(k++, o.matrix);
    }
    im.castShadow = true; cellG.add(im);
  }
  const chanMat = mat(P.channel, { r: .4 });
  for (let i = 0; i < 14; i++) { const a = i / 14 * 6.283 + .2, c = M(new THREE.CylinderGeometry(.24, .24, 1.35, 16), chanMat); c.position.set(Math.cos(a) * 8, .15, Math.sin(a) * 8); cellG.add(c); }
  const riboBig = mat(P.ribo, { r: .35 }), riboSmall = mat(P.riboSmall, { r: .35 });
  {
    const n = 150, im = new THREE.InstancedMesh(new THREE.SphereGeometry(.085, 8, 6), riboBig, n), o = new THREE.Object3D();
    for (let i = 0; i < n; i++) { const a = R() * 6.283, r = 2.6 + R() * 4.7; o.position.set(Math.cos(a) * r, .07, Math.sin(a) * r); o.updateMatrix(); im.setMatrixAt(i, o.matrix); }
    cellG.add(im);
  }
  add('membrane', cellG, [memMat, beadMat, chanMat], 0, { appearFrom: .6, boing: false });

  // ---------- ядро ----------
  const nucG = new THREE.Group(); nucG.position.set(0, 2, 0);
  const nucMat = mat(P.nucleus, { r: .3 });
  nucG.add(M(new THREE.SphereGeometry(2, 64, 48), nucMat));
  nucG.add(M(new THREE.SphereGeometry(2.14, 64, 48), P.envelope, { r: .2, op: .28 }));
  {
    const pores = new THREE.InstancedMesh(new THREE.SphereGeometry(.085, 8, 6), mat(P.pore), 70), o = new THREE.Object3D();
    for (let i = 0; i < 70; i++) { o.position.copy(new V3(R() - .5, R() - .5, R() - .5).normalize().multiplyScalar(2.1)); o.updateMatrix(); pores.setMatrixAt(i, o.matrix); }
    nucG.add(pores);
    const dnaMat = mat(P.dna, { r: .35 });
    for (let c = 0; c < 6; c++) {
      const v = new V3(R() - .5, R() * .6 - .5, R() - .5).normalize(), dir = new V3(R() - .5, R() - .5, R() - .5).normalize(), pts = [];
      for (let k = 0; k < 14; k++) { pts.push(v.clone().multiplyScalar(2.03)); dir.add(new V3(R() - .5, R() - .5, R() - .5).multiplyScalar(.9)).normalize(); v.addScaledVector(dir, .28).normalize(); }
      nucG.add(M(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 60, .06, 6), dnaMat));
    }
  }
  add('nucleus', nucG, [nucMat], .5);

  // ---------- рибосомы ----------
  const riboG = new THREE.Group(); riboG.position.set(3.6, 0, -3.4);
  const ribosome = s => {
    const g = new THREE.Group();
    const a = M(new THREE.SphereGeometry(.3 * s, 20, 14), riboBig); a.position.y = .28 * s; a.scale.set(1.15, .9, 1); g.add(a);
    const b = M(new THREE.SphereGeometry(.21 * s, 20, 14), riboSmall); b.position.y = .58 * s; b.scale.set(1.2, .8, 1); g.add(b);
    return g;
  };
  for (let i = 0; i < 9; i++) { const a = i / 9 * 6.283 + .3, r = .85 + R() * .7, rb = ribosome(.8 + R() * .55); rb.position.set(Math.cos(a) * r, 0, Math.sin(a) * r); rb.rotation.y = R() * 6; riboG.add(rb); }
  { const pts = []; for (let k = 0; k <= 12; k++) pts.push(new V3(-1.9 + k * .32, .12, Math.sin(k * 1.3) * .5 + .2)); riboG.add(M(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 80, .05, 6), P.mrna)); }
  add('ribo', riboG, [riboBig, riboSmall], .95);

  // ---------- ЭПС ----------
  const erG = new THREE.Group(), erMat = mat(P.er, { r: .35 }), erCurves = [];
  [2.85, 3.45, 4.05].forEach((r, i) => {
    const pts = [], a0 = Math.PI * .98 + i * .03, a1 = Math.PI * 1.44 - i * .02;
    for (let k = 0; k <= 40; k++) { const a = a0 + (a1 - a0) * k / 40, rr = r + .12 * Math.sin(a * 14 + i); pts.push(new V3(Math.cos(a) * rr, .3 + .1 * Math.sin(a * 9 + i * 1.7), Math.sin(a) * rr)); }
    const c = new THREE.CatmullRomCurve3(pts); erCurves.push(c);
    erG.add(M(new THREE.TubeGeometry(c, 160, .26, 14), erMat));
    for (const e of [pts[0], pts[pts.length - 1]]) { const s = M(new THREE.SphereGeometry(.26, 14, 10), erMat); s.position.copy(e); erG.add(s); }
  });
  {
    const n = 120, im = new THREE.InstancedMesh(new THREE.SphereGeometry(.065, 8, 6), mat(P.erDot), n), o = new THREE.Object3D();
    for (let i = 0; i < n; i++) { const p = erCurves[i % 3].getPoint(R()), d = new V3(R() - .5, R() * .8 + .1, R() - .5).normalize(); o.position.copy(p).addScaledVector(d, .27); o.updateMatrix(); im.setMatrixAt(i, o.matrix); }
    erG.add(im);
  }
  add('er', erG, [erMat], .8);

  // ---------- аппарат Гольджи ----------
  const golG = new THREE.Group(); golG.position.set(-4.7, 0, 2.0); golG.rotation.y = .35;
  const golMats = [];
  for (let i = 0; i < 5; i++) {
    const arc = 2.1 - i * .25, Rr = 1.3, geo = new THREE.TorusGeometry(Rr, .18, 12, 48, arc);
    geo.rotateZ(-arc / 2); geo.rotateX(-Math.PI / 2); geo.translate(-Rr, 0, 0);
    const m = mat(new THREE.Color(P.golgi).lerp(new THREE.Color(P.golgiLight), i / 4), { r: .4 }); golMats.push(m);
    const mesh = M(geo, m); mesh.scale.y = .55; mesh.position.y = .2 + i * .3; golG.add(mesh);
  }
  const vesMat = mat(P.vesicle, { r: .35 }); golMats.push(vesMat);
  [[.5, .45, .9], [.55, .8, -.95], [.75, .3, .4], [-.4, .3, 1.3], [-.3, .9, -1.25], [.9, 1.2, .2], [.35, 1.55, .7], [-.6, .6, 1.5]].forEach(([x, y, z], i) => {
    const v = M(new THREE.SphereGeometry(.1 + (i % 3) * .03, 14, 10), vesMat); v.position.set(x, y, z); golG.add(v);
  });
  add('golgi', golG, golMats, 1.1);

  // ---------- митохондрия ----------
  const mitG = new THREE.Group(); mitG.position.set(1.4, .62, 4.9); mitG.rotation.y = .25;
  const mitMat = mat(P.mito, { r: .4 }), crMat = mat(P.cristae, { r: .4 });
  { const g = new THREE.CapsuleGeometry(.62, 1.7, 12, 32); g.rotateZ(Math.PI / 2); mitG.add(M(g, mitMat)); }
  { const g = new THREE.CapsuleGeometry(.7, 1.75, 12, 32); g.rotateZ(Math.PI / 2); mitG.add(M(g, P.mitoOuter, { op: .32, r: .2 })); }
  for (const side of [1, -1]) {
    const pts = []; for (let k = 0; k <= 10; k++) { const z = (k % 2 ? .36 : -.36); pts.push(new V3(-1.15 + k * .23, side * Math.sqrt(.62 * .62 - z * z) * .97, z)); }
    mitG.add(M(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 80, .065, 8), crMat));
  }
  for (let k = 0; k < 5; k++) { const t = M(new THREE.TorusGeometry(.63, .045, 6, 32, Math.PI * .6), crMat); t.rotation.y = Math.PI / 2; t.rotation.z = -Math.PI * .3 + (k % 2) * Math.PI; t.position.x = -.9 + k * .45; mitG.add(t); }
  add('mito', mitG, [mitMat, crMat], 1.25);

  // ---------- парящие частицы ----------
  const partN = 90, partData = [];
  const parts = new THREE.InstancedMesh(new THREE.SphereGeometry(.06, 8, 6), new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: .7 }), partN);
  for (let i = 0; i < partN; i++) { const a = R() * 6.283, r = Math.sqrt(R()) * 7; partData.push([Math.cos(a) * r, .6 + R() * 3, Math.sin(a) * r, R() * 6.28, .5 + R()]); }
  scene.add(parts);
  const tmp = new THREE.Object3D();

  // ---------- точки, где стоит персонаж, и крупные планы ----------
  // stand: где ноги персонажа; cam: az (азимут от +z), el (наклон), d (дистанция), ty (сдвиг цели по y), fov
  const stand = {
    membrane: new V3(8 * Math.sin(.75), .72, 8 * Math.cos(.75)),
    nucleus: new V3(0, 4.13, 0),
    ribo: new V3(3.6, 0, -3.4),
    er: erCurves[1].getPoint(.5).add(new V3(0, .26, 0)),
    golgi: new V3(-4.7, 1.51, 2.0),
    mito: new V3(1.4, 1.32, 4.9),
  };
  const points = {
    membrane: { stand: stand.membrane, cam: { az: .75, el: .42, d: 8.2, ty: -.15, fov: 40 } },
    nucleus: { stand: stand.nucleus, cam: { az: .12, el: .5, d: 10, ty: -.85, fov: 40 } },
    ribo: { stand: stand.ribo, cam: { az: .95, el: .62, d: 7.8, ty: -.25, fov: 40 } },
    er: { stand: stand.er, cam: { az: -.55, el: .62, d: 7.8, ty: -.25, fov: 40 } },
    golgi: { stand: stand.golgi, cam: { az: -1.0, el: .55, d: 7.8, ty: -.35, fov: 40 } },
    mito: { stand: stand.mito, cam: { az: .35, el: .58, d: 7.8, ty: -.3, fov: 40 } },
  };
  const cams = {
    intro: { t: new V3(0, .5, 0), az: -1.1, el: 1.3, d: 46, fov: 50 },
    wide: { t: new V3(0, .2, 1.6), az: 0, el: 1.0, d: 33, fov: 50 },
    outro: { t: new V3(0, 2.4, .4), az: .6, el: .55, d: 15, fov: 44 },
  };

  return {
    objects, points, cams,
    update(t) {
      for (let i = 0; i < partN; i++) {
        const [x, y, z, ph, sp] = partData[i];
        tmp.position.set(x + Math.sin(t * .4 * sp + ph) * .3, y + Math.sin(t * sp + ph) * .25, z + Math.cos(t * .3 * sp + ph) * .3);
        tmp.scale.setScalar(Math.min(1, Math.max(0, t - .3))); tmp.updateMatrix(); parts.setMatrixAt(i, tmp.matrix);
      }
      parts.instanceMatrix.needsUpdate = true;
    },
  };
}
