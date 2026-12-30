// The planet. Drawn by the graphics card as about 30,000 points, so it costs very little processor time.
// It shows what VEXOR is doing: the ring speeds up while it thinks, every new word makes it glow, each waiting
// reminder is a moon, and it turns gold when answers come from your own documents.
'use strict';
const orbit = (() => {
  const canvas = document.getElementById('space'), root = document.documentElement;
  const gl = canvas.getContext('webgl', {alpha: false, antialias: false, powerPreference: 'low-power'});
  // Without a graphics card the processor would have to draw, and the AI brain needs it: then the planet stands still.
  const card = gl && gl.getExtension('WEBGL_debug_renderer_info');
  let heavy = !!card && /swiftshader|llvmpipe|software|basic render/i.test(gl.getParameter(card.UNMASKED_RENDERER_WEBGL)), late = 0;
  const calm = matchMedia('(prefers-reduced-motion:reduce)');
  const want = {think: 0, moons: 0, still: false, docs: false, fault: false, listen: false};
  let W = 0, H = 0, dpr = 1, cx = 0, cy = 0, r = 0, small = false;
  let busy = 0, glow = 0, gold = 0, fault = 0, alarm = 0, hear = 0, spin = 0, turn = 0, clock = 0, last = 0, queued = 0;

  function place() {
    dpr = heavy ? 1 : Math.min(2, devicePixelRatio || 1); W = innerWidth; H = innerHeight; small = W <= 900;
    canvas.width = W * dpr; canvas.height = H * dpr;
    cx = small ? W * .5 : W * .74; cy = small ? H * .19 : H * .51; r = small ? Math.min(W * .17, H * .105) : Math.min(W * .112, H * .235);
    for (const [k, v] of [['--cx', cx], ['--cy', cy], ['--r', r]]) root.style.setProperty(k, v + 'px');
    wake();
  }
  if (!gl) { addEventListener('resize', place); place(); return {set() {}, word() {}, ring() {}}; }

  const program = (vs, fs) => {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, 'precision highp float;' + src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    const u = {};
    for (let i = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i--;) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); }
    return {p, u};
  };
  const buffer = data => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW); return b; };

  // tilt and roll like the ring in the logo: high on the left, passing in front below the middle
  const TILT = -.36, ROLL = .30, ct = Math.cos(TILT), st = Math.sin(TILT), cr = Math.cos(ROLL), sr = Math.sin(ROLL);
  const COLOURS = `uniform float gold,fault,alarm;
    vec3 skin(){return mix(mix(vec3(.24,.86,.59),vec3(.93,.75,.40),gold),vec3(1.,.36,.28),fault);}
    vec3 dust(){return mix(mix(mix(vec3(1.,.70,.36),vec3(.24,.86,.59),gold),vec3(.75,.30,.24),fault),vec3(1.,.72,.25),alarm);}`;

  const dots = program(`attribute vec4 at;uniform vec4 geo;uniform vec2 size;uniform float kind,spin,turn,clock,busy,hear,side,dpr,glow;varying vec4 col;${COLOURS}
    void main(){vec3 p;float b=at.w,s;
      if(kind<.5){float c=cos(spin),d=sin(spin);p=vec3(at.x*c+at.z*d,at.y,at.z*c-at.x*d);
        float w=busy*.05*sin(p.y*8.+clock*7.)+hear*.07*sin(at.x*11.+clock*13.)*sin(at.y*9.-clock*9.);p*=1.+w;}
      else{float a=at.x+turn/pow(at.y,1.5);p=vec3(cos(a)*at.y,at.z,sin(a)*at.y);}
      float y=p.y*${ct.toFixed(5)}-p.z*${st.toFixed(5)},z=p.y*${st.toFixed(5)}+p.z*${ct.toFixed(5)},k=1./(1.-z*.16);
      vec2 q=vec2(p.x*${cr.toFixed(5)}-y*${sr.toFixed(5)},p.x*${sr.toFixed(5)}+y*${cr.toFixed(5)})*geo.z*k+geo.xy;
      gl_Position=vec4(q.x/size.x*2.-1.,1.-q.y/size.y*2.,0.,1.);
      if(kind<.5){float f=max(0.,z),sweep=busy*exp(-pow((p.y-sin(clock*2.2)*1.1)*5.,2.));
        s=.85+1.6*b;col=vec4(mix(skin(),vec3(1.),b*b*.55),(.14+1.25*b)*(.22+.78*f)*(.9+.5*glow)+sweep*.7*f);if(z<-.05)col.a=0.;}
      else{s=.7+1.5*b*b;col=vec4(mix(dust(),vec3(1.,.93,.80),b*b*.45),(.22+.65*b)*(z>0.?1.:.55)*(1.+.7*glow+alarm));if((z>0.)!=(side>0.))col.a=0.;}
      if(col.a<=0.)gl_Position=vec4(2.);
      s*=max(1.,geo.z/150.);gl_PointSize=max(1.5,s*dpr*1.5);}`,
    `varying vec4 col;void main(){float d=length(gl_PointCoord-.5);float a=col.a*smoothstep(.5,.15,d);gl_FragColor=vec4(col.rgb*a,a*.6);}`);

  const quad = program(`attribute vec4 at;void main(){gl_Position=vec4(at.xy,0.,1.);}`,
    `uniform vec4 geo;uniform vec2 size;uniform float kind,busy,glow,dpr,clock;${COLOURS}
    float hash(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
    void main(){vec2 at=gl_FragCoord.xy/dpr;at.y=size.y-at.y;vec2 d=(at-geo.xy)/geo.z;float l=length(d);vec3 s=skin();
      if(kind<.5){float far=length((at-geo.xy)/max(size.x,size.y));
        vec3 c=mix(vec3(.050,.215,.150),vec3(.008,.030,.022),smoothstep(0.,.62,far));c=mix(c,c.brg*.0+dot(c,vec3(.5))*s*.75,max(gold,fault)*.75);
        c+=s*(.30+.22*busy+.22*glow)*exp(-max(0.,l-1.)*2.6);c+=vec3(1.,.72,.25)*alarm*.35*exp(-max(0.,l-1.)*1.2);
        vec2 g=floor(at/28.),o=vec2(hash(g+3.),hash(g+5.))*20.+4.;c+=vec3(.75,.95,.85)*step(.8,hash(g))*(.12+.5*hash(g+7.))*smoothstep(1.3,.2,length(at-g*28.-o))*smoothstep(1.2,2.2,l)*smoothstep(3.6,2.6,-d.x);
        c+=(hash(gl_FragCoord.xy)-.5)/200.;gl_FragColor=vec4(c,1.);}
      else{float e=smoothstep(1.,1.-1.6/geo.z,l);if(e<=0.)discard;float z=sqrt(max(0.,1.-l*l));vec3 n=vec3(d,z);
        float light=max(0.,dot(n,normalize(vec3(-.5,-.62,.62)))),rim=pow(1.-z,3.2);
        vec3 c=s*(.03+.42*light*light)+s*rim*(.85+.5*glow+.3*busy)+s*exp(-l*l*7.)*(.10+.35*busy+.25*glow);
        gl_FragColor=vec4(c*e,e);}}`);

  const flat = program(`attribute vec4 at;uniform vec2 size;uniform float dpr;varying float a;void main(){gl_Position=vec4(at.x/size.x*2.-1.,1.-at.y/size.y*2.,0.,1.);gl_PointSize=at.z*dpr;a=at.w;}`,
    `uniform float moon;uniform vec3 tint;varying float a;void main(){if(moon<.5){gl_FragColor=vec4(tint*a,a);return;}
      vec2 d=gl_PointCoord*2.-1.;float l=length(d);if(l>1.)discard;float z=sqrt(1.-l*l),e=smoothstep(1.,.86,l);
      vec3 c=tint*(.12+1.1*max(0.,dot(vec3(d,z),normalize(vec3(-.5,-.62,.62)))));gl_FragColor=vec4(c*e*a,e*a);}`);

  // the points: "land" on the planet comes from a few mixed waves, gaps in the ring from its distance
  let seed = 7; const R = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const ball = [], ringDots = [], N = 15000, RN = 15000;
  for (let i = 0; i < N; i++) {
    const y = 1 - 2 * (i + .5) / N, a = i * 2.399963, s = Math.sqrt(1 - y * y), x = s * Math.cos(a), z = s * Math.sin(a);
    const land = Math.sin(3.1 * x + 1.7 * Math.sin(2.3 * y + z)) + Math.sin(4.3 * y - 2.1 * Math.sin(1.9 * z - x)) + .8 * Math.sin(5.2 * z + 2.4 * Math.sin(2.7 * x));
    ball.push(x, y, z, Math.min(1, Math.max(.04, (land * .42 + .1)) * (.35 + .75 * R()) + (R() > .985 ? .6 : 0)));
  }
  while (ringDots.length < RN * 4) {
    const d = 1.36 + .72 * Math.pow(R(), 1.25), gap = Math.abs(d - 1.78) < .022 || Math.abs(d - 1.5) < .01;
    if (gap && R() > .06) continue;
    ringDots.push(R() * 6.28319, d, (R() - .5) * .02, Math.pow(R(), 1.6) * (.65 + .35 * Math.sin(d * 34)));
  }
  const bBall = buffer(ball), bRing = buffer(ringDots), bQuad = buffer([-1, -1, 0, 0, 1, -1, 0, 0, -1, 1, 0, 0, 1, 1, 0, 0]), bFlat = gl.createBuffer();
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.enableVertexAttribArray(0);

  function use(prog, buf, extra) {
    gl.useProgram(prog.p); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    const at = gl.getAttribLocation(prog.p, 'at'); gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, 4, gl.FLOAT, false, 0, 0);
    const u = prog.u, set = (n, v) => u[n] && gl.uniform1f(u[n], v);
    if (u.geo) gl.uniform4f(u.geo, cx, cy, r, 0);
    gl.uniform2f(u.size, W, H);
    for (const [n, v] of Object.entries({dpr, clock, busy, glow, gold, fault, alarm, hear, spin, turn, ...extra})) if (typeof v === 'number') set(n, v);
    if (u.tint) gl.uniform3fv(u.tint, extra.tint);
  }
  const project = (x, y, z) => { const v = y * ct - z * st, w = y * st + z * ct, k = 1 / (1 - w * .16); return [cx + (x * cr - v * sr) * r * k, cy + (x * sr + v * cr) * r * k, w]; };
  function flats(list, mode, moon, tint) {
    if (!list.length) return;
    gl.bindBuffer(gl.ARRAY_BUFFER, bFlat); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(list), gl.DYNAMIC_DRAW);
    use(flat, bFlat, {moon, tint}); gl.drawArrays(mode, 0, list.length / 4);
  }

  const GOLD = [.85, .72, .45], moonLine = m => [cx - .6 * r, cy + 1.31 * r, 1, .55, m[0], m[1], 1, .25];
  function draw() {
    gl.viewport(0, 0, canvas.width, canvas.height);
    use(quad, bQuad, {kind: 0}); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    const back = [], front = [], amber = alarm > .02 ? [1, .72, .25] : [.95, .88, .72]; let first = null;
    for (let i = 0; i < Math.min(7, want.moons); i++) {
      const a = 2.45 + i * .9 + turn * .32, d = 2.2, p = project(Math.cos(a) * d, 0, Math.sin(a) * d);
      (p[2] > 0 ? front : back).push(p[0], p[1], r * (i ? .10 : .15) * (1 + p[2] * .12), p[2] > 0 ? 1 : .8);
      if (!i) first = p;
    }
    use(dots, bRing, {kind: 1, side: -1}); gl.drawArrays(gl.POINTS, 0, RN);
    flats(back, gl.POINTS, 1, amber);
    if (first && first[2] <= 0 && !small) flats([...moonLine(first)], gl.LINES, 0, GOLD); // behind the planet
    use(quad, bQuad, {kind: 1}); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    use(dots, bBall, {kind: 0, side: 1}); gl.drawArrays(gl.POINTS, 0, N);
    use(dots, bRing, {kind: 1, side: 1}); gl.drawArrays(gl.POINTS, 0, RN);
    flats(front, gl.POINTS, 1, amber);
    if (small) return;
    const lines = [], to = (x, y, tx, ty) => lines.push(cx + x * r, cy + y * r, 1, .55, tx, ty, 1, .1);
    const edge = (x, y) => { const l = Math.hypot(x, y); return [cx + x / l * r * 1.05, cy + y / l * r * 1.05]; };
    to(-.72, -1.27, ...edge(-.55, -.85)); to(.78, -1.27, ...edge(.55, -.85)); to(.7, 1.31, ...edge(.5, .87));
    if (!first) to(-.6, 1.31, ...edge(-.45, .9));
    else if (first[2] > 0) lines.push(...moonLine(first));
    flats(lines, gl.LINES, 0, GOLD);
  }

  const asleep = () => heavy || want.still || calm.matches;
  function frame(now) {
    queued = 0;
    if (now - last < (heavy ? 400 : 30)) { wake(); return; } // 30 pictures a second at most: the AI brain comes first
    if (!heavy && !document.hidden) { // this PC can't keep up: stop moving
      late = now - last > 90 && now - last < 1000 ? late + 1 : Math.max(0, late - 1);
      if (late > 40) { heavy = true; place(); }
    }
    const d = Math.min(heavy ? .5 : .06, (now - last) / 1000); last = now;
    const go = (v, to, speed) => v + (to - v) * Math.min(1, d * speed);
    busy = go(busy, want.think, 3); gold = go(gold, +want.docs, 3); fault = go(fault, +want.fault, 3); hear = go(hear, +want.listen, 6);
    glow = go(glow, 0, 3.5); alarm = go(alarm, 0, .35);
    if (!asleep()) { clock += d; spin += d * (.10 + .5 * busy + .5 * glow); turn += d * (.13 + 1.5 * busy + .5 * glow); }
    draw();
    const settling = Math.abs(busy - want.think) + Math.abs(gold - want.docs) + Math.abs(fault - want.fault) + Math.abs(hear - want.listen) + glow + alarm > .02;
    if (!asleep() || settling) wake();
  }
  function wake() { if (!queued) queued = requestAnimationFrame(frame); }
  addEventListener('resize', place); calm.addEventListener('change', wake);
  canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); setTimeout(() => location.reload(), 1500); });
  place();
  return {
    set(o) {
      const before = JSON.stringify(want);
      Object.assign(want, o, heavy ? {think: 0, listen: false} : {}); // no drawing while the brain works
      if (JSON.stringify(want) !== before) wake();
    },
    word() { if (!asleep()) { glow = Math.min(1, glow + .16); wake(); } },
    ring() { alarm = 1; wake(); },
  };
})();
