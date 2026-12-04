import { Object3D, Vector3 } from "three";

export type Cruce = {
  piloto: string;
  vuelta: number;
  sector: number;
  parcial_ms: number;
  reloj_ms: number;
  contexto: string;
  estado: string;
  compuesto: string;
  edad?: number;
  carril_ms: number;
  sancion_en_parada_ms?: number;
  servicio_ms?: number;
  cola_ms?: number;
};
export type Inscrito = {
  piloto: string;
  cajon: number;
  dorsal: number;
  equipo: string;
};
export type PosicionEnPista = { progreso: number; enCarril: boolean };
export type Impacto = { piloto: string; reloj_ms: number };

export function faseImpacto(
  impactos: Impacto[] | undefined,
  piloto: string,
  t: number,
) {
  const e = impactos?.findLast((i) => i.piloto === piloto && i.reloj_ms <= t);
  if (!e) return -1;
  const segundos = (t - e.reloj_ms) / 1000;
  return segundos < 5 ? segundos / 5 : -1;
}

class Polilinea {
  readonly d = [0];
  readonly puntos: Vector3[];
  readonly tangentes: Vector3[];
  constructor(puntos: Vector3[]) {
    this.puntos = puntos;
    for (let i = 1; i < puntos.length; i++)
      this.d.push(this.d[i - 1] + puntos[i].distanceTo(puntos[i - 1]));
    this.tangentes = puntos.map((p, i) =>
      p
        .clone()
        .sub(puntos[Math.max(0, i - 1)])
        .normalize()
        .add(
          puntos[Math.min(puntos.length - 1, i + 1)].clone().sub(p).normalize(),
        )
        .normalize(),
    );
  }
  get longitud() {
    return this.d[this.d.length - 1];
  }
  cercano(p: Vector3) {
    let mejor = 0;
    for (let i = 1; i < this.puntos.length; i++) {
      if (
        this.puntos[i].distanceToSquared(p) <
        this.puntos[mejor].distanceToSquared(p)
      )
        mejor = i;
    }
    return this.d[mejor];
  }
  posicion(s: number) {
    s = Math.max(0, Math.min(this.longitud, s));
    let a = 0,
      b = this.d.length - 1;
    while (b - a > 1) {
      const m = (a + b) >> 1;
      if (this.d[m] <= s) a = m;
      else b = m;
    }
    const largo = Math.max(1e-8, this.d[b] - this.d[a]),
      u = (s - this.d[a]) / largo;
    const inicio = this.puntos[a],
      fin = this.puntos[b],
      v0 = this.tangentes[a],
      v1 = this.tangentes[b];
    const delta = fin
      .clone()
      .sub(inicio)
      .multiplyScalar(1 / largo);
    const p = inicio
      .clone()
      .lerp(fin, u * u * (3 - 2 * u))
      .addScaledVector(v0, largo * u * (1 - u) * (1 - u))
      .addScaledVector(v1, largo * u * u * (u - 1));
    const velocidad = delta
      .clone()
      .multiplyScalar(6 * u * (1 - u))
      .addScaledVector(v0, 3 * u * u - 4 * u + 1)
      .addScaledVector(v1, 3 * u * u - 2 * u);
    const aceleracion = delta
      .multiplyScalar(6 - 12 * u)
      .addScaledVector(v0, 6 * u - 4)
      .addScaledVector(v1, 6 * u - 2);
    const curvatura =
      (velocidad.z * aceleracion.x - velocidad.x * aceleracion.z) /
      (largo * Math.max(0.1, velocidad.length() ** 3));
    return {
      p,
      direccion: velocidad.normalize(),
      giro: Math.max(-0.48, Math.min(0.48, Math.atan(3.16 * curvatura))),
      distancia: s,
    };
  }
}
export function leerRutas(root: Object3D) {
  function leer(nombre: string) {
    const valores = root.getObjectByName(nombre)?.userData.puntos_gltf as
      | number[]
      | undefined;
    if (!valores?.length) throw Error("Falta " + nombre);
    const puntos = [];
    // Las guías de Blender están por encima de las dos superficies de rodadura.
    const alturaGuia = nombre === "Ruta_Pits" ? 0.035 : 0.08;
    for (let i = 0; i < valores.length; i += 3)
      puntos.push(
        new Vector3(valores[i], valores[i + 1] - alturaGuia, valores[i + 2]),
      );
    return new Polilinea(puntos);
  }
  const sectores = [1, 2, 3].map((s) => leer("Ruta_S" + s)),
    pits = leer("Ruta_Pits");
  sectores.forEach((via, i) => {
    const otra = sectores[(i + 1) % 3],
      junta = via.tangentes.at(-1)!.clone().add(otra.tangentes[0]).normalize();
    via.tangentes.at(-1)!.copy(junta);
    otra.tangentes[0].copy(junta);
  });
  const perfiles = sectores.map(
    (_, i) =>
      root.getObjectByName("Ruta_S" + (i + 1))?.userData.avance as
        | number[]
        | undefined,
  );
  const lanzamiento = root.getObjectByName("Ruta_S1")?.userData.lanzamiento as
    | number[]
    | undefined;
  const marca = root.getObjectByName("Servicio_Pits");
  if (!marca) throw Error("Falta la posición del box");
  const boxes: Record<string, number> = {};
  root.traverse((o) => {
    if (o.name.startsWith("Box_") && o.userData.equipo)
      boxes[o.userData.equipo] = pits.cercano(
        o.getWorldPosition(new Vector3()),
      );
  });
  return {
    sectores,
    perfiles,
    lanzamiento,
    distancias: new WeakMap<Cruce[], number[]>(),
    pits,
    entrada: sectores[2].cercano(pits.puntos[0]),
    salida: sectores[0].cercano(pits.puntos.at(-1)!),
    meta: pits.cercano(sectores[0].puntos[0]),
    box: pits.cercano(marca.getWorldPosition(new Vector3())),
    boxes,
  };
}
export async function cargarRutas(signal: AbortSignal) {
  type Guia = { nombre: string; pos: number[]; datos: Record<string, unknown> };
  const respuesta = await fetch("/models/guias_monza.json", { signal });
  if (!respuesta.ok) throw Error("No se pudieron leer las guías del circuito.");
  const guias: Guia[] = await respuesta.json(),
    root = new Object3D();
  for (const g of guias) {
    const nodo = new Object3D();
    nodo.name = g.nombre;
    nodo.position.fromArray(g.pos);
    nodo.userData = g.datos;
    root.add(nodo);
  }
  return leerRutas(root);
}
function avancePerfil(perfil: number[] | undefined, f: number) {
  if (!perfil?.length) return f;
  const x = Math.min(1, Math.max(0, f)) * (perfil.length - 1),
    i = Math.min(perfil.length - 2, Math.floor(x));
  return perfil[i] + (perfil[i + 1] - perfil[i]) * (x - i);
}

