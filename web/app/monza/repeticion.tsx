"use client";

import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { Icono, Monoplaza } from "./graficos";
import * as T from "three";
import { camarasPista } from "./camaras-pista";
import { publicoMonza } from "./publico-monza";
import { calidadMonza } from "./calidad-monza";
import { estelasMonza } from "./estelas";
import { flotaMonza } from "./flota-monza";
import { rotulosMonza } from "./rotulos-coche";
import { ortofotoInicial, prepararOrtofoto } from "./ortofoto";
import { explorarMonza, type MandoMapa } from "./explorar-monza";
import { mapaLigero } from "./mapa-ligero";
import {
  ambienteParque,
  cargadorMonza,
  capasParque,
  cochesDeMaqueta,
} from "./escena-monza";
import {
  cargarRutas,
  cruceActual,
  faseImpacto,
  gesto,
  colorRueda,
  leerRutas,
  situar,
  situarParrilla,
  type Cruce,
  type Impacto,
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
  incidencias,
  impactos,
  directo,
}: {
  cruces: Cruce[];
  inscritos: Inscrito[];
  pilotoInicial?: string;
  incidencias?: Record<
    string,
    {
      causa_retiro: string | null;
      pista_ms: number;
      puesto?: number | null;
      brecha_ms?: number | null;
      vueltas_perdidas?: number | null;
    }
  >;
  impactos?: Impacto[];
  ambiente?: { vuelta: number; graves?: number }[];
  directo: {
    semilla: number | null;
    iniciando: boolean;
    avisos?: { tipo: string; reloj_ms: number; piloto?: string }[];
    iniciar: (repetir?: boolean) => void;
    restaurar: { ms: number; velocidad: number } | null;
    guardar: (ms: number, piloto: string, velocidad: number) => void;
    panel: (
      ms: number,
      piloto: string,
      final: boolean,
      pausar: () => void,
    ) => ReactNode;
  };
}) {
  const host = useRef<HTMLDivElement>(null);
  const mando = useRef<MandoMapa | null>(null);
  const [escala, setEscala] = useState(1);
  const [pantalla, setPantalla] = useState<"nativa" | "ampliada" | null>(null);
  async function alternarPantalla() {
    if (document.fullscreenElement) {
      await document.exitFullscreen();
      return;
    }
    if (pantalla === "ampliada") {
      setPantalla(null);
      return;
    }
    const visor = host.current?.parentElement;
    if (!visor) return;
    if (visor.requestFullscreen && document.fullscreenEnabled) {
      try {
        await visor.requestFullscreen();
        return;
      } catch {
        /* Algunos navegadores sólo amplían vídeo. */
      }
    }
    setPantalla("ampliada");
  }
  useEffect(() => {
    const cambio = () =>
      setPantalla(
        document.fullscreenElement === host.current?.parentElement
          ? "nativa"
          : null,
      );
    document.addEventListener("fullscreenchange", cambio);
    return () => document.removeEventListener("fullscreenchange", cambio);
  }, []);
  useEffect(() => {
    if (pantalla !== "ampliada") return;
    const anterior = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const salir = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPantalla(null);
    };
    document.addEventListener("keydown", salir);
    return () => {
      document.body.style.overflow = anterior;
      document.removeEventListener("keydown", salir);
    };
  }, [pantalla]);
  const lista = useRef<HTMLOListElement>(null);
  const filasPrevias = useRef(new Map<string, { x: number; y: number }>());
  const inset = useRef<HTMLDivElement>(null);
  const [estado, setEstado] = useState("Cargando modelos de Blender…");
  const [ligero, setLigero] = useState(false),
    [sinGL, setSinGL] = useState(false);
  const [tomas, setTomas] = useState(false);
  const [piloto, setPiloto] = useState(
    pilotoInicial ?? inscritos[0]?.piloto ?? "LEC",
  );
  const [vista, setCamara] = useState("tv"),
    [enToma, setEnToma] = useState(""),
    [vel, setVel] = useState(directo.restaurar?.velocidad ?? 64);
  const preparandoTV = vista === "tv" && !tomas && !ligero;
  const camara = preparandoTV || ligero ? "mapa" : vista;
  const cargando =
    estado || (preparandoTV ? "Preparando cámara de pista…" : "");
  useEffect(() => {
    // Con una descarga lenta se puede empezar en el mapa sin esperar todo el circuito.
    if (!preparandoTV || estado) return;
    const espera = window.setTimeout(() => setCamara("mapa"), 6000);
    return () => window.clearTimeout(espera);
  }, [preparandoTV, estado]);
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
  const datos = useRef({
    porPiloto,
    ambiente,
    lideres,
    inscritos,
    incidencias,
    impactos,
  });
  datos.current = {
    porPiloto,
    ambiente,
    lideres,
    inscritos,
    incidencias,
    impactos,
  };
  const firma = inscritos.map((f) => f.piloto).join("-");
  const sesion = cruces;
  const guardar = useRef(directo.guardar);
  guardar.current = directo.guardar;
  const proyeccion = useRef(new Map<string, PosicionEnPista>());
  useEffect(() => {
    if (pilotoInicial) setPiloto(pilotoInicial);
  }, [pilotoInicial]);
  useLayoutEffect(() => {
    const inicio = Math.min(fin, directo.restaurar?.ms ?? 0);
    tiempo.current = inicio;
    proyeccion.current.clear();
    setMs(inicio);
    setMarcha(directo.semilla !== null && !directo.restaurar);
    dibujar.current();
  }, [sesion]);
  useEffect(() => {
    const recordar = () => guardar.current?.(tiempo.current, piloto, vel);
    recordar();
    window.addEventListener("pagehide", recordar);
    return () => window.removeEventListener("pagehide", recordar);
  }, [sesion, piloto, vel, marcha]);
  useEffect(() => {
    if (!marcha) return;
    let anterior = performance.now(),
      publicado = 0,
      id = 0;
    function frame(ahora: number) {
      // El primer RAF puede pertenecer al cuadro que inició o reanudó la carrera.
      const transcurrido = Math.max(0, ahora - anterior);
      if (accion.current.marcha) {
        tiempo.current = Math.min(
          fin,
          tiempo.current + transcurrido * accion.current.vel,
        );
        if (tiempo.current === fin) setMarcha(false);
        dibujar.current();
        if (ahora - publicado > 150 || tiempo.current === fin) {
          setMs(tiempo.current);
          guardar.current?.(
            tiempo.current,
            accion.current.piloto,
            accion.current.vel,
          );
          publicado = ahora;
        }
      }
      anterior = Math.max(anterior, ahora);
      id = requestAnimationFrame(frame);
    }
    id = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(id);
  }, [fin, marcha, vel, sesion]);
  useEffect(() => {
    setEstado("Cargando modelos de Blender…");
    setLigero(false);
    setTomas(false);
    const div = host.current!;
    let render: T.WebGLRenderer;
    try {
      if (sinGL) throw Error("Contexto gráfico interrumpido");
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
          const d = datos.current;
          return {
            ...d,
            tiempo: tiempo.current,
            piloto: accion.current.piloto,
          };
        },
        (eq) => (paleta[eq] ?? ["#fff"])[0],
        proyeccion.current,
        mando,
        setEscala,
        setPiloto,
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
    const cancelacion = new AbortController();
    const perdida = (e: Event) => {
      e.preventDefault();
      setSinGL(true);
    };
    render.domElement.addEventListener("webglcontextlost", perdida);
    div.appendChild(render.domElement);
    render.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    render.toneMapping = T.ACESFilmicToneMapping;
    render.toneMappingExposure = 0.97;
    const calidad = calidadMonza(render);
    render.shadowMap.enabled = !calidad.software;
    render.shadowMap.type = T.PCFShadowMap;
    const scene = new T.Scene(),
      estudio = new T.Color("#263d41");
    const estelas = estelasMonza(inscritos.length);
    scene.add(estelas.mesh);
    const luzAmbiente = ambienteParque(render, scene, () => {
      salidaSucia = true;
      redibujarMapa();
    });
    scene.background = estudio;
    const camera = new T.PerspectiveCamera(43, 1, 1, 3200);
    const aerea = new T.OrthographicCamera(-1, 1, 1, -1, 1000, 7000);
    const fondoMapa = new T.WebGLRenderTarget(1, 1, { samples: 2 });
    const fondoSalida = new T.WebGLRenderTarget(1, 1, { samples: 2 }),
      camSalida = new T.PerspectiveCamera(32, 2, 0.3, 900);
    const miniaturas = cochesDeMaqueta(
      inscritos.map((f) => (paleta[f.equipo] ?? ["#fff"])[0]),
    );
    scene.add(...miniaturas);
    let explorador: ReturnType<typeof explorarMonza> | undefined,
      solicitar = 0;
    let salidaSucia = true;
    let ortofoto: ReturnType<typeof prepararOrtofoto> | undefined;
    function redibujarMapa() {
      mapaSucio = true;
      if (!cerrado && !solicitar)
        solicitar = requestAnimationFrame(() => {
          solicitar = 0;
          pintar();
        });
    }
    let mapaSucio = true;
    const hemisferio = new T.HemisphereLight(0xdfeeff, 0x737c65, 1.0);
    hemisferio.layers.enableAll();
    scene.add(hemisferio);
    const sol = new T.DirectionalLight(0xffedcb, 2.45);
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
    let flota: ReturnType<typeof flotaMonza> | undefined;
    const operarios: {
      o: T.Object3D;
      inicio: T.Vector3;
      rot: T.Quaternion;
      lado: number;
      equipo: string;
      rol: string;
    }[] = [];
    const sencillos = new Map<T.Material, T.Material>();
    function materialEnPista(m: T.MeshStandardMaterial) {
      const existente = sencillos.get(m);
      if (existente) return existente;
      if (
        !m.isMeshStandardMaterial ||
        (!calidad.software && m.name !== "Dosel del parque")
      )
        return m;
      // Los atlas de árboles ya contienen su luz exterior. El modo por software usa la misma fotografía.
      const props = {
        map: m.map,
        color: m.color,
        vertexColors: m.vertexColors,
        side: m.side,
        alphaTest: m.alphaTest,
        transparent: m.transparent,
        opacity: m.opacity,
        depthWrite: m.depthWrite,
      };
      const simple =
        m.name === "Dosel del parque" ||
        m.name === "Acabado difuso del parque" ||
        m.map
          ? new T.MeshBasicMaterial({ ...props, toneMapped: false })
          : new T.MeshLambertMaterial(props);
      simple.name = m.name;
      sencillos.set(m, simple);
      return simple;
    }
    const objetos: T.Object3D[] = [];
    let cerrado = false,
      rutas: ReturnType<typeof leerRutas> | undefined;
    const tapas: T.Sprite[] = [];
    const numeros = rotulosMonza(inscritos);
    scene.add(numeros.mesh);
    const mBase = new T.Matrix4();
    const dinamica = inscritos.map(() => ({
      d: 0,
      v: 0,
      cabeceo: 0,
      balanceo: 0,
    }));
    let ultimoInstante = -Infinity;
    const ultimoSectorBox = new Map<string, number>();
    const senales: { o: T.Object3D; tipo: string }[] = [];
    let faseSenales = "";
    let posPiloto: T.Vector3 | undefined;
    const puntosPilotos = new Map<string, T.Vector3>();
    const arribaPantalla = new T.Vector3();
    let retransmitir: ReturnType<typeof camarasPista> | undefined;
    let camaraAnterior = "",
      pilotoAnterior = "";

    const ejeZ = new T.Vector3(0, 0, 1),
      escalaMiniatura = new T.Vector3(),
      matMini = new T.Matrix4();
    let pistaLista = false,
      asistentes: ReturnType<typeof publicoMonza> | undefined;
    function liberar(root: T.Object3D) {
      const recursos = new Set<T.Material | T.BufferGeometry | T.Texture>();
      root.traverse((o) => {
        if (!(o instanceof T.Mesh)) return;
        recursos.add(o.geometry);
        for (const mat of [o.material].flat()) {
          recursos.add(mat);
          for (const x of Object.values(mat))
            if (x instanceof T.Texture) recursos.add(x);
        }
      });
      for (const r of recursos) r.dispose();
    }
    function pintar() {
      if (cerrado || !rutas) return;
      const { porPiloto, ambiente, lideres, inscritos, incidencias, impactos } =
        datos.current;
      const { piloto: seleccionado, camara } = accion.current,
        alto = Math.max(1, div.clientHeight),
        ancho = Math.max(1, div.clientWidth);
      const poses = situarParrilla(
        rutas,
        inscritos,
        porPiloto,
        tiempo.current,
        impactos,
      );
      puntosPilotos.clear();
      let idxSeguido = inscritos.findIndex((f) => f.piloto === seleccionado);
      // Mantener la selección para la estadística. Si el coche ya salió de la
      // escena, la transmisión sigue al primero que sigue rodando.
      if (camara === "tv" && !poses[idxSeguido]) {
        let mejor = -Infinity;
        for (const [i, pose] of poses.entries()) {
          if (!pose || pose.progreso <= mejor) continue;
          const finPiloto = incidencias?.[inscritos[i].piloto]?.pista_ms;
          if (finPiloto != null && tiempo.current >= finPiloto) continue;
          mejor = pose.progreso;
          idxSeguido = i;
        }
        if (mejor === -Infinity) {
          const ultimo = poses.findIndex(Boolean);
          if (ultimo >= 0) idxSeguido = ultimo;
        }
      }
      const piloto = inscritos[idxSeguido]?.piloto ?? seleccionado;
      if (
        camara === "tv" &&
        (piloto !== pilotoAnterior || camaraAnterior !== camara)
      )
        setEnToma(piloto);
      const fSeguido = inscritos[idxSeguido],
        pasosSeguido = porPiloto.get(piloto) ?? [];
      const seguido =
        poses[idxSeguido] ??
        (fSeguido && pasosSeguido.length
          ? situar(
              rutas,
              pasosSeguido,
              pasosSeguido.at(-1)!.reloj_ms,
              fSeguido.cajon,
              fSeguido.equipo,
            )
          : null);
      posPiloto = seguido?.p;
      if (camara === "mapa" && explorador?.actualizarSeguimiento())
        mapaSucio = true;
      const mapa = camara === "mapa" || !seguido,
        detalleAereo = mapa && !!flota && aerea.zoom >= 8;
      if (calidad.paso(mapa, accion.current.marcha)) {
        mapaSucio = true;
        salidaSucia = true;
      }
      const recuadro =
        pistaLista &&
        mapa &&
        aerea.zoom < 1.12 &&
        tiempo.current < 4000 &&
        ancho >= 620;
      const centroVista = detalleAereo
        ? explorador!.controles.target
        : seguido?.p;
      const radio = detalleAereo
        ? Math.hypot(aerea.right, aerea.top) / aerea.zoom + 12
        : calidad.software
          ? 32
          : 125;
      const delta = (tiempo.current - ultimoInstante) / 1000;
      ultimoInstante = tiempo.current;
      const infoPista =
        ambiente?.[
          Math.min(
            52,
            Math.max(0, lideres.filter((x) => x <= tiempo.current).length - 1),
          )
        ];
      const fase =
        tiempo.current === 0
          ? "parrilla"
          : infoPista?.graves
            ? "amarilla"
            : "verde";
      if (fase !== faseSenales) {
        for (const { o, tipo } of senales)
          o.visible =
            tipo === "salida" ? fase === "parrilla" : fase === "amarilla";
        faseSenales = fase;
        salidaSucia = true;
        mapaSucio = true;
      }
      estelas.comenzar();
      flota?.comenzar();
      ultimoSectorBox.clear();
      for (let i = 0; i < inscritos.length; i++) {
        const f = inscritos[i],
          pasos = porPiloto.get(f.piloto) ?? [];
        const pose = poses[i];
        if (pose) {
          proyeccion.current.set(f.piloto, pose);
          puntosPilotos.set(f.piloto, pose.p);
        }
        const cerca =
          pose &&
          (recuadro ||
            ((!mapa || detalleAereo) &&
              centroVista &&
              pose.p.distanceToSquared(centroVista) < radio * radio));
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
        const vistaGeneral = mapa && !detalleAereo;
        const escala = vistaGeneral
          ? Math.max(
              1,
              (2.5 + 4.7 * Math.min(1, tiempo.current / 10000)) /
                aerea.zoom ** 0.86,
            )
          : cerca
            ? 0
            : 1;
        matMini.copy(mBase).scale(escalaMiniatura.setScalar(escala));
        if (vistaGeneral) matMini.elements[13] += 2;
        for (const mini of miniaturas) mini.setMatrixAt(i, matMini);
        let baseRotulos: T.Matrix4 | null = null;
        if (pose) {
          const susp = dinamica[i];
          if (delta > 0 && delta < 0.45) {
            const velocidad = Math.max(0, (pose.distancia - susp.d) / delta),
              alpha = 1 - Math.exp(-delta / 0.13);
            const picado = T.MathUtils.clamp(
              ((velocidad - susp.v) / delta) * 0.00055,
              -0.02,
              0.02,
            );
            const apoyo = T.MathUtils.clamp(
              ((Math.tan(pose.giro) * velocidad ** 2) / 3.16) * 0.00045,
              -0.022,
              0.022,
            );
            susp.cabeceo += (picado - susp.cabeceo) * alpha;
            susp.balanceo += (apoyo - susp.balanceo) * alpha;
            susp.v = velocidad;
          } else if (delta !== 0) {
            susp.v = 0;
            susp.cabeceo = 0;
            susp.balanceo = 0;
          }
          susp.d = pose.distancia;
          const incidente = incidencias?.[f.piloto];
          const retiro =
            incidente?.causa_retiro && tiempo.current >= incidente.pista_ms;
          const golpe = faseImpacto(impactos, f.piloto, tiempo.current);
          const polvo =
            golpe >= 0 && !pose.enCarril ? Math.sin(Math.PI * golpe) ** 0.7 : 0;
          if (cerca && !mapa && (retiro || polvo)) {
            const efecto = retiro
              ? Math.min(1, (tiempo.current - incidente!.pista_ms) / 550)
              : 0;
            estelas.coche(
              mBase,
              susp.v,
              incidente?.causa_retiro === "averia_mecanica" ? efecto : 0,
              Math.max(
                polvo,
                incidente?.causa_retiro === "accidente" ? efecto : 0,
              ),
            );
          }
          if (cerca)
            baseRotulos =
              flota?.colocar(
                i,
                mBase,
                pose,
                colorRueda(pasos, pose, tiempo.current),
                susp.cabeceo,
                susp.balanceo,
              ) ?? null;
        }
        const marca = tapas[i];
        if (marca) {
          marca.visible = !!pose && camara === "mapa" && f.piloto === piloto;
          if (pose) {
            marca.position.copy(pose.p);
            const metrosPixel =
              (aerea.top - aerea.bottom) / (alto * aerea.zoom);
            marca.position.y += 2;
            marca.position.addScaledVector(
              arribaPantalla.setFromMatrixColumn(aerea.matrixWorld, 1),
              14 * metrosPixel,
            );
            marca.scale.set(34 * metrosPixel, 16 * metrosPixel, 1);
          }
        }
        numeros.colocar(i, baseRotulos);
      }
      numeros.actualizar();
      miniaturas.forEach((m) => (m.instanceMatrix.needsUpdate = true));
      for (const { o, inicio, rot, lado, equipo, rol } of operarios) {
        const h = gesto(ultimoSectorBox.get(equipo) ?? -1);
        o.position.copy(inicio);
        o.quaternion.copy(rot);
        if (rol === "pistola") o.rotateOnAxis(ejeZ, lado * 0.42 * h.gato);
        else if (rol === "gato") o.translateZ(lado * 0.24 * h.gato);
      }
      estelas.publicar(tiempo.current);
      flota?.terminar();
      camera.aspect = ancho / alto;
      if (explorador) explorador.controles.enabled = mapa;
      if (camara === "mapa" || !seguido) {
        scene.fog = null;
        scene.backgroundIntensity = 1;
        sol.castShadow = false;
        if (mapaSucio) {
          scene.background = estudio;
          aerea.layers.set(4);
          ortofoto?.actualizar(aerea);
          if (aerea.zoom >= 7) aerea.layers.enable(5);
          if (aerea.zoom >= 15) aerea.layers.enable(8);
          render.setRenderTarget(fondoMapa);
          render.render(scene, aerea);
          render.setRenderTarget(null);
          mapaSucio = false;
        }
        const ventana = inset.current;
        if (recuadro && salidaSucia && ventana) {
          const w = ventana.clientWidth,
            h = ventana.clientHeight;
          fondoSalida.setSize(
            Math.max(1, w * render.getPixelRatio()),
            Math.max(1, h * render.getPixelRatio()),
          );
          const origen = rutas.sectores[0].posicion(0),
            dir = origen.direccion,
            centro = origen.p.clone().addScaledVector(dir, -32);
          camSalida.aspect = w / Math.max(h, 1);
          camSalida.position.copy(origen.p).addScaledVector(dir, 22);
          camSalida.position.x += dir.z * 9;
          camSalida.position.z -= dir.x * 9;
          camSalida.position.y += 7.4;
          camSalida.lookAt(centro.x, centro.y + 0.6, centro.z);
          camSalida.updateProjectionMatrix();
          camSalida.layers.set(0);
          scene.background = luzAmbiente.panorama;
          render.setRenderTarget(fondoSalida);
          render.render(scene, camSalida);
          render.setRenderTarget(null);
          salidaSucia = false;
        }
        aerea.layers.set(3);
        aerea.layers.enable(6);
        if (detalleAereo) aerea.layers.enable(1);
        scene.background = fondoMapa.texture;
      } else {
        camera.layers.set(0);
        camera.layers.enable(1);
        camera.layers.enable(3);
        camera.layers.enable(7);
        camera.far = calidad.software ? 465 : 2250;
        scene.background = luzAmbiente.cielo();
        scene.backgroundIntensity = 0.93;
        const p = seguido.p;
        ortofoto?.actualizarPista(p);
        if (fSeguido) {
          retransmitir?.(
            camera,
            seguido.cruce.sector - 1,
            p,
            seguido.direccion,
            fSeguido.equipo,
            seguido.cruce.contexto.includes("pits"),
            camaraAnterior === "tv" && pilotoAnterior === piloto ? delta : -1,
          );
        }
        camera.near = 0.65;
        sol.castShadow = !calidad.software;
        sol.target.position.copy(p);
        sol.position.set(p.x - 48, p.y + 90, p.z + 38);
        scene.fog = niebla;
        asistentes?.actualizar(camera.position);
      }
      camaraAnterior = camara;
      pilotoAnterior = piloto;
      camera.updateProjectionMatrix();
      render.render(scene, mapa ? aerea : camera);
      const ventana = inset.current;
      if (recuadro && ventana) {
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
    const niebla = new T.Fog(
      "#d5dfd6",
      calidad.software ? 185 : 440,
      calidad.software ? 475 : 1550,
    );
    function resize() {
      render.setSize(div.clientWidth, div.clientHeight);
      fondoMapa.setSize(
        Math.max(1, Math.round(div.clientWidth * render.getPixelRatio())),
        Math.max(1, Math.round(div.clientHeight * render.getPixelRatio())),
      );
      mapaSucio = true;
      salidaSucia = true;
      explorador?.resize();
      pintar();
    }
    const ro = new ResizeObserver(resize);
    ro.observe(div);
    resize();
    const loader = cargadorMonza();
    const inicial = ortofotoInicial();
    scene.add(inicial.mesh);
    const fondo = loader.loadAsync("/models/parque_monza.glb");
    const cocheBase = loader.loadAsync("/models/monoplaza.glb");
    // El circuito, los mandos y los veinte monoplazas funcionan antes de descargar los GLB.
    Promise.all([
      cargarRutas(cancelacion.signal),
      inicial.lista.catch(() => fondo),
    ])
      .then(([guias]) => {
        if (cerrado) return;
        rutas = guias;
        retransmitir = camarasPista(rutas);
        explorador = explorarMonza(
          aerea,
          div,
          rutas,
          redibujarMapa,
          setEscala,
          () => posPiloto,
          { puntos: puntosPilotos, elegir: setPiloto },
        );
        mando.current = explorador;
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
        });
        dibujar.current = pintar;
        setEstado("");
        pintar();
      })
      .catch(() => {
        if (!cerrado) setSinGL(true);
      });
    Promise.all([cocheBase, fondo])
      .then(([coche, parque]) => {
        if (cerrado) {
          liberar(coche.scene);
          liberar(parque.scene);
          return;
        }
        objetos.push(coche.scene, parque.scene);
        ortofoto = prepararOrtofoto(
          parque.scene,
          render,
          redibujarMapa,
          !calidad.software,
        );
        inicial.dispose();
        scene.add(parque.scene);
        flota = flotaMonza(coche.scene, inscritos, paleta, calidad.software);
        scene.add(flota.grupo);
        redibujarMapa();
        loader.load(
          calidad.software
            ? "/models/monza_ligera.glb"
            : "/models/monza_2024.glb",
          (pista) => {
            if (cerrado) {
              liberar(pista.scene);
              return;
            }
            objetos.push(pista.scene);
            scene.add(pista.scene);
            capasParque(pista.scene);
            pista.scene.traverse((o) => {
              if (o.userData.senal_luminosa)
                senales.push({ o, tipo: o.userData.senal_luminosa });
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
                const nombre = (o.parent?.name ?? "") + " " + o.name;
                if (
                  !nombre.includes("Maqueta") &&
                  /Sector_[123]|Carril_Pits|Arcenes|Pianos|Huellas|Escapatorias|Franjas.tricolores|Calle.de.trabajo|Puestos.de.estrategia|Box.\d/.test(
                    nombre,
                  )
                )
                  o.layers.enable(8);
                if (o.name === "Terreno" || nombre.includes("Franjas_de_siega"))
                  o.layers.disable(0);
                if (o.userData.detalle_aereo) o.layers.enable(5);
                if (
                  /Muro_de_boxes|Pianos_estriados|Cajones|cuadros|Biondas|Puentes_y_sem.foro|Carteles_de_frenada|Calle_de_trabajo/.test(
                    nombre,
                  ) &&
                  !nombre.includes("Maqueta")
                )
                  o.layers.enable(5);
                for (const m of [o.material].flat())
                  if (m instanceof T.MeshStandardMaterial)
                    ortofoto?.superficie(m);
                if (
                  !(o instanceof T.InstancedMesh) &&
                  !Array.isArray(o.material)
                )
                  o.material = materialEnPista(o.material);
                o.receiveShadow = true;
                o.geometry.computeBoundingBox();
                const caja = o.geometry.boundingBox!;
                o.castShadow = caja.max.y - caja.min.y > 0.3;
                for (const m of [o.material].flat()) {
                  if (
                    m instanceof T.MeshStandardMaterial &&
                    /Asfalto|Vía/.test(m.name)
                  )
                    m.roughness = 0.86;
                }
              }
            });
            asistentes = publicoMonza(pista.scene, calidad.software, () => {
              salidaSucia = true;
              redibujarMapa();
            });
            faseSenales = "";
            pistaLista = true;
            setTomas(true);
            salidaSucia = true;
            mapaSucio = true;
            pintar();
          },
          undefined,
          () => {
            if (!cerrado) setCamara("mapa");
          },
        );
      })
      .catch(() => {
        if (!cerrado) setCamara("mapa");
      });
    return () => {
      cerrado = true;
      inicial.dispose();
      dibujar.current = () => {};
      cancelacion.abort();
      render.domElement.removeEventListener("webglcontextlost", perdida);
      ro.disconnect();
      cancelAnimationFrame(solicitar);
      explorador?.dispose();
      mando.current = null;
      asistentes?.dispose();
      ortofoto?.dispose();
      objetos.forEach(liberar);
      sencillos.forEach((_, original) => original.dispose());
      flota?.dispose();
      estelas.dispose();
      tapas.forEach((s) => {
        s.material.map?.dispose();
        s.material.dispose();
      });
      numeros.dispose();
      sol.shadow.map?.dispose();
      luzAmbiente.dispose();
      fondoMapa.dispose();
      fondoSalida.dispose();
      for (const m of miniaturas) {
        m.geometry.dispose();
        m.material.dispose();
        m.dispose();
      }
      render.dispose();
      render.domElement.remove();
    };
  }, [firma, sinGL]);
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
        puestoFinal:
          fin > 0 && ms >= fin ? incidencias?.[f.piloto]?.puesto : undefined,
        estado:
          !paso || (!activo && paso.estado === "retirado")
            ? "RET"
            : !activo
              ? "FIN"
              : proyeccion.current.get(f.piloto)?.enCarril
                ? "PIT"
                : "",
        cruce: anterior?.reloj_ms ?? 0,
        completados: idx,
      };
    })
    .sort(
      (a, b) =>
        (a.puestoFinal ?? 99) - (b.puestoFinal ?? 99) ||
        b.progreso - a.progreso ||
        a.cruce - b.cruce ||
        a.cajon - b.cajon,
    );
  // Mantener al piloto a la vista al entrar en la torre horizontal del móvil.
  useLayoutEffect(() => {
    const movil = matchMedia("(max-width: 760px)");
    const centrar = () => {
      const ol = lista.current;
      const fila = ol?.querySelector<HTMLButtonElement>(
        "button.seleccionado",
      )?.parentElement;
      if (movil.matches && ol && fila)
        ol.scrollLeft =
          fila.offsetLeft - (ol.clientWidth - fila.offsetWidth) / 2;
    };
    centrar();
    movil.addEventListener("change", centrar);
    return () => movil.removeEventListener("change", centrar);
  }, [piloto]);
  const firmaOrden = orden.map((f) => f.piloto).join("-");
  useLayoutEffect(() => {
    const listaActual = lista.current;
    if (!listaActual) return;
    // offsetTop/Left son posiciones de maquetación y excluyen la animación que aún esté en curso.
    const prev = filasPrevias.current,
      siguientes = new Map<string, { x: number; y: number }>();
    const animar =
      ms > 0 &&
      vel === 1 &&
      !matchMedia("(prefers-reduced-motion: reduce)").matches;
    for (const fila of listaActual.children) {
      const el = fila as HTMLElement,
        codigo = el.dataset.piloto!;
      const pos = { x: el.offsetLeft, y: el.offsetTop },
        ant = prev.get(codigo);
      siguientes.set(codigo, pos);
      if (ant && animar && (ant.x !== pos.x || ant.y !== pos.y)) {
        el.getAnimations().forEach((a) => a.cancel());
        el.animate(
          [
            { transform: `translate(${ant.x - pos.x}px,${ant.y - pos.y}px)` },
            { transform: "translate(0,0)" },
          ],
          { duration: 240, easing: "cubic-bezier(.18,.72,.2,1)" },
        );
      }
    }
    filasPrevias.current = siguientes;
  }, [firmaOrden]);
  const primero = orden[0],
    vueltasPrimero = porPiloto.get(primero?.piloto) ?? [];
  function intervalo(f: typeof primero) {
    if (f.piloto === primero.piloto) return "LÍDER";
    if (f.puestoFinal != null) {
      const resultado = incidencias?.[f.piloto];
      if (resultado?.vueltas_perdidas)
        return "+" + resultado.vueltas_perdidas + " v";
      if (resultado?.brecha_ms != null)
        return "+" + (resultado.brecha_ms / 1000).toFixed(1);
    }
    const dobladas = Math.floor((primero.progreso - f.progreso) / 3);
    if (dobladas >= 1) return "+" + dobladas + " v";
    const linea = vueltasPrimero[f.completados - 1];
    if (!linea || !f.completados) return "—";
    const diferencia = (f.cruce - linea.reloj_ms) / 1000;
    // Una inversión entre dos líneas puede adelantar al coche que marcó el mejor parcial.
    return (diferencia >= 0 ? "+" : "−") + Math.abs(diferencia).toFixed(1);
  }
  const vuelta = vueltaLider(ms);
  // Mantener el suceso a la vista unos segundos incluso a velocidad de exposición.
  const aviso =
    ms < fin &&
    directo.avisos?.findLast(
      (a) =>
        (a.tipo === "choque" || a.tipo === "averia") &&
        a.reloj_ms <= ms &&
        ms - a.reloj_ms < 4000 * vel,
    );
  const neutralizada = ms > 0 && ms < fin && !!ambiente?.[vuelta - 1]?.graves;
  return (
    <section
      className="puesto-mando emision"
      aria-label="Control de carrera en directo"
    >
      <div className="cronometraje">
        <strong className="numero-vuelta">
          Vuelta <b key={vuelta}>{String(vuelta).padStart(2, "0")}</b>{" "}
          <i>/ 53</i>
        </strong>
        <div className="vueltas" aria-hidden="true">
          {Array.from({ length: 53 }, (_, i) => (
            <i key={i} data-hecha={i < vuelta} />
          ))}
        </div>
        <span className="ritmo-piloto">
          Última vuelta · {piloto}{" "}
          <b>
            {(() => {
              const completados = pasos.slice(0, indice);
              const ultimo = completados.findLast((x) => x.sector === 3);
              const previo = completados.findLast(
                (x) => x.sector === 3 && x.vuelta === (ultimo?.vuelta ?? 0) - 1,
              );
              return ultimo
                ? reloj(ultimo.reloj_ms - (previo?.reloj_ms ?? 0))
                : "—";
            })()}
          </b>
        </span>
      </div>
      <div className="parque">
        <div
          className="vista-monza cine"
          data-ampliada={pantalla === "ampliada" || undefined}
          data-cargando={!!cargando || undefined}
          data-vista={vista}
        >
          <div
            ref={host}
            className={"lienzo" + (camara === "mapa" ? " exploracion" : "")}
            onPointerDown={(e) =>
              e.currentTarget.focus({ preventScroll: true })
            }
            tabIndex={camara === "mapa" ? 0 : -1}
            aria-label="Circuito y monoplazas en movimiento"
          />
          {cargando && <span role="status">{cargando}</span>}
          <div
            ref={inset}
            aria-hidden="true"
            className={
              "inset-salida" +
              (tomas &&
              !ligero &&
              camara === "mapa" &&
              escala < 1.12 &&
              ms < 4000 &&
              !estado
                ? " visible"
                : "")
            }
          >
            <b>Recta de salida</b>
          </div>
          {camara === "mapa" && !cargando && (
            <>
              <div className="herramientas-mapa" aria-label="Explorar Monza">
                <div className="botonera-mapa">
                  <button
                    type="button"
                    aria-label="Acercar mapa"
                    title="Acercar (+)"
                    disabled={escala >= 80}
                    onClick={() => mando.current?.ampliar(1.6)}
                  >
                    <Icono nombre={"acercar"} />
                  </button>
                  <output aria-label="Aumento del mapa">
                    {escala.toLocaleString("es-MX")}×
                  </output>
                  <button
                    type="button"
                    aria-label="Alejar mapa"
                    title="Alejar (−)"
                    disabled={escala <= 1}
                    onClick={() => mando.current?.ampliar(1 / 1.6)}
                  >
                    <Icono nombre={"alejar"} />
                  </button>
                  <button
                    type="button"
                    aria-label="Girar mapa"
                    title="Girar 15°"
                    onClick={() => mando.current?.girar(1)}
                  >
                    <Icono nombre={"girar"} />
                  </button>
                  <button
                    type="button"
                    aria-label="Cambiar inclinación"
                    title="Alternar vista cenital y oblicua"
                    className="inclinacion"
                    onClick={() => mando.current?.inclinar()}
                  >
                    3D
                  </button>
                  <button
                    type="button"
                    aria-label="Ver circuito completo"
                    title="Reencuadrar (Inicio)"
                    onClick={() => mando.current?.enfocar("Todo Monza")}
                  >
                    <Icono nombre={"centrar"} />
                  </button>
                  <button
                    type="button"
                    aria-label={
                      pantalla
                        ? "Salir de pantalla completa"
                        : "Pantalla completa"
                    }
                    title="Pantalla completa"
                    onClick={alternarPantalla}
                  >
                    <Icono nombre={pantalla ? "reducir" : "ampliar"} />
                  </button>
                </div>
              </div>
            </>
          )}
          <div className="corte-tv" key={vista} aria-hidden="true" />
          {vista === "tv" && (
            <button
              type="button"
              className="ampliar-tv"
              aria-label={
                pantalla ? "Salir de pantalla completa" : "Pantalla completa"
              }
              onClick={alternarPantalla}
            >
              <Icono nombre={pantalla ? "reducir" : "ampliar"} />
            </button>
          )}
          <div className="cabina-tv">
            {aviso ? (
              <h2
                key={aviso.reloj_ms}
                className="aviso-pista"
                role="status"
                data-tipo={aviso.tipo}
              >
                <Icono
                  nombre={aviso.tipo === "choque" ? "poisson" : "markov"}
                />
                {aviso.tipo === "choque"
                  ? "Poisson · Choque de "
                  : "Markov · Avería de "}
                {aviso.piloto}
              </h2>
            ) : (
              <div className="estado-tv" data-marcha={marcha}>
                {ms >= fin ? <Icono nombre="bandera" /> : <i />}
                {ms === 0
                  ? "Parrilla de salida"
                  : ms >= fin
                    ? "Bandera a cuadros"
                    : marcha
                      ? "En carrera"
                      : "En pausa"}
              </div>
            )}
          </div>
          <div className="televisor">
            {camara === "tv" && enToma && enToma !== piloto ? (
              <>
                <strong>TV · {enToma}</strong> {piloto} {situacion}
              </>
            ) : (
              <>
                <strong>{piloto}</strong> {situacion}
              </>
            )}{" "}
            <Icono nombre="reloj" />
            <time>{reloj(ms)}</time>
          </div>
          {neutralizada && (
            <div className="superficie-tv">
              <span className="bandera-tv">Bandera amarilla</span>
            </div>
          )}
        </div>
        <aside aria-label="Posiciones de los veinte coches" className="torre">
          <div className="titulo-torre">
            <Icono nombre="parrilla" />
            {ms === 0 ? "Parrilla" : "Posiciones"}
            <small>{ms === 0 ? "20 COCHES" : "AL LÍDER"}</small>
          </div>
          <ol ref={lista}>
            {orden.map((f, i) => (
              <li key={f.piloto} data-piloto={f.piloto}>
                <button
                  className={piloto === f.piloto ? "seleccionado" : ""}
                  onClick={() => setPiloto(f.piloto)}
                  aria-pressed={piloto === f.piloto}
                  aria-label={"Seleccionar a " + f.piloto}
                >
                  <span>
                    {f.puestoFinal === null
                      ? "NC"
                      : String(f.puestoFinal ?? i + 1).padStart(2, "0")}
                  </span>
                  <Monoplaza colores={paleta[f.equipo] ?? ["#fff", "#222"]} />
                  <b>{f.piloto}</b>
                  <small data-estado={f.estado}>
                    {(f.estado === "FIN" && f.puestoFinal !== undefined
                      ? ""
                      : f.estado) || (ms === 0 ? "#" + f.dorsal : intervalo(f))}
                  </small>
                </button>
              </li>
            ))}
          </ol>
        </aside>
        {directo.panel(ms, piloto, ms >= fin, () => {
          setMs(tiempo.current);
          setMarcha(false);
        })}
      </div>
      <div className="consola">
        <button
          className="arrancar"
          data-pausa={marcha}
          disabled={directo.iniciando || !!cargando}
          onClick={() => {
            if (directo.semilla === null || ms >= fin) {
              directo.iniciar();
              return;
            }
            if (marcha) {
              setMs(tiempo.current);
            }
            setMarcha(!marcha);
          }}
        >
          <Icono nombre={marcha ? "pausa" : "iniciar"} />
          {directo.iniciando
            ? "Preparando salida…"
            : marcha
              ? "Pausar"
              : ms === 0 && directo.semilla === null
                ? "Iniciar carrera"
                : ms >= fin
                  ? "Nueva carrera"
                  : "Continuar carrera"}
        </button>
        {!marcha && directo.semilla !== null && (
          <button
            type="button"
            className="repetir-demo"
            aria-label="Repetir demo"
            title="Repetir demo desde la salida"
            disabled={directo.iniciando}
            onClick={() => {
              setVel(64);
              setCamara(tomas && !ligero ? "tv" : "mapa");
              setPiloto("PER");
              mando.current?.enfocar("Todo Monza");
              directo.iniciar(true);
            }}
          >
            <Icono nombre="repetir" />
          </button>
        )}
        <div
          className="velocidad"
          role="group"
          aria-label="Velocidad de simulación"
        >
          <Icono nombre="velocidad" />
          {[1, 16, 64].map((n) => (
            <button
              type="button"
              key={n}
              aria-pressed={vel === n}
              onClick={() => setVel(n)}
            >
              {n}×
            </button>
          ))}
        </div>
        <span className="camara-actual">
          <Icono nombre={vista === "mapa" ? "mapa" : "camara"} />
          <b>{vista === "mapa" ? "Circuito completo" : "Cámara de pista"}</b>
        </span>
        {!ligero && (
          <button
            type="button"
            className="cambiar-camara"
            title={vista === "mapa" ? "Cámara de pista" : "Ver circuito"}
            aria-label={vista === "mapa" ? "Cámara de pista" : "Ver circuito"}
            disabled={!tomas}
            onClick={() => setCamara(camara === "mapa" ? "tv" : "mapa")}
          >
            <Icono nombre={vista === "mapa" ? "camara" : "mapa"} />
            {vista === "mapa" ? "Cámara de pista" : "Ver circuito"}
          </button>
        )}
      </div>
    </section>
  );
}
