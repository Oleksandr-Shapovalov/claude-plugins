// Позы гуманоида. Работают с любым персонажем, у которого есть суставы с этими именами:
// spine, head, shL, shR, elL, elR, hipL, hipR, knL, knR (оси: +z вперёд, правая рука на -x).
import { lerp } from './util.js';

export const KEYS = ['spine', 'head', 'shL', 'shR', 'elL', 'elR', 'hipL', 'hipR', 'knL', 'knR'];
export const NEUTRAL = { spine: [0, 0, 0], head: [0, 0, 0], shL: [0, 0, .12], shR: [0, 0, -.12], elL: [-.15, 0, 0], elR: [-.15, 0, 0], hipL: [0, 0, 0], hipR: [0, 0, 0], knL: [0, 0, 0], knR: [0, 0, 0] };
export const CROUCH = { spine: [.35, 0, 0], head: [-.2, 0, 0], shL: [.9, 0, .2], shR: [.9, 0, -.2], elL: [-.4, 0, 0], elR: [-.4, 0, 0], hipL: [-.8, 0, 0], hipR: [-.8, 0, 0], knL: [1.4, 0, 0], knR: [1.4, 0, 0] };
export const AIR = { spine: [-.1, 0, 0], head: [-.12, 0, 0], shL: [-.2, 0, 2.6], shR: [-.2, 0, -2.6], elL: [-.3, 0, 0], elR: [-.3, 0, 0], hipL: [.4, 0, 0], hipR: [-.9, 0, 0], knL: [1.1, 0, 0], knR: [.5, 0, 0] };
export const TUCK = { spine: [.5, 0, 0], head: [.3, 0, 0], shL: [-1.3, 0, .3], shR: [-1.3, 0, -.3], elL: [-1.2, 0, 0], elR: [-1.2, 0, 0], hipL: [-1.8, 0, 0], hipR: [-1.8, 0, 0], knL: [2.2, 0, 0], knR: [2.2, 0, 0] };

export const mixPose = (a, b, w) => { const o = {}; for (const k of KEYS) o[k] = a[k].map((v, i) => lerp(v, b[k][i], w)); return o; };

// Рассказывает: правая рука жестикулирует, левая на бедре.
export function talkPose(t) {
  const g1 = Math.sin(t * 3.1), g2 = Math.sin(t * 2.3 + 1), g3 = Math.sin(t * 4.7);
  return {
    spine: [.02, .05 * g2, .03 * g1], head: [-.05 + .05 * Math.sin(t * 6), .12 * Math.sin(t * 1.1), .09 * Math.sin(t * 1.6)],
    shR: [-.6 - .25 * g1, 0, -.35 - .2 * g2], elR: [-.9 - .35 * g3, 0, 0],
    shL: [.1, 0, .62], elL: [-.25, 0, -1.85],
    hipL: [0, 0, .04], hipR: [-.05, 0, -.03], knL: [0, 0, 0], knR: [.12, 0, 0],
  };
}
export function wavePose(t) { const p = talkPose(t); p.shR = [-.2, 0, -2.5]; p.elR = [0, 0, -.45 + .45 * Math.sin(t * 13)]; return p; }
export function fallPose(t) {
  const a = Math.sin(t * 18) * .35;
  return { ...AIR, shL: [a, 0, 2.3], shR: [-a, 0, -2.3], hipL: [a * 1.5, 0, 0], hipR: [-a * 1.5, 0, 0], knL: [.6, 0, 0], knR: [.6, 0, 0] };
}
export function applyPose(J, P) { for (const k of KEYS) J[k].rotation.set(P[k][0], P[k][1], P[k][2]); }

// Стоит без речи: дышит, правая рука расслаблена, левая на бедре.
export function idlePose(t) {
  const b = Math.sin(t * 1.7);
  return {
    spine: [.02 + .015 * b, .03 * Math.sin(t * .7), 0], head: [-.03 + .02 * b, .1 * Math.sin(t * .6), .05 * Math.sin(t * .9)],
    shR: [-.05 + .05 * b, 0, -.2], elR: [-.3, 0, 0],
    shL: [.1, 0, .62], elL: [-.25, 0, -1.85],
    hipL: [0, 0, .04], hipR: [-.05, 0, -.03], knL: [0, 0, 0], knR: [.12, 0, 0],
  };
}
// Шаг: phase растёт на 2π за пару шагов.
export function walkPose(phase) {
  const s = Math.sin(phase);
  return {
    spine: [.06, .08 * s, 0], head: [-.04, -.06 * s, 0],
    shL: [-.55 * s, 0, .15], shR: [.55 * s, 0, -.15], elL: [-.45, 0, 0], elR: [-.45, 0, 0],
    hipL: [.55 * s, 0, 0], hipR: [-.55 * s, 0, 0], knL: [.1 + Math.max(0, -s) * .9, 0, 0], knR: [.1 + Math.max(0, s) * .9, 0, 0],
  };
}
// Указывает правой рукой вперёд-вверх (корпус довернёт движок).
export function pointPose(t) {
  const p = talkPose(t); p.shR = [-1.45 - .05 * Math.sin(t * 3), 0, -.25]; p.elR = [-.08, 0, 0]; return p;
}
