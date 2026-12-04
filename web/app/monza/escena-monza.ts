import * as T from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

export const cargadorMonza = () =>
  new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

export function capasParque(parque: T.Object3D) {
  let maqueta = false;
  parque.traverse((o) => {
    if (o.userData.solo_panorama) maqueta = true;
  });
  parque.traverse((o) => {
    if (!(o instanceof T.Mesh)) return;
    let panorama = false,
      nombre = "";
    for (let p: T.Object3D | null = o; p; p = p.parent) {
      panorama ||= !!p.userData.solo_panorama;
      nombre += " " + p.name;
    }
    if (panorama) o.layers.set(2);
    else if (
      !maqueta ||
      /Puentes|Bandera a cuadros|Paddock|Hospitalidad|Festejo/.test(nombre)
    )
      o.layers.enable(2);
  });
}

export function mesaEstudio() {
  const m = new T.Mesh(
    new T.PlaneGeometry(15000, 15000),
    new T.MeshStandardMaterial({ color: "#31494c", roughness: 1 }),
  );
  m.rotation.x = -Math.PI / 2;
  m.position.y = -56;
  m.receiveShadow = true;
  m.layers.set(2);
  return m;
}

// Las gotas siguen el volumen de la cámara. El reloj de carrera mantiene quieta la lluvia en pausa.
export function lluviaDePista() {
  const puntos: number[] = [];
  let semilla = 9590;
  const azar = () =>
    (semilla = (Math.imul(1664525, semilla) + 1013904223) >>> 0) / 4294967296;
  for (let i = 0; i < 520; i++) {
    const x = (azar() - 0.5) * 44,
      y = azar() * 22,
      z = (azar() - 0.5) * 44;
    puntos.push(x, y, z, x + 0.034, y, z + 0.1);
  }
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(puntos, 3));
  const m = new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: { segundos: { value: 0 }, opacidad: { value: 0.25 } },
    vertexShader: `uniform float segundos;void main(){
      vec3 p=position; float h=mod(position.y-segundos*14.,22.);
      p.y=h-4.+.42*float(gl_VertexID%2);p.x+=.08*h;p.z+=.20*h;
      gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
    }`,
    fragmentShader: `uniform float opacidad;void main(){gl_FragColor=vec4(.76,.85,.88,opacidad);}`,
  });
  const lluvia = new T.LineSegments(g, m);
  lluvia.layers.set(1);
  lluvia.frustumCulled = false;
  lluvia.visible = false;
  return lluvia;
}

export function referenciasMonza(
  rutas: ReturnType<typeof import("./trayectorias").leerRutas>,
) {
  const grupo = new T.Group();
  const tramos: [string, number, number, number, number][] = [
    ["RETTIFILO", 0, 985, 112, 65],
    ["LESMO", 1, 970, -100, 40],
    ["ASCARI", 2, 285, 85, -55],
    ["PARABOLICA", 2, 1570, 35, 85],
  ];
  for (const [nombre, sector, d, x, z] of tramos) {
    const pie = rutas.sectores[sector].posicion(d).p,
      cartel = pie.clone().add(new T.Vector3(x, 18, z));
    const canvas = document.createElement("canvas");
    canvas.width = 256;
    canvas.height = 64;
    const ctx = canvas.getContext("2d")!;
    ctx.fillStyle = "rgba(24,46,44,.92)";
    ctx.fillRect(0, 0, 256, 64);
    ctx.fillStyle = ["#e3ae67", "#76c7be", "#8cb0e2"][sector];
    ctx.fillRect(0, 0, 8, 64);
    ctx.fillStyle = "#f6f7e9";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = "600 33px Arial";
    ctx.fillText(nombre, 132, 34);
    const map = new T.CanvasTexture(canvas);
    map.colorSpace = T.SRGBColorSpace;
    const sprite = new T.Sprite(
      new T.SpriteMaterial({ map, depthTest: false, toneMapped: false }),
    );
    sprite.position.copy(cartel);
    sprite.scale.set(160, 40, 1);
    sprite.layers.set(2);
    sprite.renderOrder = 2;
    grupo.add(sprite);
    const linea = new T.Line(
      new T.BufferGeometry().setFromPoints([pie.clone().setY(2), cartel]),
      new T.LineBasicMaterial({ color: "#304839" }),
    );
    linea.layers.set(2);
    grupo.add(linea);
  }
  return grupo;
}