function suave(x: number) {
  x = Math.max(0, Math.min(1, x));
  return x * x * (3 - 2 * x);
}

// Velocidad cero junto al gato; el tramo central conserva la velocidad de tránsito.
function recorridoBox(
  t: number,
  frenar: boolean,
  arrancar: boolean,
  escala: number,
) {
  const r = Math.min(0.48, escala),
    a = arrancar ? r : 0,
    b = frenar ? r : 0;
  const area = 1 - (a + b) / 2;
  if (a && t < a) return (t * t) / (2 * a * area);
  if (b && t > 1 - b) return 1 - (1 - t) ** 2 / (2 * b * area);
  return (t - a / 2) / area;
}
export function cruceActual(pasos: Cruce[], t: number) {
  let a = 0,
    b = pasos.length;
  while (a < b) {
    const m = (a + b) >> 1;
    if (pasos[m].reloj_ms < t) a = m + 1;
    else b = m;
  }
  return a;
}
export function gesto(f: number) {
  if (f < 0 || f > 1) return { gato: 0, rueda: 0 };
  return {
    gato: suave(f / 0.16) * suave((1 - f) / 0.19),
    rueda: suave((f - 0.2) / 0.18) * suave((0.8 - f) / 0.19),
  };
}

export function colorRueda(
  pasos: Cruce[],
  pose: NonNullable<ReturnType<typeof situar>>,
  t: number,
) {
  const i = cruceActual(pasos, t),
    actual = pose.cruce;
  if (actual.contexto === "entrada_pits" && pose.cambiado)
    return pasos[i + 1]?.compuesto ?? actual.compuesto;
  if (
    actual.contexto === "salida_pits" &&
    pasos[i - 1] &&
    pose.compuestoAnterior
  )
    return pasos[i - 1].compuesto;
  return actual.compuesto;
}
export function situar(
  r: ReturnType<typeof leerRutas>,
  pasos: Cruce[],
  t: number,
  cajon: number,
  equipo = "",
) {
  if (!pasos.length) return null;
  const i = cruceActual(pasos, t),
    c = pasos[Math.min(i, pasos.length - 1)],
    previo = pasos[i - 1];
  if (i === pasos.length) return null;
  const via = r.sectores[c.sector - 1];
  let distancias = r.distancias.get(pasos);
  if (!distancias) {
    distancias = [];
    let total = 0;
    for (const paso of pasos) {
      distancias.push(total);
      total +=
        paso.contexto === "entrada_pits"
          ? r.entrada + r.meta
          : paso.contexto === "salida_pits"
            ? r.pits.longitud - r.meta + r.sectores[0].longitud - r.salida
            : r.sectores[paso.sector - 1].longitud;
    }
    r.distancias.set(pasos, distancias);
  }
  const f = Math.max(0, Math.min(1, 1 - (c.reloj_ms - t) / c.parcial_ms));
  const lanzamiento = c.vuelta === 1 && c.sector === 1;
  const fraccion = avancePerfil(
    lanzamiento ? r.lanzamiento : r.perfiles[c.sector - 1],
    f,
  );
  let pose = via.posicion(fraccion * via.longitud),
    enBox = false,
    enCarril = false,
    enCola = false,
    servicioFase = -1,
    servicioInicio = 0,
    servicioFin = 0,
    desvio = 0,
    compuestoAnterior = false,
    cambiado = false;
  let rodaje = pose.distancia,
    equivalente = pose.distancia;
  if (c.contexto === "entrada_pits" || c.contexto === "salida_pits") {
    const entrada = c.contexto === "entrada_pits",
      parada = entrada ? c : previo;
    const ini = entrada ? 0 : r.meta,
      fin = entrada ? r.meta : r.pits.longitud;
    const box = r.boxes[equipo] ?? r.box;
    const servicio = parada
      ? (parada.servicio_ms ?? 2500) + (parada.sancion_en_parada_ms ?? 0)
      : 0;
    const cola = parada?.cola_ms ?? 0,
      detencion = servicio + cola;
    const estaciones = [
      { d: box - 7.5, ms: cola, box: false },
      { d: box, ms: servicio, box: true },
    ].filter((e) => e.d >= ini && e.d < fin);
    const pausa = estaciones.reduce((s, e) => s + e.ms, 0);
    const transito =
      (Math.max(1, (parada?.carril_ms ?? 24000) - detencion) * (fin - ini)) /
      r.pits.longitud;
    const escala = Math.min(1, (0.95 * c.parcial_ms) / (pausa + transito));
    const rodando = transito * escala,
      quieto = pausa * escala,
      normal = c.parcial_ms - rodando - quieto;
    const ms = f * c.parcial_ms - (entrada ? normal : 0);
    if (ms < 0) {
      pose = via.posicion((r.entrada * f * c.parcial_ms) / normal);
      rodaje = equivalente = pose.distancia;
    } else if (ms <= rodando + quieto) {
      enCarril = true;
      let inicio = ini,
        instante = 0,
        reposo = false,
        distancia = ini;
      for (const e of [
        ...estaciones.filter((x) => x.ms > 0),
        { d: fin, ms: 0, box: false },
      ]) {
        const duracion = ((e.d - inicio) / (fin - ini)) * rodando;
        if (ms < instante + duracion) {
          const u = (ms - instante) / duracion;
          distancia =
            inicio +
            (e.d - inicio) *
              recorridoBox(u, e.ms > 0, reposo, 12 / Math.max(1, e.d - inicio));
          break;
        }
        instante += duracion;
        distancia = e.d;
        if (ms < instante + e.ms * escala) {
          enBox = e.box;
          enCola = !e.box;
          if (e.box) {
            servicioInicio =
              c.reloj_ms -
              c.parcial_ms +
              (entrada ? normal : 0) +
              instante +
              (parada?.sancion_en_parada_ms ?? 0) * escala;
            servicioFin =
              c.reloj_ms -
              c.parcial_ms +
              (entrada ? normal : 0) +
              instante +
              e.ms * escala;
            servicioFase = Math.max(
              0,
              (t - servicioInicio) / Math.max(1, servicioFin - servicioInicio),
            );
          }
          break;
        }
        inicio = e.d;
        instante += e.ms * escala;
        reposo = e.ms > 0;
      }
      pose = r.pits.posicion(distancia);
      cambiado = distancia > box || (enBox && servicioFase >= 0.5);
      compuestoAnterior = !entrada && !cambiado;
      desvio = 4.2 * suave(1 - Math.abs(distancia - box) / 20);
      pose.p.x -= pose.direccion.z * desvio;
      pose.p.z += pose.direccion.x * desvio;
      rodaje = (entrada ? r.entrada : 0) + distancia - ini;
      const recorrido = (distancia - ini) / (fin - ini);
      equivalente = entrada
        ? r.entrada + (via.longitud - r.entrada) * recorrido
        : r.salida * recorrido;
    } else {
      pose = via.posicion(
        r.salida +
          ((via.longitud - r.salida) * (ms - rodando - quieto)) / normal,
      );
      rodaje = fin - ini + pose.distancia - r.salida;
      equivalente = pose.distancia;
    }
  } else if (c.vuelta === 1 && c.sector === 1) {
    const retroceso = 7.6 * (cajon - 1) + 2;
    const d = (via.longitud + retroceso) * fraccion - retroceso;
    rodaje = equivalente = d;
    pose =
      d < 0
        ? r.sectores[2].posicion(r.sectores[2].longitud + d)
        : via.posicion(d);
    const lateral = (cajon % 2 ? 1 : -1) * 2.6 * Math.max(0, 1 - f * 2.2);
    pose.p.x -= pose.direccion.z * lateral;
    pose.p.z += pose.direccion.x * lateral;
  }
  const progreso =
    (c.vuelta - 1) * 3 + c.sector - 1 + equivalente / via.longitud;
  return {
    ...pose,
    progreso,
    distancia: distancias[i] + rodaje,
    enBox,
    enCola,
    enCarril,
    compuestoAnterior,
    cambiado,
    servicioFase,
    servicioInicio,
    servicioFin,
    cruce: c,
  };
}

