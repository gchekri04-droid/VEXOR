// The dust: 14,000 points of light that behave like the four elements.
// Waiting is air: a little dust drifts past. Listening is water: it becomes waves. Thinking is all four, blending in one
// ring: fire, air, water and earth. The answer is that ring settling into words. A reminder is fire.
// A calm minute is air that opens and closes with your breath.
// Once the words stand, the real letters take over and only the air keeps moving, so at rest this costs next to nothing.
'use strict';
const dust = (() => {
  const canvas = document.getElementById('space'), gl = canvas.getContext('webgl', {alpha: false, antialias: false, powerPreference: 'low-power'});
  if (!gl) return {think() {}, set() {}, gather() {}, breathe() {}, ring() {}};
  // Without a graphics card the processor would have to draw, and the AI brain needs it: then nothing moves.
  const card = gl.getExtension('WEBGL_debug_renderer_info');
  let heavy = !!card && /swiftshader|llvmpipe|software|basic render/i.test(gl.getParameter(card.UNMASKED_RENDERER_WEBGL)), late = 0;
  const calm = matchMedia('(prefers-reduced-motion:reduce)');
  const want = {think: false, still: false, docs: false, fault: false, listen: false};

  const N = 14000, DRIFT = 1100; // the first DRIFT points are the air: they never become letters
  const pos = new Float32Array(N * 2), vel = new Float32Array(N * 2), aim = new Float32Array(N * 2), near = new Float32Array(N).fill(1);
  const out = new Float32Array(N * 4), a1 = Float32Array.from({length: N}, Math.random), a2 = Float32Array.from({length: N}, Math.random);
  const FIRE = 0, AIR = 1, WATER = 2; // and 3 is earth: a quarter of the ring each, mixed where they meet
  const kind = Uint8Array.from({length: N}, (_, i) => Math.floor(a1[i] * 4 + (a2[(i * 7) % N] - .5) * .5 + 4) % 4);
  let W = 0, H = 0, dpr = 1, target = null, loose = 1, rest = 0, clock = 0, last = 0, queued = 0, docs = 0, wet = 0, hot = 0, burn = 0, breathing = null, open = 0, fault = 0, glow = 0, settled = 0;

  const program = (vs, fs, names) => {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, 'precision highp float;' + src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    names.forEach((n, i) => gl.bindAttribLocation(p, i, n)); gl.linkProgram(p);
    return {p, u: new Proxy({}, {get: (o, n) => n in o ? o[n] : o[n] = gl.getUniformLocation(p, n)})};
  };
  const buffer = data => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); if (data) gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW); return b; };
  const back = program('attribute vec2 at;void main(){gl_Position=vec4(at,0.,1.);}', `uniform vec2 size;uniform float busy,fault,glow;
    float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
    void main(){vec2 p=gl_FragCoord.xy/size,a=vec2(size.x/size.y,1.);vec3 c=vec3(.012,.030,.021);
      vec2 l=(p-vec2(.22,.66))*a,r=(p-vec2(.80,.60))*a;c+=vec3(.010,.105,.066)*exp(-dot(l,l)*2.4)*(1.+.7*busy)*(1.-fault);
      c+=mix(vec3(.085,.060,.018),vec3(.15,.03,.02),fault)*exp(-dot(r,r)*2.6)*(1.+.7*busy+1.8*glow);
      gl_FragColor=vec4(c+(h(gl_FragCoord.xy)-.5)/170.,1.);}`, ['at']);
  const dots = program(`attribute vec4 at;attribute vec2 kind;uniform vec3 size;uniform float docs,fault,wet,hot;varying vec4 col;
    void main(){gl_Position=vec4(at.x/size.x*2.-1.,1.-at.y/size.y*2.,0.,1.);gl_PointSize=at.z*size.z;
      vec3 water=vec3(.06,.66,.66),earth=vec3(.10,.72,.36);
      vec3 lo=kind.x<.5?vec3(1.,.40,.05):kind.x<1.5?vec3(.88,.74,.44):kind.x<2.5?water:earth;
      vec3 hi=kind.x<.5?vec3(1.,.86,.46):kind.x<1.5?vec3(1.,.96,.84):kind.x<2.5?vec3(.55,1.,.94):vec3(.52,1.,.64);
      lo=mix(mix(lo,water,wet*.8),earth,docs*.7*step(kind.y,.7));lo=mix(lo,vec3(1.,.40,.05),hot*.85);hi=mix(hi,vec3(1.,.86,.46),hot*.85);vec3 c=mix(lo,hi,at.w*at.w);
      c=mix(c,vec3(1.,.42,.30),fault*.7);col=vec4(c,at.w<=0.?0.:.30+.95*at.w);}`,
    'varying vec4 col;void main(){float k=smoothstep(.5,0.,length(gl_PointCoord-.5));gl_FragColor=vec4(col.rgb*col.a*k*k,0.);}', ['at', 'kind']);
  const bBack = buffer(new Float32Array([-1, -1, 3, -1, -1, 3])), bKind = buffer(Float32Array.from({length: N * 2}, (_, i) => i % 2 ? a2[i >> 1] : kind[i >> 1])), bDots = buffer();
  gl.blendFunc(gl.ONE, gl.ONE); gl.enableVertexAttribArray(0);

  function place() {
    W = innerWidth; H = innerHeight; dpr = heavy ? 1 : Math.min(1.5, devicePixelRatio || 1);
    canvas.width = W * dpr; canvas.height = H * dpr; letters(); wake();
  }

  // where the letters are: draw the words on a hidden canvas and pick points on them
  const paper = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  function letters() {
    const node = target?.isConnected && target.firstChild, box = node && target.getBoundingClientRect();
    if (!box || box.width < 2 || box.height < 2) return;
    const w = Math.ceil(box.width), h = Math.min(Math.ceil(box.height), H), css = getComputedStyle(target);
    if (asleep()) return;
    paper.canvas.width = w; paper.canvas.height = h; paper.font = `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`; paper.fillStyle = '#fff';
    const range = document.createRange(); let at = 0;
    for (const word of node.data.split(' ')) {
      if (word) {
        range.setStart(node, at); range.setEnd(node, at + word.length);
        const r = range.getClientRects()[0], m = paper.measureText(word);
        if (r) paper.fillText(word, r.left - box.left, r.top - box.top + (r.height + m.fontBoundingBoxAscent - m.fontBoundingBoxDescent) / 2);
      }
      at += word.length + 1;
    }
    const data = paper.getImageData(0, 0, w, h).data, on = [];
    for (let i = 3; i < data.length; i += 4) if (data[i] > 110) on.push(i >> 2);
    if (!on.length) return;
    for (let i = DRIFT; i < N; i++) {
      const k = on[Math.random() * on.length | 0];
      aim[i * 2] = box.left + k % w + Math.random(); aim[i * 2 + 1] = box.top + (k / w | 0) + Math.random();
    }
  }

  const asleep = () => heavy || want.still || calm.matches;
  const at = [0, 0, 0]; // where a point wants to be: x, y and how near it is (0 to 1)
  /** Air: a few long streams that blow across the window. */
  function air(i) {
    const stream = i % 7, x = ((a1[i] + clock * (.012 + .004 * (stream % 3))) % 1) * 1.2 - .1, thin = (a2[i] - .5) * (a2[i] - .5) * Math.sign(a2[i] - .5) * 4;
    const y = .16 + stream * .105 + .07 * Math.sin(x * 5.2 + stream * 1.9 + clock * .16) + .035 * Math.sin(x * 11 - stream + clock * .23);
    at[0] = x * W; at[1] = (y + thin * (.035 + .05 * Math.sin(x * 3 + stream))) * H; at[2] = .4 + .6 * Math.max(0, Math.sin(x * 3.1416 * 2 + stream * 2.4 + clock * .2));
  }
  /** Water: a sea of waves under the words. */
  function water(i) {
    const row = Math.floor(a2[i] * 26) / 26, x = (a1[i] - .5) * 2, deep = .25 + .75 * row;
    const wave = Math.sin(x * 5 / deep * .6 + clock * 2.1 + row * 5) * .5 + Math.sin(x * 9 - clock * 2.8 + row * 9) * .28 + Math.sin(x * 2.2 + clock * 1.1) * .5;
    at[0] = W * (.5 + x * .75 * (.6 + .5 * row)); at[1] = H * (.545 + .17 * row * row + wave * .036 * (.35 + row)); at[2] = .15 + .75 * row * (.55 + .45 * wave);
  }
  /** Fire: flames under the words. */
  function fire(i) {
    const life = (a2[i] + clock * (.5 + .4 * a1[(i * 5) % N])) % 1, x = (a1[i] - .5) * 2, tongue = .5 + .5 * Math.sin(x * 15 + clock * 2.1) * Math.sin(x * 6 - clock * 1.6);
    const tall = (1 - x * x) * (.10 + .30 * tongue * tongue);
    at[0] = W * .5 + W * .36 * x + Math.sin(life * 6 + clock * 4 + x * 20) * 12 * life; at[1] = H * (.735 - life * tall); at[2] = Math.max(0, 1.1 - 1.1 * life);
  }
  /** A breath: threads of air in a circle that opens and closes. */
  function breath(i) {
    const thread = i % 9, u = a1[i] * 6.2832 + clock * .07, c = u * 9 + clock * .5 + thread * .698, wide = .07 + .05 * open;
    const r = Math.min(H * .345, W * .38) * (.58 + .42 * open) * (1 + Math.cos(c) * wide), z = Math.sin(c);
    at[0] = W * .5 + Math.cos(u) * r; at[1] = H * .435 + Math.sin(u) * r; at[2] = .55 + .4 * z;
  }
  /** All four in one ring that turns slowly. */
  function ring(i, R) {
    const e = kind[i], q = a2[i]; let u = a1[i] * 6.2832 + clock * .5, v = q - .5, r = 1, y = 0, up = 0, light = 1;
    if (e === FIRE) { // flames: every point rises, gets fainter and starts again
      const life = (q + clock * (.55 + .35 * a1[(i * 5) % N])) % 1, tongue = .5 + .5 * Math.sin(u * 13 + clock * 1.7) * Math.sin(u * 5 - clock * 2.3);
      r += (a1[(i * 11) % N] - .5) * .26 * (1 - life) * (1 - life * .5); up = life * (.14 + .85 * tongue * tongue); u += Math.sin(life * 7 + clock * 3 + u * 9) * .05 * life; light = 1.9 - 1.75 * life;
    } else if (e === AIR) { // thin threads that curl around the ring
      const thread = i % 5, c = u * 5 + clock * 2.4 + thread * 1.2566; r += Math.cos(c) * (.17 + .02 * thread); y = Math.sin(c) * .17; u += v * .06; light = .75;
    } else if (e === WATER) { // smooth lines that run in waves
      const line = Math.floor(q * 15) / 14 - .5; r += line * .42; y = Math.sin(u * 7 - clock * 3.6 + line * 3) * .085 + Math.sin(u * 3 + clock * 2) * .05;
    } else { // stones: small blocks, a little apart, slowly turning
      const n = 21, k = Math.floor((u - clock * .5) / 6.2832 * n) , half = .062 + .040 * (Math.sin(k * 12.9) * .5 + .5), side = i % 6, f = a1[(i * 3) % N] * 2 - 1, g = a1[(i * 13) % N] * 2 - 1, s = side & 1 ? 1 : -1;
      const p = side < 2 ? [s, f, g] : side < 4 ? [f, s, g] : [f, g, s], t = clock * .7 + k, cs = Math.cos(t), sn = Math.sin(t);
      u = (k + .5) / n * 6.2832 + clock * .5; r += (Math.sin(k * 7.7) * .10) + (p[0] * cs - p[2] * sn) * half; y = Math.sin(k * 4.1 + clock) * .09 + p[1] * half; u += (p[0] * sn + p[2] * cs) * half; light = side === 2 ? 1.25 : side === 3 ? .35 : .55 + .25 * Math.cos(t + side);
    }
    const pz = r * Math.sin(u), z = pz * .84 - y * .3, k = 1 / (1 - z * .26);
    at[0] = W * .5 + r * Math.cos(u) * k * R; at[1] = H * .45 + (y + pz * .46) * k * R - up * R * .75; at[2] = Math.max(0, Math.min(1.1, (z * .42 + .62) * light));
  }
  function move(d) {
    if (breathing) { // opens and closes softly, in the time it is given
      const p = Math.min(1, (breathing.at += d) / breathing.seconds); open = breathing.from + (breathing.to - breathing.from) * (.5 - .5 * Math.cos(p * Math.PI));
    }
    burn = Math.max(0, burn - d); const free = want.think || want.listen || burn > 0 || !!breathing, R = Math.min(W * .27, H * .46), upTo = rest >= 1 ? DRIFT : N;
    loose += (free - loose) * Math.min(1, d * 5); let far = 0;
    for (let i = 0; i < upTo; i++) {
      const x = i * 2, y = x + 1; let pull = 34, drag = 9;
      if (breathing) breath(i); else if (want.think) ring(i, R); else if (want.listen) water(i); else if (burn > 0) fire(i);
      else if (i < DRIFT) { air(i); pull = 9; drag = 5; if (Math.abs(at[0] - pos[x]) > W * .8) { pos[x] = at[0]; pos[y] = at[1]; } }
      else { at[0] = aim[x]; at[1] = aim[y]; at[2] = 1; pull = 70; drag = 13; far += Math.abs(at[0] - pos[x]) + Math.abs(at[1] - pos[y]); }
      near[i] += (at[2] - near[i]) * .22;
      vel[x] += ((at[0] - pos[x]) * pull - vel[x] * drag) * d; vel[y] += ((at[1] - pos[y]) * pull - vel[y] * drag) * d;
      pos[x] += vel[x] * d; pos[y] += vel[y] * d;
    }
    if (free) { rest = settled = 0; } else if (rest < 1 && (settled || far / N < 6)) { settled = 1; rest = Math.min(1, rest + d * 1.1); }
  }
  function draw() {
    const n = rest >= 1 || asleep() ? DRIFT : N;
    gl.viewport(0, 0, canvas.width, canvas.height); gl.disable(gl.BLEND);
    gl.useProgram(back.p); gl.uniform2f(back.u.size, canvas.width, canvas.height); gl.uniform1f(back.u.busy, loose); gl.uniform1f(back.u.fault, fault); gl.uniform1f(back.u.glow, glow);
    gl.disableVertexAttribArray(1); gl.bindBuffer(gl.ARRAY_BUFFER, bBack); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0); gl.drawArrays(gl.TRIANGLES, 0, 3);
    for (let i = 0; i < n; i++) {
      const o = i * 4, light = (1 - loose * (1 - near[i]) * .95) * (.6 + .4 * a2[i]);
      out[o] = pos[i * 2]; out[o + 1] = pos[i * 2 + 1]; out[o + 2] = 1.6 + a1[(i * 3) % N] * 1.5 + loose * near[i] * 1.6; out[o + 3] = i < DRIFT ? near[i] * (.62 + .38 * loose) * (.5 + .5 * a2[i]) : light * (1 - rest);
    }
    gl.enable(gl.BLEND); gl.useProgram(dots.p); gl.uniform3f(dots.u.size, W, H, dpr); gl.uniform1f(dots.u.docs, docs); gl.uniform1f(dots.u.wet, wet); gl.uniform1f(dots.u.hot, hot); gl.uniform1f(dots.u.fault, fault);
    gl.bindBuffer(gl.ARRAY_BUFFER, bDots); gl.bufferData(gl.ARRAY_BUFFER, out.subarray(0, n * 4), gl.DYNAMIC_DRAW); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 0, 0);
    gl.enableVertexAttribArray(1); gl.bindBuffer(gl.ARRAY_BUFFER, bKind); gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 0, 0); gl.drawArrays(gl.POINTS, 0, n);
  }
  function frame(now) {
    queued = 0;
    if (asleep()) { // one still picture
      docs = +want.docs; fault = +want.fault; loose = 0; rest = 1; glow = 0; for (let i = 0; i < DRIFT; i++) { air(i); pos[i * 2] = at[0]; pos[i * 2 + 1] = at[1]; near[i] = at[2]; } draw(); return;
    }
    if (now - last < 30) { wake(); return; } // 30 pictures a second at most: the AI brain comes first
    late = now - last > 90 && now - last < 1000 ? late + 1 : Math.max(0, late - 1);
    if (late > 40) { heavy = true; place(); return; } // this PC can't keep up: stop moving
    const d = Math.min(.033, (now - last) / 1000); last = now; clock += d;
    docs += (want.docs - docs) * Math.min(1, d * 3); fault += (want.fault - fault) * Math.min(1, d * 3); wet += ((want.listen && !want.think) - wet) * Math.min(1, d * 4); hot += ((burn > 0) - hot) * Math.min(1, d * 5); glow *= 1 - Math.min(1, d * .5);
    move(d); draw(); wake();
  }
  function wake() { if (!queued) queued = requestAnimationFrame(frame); }

  for (let i = 0; i < N; i++) { pos[i * 2] = Math.random() * innerWidth; pos[i * 2 + 1] = Math.random() * innerHeight; }
  addEventListener('resize', place); document.addEventListener('scroll', () => { if (rest < 1 && !want.think && !want.listen && !breathing) letters(); }, true); calm.addEventListener('change', wake); document.fonts.ready.then(() => { letters(); wake(); });
  canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); setTimeout(() => location.reload(), 1500); });
  place();
  let due = 0;
  return {
    /** Asks the ribbon to start. Nothing is drawn without a graphics card: the brain needs the processor. */
    think() { want.think = true; if (!asleep()) wake(); },
    set(o) { const before = JSON.stringify(want); Object.assign(want, o); if (JSON.stringify(want) !== before) wake(); },
    /** Form the words of this element. While they are still being written it is called often, so it waits a moment. */
    gather(el) {
      const fresh = el !== target; target = el; want.think = false;
      if (fresh) { rest = settled = 0; }
      if (!due) due = setTimeout(() => { due = 0; if (rest < 1) letters(); if (asleep()) wake(); }, fresh ? 0 : 160);
    },
    /** to: 1 opens, 0 closes, null ends. */
    breathe(to, seconds) { if (to === 1 && !breathing) open = 0; breathing = to === null ? null : {from: open, to, seconds, at: 0}; if (!asleep()) wake(); },
    /** A reminder rings: fire for a few seconds. */
ring() { if (asleep()) return; glow = 1; burn = 4; wake(); },
  };
})();
