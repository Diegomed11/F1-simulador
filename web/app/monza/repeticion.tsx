"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import * as T from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import {
  cruceActual,
  leerRutas,
  situar,
  situarParrilla,
  type Cruce,
  type Inscrito,
} from "./trayectorias";

const paleta: Record<string, [string, string]> = {
  Ferrari: ["#d83237", "#f3de97"],
  "McLaren Mercedes": ["#fa9124", "#202c32"],
  "Red Bull Racing Honda RBPT": ["#202e53", "#f4c040"],
  Mercedes: ["#283e43", "#45d6bd"],
  "Aston Martin Aramco Mercedes": ["#216b59", "#d2dc52"],
  "Alpine Renault": ["#3262a5", "#ed9fb7"],
  "Haas Ferrari": ["#e1e0d7", "#ce4147"],
  "RB Honda RBPT": ["#4262cc", "#e6e6dc"],
  "Williams Mercedes": ["#3782c1", "#122d55"],
  "Kick Sauber Ferrari": ["#69c944", "#26302b"],
};
const reloj = (ms: number) =>
  Math.floor(ms / 60000) +
  ":" +
  String(Math.floor(ms / 1000) % 60).padStart(2, "0") +
  "." +
  String(Math.floor(ms) % 1000).padStart(3, "0");

