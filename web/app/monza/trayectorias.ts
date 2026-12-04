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

class Polilinea {
  readonly d = [0];
  readonly puntos: Vector3[];
  constructor(puntos: Vector3[]) {
    this.puntos = puntos;
    for (let i = 1; i < puntos.length; i++)
      this.d.push(this.d[i - 1] + puntos[i].distanceTo(puntos[i - 1]));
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
    const direccion = this.puntos[b].clone().sub(this.puntos[a]).normalize();
    return {
      p: this.puntos[a].clone().addScaledVector(direccion, s - this.d[a]),
      direccion,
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
    pits,
    entrada: sectores[2].cercano(pits.puntos[0]),
    salida: sectores[0].cercano(pits.puntos.at(-1)!),
    meta: pits.cercano(sectores[0].puntos[0]),
    box: pits.cercano(marca.getWorldPosition(new Vector3())),
    boxes,
  };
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
  const f = Math.max(0, Math.min(1, 1 - (c.reloj_ms - t) / c.parcial_ms));
  let pose = via.posicion(f * via.longitud),
    enBox = false,
    enCola = false;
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
    if (ms < 0) pose = via.posicion((r.entrada * f * c.parcial_ms) / normal);
    else if (ms <= rodando + quieto) {
      let avance = ms;
      for (const e of estaciones) {
        const antes = ((e.d - ini) / (fin - ini)) * rodando;
        if (avance < antes) break;
        if (avance < antes + e.ms * escala) {
          avance = antes;
          enBox = e.box;
          enCola = !e.box;
          break;
        }
        avance -= e.ms * escala;
      }
      pose = r.pits.posicion(ini + ((fin - ini) * avance) / rodando);
    } else
      pose = via.posicion(
        r.salida +
          ((via.longitud - r.salida) * (ms - rodando - quieto)) / normal,
      );
  } else if (c.vuelta === 1 && c.sector === 1) {
    const retroceso = 7.6 * (cajon - 1) + 2;
    const d = (via.longitud + retroceso) * f - retroceso;
    pose =
      d < 0
        ? r.sectores[2].posicion(r.sectores[2].longitud + d)
        : via.posicion(d);
    const lateral = (cajon % 2 ? 1 : -1) * 2.6 * Math.max(0, 1 - f * 2.2);
    pose.p.x -= pose.direccion.z * lateral;
    pose.p.z += pose.direccion.x * lateral;
  }
  return { ...pose, enBox, enCola, cruce: c };
}

export function situarParrilla(
  r: ReturnType<typeof leerRutas>,
  inscritos: Inscrito[],
  pasos: Map<string, Cruce[]>,
  t: number,
) {
  const poses = inscritos.map((f) =>
    situar(r, pasos.get(f.piloto) ?? [], t, f.cajon, f.equipo),
  );
  const lateral = poses.map(() => 0);
  for (let i = 0; i < poses.length; i++)
    for (let j = i + 1; j < poses.length; j++) {
      const a = poses[i],
        b = poses[j];
      if (
        !a ||
        !b ||
        a.cruce.contexto !== "pista" ||
        b.cruce.contexto !== "pista" ||
        a.cruce.sector !== b.cruce.sector
      )
        continue;
      const proximidad = Math.max(0, 1 - a.p.distanceTo(b.p) / 20);
      const lado = inscritos[i].dorsal < inscritos[j].dorsal ? 1 : -1;
      lateral[i] += lado * 2.1 * proximidad;
      lateral[j] -= lado * 2.1 * proximidad;
    }
  poses.forEach((p, i) => {
    if (p) {
      const l = Math.max(-2.65, Math.min(2.65, lateral[i]));
      p.p.x -= p.direccion.z * l;
      p.p.z += p.direccion.x * l;
    }
  });
  return poses;
}
