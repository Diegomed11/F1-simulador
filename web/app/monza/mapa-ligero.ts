import parcelas from "../../public/models/parque/detalle.json";
import { OrthographicCamera, Vector3 } from "three";
import { explorarMonza, type Destino, type MandoMapa } from "./explorar-monza";
import {
  cargarRutas,
  situarParrilla,
  type Inscrito,
  type Cruce,
  type Impacto,
  type PosicionEnPista,
} from "./trayectorias";

export async function mapaLigero(
  host: HTMLElement,
  signal: AbortSignal,
  estado: () => {
    inscritos: Inscrito[];
    porPiloto: Map<string, Cruce[]>;
    tiempo: number;
    piloto: string;
    humedad: number;
    impactos?: Impacto[];
  },
  color: (equipo: string) => string,
  progreso: Map<string, PosicionEnPista>,
  mando: { current: MandoMapa | null },
  indicar: (zoom: number, lugar: Destino | "") => void,
  elegir?: (piloto: string) => void,
) {
  const rutas = await cargarRutas(signal);
  let img = new Image();
  img.src = "/models/parque/parque-inicial.webp";
  const registro = fetch("/models/parque/registro.json", { signal }).then(
    (r) => {
      if (!r.ok) throw Error("No se pudo leer el registro de la ortofoto.");
      return r.json() as Promise<{
        afin: number[][];
        ancho: number;
        alto: number;
      }>;
    },
  );
  const [
    ,
    {
      afin: [[a, b, c], [d, e, f]],
      ancho,
      alto,
    },
  ] = await Promise.all([img.decode(), registro]);
  const det = a * e - b * d;
  const mundo = (u: number, v: number) =>
    new Vector3(
      ((u - c) * e - (v - f) * b) / det,
      0,
      ((v - f) * a - (u - c) * d) / det,
    );
  const esquinas = [mundo(0, 0), mundo(ancho, 0), mundo(0, alto)];
  const cam = new OrthographicCamera();
  signal.throwIfAborted();
  const lienzo = document.createElement("canvas");
  host.append(lienzo);
  lienzo.style.cssText = "display:block;width:100%;height:100%";
  const ctx = lienzo.getContext("2d")!,
    v = new Vector3();
  const fondo = document.createElement("canvas"),
    papel = fondo.getContext("2d")!;
  const piezas = new Map<string, HTMLImageElement>(),
    cargando = new Set<string>();
  let sucio = true,
    aguaPrevia = -1;
  let seleccionado: Vector3 | undefined;
  const puntos = new Map<string, Vector3>();
  let explorar: ReturnType<typeof explorarMonza> | undefined;
  function pintar() {
    const { inscritos, porPiloto, tiempo, piloto, humedad, impactos } =
      estado();
    const w = host.clientWidth,
      h = host.clientHeight;
    if (w <= 0 || h <= 0) return;
    const poses = situarParrilla(rutas, inscritos, porPiloto, tiempo, impactos);
    seleccionado = poses[inscritos.findIndex((f) => f.piloto === piloto)]?.p;
    if (explorar?.actualizarSeguimiento()) sucio = true;
    const dpr = Math.min(devicePixelRatio, 2);
    if (
      lienzo.width !== Math.round(w * dpr) ||
      lienzo.height !== Math.round(h * dpr)
    ) {
      lienzo.width = Math.round(w * dpr);
      lienzo.height = Math.round(h * dpr);
      fondo.width = lienzo.width;
      fondo.height = lienzo.height;
      sucio = true;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const xy = (p: Vector3) => {
      v.copy(p).project(cam);
      return [(w * (1 + v.x)) / 2, (h * (1 - v.y)) / 2];
    };
    const agua = Math.round(humedad * 30) / 30;
    if (sucio || aguaPrevia !== agua) {
      sucio = false;
      aguaPrevia = agua;
      const [o, x, y] = esquinas.map(xy);
      papel.setTransform(dpr, 0, 0, dpr, 0, 0);
      papel.fillStyle = "#354a38";
      papel.fillRect(0, 0, w, h);
      papel.save();
      papel.transform(
        (x[0] - o[0]) / ancho,
        (x[1] - o[1]) / ancho,
        (y[0] - o[0]) / alto,
        (y[1] - o[1]) / alto,
        o[0],
        o[1],
      );
      papel.drawImage(img, 0, 0, ancho, alto);
      const vistas = new Set<string>();
      if (cam.zoom > 2.6) {
        for (const [col, fila] of parcelas) {
          const izq = col * 512,
            arriba = fila * 512;
          const esquinasPantalla = [
            [0, 0],
            [512, 0],
            [0, 512],
            [512, 512],
          ].map(([px, py]) => xy(mundo(izq + px, arriba + py)));
          if (
            esquinasPantalla.every((p) => p[0] < 0) ||
            esquinasPantalla.every((p) => p[1] < 0) ||
            esquinasPantalla.every((p) => p[0] > w) ||
            esquinasPantalla.every((p) => p[1] > h)
          )
            continue;
          const clave = col + "-" + fila;
          vistas.add(clave);
          const im = piezas.get(clave);
          if (im) papel.drawImage(im, izq, arriba, 512, 512);
          else if (!cargando.has(clave)) {
            const detalle = new Image();
            cargando.add(clave);
            detalle.src = "/models/parque/detalle-" + clave + ".webp";
            detalle
              .decode()
              .then(() => {
                if (signal.aborted) return;
                cargando.delete(clave);
                piezas.set(clave, detalle);
                sucio = true;
                pintar();
              })
              .catch(() => {
                /* Se conserva el mosaico base. */
              });
          }
        }
      }
      for (const clave of piezas.keys())
        if (piezas.size > 8 && !vistas.has(clave)) piezas.delete(clave);
      papel.restore();
      if (agua) {
        papel.fillStyle = `rgba(39,60,77,${agua * 0.25})`;
        papel.fillRect(0, 0, w, h);
      }
    }
    ctx.drawImage(fondo, 0, 0, w, h);
    puntos.clear();
    for (const [i, p] of poses.entries()) {
      if (!p) continue;
      const f = inscritos[i];
      puntos.set(f.piloto, p.p);
      progreso.set(f.piloto, p);
      const [x, y] = xy(p.p),
        [fx, fy] = xy(p.p.clone().add(p.direccion)),
        seleccion = f.piloto === piloto;
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(Math.atan2(fy - y, fx - x));
      const escala = Math.max(1, (cam.zoom * h) / (cam.top - cam.bottom));
      ctx.scale(escala, escala);
      ctx.fillStyle = "#1b2227";
      for (const eje of [-1.63, 1.53])
        for (const lado of [-1, 1])
          ctx.fillRect(eje - 0.34, lado * 0.82 - 0.18, 0.68, 0.36);
      ctx.fillRect(-2.38, -0.61, 0.32, 1.22);
      ctx.fillRect(2.05, -0.96, 0.32, 1.92);
      ctx.fillStyle = color(f.equipo);
      ctx.beginPath();
      ctx.moveTo(2.45, -0.12);
      ctx.lineTo(0.56, -0.38);
      ctx.lineTo(0.26, -0.79);
      ctx.lineTo(-1.27, -0.71);
      ctx.lineTo(-2.13, -0.29);
      ctx.lineTo(-2.13, 0.29);
      ctx.lineTo(-1.27, 0.71);
      ctx.lineTo(0.26, 0.79);
      ctx.lineTo(0.56, 0.38);
      ctx.lineTo(2.45, 0.12);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = "#172126";
      ctx.beginPath();
      ctx.ellipse(-0.12, 0, 0.45, 0.27, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "#eed494";
      ctx.beginPath();
      ctx.arc(-0.19, 0, 0.16, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      if (seleccion) {
        ctx.fillStyle = "#152a2d";
        ctx.fillRect(x - 16, y - 17, 32, 13);
        ctx.fillStyle = "#fff";
        ctx.font = "bold 10px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(f.piloto, x, y - 7);
      }
    }
  }
  explorar = explorarMonza(
    cam,
    host,
    rutas,
    () => {
      sucio = true;
      pintar();
    },
    indicar,
    () => seleccionado,
    elegir ? { puntos, elegir } : undefined,
  );
  mando.current = explorar;
  const resize = new ResizeObserver(explorar.resize);
  resize.observe(host);
  signal.addEventListener(
    "abort",
    () => {
      resize.disconnect();
      explorar?.dispose();
      mando.current = null;
      lienzo.remove();
    },
    { once: true },
  );
  pintar();
  const completa = new Image();
  completa.src = "/models/parque/parque.webp";
  completa
    .decode()
    .then(() => {
      if (signal.aborted) return;
      img = completa;
      sucio = true;
      pintar();
    })
    .catch(() => {
      /* La base del circuito y los acercamientos siguen disponibles. */
    });
  return pintar;
}
