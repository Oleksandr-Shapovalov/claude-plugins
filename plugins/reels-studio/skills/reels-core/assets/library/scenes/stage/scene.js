// Сцена «Подиум»: нейтральная площадка для диалогов, превью персонажей и тем. Целиком красится темой.
// Точки: left, center, right (на полу), box (на кубе сзади), step (на низкой ступеньке спереди справа).
import * as THREE from 'three';
import { V3, M, rng } from './util.js';
import { tc, platform, blob, scatter, floaters } from './kit.js';

export const SCENE_INFO = {
  name: 'stage',
  points: ['left', 'center', 'right', 'box', 'step'],
};

export function buildScene(scene, ctx = {}) {
  const T = ctx.theme || {}, R = rng(11);
  const objects = {};
  const add = (key, group, mats, appear, extra = {}) => { objects[key] = { group, mats, appear, ...extra }; scene.add(group); };

  const base = new THREE.Group();
  base.add(platform(6.2, .3, tc(T, 'floor', '#eef1ff'), tc(T, 'rim', '#c7ccff', 1)));
  base.add(scatter(new THREE.SphereGeometry(1, 8, 6), tc(T, 'dots', '#dfe3ff'), 140, R, (i, o, r) => {
    const a = r() * 6.283, d = Math.sqrt(r()) * 5.8; o.position.set(Math.cos(a) * d, .3, Math.sin(a) * d); o.scale.setScalar(.04 + r() * .05);
  }));
  // дуга колонн-«кулис» сзади
  for (let i = 0; i < 9; i++) {
    const a = Math.PI * (1.12 + i * .095), h = 1.4 + (i % 3) * .6;
    const col = M(new THREE.CapsuleGeometry(.32, h, 8, 16), tc(T, 'pillar', '#ffd1e3', i));
    col.position.set(Math.cos(a) * 7, .3 + h / 2 + .32, Math.sin(a) * 7); base.add(col);
  }
  add('floor', base, [], 0, { appearFrom: .6, boing: false });

  const boxM = M(new THREE.BoxGeometry(1.6, 1.2, 1.6), tc(T, 'box', '#b9a4ff', 2), { r: .45 });
  boxM.position.y = .6;
  const box = new THREE.Group(); box.add(boxM); box.position.set(0, .3, -3); add('box', box, [boxM.material], .5);

  const stepM = M(new THREE.CylinderGeometry(1, 1.1, .4, 40), tc(T, 'step', '#8fd3ff', 3), { r: .45 });
  stepM.position.y = .2;
  const step = new THREE.Group(); step.add(stepM); step.position.set(3.2, .3, 2.2); add('step', step, [stepM.material], .7);

  const deco = new THREE.Group();
  [[-4.2, -1.5, .7, 4], [4.4, -1.2, .55, 5], [-3.5, 3.2, .45, 0]].forEach(([x, z, r, k]) => {
    const b = blob(r, tc(T, 'deco', '#ffb48a', k)); b.position.x = x; b.position.z = z; b.position.y += .3; deco.add(b);
  });
  add('deco', deco, [], .9);

  const fl = floaters(70, 6, R, tc(T, 'floaters', '#ffffff'));
  scene.add(fl.mesh);

  const y = .3;
  const points = {
    left: { stand: new V3(-1.25, y, .6), cam: { az: -.3, el: .38, d: 7, ty: -.2, fov: 40 } },
    center: { stand: new V3(0, y, .3), cam: { az: 0, el: .38, d: 7, ty: -.2, fov: 40 } },
    right: { stand: new V3(1.25, y, .6), cam: { az: .3, el: .38, d: 7, ty: -.2, fov: 40 } },
    box: { stand: new V3(0, y + 1.2, -3), cam: { az: .6, el: .45, d: 8, ty: -.6, fov: 40 } },
    step: { stand: new V3(3.2, y + .4, 2.2), cam: { az: .5, el: .45, d: 7.4, ty: -.3, fov: 40 } },
  };
  const cams = {
    intro: { t: new V3(0, .5, 0), az: -.9, el: 1.1, d: 34, fov: 50 },
    wide: { t: new V3(0, .8, .6), az: 0, el: .62, d: 22, fov: 50 },
    outro: { t: new V3(0, 1.4, .4), az: .35, el: .45, d: 13, fov: 44 },
  };
  return { objects, points, cams, update: fl.update };
}