export default function Repeticion({
  cruces,
  inscritos,
  pilotoInicial,
}: {
  cruces: Cruce[];
  inscritos: Inscrito[];
  pilotoInicial?: string;
}) {
  const host = useRef<HTMLDivElement>(null);
  const [estado, setEstado] = useState("Cargando modelos de Blender…");
  const [piloto, setPiloto] = useState(
    pilotoInicial ?? inscritos[0]?.piloto ?? "LEC",
  );
  const [camara, setCamara] = useState("seguir"),
    [vel, setVel] = useState(1);
  const [marcha, setMarcha] = useState(false),
    [ms, setMs] = useState(0);
  const tiempo = useRef(0),
    accion = useRef({ piloto, camara, vel, marcha });
  const dibujar = useRef<() => void>(() => {});
  useEffect(() => {
    accion.current = { piloto, camara, vel, marcha };
    dibujar.current();
  }, [piloto, camara, vel, marcha]);
  const porPiloto = useMemo(() => {
    const m = new Map<string, Cruce[]>();
    for (const c of cruces) {
      if (!m.has(c.piloto)) m.set(c.piloto, []);
      m.get(c.piloto)!.push(c);
    }
    return m;
  }, [cruces]);
  const fin = cruces.at(-1)?.reloj_ms ?? 0;
  const saltar = (t: number) => {
    tiempo.current = t;
    setMs(t);
    dibujar.current();
  };
  useEffect(() => {
    tiempo.current = 0;
    setMs(0);
    setMarcha(false);
  }, [cruces]);
  useEffect(() => {
    if (!marcha) return;
    let anterior = performance.now(),
      publicado = 0,
      id = 0;
    function frame(ahora: number) {
      if (accion.current.marcha) {
        tiempo.current = Math.min(
          fin,
          tiempo.current + (ahora - anterior) * accion.current.vel,
        );
        if (tiempo.current === fin) setMarcha(false);
        dibujar.current();
        if (ahora - publicado > 90 || tiempo.current === fin) {
          setMs(tiempo.current);
          publicado = ahora;
        }
      }
      anterior = ahora;
      id = requestAnimationFrame(frame);
    }
    id = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(id);
  }, [fin, marcha, vel]);
  useEffect(() => {
    setEstado("Cargando modelos de Blender…");
    const div = host.current!;
    let render: T.WebGLRenderer;
    try {
      render = new T.WebGLRenderer({
        antialias: true,
        powerPreference: "high-performance",
      });
    } catch {
      setEstado(
        "La vista 3D requiere WebGL. El reloj de reproducción está disponible.",
      );
      return;
    }
    div.appendChild(render.domElement);
    render.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    render.shadowMap.enabled = true;
    render.shadowMap.type = T.PCFShadowMap;
    const scene = new T.Scene();
    scene.background = new T.Color("#c6dfdf");
    const camera = new T.PerspectiveCamera(43, 1, 1, 3200);
    const aerea = new T.OrthographicCamera(-1, 1, 1, -1, 1000, 7000);
    aerea.position.set(2300, 2650, 590);
    aerea.lookAt(0, 0, 0);
    const coordenadas = new T.Float32BufferAttribute(
      new Float32Array(inscritos.length * 3),
      3,
    );
    const marcas = new T.BufferGeometry();
    marcas.setAttribute("position", coordenadas);
    marcas.setAttribute(
      "color",
      new T.Float32BufferAttribute(
        inscritos.flatMap((f) =>
          new T.Color((paleta[f.equipo] ?? ["#ffffff"])[0]).toArray(),
        ),
        3,
      ),
    );
    const puntos = new T.Points(
      marcas,
      new T.PointsMaterial({
        size: 6,
        sizeAttenuation: false,
        vertexColors: true,
        depthTest: false,
      }),
    );
    puntos.frustumCulled = false;
    puntos.renderOrder = 2;
    scene.add(puntos);
    scene.add(new T.HemisphereLight(0xfff7e8, 0x91a18e, 2.2));
    const sol = new T.DirectionalLight(0xffefd7, 2.4);
    sol.position.set(-500, 1100, 400);
    scene.add(sol);
    sol.castShadow = true;
    scene.add(sol.target);
    sol.shadow.mapSize.set(1024, 1024);
    Object.assign(sol.shadow.camera, {
      left: -45,
      right: 45,
      top: 45,
      bottom: -45,
      near: 1,
      far: 230,
    });
    sol.shadow.normalBias = 0.045;
    sol.shadow.bias = -0.00018;
    const meshes: T.InstancedMesh[] = [],
      ruedas = new Map<T.InstancedMesh, number>();
    const objetos: T.Object3D[] = [];
    let cerrado = false,
      rutas: ReturnType<typeof leerRutas> | undefined;
    const tapas: T.Sprite[] = [],
      numeros: T.Mesh<T.PlaneGeometry, T.MeshBasicMaterial>[] = [];
    const mRot = new T.Matrix4(),
      mBase = new T.Matrix4(),
      temp = new T.Matrix4();
    const aros = new Set<T.InstancedMesh>();
    const compuestos: Record<string, string> = {
      MEDIUM: "#ffd343",
      HARD: "#ecece5",
      SOFT: "#e74348",
      INTERMEDIATE: "#47c273",
    };
    function liberar(root: T.Object3D) {
      root.traverse((o) => {
        if (o instanceof T.Mesh) {
          o.geometry.dispose();
          for (const m of [o.material].flat()) m.dispose();
        }
      });
    }
    function pintar() {
      if (cerrado || !rutas) return;
      const { piloto, camara } = accion.current,
        alto = Math.max(1, div.clientHeight),
        ancho = Math.max(1, div.clientWidth);
      let seguido: ReturnType<typeof situar> = null;
      const poses = situarParrilla(rutas, inscritos, porPiloto, tiempo.current);
      for (let i = 0; i < inscritos.length; i++) {
        const f = inscritos[i],
          pasos = porPiloto.get(f.piloto) ?? [];
        const pose = poses[i];
        if (f.piloto === piloto)
          seguido =
            pose ??
            (pasos.length
              ? situar(rutas, pasos, pasos.at(-1)!.reloj_ms, f.cajon, f.equipo)
              : null);
        if (!pose) {
          mBase.makeScale(0, 0, 0);
        } else {
          const yaw = Math.atan2(-pose.direccion.x, -pose.direccion.z);
          mBase.makeRotationY(yaw);
          mBase.setPosition(pose.p);
        }
        for (const m of meshes) {
          const eje = ruedas.get(m);
          if (eje !== undefined && pose) {
            const ang = -pose.distancia / 0.365;
            mRot
              .makeTranslation(0, 0.365, eje)
              .multiply(temp.makeRotationX(ang))
              .multiply(temp.makeTranslation(0, -0.365, -eje));
            m.setMatrixAt(i, temp.multiplyMatrices(mBase, mRot));
          } else m.setMatrixAt(i, mBase);
          if (pose && aros.has(m))
            m.setColorAt(
              i,
              new T.Color(compuestos[pose.cruce.compuesto] ?? "#fff"),
            );
        }
        const marca = tapas[i];
        if (marca) {
          marca.visible = !!pose && camara === "mapa" && f.piloto === piloto;
          if (pose) {
            marca.position.copy(pose.p);
            marca.position.y += 70;
            marca.scale.set(72, 34, 1);
          }
        }
        coordenadas.setXYZ(
          i,
          pose?.p.x ?? 100000,
          (pose?.p.y ?? 0) + 2,
          pose?.p.z ?? 100000,
        );
        if (numeros[i]) {
          numeros[i].visible = !!pose;
          numeros[i].matrix.copy(mBase);
          numeros[i].matrixWorldNeedsUpdate = true;
        }
      }
      for (const m of meshes) {
        m.instanceMatrix.needsUpdate = true;
        if (aros.has(m) && m.instanceColor) m.instanceColor.needsUpdate = true;
      }
      camera.aspect = ancho / alto;
      const mapa = camara === "mapa" || !seguido;
      puntos.visible = mapa;
      if (camara === "mapa" || !seguido) {
        coordenadas.needsUpdate = true;
        const mitad = Math.max(845, 1350 / camera.aspect);
        aerea.top = mitad;
        aerea.bottom = -mitad;
        aerea.left = -mitad * camera.aspect;
        aerea.right = mitad * camera.aspect;
        aerea.updateProjectionMatrix();
        scene.fog = null;
        sol.castShadow = false;
      } else {
        const dir = seguido.direccion,
          p = seguido.p;
        camera.position.set(
          p.x - dir.x * 14 - dir.z * 3.8,
          p.y + 5.9,
          p.z - dir.z * 14 + dir.x * 3.8,
        );
        camera.lookAt(p.x + dir.x * 9, p.y + 0.65, p.z + dir.z * 9);
        sol.castShadow = true;
        sol.target.position.copy(p);
        sol.position.set(p.x - 48, p.y + 90, p.z + 38);
        scene.fog = niebla;
      }
      camera.updateProjectionMatrix();
      render.render(scene, mapa ? aerea : camera);
    }
    const niebla = new T.Fog("#c6dfdf", 320, 1600);
    function resize() {
      render.setSize(div.clientWidth, div.clientHeight);
      pintar();
    }
    const ro = new ResizeObserver(resize);
    ro.observe(div);
    resize();
    const loader = new GLTFLoader();
    Promise.all(
      ["monza_2024", "monoplaza"].map((n) =>
        loader.loadAsync("/models/" + n + ".glb"),
      ),
    )
      .then(([pista, coche]) => {
        if (cerrado) {
          liberar(pista.scene);
          liberar(coche.scene);
          return;
        }
        objetos.push(pista.scene, coche.scene);
        scene.add(pista.scene);
        rutas = leerRutas(pista.scene);
        pista.scene.traverse((o) => {
          if (o instanceof T.Mesh) {
            o.receiveShadow = true;
            o.geometry.computeBoundingBox();
            const caja = o.geometry.boundingBox!;
            o.castShadow = caja.max.y - caja.min.y > 0.3;
          }
        });
        coche.scene.updateMatrixWorld(true);
        coche.scene.traverse((n) => {
          if (!(n instanceof T.Mesh)) return;
          const mat = (n.material as T.MeshStandardMaterial).clone();
          const pintado = mat.name.includes("Carrocería"),
            acento = mat.name.includes("Acento"),
            casco = mat.name.includes("Casco");
          const aro = mat.name.endsWith("Goma");
          if (pintado || acento || casco || aro) mat.color.set(0xffffff);
          const geom = n.geometry.clone().applyMatrix4(n.matrixWorld);
          const inst = new T.InstancedMesh(geom, mat, inscritos.length);
          inst.frustumCulled = false;
          inst.castShadow = true;
          inst.receiveShadow = true;
          if (aro) aros.add(inst);
          const nombre = (n.parent?.name ?? "") + " " + n.name;
          if (nombre.includes("Delantera") || nombre.includes("Trasera"))
            ruedas.set(inst, nombre.includes("Delantera") ? -1.53 : 1.63);
          inscritos.forEach((f, i) => {
            const colores = paleta[f.equipo] ?? ["#4785a8", "#d9e0cd"];
            inst.setColorAt(
              i,
              new T.Color(
                pintado
                  ? colores[0]
                  : acento
                    ? colores[1]
                    : casco
                      ? f.dorsal % 2
                        ? "#ecc64d"
                        : "#82cad2"
                      : "#ffffff",
              ),
            );
          });
          scene.add(inst);
          meshes.push(inst);
        });
        inscritos.forEach((f) => {
          const cv = document.createElement("canvas");
          cv.width = 128;
          cv.height = 60;
          const ctx = cv.getContext("2d")!;
          ctx.fillStyle = "#1e2c33";
          ctx.fillRect(0, 0, 128, 60);
          ctx.fillStyle = (paleta[f.equipo] ?? ["#fff"])[0];
          ctx.fillRect(0, 0, 12, 60);
          ctx.fillStyle = "#fff";
          ctx.font = "bold 34px sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(f.piloto, 69, 42);
          const map = new T.CanvasTexture(cv);
          map.colorSpace = T.SRGBColorSpace;
          const sp = new T.Sprite(
            new T.SpriteMaterial({ map, depthTest: false }),
          );
          sp.renderOrder = 3;
          scene.add(sp);
          tapas.push(sp);
          const dorsal = document.createElement("canvas");
          dorsal.width = 128;
          dorsal.height = 96;
          const tinta = dorsal.getContext("2d")!;
          tinta.fillStyle = "#fff8e6";
          tinta.strokeStyle = "#20242b";
          tinta.lineWidth = 6;
          tinta.font = "bold italic 78px sans-serif";
          tinta.textAlign = "center";
          tinta.strokeText(String(f.dorsal), 64, 76);
          tinta.fillText(String(f.dorsal), 64, 76);
          const tex = new T.CanvasTexture(dorsal);
          tex.colorSpace = T.SRGBColorSpace;
          const placa = new T.Mesh(
            new T.PlaneGeometry(0.49, 0.38)
              .rotateX(-Math.PI / 2 - 0.16)
              .translate(0, 0.681, -1.05),
            new T.MeshBasicMaterial({
              map: tex,
              transparent: true,
              depthWrite: false,
              polygonOffset: true,
              polygonOffsetFactor: -2,
            }),
          );
          placa.matrixAutoUpdate = false;
          scene.add(placa);
          numeros.push(placa);
        });
        dibujar.current = pintar;
        setEstado("");
        pintar();
      })
      .catch(() => {
        if (!cerrado)
          setEstado("No se pudieron leer los modelos 3D del circuito.");
      });
    return () => {
      cerrado = true;
      dibujar.current = () => {};
      ro.disconnect();
      objetos.forEach(liberar);
      meshes.forEach((m) => {
        liberar(m);
        m.dispose();
      });
      tapas.forEach((s) => {
        s.material.map?.dispose();
        s.material.dispose();
      });
      numeros.forEach((m) => {
        m.material.map?.dispose();
        liberar(m);
      });
      marcas.dispose();
      puntos.material.dispose();
      sol.shadow.map?.dispose();
      render.dispose();
      render.domElement.remove();
    };
  }, [inscritos, porPiloto]);
  const pasos = porPiloto.get(piloto) ?? [],
    indice = cruceActual(pasos, ms),
    actual = pasos[Math.min(indice, pasos.length - 1)];
  const situacion = !actual
    ? "Retirado en la salida"
    : indice === pasos.length
      ? actual.estado === "retirado"
        ? "Retirado"
        : "Meta"
      : "V" + actual.vuelta + " · S" + actual.sector;
  const parada = pasos.find(
    (p) => p.contexto === "entrada_pits" && p.reloj_ms - 4000 > ms,
  );
  return (
    <section className="repeticion">
      <h2>Carrera en 3D</h2>
      <div className="vista-monza cine">
        <div
          ref={host}
          className="lienzo"
          aria-label="Circuito y monoplazas en movimiento"
        />
        {estado && <span role="status">{estado}</span>}
        <div className="televisor">
          <strong>{piloto}</strong> {situacion} · <time>{reloj(ms)}</time>
        </div>
      </div>
      <div className="mandos">
        <button
          onClick={() => {
            if (ms >= fin) saltar(0);
            else if (marcha) setMs(tiempo.current);
            setMarcha(!marcha);
          }}
        >
          {marcha ? "Pausar" : "Reproducir"}
        </button>
        <label>
          Seguir a
          <select value={piloto} onChange={(e) => setPiloto(e.target.value)}>
            {inscritos.map((f) => (
              <option key={f.piloto}>{f.piloto}</option>
            ))}
          </select>
        </label>
        <label>
          Cámara
          <select
            aria-label="Cámara"
            value={camara}
            onChange={(e) => setCamara(e.target.value)}
          >
            <option value="seguir">Desde atrás</option>
            <option value="mapa">Circuito completo</option>
          </select>
        </label>
        <label>
          Velocidad
          <select value={vel} onChange={(e) => setVel(+e.target.value)}>
            {[1, 4, 16, 64].map((n) => (
              <option value={n} key={n}>
                {n}×
              </option>
            ))}
          </select>
        </label>
        <button
          disabled={!parada}
          onClick={() => parada && saltar(parada.reloj_ms - 4000)}
        >
          Ir a la próxima parada
        </button>
      </div>
      <label>
        Tiempo de carrera
        <input
          type="range"
          min={0}
          max={fin}
          step={1}
          value={Math.floor(ms)}
          onChange={(e) => saltar(+e.target.value)}
        />
      </label>
    </section>
  );
}
