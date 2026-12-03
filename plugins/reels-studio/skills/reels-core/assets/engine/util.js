// Общие хелперы: математика, easing, материалы. Детерминировано, без состояния.
import * as THREE from 'three';

export const V3 = THREE.Vector3;
export const lerp = (a, b, t) => a + (b - a) * t;
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const ease = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
export const easeOut = x => 1 - Math.pow(1 - x, 3);
export const easeOutBack = (x, s = 1.5) => 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2);
export const elastic = x => x <= 0 ? 0 : x >= 1 ? 1 : Math.pow(2, -10 * x) * Math.sin((x * 10 - .75) * (2 * Math.PI) / 3) + 1;
export const lerpAngle = (a, b, t) => { const d = ((b - a + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI; return a + d * t; };

// Детерминированный ГСЧ: одинаковый seed -> одинаковая сцена в каждом кадре и в экспорте.
export function rng(seed) {
  return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}

export function mat(color, o = {}) {
  return new THREE.MeshStandardMaterial({
    color, roughness: o.r ?? .5, metalness: o.m ?? 0,
    transparent: o.op !== undefined, opacity: o.op ?? 1, depthWrite: o.op === undefined,
    side: o.side ?? THREE.FrontSide,
  });
}
export function M(geo, color, o = {}) {
  const m = new THREE.Mesh(geo, color && color.isMaterial ? color : mat(color, o));
  m.castShadow = o.cast ?? (o.op === undefined);
  m.receiveShadow = o.recv ?? true;
  return m;
}
export function limb(p1, p2, r, color) {
  const d = new V3().subVectors(p2, p1);
  const m = M(new THREE.CylinderGeometry(r, r, d.length(), 8), color);
  m.position.copy(p1).addScaledVector(d, .5);
  m.quaternion.setFromUnitVectors(new V3(0, 1, 0), d.clone().normalize());
  return m;
}

// Круговое среднее углов: сглаживает поворот без хранения состояния (детерминированно).
export function meanAngle(angles) {
  let s = 0, c = 0;
  for (const a of angles) { s += Math.sin(a); c += Math.cos(a); }
  return Math.atan2(s, c);
}
