import {
  AdditiveBlending, BufferAttribute, BufferGeometry, CatmullRomCurve3, Color, Group,
  LineBasicMaterial, LineSegments, Mesh, OrthographicCamera, Points,
  Scene, ShaderMaterial, TubeGeometry, Vector3, WebGLRenderer,
} from 'three';

const tau = Math.PI * 2;
const vertexShader = `
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vPosition;
  void main() {
    vUv = uv;
    vNormal = normalMatrix * normal;
    vPosition = (modelViewMatrix * vec4(position,1.)).xyz;
    gl_Position = projectionMatrix * vec4(vPosition,1.);
  }`;

// Thin longitudinal ridges on a single tube. Filter sub-pixel filaments near the silhouette.
const fragmentShader = `
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vPosition;
  void main() {
    vec3 n = normalize(vNormal);
    vec3 p = vPosition + vec3(0.,0.,10.);
    float u = vUv.x * 6.283185;
    float v = vUv.y + 0.10*sin(3.*u) + 0.042*cos(6.*u);
    float facing = max(0.,n.z);
    float rim = pow(1.-facing,1.75);
    float side = dot(n,normalize(vec3(-.52,.78,.36)));
    float reflection = sin(13.*side + 1.7*p.x + p.y);
    float striation = pow(max(0.,cos(v*6.283185*96.)),4.);
    float thread = mix(striation,0.16,smoothstep(.15,.72,fwidth(v)*96.));
    float bands = .5+.5*cos(6.283185*7.*v+sin(5.*u));
    float streak = pow(bands,7.);
    float hue = smoothstep(-2.8,2.6,p.x-.48*p.y+.74*n.y);
    vec3 pigment = mix(vec3(.14,.47,1.),vec3(.53,.27,1.),smoothstep(.06,.54,hue));
    pigment = mix(pigment,vec3(.95,.4,.81),smoothstep(.6,1.0,hue));
    float shine = pow(max(0.,side),5.) + .72*pow(max(0.,dot(n,normalize(vec3(.9,-.65,.24)))),9.);
    float intensity = .21+.32*bands+.19*reflection + .31*rim + .72*shine;
    vec3 color = pigment * intensity;
    color += (pigment+.21) * (.58*thread+.36*streak+.58*rim);
    color += vec3(.78,.79,1.)*(.38*pow(shine,2.)+.5*streak*shine+.45*pow(rim,2.)+.17*thread);
    color *= .48+.59*smoothstep(-1.6,1.45,p.z);
    gl_FragColor=vec4(color,1.);
  }`;

function makeWeave() {
  const path = new CatmullRomCurve3(Array.from({ length: 144 }, (_, i) => {
    const t = tau * i / 144;
    const r = 2.1 + .94 * Math.cos(3 * t);
    return new Vector3(r * Math.cos(2 * t), r * Math.sin(2 * t), 1.14 * Math.sin(3 * t));
  }), true);
  const geometry = new TubeGeometry(path, 320, .56, 48, true);
  const weave = new Group();
  weave.add(new Mesh(geometry, new ShaderMaterial({ vertexShader, fragmentShader })));

  // Free strands follow the same moving coordinate frame as the surface.
  const fibers: number[] = [];
  const centers = path.getSpacedPoints(320);
  for (let strand = 0; strand < 32; strand++) {
    for (let i = 0; i <= 320; i++) {
      const u = tau * i / 320;
      const angle = strand * 2.4 + .8 * Math.sin(u * 3 + strand * .05);
      const radius = .59 + .20 * (.5 + .5 * Math.sin(2 * u + strand));
      const point = centers[i].clone()
        .addScaledVector(geometry.normals[i], Math.cos(angle) * radius)
        .addScaledVector(geometry.binormals[i], Math.sin(angle) * radius);
      if (i > 0) fibers.push(point.x, point.y, point.z);
      if (i < 320) fibers.push(point.x, point.y, point.z);
    }
  }
  const lines = new BufferGeometry();
  lines.setAttribute('position', new BufferAttribute(new Float32Array(fibers), 3));
  weave.add(new LineSegments(lines, new LineBasicMaterial({
    color: 0xa69afa, transparent: true, opacity: .29, blending: AdditiveBlending, depthWrite: false,
  })));
  return weave;
}

