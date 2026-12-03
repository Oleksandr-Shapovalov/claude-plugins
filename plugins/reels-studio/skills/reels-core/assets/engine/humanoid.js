// Параметрический мультяшный человек. Один код на всех персонажей: внешность задаётся params из character.json.
// Контракт для движка: { root, flip, body, J, scale:{x,y,z}, height, setMouth(0..1), setBlink(0..1) }
// J: spine, head, shL, shR, elL, elR, hipL, hipR, knL, knR (оси: +z вперёд, правая рука на -x).
import * as THREE from 'three';
import { V3, M, mat, limb } from './util.js';

export const HUMANOID_DEFAULTS = {
  skin: '#f6c5a3', hair: '#e9b85a', hairDark: '#c9923a', iris: '#22b0b5', lip: '#d6646a',
  top: '#6f4a3c', topAccent: '#ffffff', bottom: '#93b3cf', bottomDark: '#6d8fad', shoes: '#6b4430',
  hairStyle: 'bob',      // bob | long | bun | ponytail | short | bald
  beard: 'none',         // none | stubble | full
  glasses: false,
  blush: true,
  topStyle: 'tee',       // halter | tee | shirt | dress
  bottomStyle: 'pants',  // pants | skirt | shorts
  height: 1,             // множитель роста
  build: 1,              // множитель ширины
  scale: .8,             // общий масштаб в мире сцены
};