export function encuadrarMapa(
  camara: T.OrthographicCamera,
  ancho: number,
  alto: number,
  recorrido?: T.Vector3[],
) {
  const aspecto = ancho / Math.max(1, alto);
  const angulo = T.MathUtils.degToRad(
    T.MathUtils.clamp(12 + 41 * (aspecto - 1), 6, 64),
  );
  camara.position.set(2700 * Math.sin(angulo), 3600, 2700 * Math.cos(angulo));
  camara.lookAt(0, 0, 0);
  camara.updateMatrixWorld(true);
  const caja = new T.Box3();
  const perfil =
    recorrido ??
    [-700, 700].flatMap((x) =>
      [-1162, 1162].map((z) => new T.Vector3(x, 0, z)),
    );
  for (const p of perfil)
    caja.expandByPoint(p.clone().applyMatrix4(camara.matrixWorldInverse));
  const tam = caja.getSize(new T.Vector3()),
    centro = caja.getCenter(new T.Vector3()),
    margen = recorrido ? 115 : 15;
  const mitad =
    Math.max(tam.y / 2 + margen, (tam.x / 2 + margen) / aspecto) * 1.035;
  camara.left = centro.x - mitad * aspecto;
  camara.right = centro.x + mitad * aspecto;
  camara.top = centro.y + mitad;
  camara.bottom = centro.y - mitad;
  camara.near = 600;
  camara.far = 7600;
  camara.updateProjectionMatrix();
}

// Siluetas tridimensionales legibles en la vista general. La cámara de pista usa el GLB detallado.
export function cochesDeMaqueta(colores: string[]) {
  function caja(
    x: number,
    y: number,
    z: number,
    a: number,
    h: number,
    l: number,
  ) {
    return new T.BoxGeometry(a, h, l).translate(x, y, z);
  }
  function grupo(
    geometrias: T.BufferGeometry[],
    color: string,
    pintar: boolean,
  ) {
    const g = mergeGeometries(geometrias)!;
    geometrias.forEach((x) => x.dispose());
    const m = new T.InstancedMesh(
      g,
      new T.MeshStandardMaterial({ color, roughness: 0.58 }),
      colores.length,
    );
    if (pintar) colores.forEach((c, i) => m.setColorAt(i, new T.Color(c)));
    m.frustumCulled = false;
    m.layers.set(3);
    return m;
  }
  return [
    grupo(
      [
        caja(0, 0.36, -0.09, 1.23, 0.62, 2.7),
        caja(0, 0.43, -1.55, 0.47, 0.4, 1.5),
        caja(0, 0.46, 1.21, 0.64, 0.52, 1.35),
        caja(0, 0.89, 1.98, 1.74, 0.17, 0.38),
      ],
      "#ffffff",
      true,
    ),
    grupo(
      [
        caja(0, 0.16, -2.2, 1.95, 0.2, 0.43),
        ...[-1, 1].flatMap((s) =>
          [-1.52, 1.5].map((z) =>
            new T.CylinderGeometry(0.41, 0.41, 0.41, 10)
              .rotateZ(Math.PI / 2)
              .translate(s * 0.82, 0.41, z),
          ),
        ),
      ],
      "#242937",
      false,
    ),
    grupo(
      [new T.SphereGeometry(0.28, 8, 6).translate(0, 0.73, -0.1)],
      "#fff1bb",
      false,
    ),
  ];
}

export function ambienteParque(renderer: T.WebGLRenderer, scene: T.Scene) {
  const pmrem = new T.PMREMGenerator(renderer),
    habitacion = new RoomEnvironment();
  const reflejos = pmrem.fromScene(habitacion, 0.035);
  scene.environment = reflejos.texture;
  scene.environmentIntensity = 0.38;
  habitacion.dispose();
  pmrem.dispose();
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 256;
  const g = canvas.getContext("2d")!,
    cielo = g.createLinearGradient(0, 0, 0, 171);
  cielo.addColorStop(0, "#527ba3");
  cielo.addColorStop(0.56, "#91bcd4");
  cielo.addColorStop(0.78, "#dee1cb");
  cielo.addColorStop(1, "#9eac84");
  g.fillStyle = cielo;
  g.fillRect(0, 0, 512, 256);
  let semilla = 9590;
  const azar = () => {
    semilla = (1664525 * semilla + 1013904223) >>> 0;
    return semilla / 4294967296;
  };
  for (let i = 0; i < 60; i++) {
    const x = azar() * 512,
      y = 64 + azar() * 54,
      r = 9 + azar() * 36;
    for (const xx of [x - 512, x, x + 512]) {
      g.save();
      g.translate(xx, y);
      g.scale(1, 0.13 + azar() * 0.08);
      const nube = g.createRadialGradient(0, 0, 0, 0, 0, r);
      nube.addColorStop(0, "#fffcf045");
      nube.addColorStop(1, "#fffdf000");
      g.fillStyle = nube;
      g.fillRect(-r, -r, 2 * r, 2 * r);
      g.restore();
    }
  }
  const panorama = new T.CanvasTexture(canvas);
  panorama.mapping = T.EquirectangularReflectionMapping;
  panorama.colorSpace = T.SRGBColorSpace;
  return {
    panorama,
    dispose() {
      reflejos.dispose();
      panorama.dispose();
    },
  };
}
