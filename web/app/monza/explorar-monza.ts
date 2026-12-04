import * as T from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { cartografiaMonza } from "./cartografia";
import type { leerRutas } from "./trayectorias";

export const destinos = [
  "Todo Monza",
  "Seguir piloto",
  "Recta y boxes",
  "Rettifilo",
  "Roggia",
  "Lesmo",
  "Puente del óvalo",
  "Ascari",
  "Parabolica",
] as const;
export type Destino = (typeof destinos)[number];
type Rutas = ReturnType<typeof leerRutas>;
export type MandoMapa = {
  enfocar: (lugar: Destino) => void;
  ampliar: (factor: number) => void;
  girar: (sentido: number) => void;
  inclinar: () => void;
  mostrarSectores: (v: boolean) => void;
};

// Tanto el lienzo 2D como WebGL usan la misma cámara y el mismo plano del circuito.
export function explorarMonza(
  cam: T.OrthographicCamera,
  host: HTMLElement,
  rutas: Rutas,
  cambio: () => void,
  indicar: (zoom: number, destino: Destino | "") => void,
  seguido?: () => T.Vector3 | undefined,
  seleccion?: {
    puntos: Map<string, T.Vector3>;
    elegir: (piloto: string) => void;
  },
) {
  const canvas = host.querySelector("canvas")!;
  const sectorial = cartografiaMonza(host, rutas);
  const ctrl = new OrbitControls(cam, canvas);
  ctrl.mouseButtons = {
    LEFT: T.MOUSE.PAN,
    MIDDLE: T.MOUSE.DOLLY,
    RIGHT: T.MOUSE.ROTATE,
  };
  ctrl.touches = { ONE: T.TOUCH.PAN, TWO: T.TOUCH.DOLLY_ROTATE };
  ctrl.zoomToCursor = true;
  ctrl.screenSpacePanning = false;
  ctrl.minZoom = 1;
  ctrl.maxZoom = 80;
  ctrl.minPolarAngle = 0.025;
  ctrl.maxPolarAngle = Math.PI / 2.95;
  ctrl.zoomSpeed = 1.1;
  ctrl.rotateSpeed = 0.64;
  const linea = rutas.sectores.flatMap((s) => s.puntos);
  const limites = new T.Box3().setFromPoints(linea).expandByScalar(150);
  const centro = new T.Vector3(),
    arriba = new T.Vector3(0, 1, 0);
  const desplazamiento = new T.Vector3();
  let lugar: Destino | "" = "Todo Monza",
    automatico = false;
  let polarGeneral = 0.46,
    zoomObjetivo = 0;
  let animacion = 0,
    anterior = -1,
    destinoAnterior: Destino | "" | undefined;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");

  function modificar() {
    const p = ctrl.target;
    desplazamiento.set(
      T.MathUtils.clamp(p.x, limites.min.x, limites.max.x) - p.x,
      -p.y,
      T.MathUtils.clamp(p.z, limites.min.z, limites.max.z) - p.z,
    );
    cam.position.add(desplazamiento);
    p.add(desplazamiento);
    cam.updateMatrixWorld();
    if (!automatico) lugar = "";
    const zoom = Math.round(cam.zoom * 10) / 10;
    if (zoom !== anterior || destinoAnterior !== lugar) {
      indicar(zoom, lugar);
      anterior = zoom;
      destinoAnterior = lugar;
    }
    sectorial.pintar(cam);
    cambio();
  }
  ctrl.addEventListener("change", modificar);
  function cancelar() {
    cancelAnimationFrame(animacion);
    animacion = 0;
    zoomObjetivo = 0;
  }
  ctrl.addEventListener("start", cancelar);
  const proyectado = new T.Vector3();
  let pulsado: { x: number; y: number; id: number } | undefined;
  function cocheEn(e: PointerEvent) {
    if (!seleccion || !ctrl.enabled) return "";
    const caja = canvas.getBoundingClientRect();
    const x = e.clientX - caja.left,
      y = e.clientY - caja.top;
    let mejor = "",
      dist = (e.pointerType === "touch" ? 17 : 12) ** 2;
    for (const [piloto, p] of seleccion.puntos) {
      proyectado.copy(p).project(cam);
      const dx = ((1 + proyectado.x) * caja.width) / 2 - x,
        dy = ((1 - proyectado.y) * caja.height) / 2 - y;
      const d = dx * dx + dy * dy;
      if (d < dist) {
        mejor = piloto;
        dist = d;
      }
    }
    return mejor;
  }
  function presionar(e: PointerEvent) {
    pulsado =
      e.isPrimary && e.button === 0
        ? { x: e.clientX, y: e.clientY, id: e.pointerId }
        : undefined;
  }
  function mover(e: PointerEvent) {
    if (pulsado && Math.hypot(e.clientX - pulsado.x, e.clientY - pulsado.y) > 5)
      pulsado = undefined;
    if (e.buttons || e.pointerType === "touch") return;
    const piloto = cocheEn(e);
    canvas.style.cursor = piloto ? "pointer" : "";
    canvas.title = piloto ? "Seleccionar a " + piloto : "";
  }
  function soltar(e: PointerEvent) {
    if (pulsado?.id === e.pointerId) {
      const piloto = cocheEn(e);
      if (piloto) seleccion?.elegir(piloto);
    }
    pulsado = undefined;
  }
  const gestos = new AbortController();
  if (seleccion) {
    const opciones = { signal: gestos.signal };
    canvas.addEventListener("pointerdown", presionar, opciones);
    canvas.addEventListener("pointermove", mover, opciones);
    canvas.addEventListener("pointerup", soltar, opciones);
    canvas.addEventListener(
      "pointercancel",
      () => {
        pulsado = undefined;
      },
      opciones,
    );
  }

  function ajustar() {
    const ratio =
      Math.max(1, host.clientWidth) / Math.max(1, host.clientHeight);
    // Probar rumbos reales de cámara para aprovechar el panel completo también en vertical.
    // Se mantiene el norte hacia la parte alta o hacia la izquierda de la pantalla.
    let escala = Infinity,
      orientacion = 0,
      cx = 0,
      cz = 0;
    const polar = polarGeneral,
      cosP = Math.cos(polar);
    for (let ang = 0; ang <= 90; ang += 2) {
      const az = T.MathUtils.degToRad(ang),
        a = Math.cos(az),
        b = Math.sin(az);
      let xMin = Infinity,
        xMax = -Infinity,
        yMin = Infinity,
        yMax = -Infinity;
      for (const p of linea) {
        const x = p.x * a - p.z * b,
          y = -cosP * (p.x * b + p.z * a);
        xMin = Math.min(xMin, x);
        xMax = Math.max(xMax, x);
        yMin = Math.min(yMin, y);
        yMax = Math.max(yMax, y);
      }
      const h = Math.max((xMax - xMin) / ratio, yMax - yMin);
      if (h < escala) {
        escala = h;
        orientacion = az;
        const x = (xMin + xMax) / 2,
          z = -(yMin + yMax) / (2 * cosP);
        cx = x * a + z * b;
        cz = -x * b + z * a;
      }
    }
    const mitad = escala * 0.52 + 16;
    cam.left = -mitad * ratio;
    cam.right = mitad * ratio;
    cam.top = mitad;
    cam.bottom = -mitad;
    cam.near = 1;
    cam.far = 11500;
    cam.updateProjectionMatrix();
    centro.set(cx, 0, cz);
    return new T.Vector3().setFromSphericalCoords(4500, polar, orientacion);
  }

  function aplicar(p: T.Vector3, offset: T.Vector3, zoom: number) {
    automatico = true;
    ctrl.target.copy(p);
    cam.position.copy(p).add(offset);
    cam.zoom = zoom;
    cam.updateProjectionMatrix();
    ctrl.update();
    modificar();
    automatico = false;
  }
  const sitios: Record<
    Exclude<Destino, "Todo Monza" | "Seguir piloto">,
    () => T.Vector3
  > = {
    "Recta y boxes": () => rutas.pits.posicion(rutas.box).p,
    Rettifilo: () => rutas.sectores[0].posicion(990).p,
    Roggia: () => rutas.sectores[1].posicion(385).p,
    Lesmo: () => rutas.sectores[1].posicion(960).p,
    "Puente del óvalo": () => rutas.sectores[1].posicion(1650).p,
    Ascari: () => rutas.sectores[2].posicion(265).p,
    Parabolica: () => rutas.sectores[2].posicion(1540).p,
  };
  function viajar(
    punto: T.Vector3,
    base: T.Vector3,
    zoom: number,
    milisegundos: number,
  ) {
    const desde = ctrl.target.clone(),
      inicial = cam.position.clone().sub(desde);
    const z0 = cam.zoom,
      t0 = performance.now();
    const duracion = reduced.matches ? 0 : milisegundos;
    zoomObjetivo = zoom;
    const p = new T.Vector3(),
      offset = new T.Vector3();
    function paso(t: number) {
      const u = duracion ? Math.min(1, (t - t0) / duracion) : 1,
        k = u * u * (3 - 2 * u);
      const piloto = lugar === "Seguir piloto" ? seguido?.() : undefined;
      if (piloto) punto.copy(piloto).setY(0);
      aplicar(
        p.lerpVectors(desde, punto, k),
        offset.lerpVectors(inicial, base, k),
        z0 * (zoom / z0) ** k,
      );
      if (u < 1) animacion = requestAnimationFrame(paso);
      else {
        animacion = 0;
        zoomObjetivo = 0;
      }
    }
    animacion = requestAnimationFrame(paso);
  }
  function enfocar(nombre: Destino) {
    cancelar();
    lugar = nombre;
    if (nombre === "Todo Monza") polarGeneral = 0.46;
    const base = ajustar(),
      completo = nombre === "Todo Monza";
    const punto = completo
      ? centro.clone()
      : nombre === "Seguir piloto"
        ? (seguido?.()?.clone() ?? ctrl.target.clone()).setY(0)
        : sitios[nombre]().clone().setY(0);
    viajar(
      punto,
      base,
      completo
        ? 1
        : nombre === "Seguir piloto"
          ? 9
          : nombre === "Recta y boxes"
            ? 10
            : 6,
      470,
    );
  }
  function ampliar(factor: number) {
    const nuevo = T.MathUtils.clamp(
      (zoomObjetivo || cam.zoom) * factor,
      ctrl.minZoom,
      ctrl.maxZoom,
    );
    cancelar();
    if (lugar !== "Seguir piloto") lugar = "";
    viajar(
      ctrl.target.clone(),
      cam.position.clone().sub(ctrl.target),
      nuevo,
      175,
    );
  }
  function girar(sentido: number) {
    cancelar();
    if (lugar !== "Seguir piloto") lugar = "";
    viajar(
      ctrl.target.clone(),
      cam.position
        .clone()
        .sub(ctrl.target)
        .applyAxisAngle(arriba, (sentido * Math.PI) / 12),
      cam.zoom,
      210,
    );
  }
  function inclinar() {
    cancelar();
    const polar = ctrl.getPolarAngle() > 0.18 ? 0.035 : 0.79;
    if (lugar === "Todo Monza") {
      polarGeneral = polar;
      const base = ajustar();
      viajar(centro.clone(), base, 1, 270);
    } else {
      const offset = new T.Vector3().setFromSphericalCoords(
        cam.position.distanceTo(ctrl.target),
        polar,
        ctrl.getAzimuthalAngle(),
      );
      viajar(ctrl.target.clone(), offset, cam.zoom, 270);
    }
  }
  function teclado(e: KeyboardEvent) {
    if (!ctrl.enabled) return;
    if (
      [
        "+",
        "=",
        "-",
        "Home",
        "ArrowLeft",
        "ArrowRight",
        "ArrowUp",
        "ArrowDown",
        "[",
        "]",
      ].includes(e.key)
    ) {
      e.preventDefault();
      if (e.key === "Home") enfocar("Todo Monza");
      else if (e.key === "-" || e.key === "+" || e.key === "=")
        ampliar(e.key === "-" ? 1 / 1.5 : 1.5);
      else if (e.key === "[" || e.key === "]") girar(e.key === "[" ? -1 : 1);
      else {
        cancelar();
        lugar = "";
        const az = ctrl.getAzimuthalAngle();
        const paso = ((cam.top - cam.bottom) * 0.1) / cam.zoom;
        const dx = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0,
          dz = e.key === "ArrowUp" ? -1 : e.key === "ArrowDown" ? 1 : 0;
        const p = ctrl.target
          .clone()
          .add(
            new T.Vector3(dx * paso, 0, dz * paso).applyAxisAngle(arriba, az),
          );
        aplicar(p, cam.position.clone().sub(ctrl.target), cam.zoom);
      }
    }
  }
  function resize() {
    cancelar();
    const base = ajustar();
    if (lugar === "Todo Monza") aplicar(centro, base, 1);
    else {
      automatico = true;
      modificar();
      automatico = false;
    }
  }
  function actualizarSeguimiento() {
    if (lugar !== "Seguir piloto" || animacion) return false;
    const p = seguido?.();
    if (!p) return false;
    desplazamiento.copy(p).setY(0).sub(ctrl.target);
    if (desplazamiento.lengthSq() < 0.0004) return false;
    ctrl.target.add(desplazamiento);
    cam.position.add(desplazamiento);
    cam.updateMatrixWorld();
    sectorial.pintar(cam);
    return true;
  }
  host.addEventListener("keydown", teclado);
  resize();
  return {
    enfocar,
    ampliar,
    girar,
    inclinar,
    resize,
    actualizarSeguimiento,
    controles: ctrl,
    mostrarSectores(v: boolean) {
      sectorial.mostrar(v);
      sectorial.pintar(cam);
    },
    dispose() {
      cancelar();
      gestos.abort();
      host.removeEventListener("keydown", teclado);
      ctrl.dispose();
      sectorial.dispose();
    },
  };
}