function makeOrbits() {
  const vertices: number[] = [];
  const lights: number[] = [];
  const sizes: number[] = [];
  // Repeat the exact arrangement on every visit and in the still image.
  let seed = 872;
  const random = () => {
    seed = seed * 16807 % 2147483647;
    return seed / 2147483647;
  };
  for (let i = 0; i < 1150; i++) {
    const t = random() * tau;
    const r = 2 + random() * 3.78;
    lights.push(r * Math.cos(t), r * Math.sin(t) * .81, random() * 5 - 2.5);
    sizes.push(1 + Math.pow(random(), 6) * 5);
  }
  for (const [tilt, angle, radius] of [[1.19, .46, 4.46], [1.04, -.42, 4.22], [.56, 1.12, 3.92]]) {
    for (let i = 0; i <= 256; i++) {
      const t = tau * i / 256;
      const p = new Vector3(Math.cos(t) * radius, Math.sin(t) * radius, 0)
        .applyAxisAngle(new Vector3(1, 0, 0), tilt).applyAxisAngle(new Vector3(0, 0, 1), angle);
      if (i > 0) vertices.push(p.x, p.y, p.z);
      if (i < 256) vertices.push(p.x, p.y, p.z);
      if (i % 61 === 8) {
        lights.push(p.x, p.y, p.z);
        sizes.push(24 + random() * 35);
      }
    }
  }
  const orbits = new Group();
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new BufferAttribute(new Float32Array(vertices), 3));
  orbits.add(new LineSegments(geometry, new LineBasicMaterial({
    color: new Color(0xb0a4ff), transparent: true, opacity: .28, depthWrite: false,
  })));
  const particles = new BufferGeometry();
  particles.setAttribute('position', new BufferAttribute(new Float32Array(lights), 3));
  particles.setAttribute('size', new BufferAttribute(new Float32Array(sizes), 1));
  orbits.add(new Points(particles, new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending,
    vertexShader: `
      attribute float size;
      varying float large;
      void main() {
        large = step(10.,size);
        gl_PointSize = size;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.);
      }`,
    fragmentShader: `
      varying float large;
      void main(){
        float r=length(gl_PointCoord-.5);
        float glow=pow(max(0.,1.-2.*r),4.);
        float core=1.-smoothstep(.048,.09,r);
        gl_FragColor=vec4(mix(vec3(.54,.47,1.),vec3(1.),core),
          mix(.56*max(0.,1.-2.*r),core+.65*glow,large));
      }`,
  })));
  return orbits;
}

export function mountSculpture(canvas: HTMLCanvasElement, context: WebGL2RenderingContext) {
  const renderer = new WebGLRenderer({ canvas, context, alpha: true, antialias: true });
  const camera = new OrthographicCamera(-5, 5, 4, -4, .1, 20);
  camera.position.z = 10;
  const scene = new Scene();
  const weave = makeWeave();
  const orbits = makeOrbits();
  scene.add(weave, orbits);
  let time = 0, frame = 0, last = 0;
  let visible = true, paused = false, changed = false;
  let drag: { x: number; y: number } | undefined;
  let yaw = 0, pitch = 0, hoverX = 0, hoverY = 0;
  let pending: WebGLSync | null = null;
  function draw() {
    if (pending) context.deleteSync(pending);
    weave.rotation.set(-.38 + pitch + hoverY + .13 * Math.sin(time * .25),
      -.2 + yaw + hoverX + .18 * Math.sin(time * .19), .62 + time * .036);
    orbits.rotation.z = -.08 + .10 * Math.sin(time * .26);
    renderer.render(scene, camera);
    pending = context.fenceSync(context.SYNC_GPU_COMMANDS_COMPLETE, 0);
  }
  function animate(now: number) {
    frame = 0;
    if (!visible || document.hidden) return;
    const rotating = !paused && !drag;
    if (!rotating && !changed) return;
    // Do not queue frames behind a busy GPU.
    if (now - last >= 32 && (!pending || context.getSyncParameter(pending, context.SYNC_STATUS) === context.SIGNALED)) {
      if (rotating) time += Math.min(now - last, 65) / 1000;
      changed = false;
      last = now;
      draw();
    }
    frame = requestAnimationFrame(animate);
  }
  function resume() {
    if (!frame) frame = requestAnimationFrame(animate);
  }
  const resize = new ResizeObserver(() => {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    const ratio = Math.min(1.6, window.devicePixelRatio, 1100 / w);
    renderer.setSize(w * ratio, h * ratio, false);
    camera.right = Math.max(4.86, 4.46 * w / h);
    camera.left = -camera.right;
    camera.top = camera.right * h / w;
    camera.bottom = -camera.top;
    camera.updateProjectionMatrix();
    draw();
  });
  resize.observe(canvas);
  const watch = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    resume();
  });
  watch.observe(canvas);
  document.addEventListener('visibilitychange', resume);
  canvas.onpointerdown = event => {
    canvas.setPointerCapture(event.pointerId);
    drag = { x: event.clientX, y: event.clientY };
  };
  canvas.onpointermove = event => {
    if (drag) {
      yaw += (event.clientX - drag.x) * .008;
      pitch += (event.clientY - drag.y) * .008;
      drag = { x: event.clientX, y: event.clientY };
      changed = true;
      resume();
    } else if (!paused && event.pointerType === 'mouse') {
      hoverX = (event.offsetX / canvas.clientWidth - .5) * .19;
      hoverY = (event.offsetY / canvas.clientHeight - .5) * .19;
    }
  };
  canvas.onlostpointercapture = () => { drag = undefined; resume(); };
  resume();
  return {
    pause(value: boolean) { paused = value; resume(); },
    reset() { time = yaw = pitch = hoverX = hoverY = 0; draw(); },
    dispose() {
      cancelAnimationFrame(frame);
      resize.disconnect();
      watch.disconnect();
      document.removeEventListener('visibilitychange', resume);
      canvas.onpointermove = canvas.onpointerdown = canvas.onlostpointercapture = null;
      scene.traverse(item => {
        if (item instanceof Mesh || item instanceof Points || item instanceof LineSegments) {
          item.geometry.dispose();
          item.material.dispose();
        }
      });
      if (pending) context.deleteSync(pending);
      renderer.dispose();
    },
  };
}
