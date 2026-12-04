"use client";

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import * as T from "three";
import { mapaLigero } from "./mapa-ligero";
import {
  ambienteParque,
  cargadorMonza,
  encuadrarMapa,
  capasParque,
  mesaEstudio,
  referenciasMonza,
  cochesDeMaqueta,
  lluviaDePista,
} from "./escena-monza";
import {
  cruceActual,
  gesto,
  colorRueda,
  leerRutas,
  situar,
  situarParrilla,
  type Cruce,
  type Inscrito,
  type PosicionEnPista,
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
  ambiente,
  directo,
}: {
  cruces: Cruce[];
  inscritos: Inscrito[];
  pilotoInicial?: string;
  ambiente?: { vuelta: number; superficie: string }[];
  directo?: {
    semilla: number | null;
    iniciando: boolean;
    iniciar: () => void;
    publicar: (ms: number) => void;
    panel: ReactNode;
    reloj: { current: number };
    limiteOrden: { current: number };
  };
}) {
  const host = useRef<HTMLDivElement>(null);
  const inset = useRef<HTMLDivElement>(null);
  const [estado, setEstado] = useState("Cargando modelos de Blender…");
  const [ligero, setLigero] = useState(false);
  const [piloto, setPiloto] = useState(
    pilotoInicial ?? inscritos[0]?.piloto ?? "LEC",
  );
  const [camara, setCamara] = useState("mapa"),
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
  const lideres = useMemo(() => {
    const marcas = [0];
    for (const c of cruces)
      if (c.sector === 3 && marcas[c.vuelta] === undefined)
        marcas[c.vuelta] = c.reloj_ms;
    return marcas;
  }, [cruces]);
  const vueltaLider = (t: number) =>
    Math.min(53, lideres.filter((x) => x <= t).length || 1);
  const datos = useRef({ porPiloto, ambiente, lideres, inscritos });
  datos.current = { porPiloto, ambiente, lideres, inscritos };
  const firma = inscritos.map((f) => f.piloto).join("-");
  const sesion = directo ? (directo.semilla ?? -1) : cruces;
  const publicar = directo?.publicar;
  const relojDirecto = directo?.reloj,
    limiteOrden = directo?.limiteOrden;
  const proyeccion = useRef(new Map<string, PosicionEnPista>());
  useEffect(() => {
    if (pilotoInicial) setPiloto(pilotoInicial);
  }, [pilotoInicial]);
  const saltar = (t: number) => {
    tiempo.current = t;
    setMs(t);
    dibujar.current();
  };
  useEffect(() => {
    tiempo.current = 0;
    proyeccion.current.clear();
    if (relojDirecto) relojDirecto.current = 0;
    setMs(0);
    setMarcha(!!directo && directo.semilla !== null);
    publicar?.(0);
  }, [sesion]);
  useEffect(() => {
    if (!marcha) return;
    let anterior = performance.now(),
      publicado = 0,
      id = 0;
    function frame(ahora: number) {
      if (accion.current.marcha) {
        tiempo.current = Math.min(
          fin,
          limiteOrden?.current ?? Infinity,
          tiempo.current + (ahora - anterior) * accion.current.vel,
        );
        if (relojDirecto) relojDirecto.current = tiempo.current;
        if (tiempo.current === fin) setMarcha(false);
        dibujar.current();
        if (ahora - publicado > 150 || tiempo.current === fin) {
          setMs(tiempo.current);
          publicar?.(tiempo.current);
          publicado = ahora;
        }
      }
      anterior = ahora;
      id = requestAnimationFrame(frame);
    }
    id = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(id);
  }, [fin, marcha, vel, publicar]);
  useEffect(() => {
    setEstado("Cargando modelos de Blender…");
    setLigero(false);
    const div = host.current!;
    let render: T.WebGLRenderer;
    try {
      render = new T.WebGLRenderer({
        antialias: true,
        powerPreference: "high-performance",
      });
    } catch {
      const abortar = new AbortController();
      setLigero(true);
      setCamara("mapa");
      mapaLigero(
        div,
        abortar.signal,
        () => {
          const d = datos.current,
            vuelta = Math.max(
              0,
              d.lideres.filter((t) => t <= tiempo.current).length - 1,
            );
          return {
            ...d,
            tiempo: tiempo.current,
            piloto: accion.current.piloto,
            mojado: (d.ambiente?.[vuelta]?.superficie ?? "seca") !== "seca",
          };
        },
        (eq) => (paleta[eq] ?? ["#fff"])[0],
        proyeccion.current,
      )
        .then((fn) => {
          if (!abortar.signal.aborted) {
            dibujar.current = fn;
            setEstado("");
          }
        })
        .catch(() => {
          if (!abortar.signal.aborted)
            setEstado("No se pudo cargar la vista del circuito.");
        });
      return () => {
        abortar.abort();
        dibujar.current = () => {};
      };
    }
    div.appendChild(render.domElement);
    render.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    render.shadowMap.enabled = true;
    render.shadowMap.type = T.PCFShadowMap;
    const scene = new T.Scene(),
      estudio = new T.Color("#263d41");
    const mesa = mesaEstudio();
    scene.add(mesa);
    const lluvia = lluviaDePista();
    scene.add(lluvia);
    const luzAmbiente = ambienteParque(render, scene);
    scene.background = estudio;
    const camera = new T.PerspectiveCamera(43, 1, 1, 3200);
    const aerea = new T.OrthographicCamera(-1, 1, 1, -1, 1000, 7000);
    const fondoMapa = new T.WebGLRenderTarget(1, 1, { samples: 2 });
    const fondoSalida = new T.WebGLRenderTarget(1, 1, { samples: 2 }),
      camSalida = new T.OrthographicCamera(-95, 95, 45, -45, 0.2, 1400);
    const miniaturas = cochesDeMaqueta(
      inscritos.map((f) => (paleta[f.equipo] ?? ["#fff"])[0]),
    );
    scene.add(...miniaturas);
    let contorno: T.Vector3[] = [];
    let mapaSucio = true,
      ultimoClima = "";
    const hemisferio = new T.HemisphereLight(0xe8f4ff, 0x6b7754, 1.55);
    hemisferio.layers.enableAll();
    scene.add(hemisferio);
    const sol = new T.DirectionalLight(0xffe3ad, 2.8);
    sol.layers.enableAll();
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
      ruedas = new Map<T.InstancedMesh, { eje: number; lado: number }>();
    const operarios: {
      o: T.Object3D;
      inicio: T.Vector3;
      rot: T.Quaternion;
      lado: number;
      equipo: string;
      rol: string;
    }[] = [];
    const asfaltos = new Map<T.MeshStandardMaterial, T.Color>();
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
    const tintas = Object.fromEntries(
      Object.entries(compuestos).map(([k, v]) => [k, new T.Color(v)]),
    );
    const ultimoSectorBox = new Map<string, number>();
    const ejeZ = new T.Vector3(0, 0, 1),
      escalaMiniatura = new T.Vector3(),
      matMini = new T.Matrix4();
    let referencias: T.Group | undefined;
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
      const { porPiloto, ambiente, lideres, inscritos } = datos.current;
      const { piloto, camara } = accion.current,
        alto = Math.max(1, div.clientHeight),
        ancho = Math.max(1, div.clientWidth);
      let seguido: ReturnType<typeof situar> = null;
      const poses = situarParrilla(rutas, inscritos, porPiloto, tiempo.current);
      ultimoSectorBox.clear();
      for (let i = 0; i < inscritos.length; i++) {
        const f = inscritos[i],
          pasos = porPiloto.get(f.piloto) ?? [];
        const pose = poses[i];
        if (pose) proyeccion.current.set(f.piloto, pose);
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
          const h = gesto(pose.servicioFase);
          mBase.setPosition(pose.p.x, pose.p.y + 0.105 * h.gato, pose.p.z);
          if (pose.servicioFase >= 0)
            ultimoSectorBox.set(f.equipo, pose.servicioFase);
        }
        matMini
          .copy(mBase)
          .scale(
            escalaMiniatura.setScalar(
              1.8 + 4.9 * Math.min(1, tiempo.current / 14000),
            ),
          );
        matMini.elements[13] += 2;
        for (const mini of miniaturas) mini.setMatrixAt(i, matMini);
        for (const m of meshes) {
          const rueda = ruedas.get(m);
          if (rueda && pose) {
            const ang = -pose.distancia / 0.365;
            const { eje, lado } = rueda,
              x = lado * 0.8;
            mRot
              .makeTranslation(
                x + lado * 0.52 * gesto(pose.servicioFase).rueda,
                0.365,
                eje,
              )
              .multiply(temp.makeRotationY(eje < 0 ? pose.giro : 0))
              .multiply(temp.makeRotationX(ang))
              .multiply(temp.makeTranslation(-x, -0.365, -eje));
            m.setMatrixAt(i, temp.multiplyMatrices(mBase, mRot));
          } else m.setMatrixAt(i, mBase);
          if (pose && aros.has(m))
            m.setColorAt(
              i,
              tintas[colorRueda(pasos, pose, tiempo.current)] ?? tintas.HARD,
            );
        }
        const marca = tapas[i];
        if (marca) {
          marca.visible = !!pose && camara === "mapa" && f.piloto === piloto;
          if (pose) {
            marca.position.copy(pose.p);
            marca.position.y += 80;
            marca.scale.set(72, 34, 1);
          }
        }
        if (numeros[i]) {
          numeros[i].visible = !!pose;
          numeros[i].matrix.copy(mBase);
          numeros[i].matrixWorldNeedsUpdate = true;
        }
      }
      miniaturas.forEach((m) => (m.instanceMatrix.needsUpdate = true));
      for (const { o, inicio, rot, lado, equipo, rol } of operarios) {
        const h = gesto(ultimoSectorBox.get(equipo) ?? -1);
        o.position.copy(inicio);
        o.quaternion.copy(rot);
        if (rol === "pistola") o.rotateOnAxis(ejeZ, lado * 0.42 * h.gato);
        else if (rol === "gato") o.translateZ(lado * 0.24 * h.gato);
      }
      for (const m of meshes) {
        m.instanceMatrix.needsUpdate = true;
        if (aros.has(m) && m.instanceColor) m.instanceColor.needsUpdate = true;
      }
      camera.aspect = ancho / alto;
      const mapa = camara === "mapa" || !seguido;
      const clima =
        ambiente?.[
          Math.min(
            52,
            Math.max(0, lideres.filter((x) => x <= tiempo.current).length - 1),
          )
        ]?.superficie ?? "seca";
      const mojado = clima !== "seca";
      if (clima !== ultimoClima) {
        ultimoClima = clima;
        mapaSucio = true;
        for (const [m, c] of asfaltos) {
          m.color.copy(c).multiplyScalar(mojado ? 0.64 : 1);
          m.roughness = mojado ? 0.31 : 0.86;
        }
        sol.intensity = mojado ? 1.15 : 2.8;
      }
      if (camara === "mapa" || !seguido) {
        scene.fog = null;
        sol.castShadow = false;
        if (mapaSucio) {
          encuadrarMapa(aerea, ancho, alto, contorno);
          scene.background = estudio;
          aerea.layers.set(2);
          sol.castShadow = true;
          sol.target.position.set(0, 0, 0);
          sol.position.set(-1050, 1900, 1150);
          Object.assign(sol.shadow.camera, {
            left: -1420,
            right: 1420,
            top: 1420,
            bottom: -1420,
            near: 100,
            far: 5000,
          });
          sol.shadow.camera.updateProjectionMatrix();
          sol.shadow.normalBias = 0.45;
          render.setRenderTarget(fondoMapa);
          render.render(scene, aerea);
          render.setRenderTarget(null);
          sol.castShadow = false;
          Object.assign(sol.shadow.camera, {
            left: -45,
            right: 45,
            top: 45,
            bottom: -45,
            near: 1,
            far: 230,
          });
          sol.shadow.camera.updateProjectionMatrix();
          sol.shadow.normalBias = 0.045;
          const ventana = inset.current;
          if (ventana) {
            const w = ventana.clientWidth,
              h = ventana.clientHeight;
            fondoSalida.setSize(
              Math.max(1, w * render.getPixelRatio()),
              Math.max(1, h * render.getPixelRatio()),
            );
            const origen = rutas.sectores[0].posicion(0),
              dir = origen.direccion,
              centro = origen.p.clone().addScaledVector(dir, -62);
            camSalida.left = -86;
            camSalida.right = 86;
            camSalida.top = (86 * h) / Math.max(1, w);
            camSalida.bottom = -camSalida.top;
            camSalida.position.copy(centro);
            camSalida.position.x -= dir.z * 48;
            camSalida.position.z += dir.x * 48;
            camSalida.position.y += 160;
            camSalida.lookAt(centro);
            camSalida.updateProjectionMatrix();
            camSalida.layers.set(0);
            scene.background = luzAmbiente.panorama;
            render.setRenderTarget(fondoSalida);
            render.render(scene, camSalida);
            render.setRenderTarget(null);
          }
          mapaSucio = false;
        }
        aerea.layers.set(3);
        scene.background = fondoMapa.texture;
      } else {
        camera.layers.set(0);
        camera.layers.enable(1);
        scene.background = mojado ? gris : luzAmbiente.panorama;
        const dir = seguido.direccion,
          p = seguido.p;
        camera.position.set(
          p.x - dir.x * 14 - dir.z * 3.8,
          p.y + 5.9,
          p.z - dir.z * 14 + dir.x * 3.8,
        );
        camera.lookAt(p.x + dir.x * 9, p.y + 0.65, p.z + dir.z * 9);
        if (camara === "cabina") {
          camera.position.set(
            p.x - dir.x * 0.65,
            p.y + 1.34,
            p.z - dir.z * 0.65,
          );
          camera.lookAt(p.x + dir.x * 24, p.y + 0.85, p.z + dir.z * 24);
        } else if (camara === "tv") {
          const via = rutas.sectores[seguido.cruce.sector - 1];
          const box =
            rutas.boxes[inscritos.find((x) => x.piloto === piloto)!.equipo] ??
            rutas.box;
          const enPits =
            seguido.cruce.contexto.includes("pits") &&
            p.distanceTo(rutas.pits.posicion(box).p) < 90;
          const estacion = enPits
            ? rutas.pits.posicion(box)
            : via.posicion(
                Math.min(
                  via.longitud - 8,
                  Math.floor(via.cercano(p) / 120) * 120 + 88,
                ),
              );
          const lado = enPits ? -1 : 1;
          camera.position
            .copy(estacion.p)
            .addScaledVector(estacion.direccion, enPits ? 5 : 0);
          camera.position.x -= estacion.direccion.z * (enPits ? 6 : 15) * lado;
          camera.position.z += estacion.direccion.x * (enPits ? 6 : 15) * lado;
          camera.position.y += enPits ? 2.2 : 5;
          camera.lookAt(p.x, p.y + 0.65, p.z);
          camera.fov = Math.min(
            47,
            Math.max(
              10,
              80 / Math.sqrt(Math.max(3, camera.position.distanceTo(p))),
            ),
          );
        }
        if (camara !== "tv") camera.fov = camara === "cabina" ? 67 : 39;
        camera.near = camara === "cabina" ? 0.12 : 0.65;
        sol.castShadow = true;
        sol.target.position.copy(p);
        sol.position.set(p.x - 48, p.y + 90, p.z + 38);
        scene.fog = mojado ? bruma : niebla;
      }
      camera.updateProjectionMatrix();
      lluvia.visible = !mapa && mojado;
      if (lluvia.visible) {
        lluvia.position.copy(camera.position);
        lluvia.material.uniforms.segundos.value = tiempo.current / 1000;
        lluvia.material.uniforms.opacidad.value =
          clima === "mojada" ? 0.36 : 0.16;
      }
      render.render(scene, mapa ? aerea : camera);
      const ventana = inset.current;
      if (mapa && tiempo.current < 4000 && ventana && ancho >= 620) {
        const w = ventana.clientWidth,
          h = ventana.clientHeight,
          x = ventana.offsetLeft,
          y = alto - ventana.offsetTop - h;
        render.setViewport(x, y, w, h);
        render.setScissor(x, y, w, h);
        render.setScissorTest(true);
        scene.background = fondoSalida.texture;
        camSalida.layers.set(1);
        render.render(scene, camSalida);
        render.setScissorTest(false);
        render.setViewport(0, 0, ancho, alto);
      }
    }
    const niebla = new T.Fog("#d5dfd6", 440, 1550),
      gris = new T.Color("#a2afb1"),
      bruma = new T.Fog("#a2afb1", 170, 750);
    function resize() {
      render.setSize(div.clientWidth, div.clientHeight);
      fondoMapa.setSize(
        Math.max(1, Math.round(div.clientWidth * render.getPixelRatio())),
        Math.max(1, Math.round(div.clientHeight * render.getPixelRatio())),
      );
      mapaSucio = true;
      pintar();
    }
    const ro = new ResizeObserver(resize);
    ro.observe(div);
    resize();
    const loader = cargadorMonza();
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
        capasParque(pista.scene);
        rutas = leerRutas(pista.scene);
        contorno = rutas.sectores.flatMap((s) => s.puntos);
        referencias = referenciasMonza(rutas);
        scene.add(referencias);
        pista.scene.traverse((o) => {
          if (o.userData.gesto_box && o.userData.gesto_box !== "rodillas") {
            operarios.push({
              o,
              inicio: o.position.clone(),
              rot: o.quaternion.clone(),
              lado: o.userData.lado_box,
              equipo: o.userData.equipo_box,
              rol: o.userData.gesto_box,
            });
          }
          if (o instanceof T.Mesh) {
            o.receiveShadow = true;
            o.geometry.computeBoundingBox();
            const caja = o.geometry.boundingBox!;
            o.castShadow = caja.max.y - caja.min.y > 0.3;
            for (const m of [o.material].flat())
              if (
                m instanceof T.MeshStandardMaterial &&
                /Asfalto|Vía/.test(m.name)
              )
                asfaltos.set(m, m.color.clone());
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
          inst.layers.set(1);
          if (aro) aros.add(inst);
          const nombre = (n.parent?.name ?? "") + " " + n.name;
          if (nombre.includes("Delantera") || nombre.includes("Trasera"))
            ruedas.set(inst, {
              eje: nombre.includes("Delantera") ? -1.53 : 1.63,
              lado: nombre.includes("izquierda") ? -1 : 1,
            });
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
          sp.layers.set(3);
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
          placa.layers.set(1);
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
      sol.shadow.map?.dispose();
      luzAmbiente.dispose();
      fondoMapa.dispose();
      fondoSalida.dispose();
      for (const m of miniaturas) {
        m.geometry.dispose();
        m.material.dispose();
        m.dispose();
      }
      mesa.geometry.dispose();
      mesa.material.dispose();
      lluvia.geometry.dispose();
      lluvia.material.dispose();
      referencias?.traverse((o) => {
        if (o instanceof T.Sprite) {
          o.material.map?.dispose();
          o.material.dispose();
        }
        if (o instanceof T.Line) {
          o.geometry.dispose();
          o.material.dispose();
        }
      });
      render.dispose();
      render.domElement.remove();
    };
  }, [firma]);
  const pasos = porPiloto.get(piloto) ?? [],
    indice =
      pasos.length && pasos.at(-1)!.reloj_ms <= ms
        ? pasos.length
        : cruceActual(pasos, ms),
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
  const orden = inscritos
    .map((f) => {
      const vueltas = porPiloto.get(f.piloto) ?? [],
        idx =
          vueltas.length && vueltas.at(-1)!.reloj_ms <= ms
            ? vueltas.length
            : cruceActual(vueltas, ms),
        paso = vueltas[Math.min(idx, vueltas.length - 1)];
      const anterior = vueltas[idx - 1],
        activo = idx < vueltas.length;
      const progreso =
        activo && paso
          ? (proyeccion.current.get(f.piloto)?.progreso ??
            idx + Math.max(0, 1 - (paso.reloj_ms - ms) / paso.parcial_ms))
          : paso
            ? idx
            : -1000;
      return {
        ...f,
        progreso,
        estado:
          !paso || (!activo && paso.estado === "retirado")
            ? "RET"
            : !activo
              ? "FIN"
              : proyeccion.current.get(f.piloto)?.enCarril
                ? "PIT"
                : "",
        cruce: anterior?.reloj_ms ?? 0,
      };
    })
    .sort(
      (a, b) =>
        b.progreso - a.progreso || a.cruce - b.cruce || a.cajon - b.cajon,
    );
  const superficie = ambiente?.[vueltaLider(ms) - 1]?.superficie ?? "seca";
  return (
    <section
      className={"repeticion puesto-mando" + (directo ? " transmision" : "")}
      aria-label="Control de carrera en directo"
    >
      <div className="directo-barra">
        <div>
          <span className={"testigo" + (marcha ? " encendido" : "")} />
          <h2>Carrera en 3D</h2>
        </div>
        <span>
          {ms === 0
            ? "PARRILLA DE SALIDA"
            : ms >= fin
              ? "BANDERA A CUADROS"
              : marcha
                ? "EN CARRERA"
                : "EN PAUSA"}
        </span>
        <strong>
          VUELTA {vueltaLider(ms)} <i>/ 53</i>
        </strong>
      </div>
      <div className="directo-grid">
        <div className="vista-monza cine">
          <div
            ref={host}
            className="lienzo"
            aria-label="Circuito y monoplazas en movimiento"
          />
          {estado && <span role="status">{estado}</span>}
          <div
            ref={inset}
            aria-hidden="true"
            className={
              "inset-salida" +
              (!ligero && camara === "mapa" && ms < 4000 && !estado
                ? " visible"
                : "")
            }
          >
            <b>Recta de salida</b>
          </div>
          <div className="televisor">
            <strong>{piloto}</strong> {situacion} · <time>{reloj(ms)}</time>
          </div>
          <div className="superficie-tv">
            {superficie === "seca"
              ? "Pista seca"
              : superficie === "humeda"
                ? "Pista húmeda"
                : "Pista mojada"}
          </div>
        </div>
        <aside aria-label="Posiciones de los veinte coches" className="torre">
          {directo && (
            <div className="telemetria-vivo">
              <small>VUELTA DEL LÍDER</small>
              <b>
                {vueltaLider(ms)} <em>/ 53</em>
              </b>
              <small>RITMO · {piloto}</small>
              <strong>
                {(() => {
                  const completados = pasos.slice(0, indice);
                  const ultimo = completados.findLast((x) => x.sector === 3);
                  const previo = completados.findLast(
                    (x) =>
                      x.sector === 3 && x.vuelta === (ultimo?.vuelta ?? 0) - 1,
                  );
                  return ultimo
                    ? reloj(ultimo.reloj_ms - (previo?.reloj_ms ?? 0))
                    : "—";
                })()}
              </strong>
            </div>
          )}
          <div className="titulo-torre">
            {ms === 0 ? "Parrilla" : "Posiciones"}
            <small>20 COCHES</small>
          </div>
          <ol>
            {orden.map((f, i) => (
              <li key={f.piloto}>
                <button
                  className={piloto === f.piloto ? "seleccionado" : ""}
                  onClick={() => setPiloto(f.piloto)}
                  aria-pressed={piloto === f.piloto}
                  aria-label={"Seleccionar a " + f.piloto}
                >
                  <span>{String(i + 1).padStart(2, "0")}</span>
                  <i
                    style={{ background: (paleta[f.equipo] ?? ["#fff"])[0] }}
                  />
                  <b>{f.piloto}</b>
                  <small>{f.estado || "#" + f.dorsal}</small>
                </button>
              </li>
            ))}
          </ol>
        </aside>
        {directo?.panel}
      </div>
      <div className="mandos mandos-directo">
        <button
          className="arrancar"
          disabled={directo?.iniciando || !!estado}
          onClick={() => {
            if (directo && (directo.semilla === null || ms >= fin)) {
              directo.iniciar();
              return;
            }
            if (ms >= fin) saltar(0);
            else if (marcha) {
              setMs(tiempo.current);
              publicar?.(tiempo.current);
            }
            setMarcha(!marcha);
          }}
        >
          {directo?.iniciando
            ? "Preparando salida…"
            : marcha
              ? "Pausar"
              : ms === 0
                ? "Iniciar carrera"
                : ms >= fin
                  ? "Nueva carrera"
                  : "Continuar carrera"}
        </button>
        <label>
          {ligero ? "Vista ligera" : "Cámara"}
          <select
            aria-label="Cámara"
            disabled={ligero}
            value={camara}
            onChange={(e) => setCamara(e.target.value)}
          >
            <option value="mapa">Circuito completo</option>
            <option value="tv">Cámara de pista</option>
            <option value="seguir">Persecución</option>
            <option value="cabina">A bordo</option>
          </select>
        </label>
        <label>
          Seguir a
          <select
            aria-label="Seguir a"
            value={piloto}
            onChange={(e) => setPiloto(e.target.value)}
          >
            {inscritos.map((f) => (
              <option key={f.piloto}>{f.piloto}</option>
            ))}
          </select>
        </label>
        {directo ? (
          <small className="ritmo-reloj">1× · Tiempo real</small>
        ) : (
          <>
            <label>
              Velocidad
              <select
                aria-label="Velocidad"
                value={vel}
                onChange={(e) => setVel(+e.target.value)}
              >
                {[1, 4, 16, 64].map((n) => (
                  <option value={n} key={n}>
                    {n}×{n === 1 ? " · tiempo real" : ""}
                  </option>
                ))}
              </select>
            </label>
            <button
              className="saltar-pits"
              disabled={!parada}
              onClick={() => parada && saltar(parada.reloj_ms - 4000)}
            >
              Ir a la próxima parada
            </button>
          </>
        )}
      </div>
      {!directo && (
        <label className="tiempo-pista">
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
      )}
    </section>
  );
}