export function createCharacter(params = {}) {
  const C = { ...HUMANOID_DEFAULTS, ...params };
  const J = {};
  const root = new THREE.Group();
  const flip = new THREE.Group(); flip.position.y = 1.0; root.add(flip);
  const body = new THREE.Group(); body.position.y = -1.0; flip.add(body);
  const legSkin = C.bottomStyle !== 'pants';
  const dress = C.topStyle === 'dress';
  const lowerColor = dress ? C.top : C.bottom;

  // ---------- низ ----------
  const pelvis = M(new THREE.CylinderGeometry(.2, .23, .22, 24), lowerColor); pelvis.position.y = .88; body.add(pelvis);
  if (!dress) { const band = M(new THREE.TorusGeometry(.2, .022, 8, 32), C.bottomDark); band.rotation.x = Math.PI / 2; band.position.y = .98; body.add(band); }
  if (C.bottomStyle === 'skirt' || dress) {
    const sk = M(new THREE.CylinderGeometry(.21, .34, .42, 32, 1, true), mat(lowerColor, { side: THREE.DoubleSide })); sk.position.y = .72; body.add(sk);
  }
  for (const [n, s] of [['L', 1], ['R', -1]]) {
    const hip = new THREE.Group(); hip.position.set(.11 * s, .85, 0); body.add(hip); J['hip' + n] = hip;
    const upColor = C.bottomStyle === 'pants' ? C.bottom : C.bottomStyle === 'shorts' ? C.bottom : C.skin;
    if (C.bottomStyle === 'shorts') {
      const sh = M(new THREE.CylinderGeometry(.115, .125, .24, 16), C.bottom); sh.position.y = -.1; hip.add(sh);
      const th = M(new THREE.CylinderGeometry(.085, .08, .22, 12), C.skin); th.position.y = -.31; hip.add(th);
    } else {
      const up = M(new THREE.CylinderGeometry(legSkin ? .085 : .115, legSkin ? .08 : .12, .44, 16), upColor); up.position.y = -.2; hip.add(up);
    }
    const knee = new THREE.Group(); knee.position.y = -.42; hip.add(knee); J['kn' + n] = knee;
    if (legSkin) {
      const lo = M(new THREE.CylinderGeometry(.075, .06, .4, 12), C.skin); lo.position.y = -.2; knee.add(lo);
    } else {
      const lo = M(new THREE.CylinderGeometry(.12, .155, .4, 16), C.bottom); lo.position.y = -.2; knee.add(lo);
      const hem = M(new THREE.TorusGeometry(.152, .016, 6, 24), C.bottomDark); hem.rotation.x = Math.PI / 2; hem.position.y = -.385; knee.add(hem);
    }
    const foot = new THREE.Group(); foot.position.y = -.4; knee.add(foot);
    const sole = M(new THREE.BoxGeometry(.12, .035, .27), C.shoes); sole.position.set(0, -.012, .05); foot.add(sole);
    const toes = M(new THREE.BoxGeometry(.1, .05, .2), legSkin ? C.shoes : C.skin); toes.position.set(0, .02, .07); foot.add(toes);
    const strap = M(new THREE.BoxGeometry(.115, .02, .035), C.shoes); strap.position.set(0, .045, .13); foot.add(strap);
  }

  // ---------- торс ----------
  const spine = new THREE.Group(); spine.position.y = .97; body.add(spine); J.spine = spine;
  const torso = M(new THREE.CylinderGeometry(.165, .205, .37, 24), C.top); torso.position.y = .18; spine.add(torso);
  const covered = C.topStyle !== 'halter';
  if (covered) {
    const chestT = M(new THREE.CylinderGeometry(.15, .168, .1, 24), C.top); chestT.position.y = .41; spine.add(chestT);
    const sh = M(new THREE.SphereGeometry(.17, 24, 16), C.top); sh.scale.set(1.3, .45, .75); sh.position.y = .44; spine.add(sh);
    if (C.topStyle === 'shirt') {
      for (const s of [1, -1]) { const col = M(new THREE.BoxGeometry(.09, .02, .07), C.topAccent); col.position.set(.05 * s, .5, .1); col.rotation.set(-.5, 0, .5 * s); spine.add(col); }
      for (let i = 0; i < 3; i++) { const b = M(new THREE.SphereGeometry(.012, 6, 4), C.topAccent); b.position.set(0, .38 - i * .1, .18 + i * .006); spine.add(b); }
    }
  } else {
    const gather = M(new THREE.TorusGeometry(.148, .028, 8, 24), C.top); gather.rotation.x = Math.PI / 2; gather.position.y = .36; spine.add(gather);
    const chest = M(new THREE.CylinderGeometry(.13, .158, .1, 24), C.skin); chest.position.y = .41; spine.add(chest);
    const sh = M(new THREE.SphereGeometry(.17, 24, 16), C.skin); sh.scale.set(1.3, .45, .75); sh.position.y = .44; spine.add(sh);
    spine.add(limb(new V3(.07, .37, .1), new V3(.03, .53, .05), .018, C.top));
    spine.add(limb(new V3(-.07, .37, .1), new V3(-.03, .53, .05), .018, C.top));
  }
  const neck = M(new THREE.CylinderGeometry(.056, .062, .16, 12), C.skin); neck.position.y = .53; spine.add(neck);

  // ---------- руки ----------
  for (const [n, s] of [['L', 1], ['R', -1]]) {
    const sh = new THREE.Group(); sh.position.set(.22 * s, .42, 0); spine.add(sh); J['sh' + n] = sh;
    const ua = M(new THREE.CapsuleGeometry(.055, .18, 6, 12), covered ? C.top : C.skin); ua.position.y = -.13; sh.add(ua);
    const el = new THREE.Group(); el.position.y = -.27; sh.add(el); J['el' + n] = el;
    const fa = M(new THREE.CapsuleGeometry(.048, .16, 6, 12), C.topStyle === 'shirt' ? C.top : C.skin); fa.position.y = -.12; el.add(fa);
    const hand = M(new THREE.SphereGeometry(.062, 12, 10), C.skin); hand.position.y = -.265; hand.scale.set(.9, 1.15, .7); el.add(hand);
  }

  // ---------- голова ----------
  const head = new THREE.Group(); head.position.y = .6; spine.add(head); J.head = head;
  const hc = .33;
  const skull = M(new THREE.SphereGeometry(.4, 40, 30), C.skin); skull.position.set(0, hc, 0); head.add(skull);
  const eyes = [];
  for (const s of [1, -1]) {
    const e = new THREE.Group(); e.position.set(.15 * s, hc + .01, .30); e.scale.set(1, 1.1, .8); head.add(e); eyes.push(e);
    e.add(M(new THREE.SphereGeometry(.105, 24, 18), '#ffffff', { r: .2 }));
    const iris = M(new THREE.SphereGeometry(.107, 24, 12, 0, Math.PI * 2, 0, .72), C.iris, { r: .25 }); iris.rotation.x = Math.PI / 2; e.add(iris);
    const pup = M(new THREE.SphereGeometry(.109, 24, 8, 0, Math.PI * 2, 0, .36), '#14232a', { r: .2 }); pup.rotation.x = Math.PI / 2; e.add(pup);
    const hl = new THREE.Mesh(new THREE.SphereGeometry(.02, 8, 6), new THREE.MeshBasicMaterial({ color: '#fff' })); hl.position.set(.03, .035, .1); e.add(hl);
    const lid = M(new THREE.TorusGeometry(.108, .013, 6, 20, Math.PI), '#4a2e22'); lid.rotation.x = -.25; e.add(lid);
    if (C.glasses) {
      const ring = M(new THREE.TorusGeometry(.135, .009, 8, 40), '#d9dbe2', { m: .85, r: .25 }); ring.position.set(.15 * s, hc + .01, .405); head.add(ring);
      head.add(limb(new V3(.285 * s, hc + .01, .4), new V3(.38 * s, hc + .03, .02), .007, '#d9dbe2'));
    }
    const brow = M(new THREE.CapsuleGeometry(.014, .11, 4, 8), C.hairDark); brow.rotation.z = Math.PI / 2 + .12 * s; brow.position.set(.15 * s, hc + .175, .345); head.add(brow);
    if (C.blush) { const blush = M(new THREE.SphereGeometry(.055, 16, 10), '#ff9a9a', { op: .45 }); blush.scale.set(1, .6, .3); blush.position.set(.24 * s, hc - .1, .31); head.add(blush); }
  }
  if (C.glasses) { const bridge = M(new THREE.CylinderGeometry(.008, .008, .05, 6), '#d9dbe2', { m: .85, r: .25 }); bridge.rotation.z = Math.PI / 2; bridge.position.set(0, hc + .03, .41); head.add(bridge); }
  const nose = M(new THREE.SphereGeometry(.038, 12, 10), C.skin); nose.position.set(0, hc - .08, .393); head.add(nose);
  const mouth = new THREE.Group(); mouth.position.set(0, hc - .18, .36); mouth.rotation.x = -.45; head.add(mouth);
  const smile = M(new THREE.TorusGeometry(.062, .015, 8, 20, Math.PI), C.lip); smile.rotation.z = Math.PI; smile.position.z = .008; mouth.add(smile);
  const inner = M(new THREE.SphereGeometry(.05, 16, 10), '#5a1f2b'); inner.scale.set(1.15, .2, .45); inner.position.set(0, -.03, 0); mouth.add(inner);
  if (C.beard !== 'none') {
    const full = C.beard === 'full';
    const bd = M(new THREE.SphereGeometry(full ? .36 : .34, 32, 20, 0, Math.PI * 2, Math.PI * .52, Math.PI * .4), mat(C.hairDark, { r: .6, side: THREE.DoubleSide }));
    bd.position.set(0, hc + .02, full ? .03 : .01); bd.scale.set(1.02, full ? 1.12 : 1, 1.05); head.add(bd);
  }

  // ---------- волосы ----------
  const hairMat = mat(C.hair, { r: .45 });
  if (C.hairStyle !== 'bald') {
    const cap = M(new THREE.SphereGeometry(.43, 40, 30), hairMat); cap.scale.set(1.07, 1, 1.04); cap.position.set(0, hc + .04, -.05); head.add(cap);
    const short = C.hairStyle === 'short';
    const bang1 = M(new THREE.SphereGeometry(.2, 24, 16), hairMat); bang1.scale.set(short ? 1.25 : 1.45, short ? .35 : .45, .55); bang1.rotation.z = -.4; bang1.position.set(.1, hc + (short ? .34 : .31), .25); head.add(bang1);
    if (C.hairStyle === 'bun') { const bun = M(new THREE.SphereGeometry(.17, 24, 16), hairMat); bun.position.set(0, hc + .36, -.28); head.add(bun); }
    if (C.hairStyle === 'ponytail') {
      const tie = M(new THREE.TorusGeometry(.06, .02, 6, 16), C.hairDark); tie.position.set(0, hc + .12, -.42); head.add(tie);
      const tail = M(new THREE.CapsuleGeometry(.09, .42, 8, 16), hairMat); tail.position.set(0, hc - .12, -.47); tail.rotation.x = .25; head.add(tail);
    }
    if (C.hairStyle === 'bob' || C.hairStyle === 'long') {
      const len = C.hairStyle === 'long' ? .78 : .4;
      const skirt = M(new THREE.CylinderGeometry(.45, .5, len, 48, 1, true, 1.05, Math.PI * 2 - 2.1), mat(C.hair, { r: .45, side: THREE.DoubleSide }));
      skirt.position.set(0, hc + .03 - len / 2, -.06); head.add(skirt);
      const bang2 = M(new THREE.SphereGeometry(.14, 20, 14), hairMat); bang2.scale.set(.8, 1.45, .6); bang2.rotation.z = .5; bang2.position.set(-.31, hc + .19, .17); head.add(bang2);
    }
  }

  root.traverse(o => { if (o.isMesh) o.castShadow = true; });
  const scale = { x: C.scale * C.build, y: C.scale * C.height, z: C.scale * C.build };
  root.scale.set(scale.x, scale.y, scale.z);
  return {
    root, flip, body, J, scale, height: 2.28 * scale.y,
    setMouth(v) { inner.scale.y = .2 + v * 1.1; smile.scale.y = 1 - v * .35; },
    setBlink(open) { for (const e of eyes) e.scale.y = 1.1 * open; },
  };
}
