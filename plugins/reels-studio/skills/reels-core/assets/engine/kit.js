// Набор деталей для сцен. Всё красится цветами темы, детерминировано (rng передаётся снаружи).
import * as THREE from 'three';
import { V3, M, mat } from './util.js';

// Цвет из темы: theme.scene[key] -> theme.palette[i] -> fallback.
export function tc(theme, key, fallback, paletteIndex) {
  if (theme && theme.scene && theme.scene[key]) return theme.scene[key];
  if (paletteIndex != null && theme && theme.palette && theme.palette.length) return theme.palette[paletteIndex % theme.palette.length];
  return fallback;
}

// Круглая платформа с бортиком. Верх на y = h.
export function platform(r, h, color, rimColor) {
  const g = new THREE.Group();
  const top = M(new THREE.CylinderGeometry(r, r * 1.02, h, 64), color, { r: .6 }); top.position.y = h / 2; g.add(top);
  if (rimColor) { const rim = M(new THREE.TorusGeometry(r, Math.min(.12, h * .4), 12, 96), rimColor, { r: .4 }); rim.rotation.x = Math.PI / 2; rim.position.y = h; g.add(rim); }
  return g;
}

// Мягкий «пузырь»-объект (сплюснутая сфера). Верх на y = r * sy * 2.
export function blob(r, color, sy = .8) {
  const m = M(new THREE.SphereGeometry(r, 40, 28), color, { r: .4 }); m.scale.y = sy; m.position.y = r * sy; return m;
}

// Россыпь одинаковых мелких объектов через InstancedMesh. place(i, obj, R) задаёт позицию/масштаб.
export function scatter(geo, color, n, R, place) {
  const im = new THREE.InstancedMesh(geo, color && color.isMaterial ? color : mat(color), n), o = new THREE.Object3D();
  for (let i = 0; i < n; i++) { o.position.set(0, 0, 0); o.scale.setScalar(1); o.rotation.set(0, 0, 0); place(i, o, R); o.updateMatrix(); im.setMatrixAt(i, o.matrix); }
  return im;
}

// Парящие частицы. Возвращает { mesh, update(t) }.
export function floaters(n, radius, R, color = '#ffffff', y0 = .6, y1 = 3.6) {
  const data = [];
  const mesh = new THREE.InstancedMesh(new THREE.SphereGeometry(.06, 8, 6), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: .7 }), n);
  for (let i = 0; i < n; i++) { const a = R() * 6.283, r = Math.sqrt(R()) * radius; data.push([Math.cos(a) * r, y0 + R() * (y1 - y0), Math.sin(a) * r, R() * 6.28, .5 + R()]); }
  const o = new THREE.Object3D();
  return {
    mesh,
    update(t) {
      for (let i = 0; i < n; i++) {
        const [x, y, z, ph, sp] = data[i];
        o.position.set(x + Math.sin(t * .4 * sp + ph) * .3, y + Math.sin(t * sp + ph) * .25, z + Math.cos(t * .3 * sp + ph) * .3);
        o.scale.setScalar(Math.min(1, Math.max(0, t - .3))); o.updateMatrix(); mesh.setMatrixAt(i, o.matrix);
      }
      mesh.instanceMatrix.needsUpdate = true;
    },
  };
}

// Стандартные планы камеры для сцены радиусом r.
export function defaultCams(r = 8) {
  return {
    intro: { t: new V3(0, .5, 0), az: -1.1, el: 1.3, d: r * 5.6, fov: 50 },
    wide: { t: new V3(0, .2, r * .2), az: 0, el: 1.0, d: r * 4.1, fov: 50 },
  };
}