export function situarParrilla(
  r: ReturnType<typeof leerRutas>,
  inscritos: Inscrito[],
  pasos: Map<string, Cruce[]>,
  t: number,
  impactos?: Impacto[],
) {
  const poses = inscritos.map((f) => {
    const cruces = pasos.get(f.piloto) ?? [],
      fin = cruces.at(-1);
    const pose = situar(r, cruces, t, f.cajon, f.equipo);
    if (
      pose ||
      !fin ||
      t - fin.reloj_ms > 12000 ||
      !["meta", "retirado"].includes(fin.estado)
    )
      return pose;
    const ultimo = situar(r, cruces, fin.reloj_ms, f.cajon, f.equipo)!;
    const segundos = (t - fin.reloj_ms) / 1000;
    const retiro = fin.estado === "retirado",
      u = Math.min(1, segundos / 2.6);
    // Movimiento visual tras el último transpondedor. Conserva su distancia clasificada.
    const avance = retiro ? 65 * (1 - (1 - u) ** 2) : 44 * segundos;
    const a =
      fin.contexto === "entrada_pits"
        ? r.pits.posicion(r.meta + avance)
        : r.sectores[fin.sector % 3].posicion(avance);
    if (retiro) {
      const l = 12 * suave(u);
      a.p.x += a.direccion.z * l;
      a.p.z -= a.direccion.x * l;
    }
    return {
      ...ultimo,
      p: a.p,
      direccion: a.direccion,
      distancia: ultimo.distancia + avance,
      giro: a.giro,
    };
  });
  const lateral = poses.map(() => 0);
  for (let i = 0; i < poses.length; i++)
    for (let j = i + 1; j < poses.length; j++) {
      const a = poses[i],
        b = poses[j];
      if (
        !a ||
        !b ||
        a.enBox ||
        b.enBox ||
        a.enCola ||
        b.enCola ||
        a.direccion.dot(b.direccion) < 0.7
      )
        continue;
      const proximidad = suave(1 - a.p.distanceTo(b.p) / 21);
      const lanzamiento = Math.min(a.distancia, b.distancia);
      const entrada = suave((lanzamiento - 32) / 95);
      const preferencia = (p: Inscrito) => (p.cajon % 2) * 30 + p.cajon;
      const lado =
        preferencia(inscritos[i]) > preferencia(inscritos[j]) ? 1 : -1;
      lateral[i] += lado * 1.48 * proximidad * entrada;
      lateral[j] -= lado * 1.48 * proximidad * entrada;
    }
  poses.forEach((p, i) => {
    if (p) {
      const l = Math.max(-4.5, Math.min(4.5, lateral[i]));
      p.p.x -= p.direccion.z * l;
      p.p.z += p.direccion.x * l;
      const u = faseImpacto(impactos, inscritos[i].piloto, t);
      if (u >= 0 && !p.enCarril && p.distancia > 8) {
        const lado = l === 0 ? (inscritos[i].cajon % 2 ? 1 : -1) : Math.sign(l);
        const deriva = lado * 2.7 * suave(u / 0.23) * suave((1 - u) / 0.7);
        p.p.x -= p.direccion.z * deriva;
        p.p.z += p.direccion.x * deriva;
        const giro =
          lado *
          (0.21 * Math.sin(Math.PI * Math.min(1, u / 0.48)) -
            0.085 * Math.sin(Math.PI * Math.max(0, (u - 0.36) / 0.64)));
        const x = p.direccion.x,
          z = p.direccion.z;
        p.direccion.x = x * Math.cos(giro) + z * Math.sin(giro);
        p.direccion.z = z * Math.cos(giro) - x * Math.sin(giro);
        p.giro = Math.max(-0.48, Math.min(0.48, p.giro - giro));
      }
    }
  });
  return poses;
}
