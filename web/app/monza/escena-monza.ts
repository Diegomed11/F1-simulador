import * as T from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { HDRLoader } from "three/addons/loaders/HDRLoader.js";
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

export function ambienteParque(
  renderer: T.WebGLRenderer,
  scene: T.Scene,
  cambio?: () => void,
) {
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
  const boveda = new T.ShaderMaterial({
    side: T.BackSide,
    depthWrite: false,
    depthTest: false,
    uniforms: {
      sol: { value: panorama as T.Texture },
      nubes: { value: panorama as T.Texture },
      agua: { value: 0 },
    },
    vertexShader: `varying vec3 rumbo;void main(){
      rumbo=position;vec4 clip=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);
      gl_Position=clip.xyww;
    }`,
    fragmentShader: `varying vec3 rumbo;uniform sampler2D sol,nubes;uniform float agua;
    void main(){
      vec3 dir=normalize(rumbo);vec2 uv=vec2(atan(dir.z,dir.x)*.1591549431+.5,asin(clamp(dir.y,-1.,1.))*.3183098862+.5);
      vec3 dia=texture2D(sol,uv).rgb*.93, lluvia=texture2D(nubes,uv).rgb*.72;
      gl_FragColor=vec4(mix(dia,lluvia,agua),1.);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`,
  });
  const domo = new T.Mesh(new T.SphereGeometry(1, 24, 12), boveda);
  domo.layers.set(7);
  domo.frustumCulled = false;
  domo.renderOrder = -100;
  scene.add(domo);
  let seco: T.DataTexture | undefined, humedo: T.DataTexture | undefined;
  let cerrado = false,
    pidioMojado = false;
  function cargar(mojado: boolean) {
    new HDRLoader().load(
      "/models/parque/cielo-" + (mojado ? "lluvia" : "seco") + ".hdr",
      (textura) => {
        if (cerrado) {
          textura.dispose();
          return;
        }
        textura.mapping = T.EquirectangularReflectionMapping;
        if (mojado) {
          humedo = textura;
          boveda.uniforms.nubes.value = textura;
        } else {
          seco = textura;
          boveda.uniforms.sol.value = textura;
        }
        cambio?.();
      },
      undefined,
      () => {
        /* El cielo generado queda disponible si falla la imagen. */
      },
    );
  }
  cargar(false);
  return {
    get panorama() {
      return seco ?? panorama;
    },
    cielo(agua: number, precipita: boolean) {
      boveda.uniforms.agua.value = agua;
      if (precipita && !pidioMojado) {
        pidioMojado = true;
        cargar(true);
      }
      const mapa = agua > 0.5 ? humedo : seco;
      scene.environment = mapa ?? reflejos.texture;
      scene.environmentIntensity = mapa ? 0.58 : 0.38;
      return mapa ?? panorama;
    },
    dispose() {
      cerrado = true;
      domo.geometry.dispose();
      boveda.dispose();
      reflejos.dispose();
      panorama.dispose();
      seco?.dispose();
      humedo?.dispose();
    },
  };
}
