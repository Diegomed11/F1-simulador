import * as T from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { gesto, type Inscrito, type situar } from "./trayectorias";

type Pose = NonNullable<ReturnType<typeof situar>>;
const gomas: Record<string, T.Color> = Object.fromEntries(
  Object.entries({
    MEDIUM: "#ffd343",
    HARD: "#ecece5",
    SOFT: "#e74348",
    INTERMEDIATE: "#47c273",
  }).map(([nombre, tinta]) => [nombre, new T.Color(tinta)]),
);

// La geometría rígida de un mismo material se dibuja junta. Cada rueda conserva su pivote.
export function flotaMonza(
  modelo: T.Object3D,
  inscritos: Inscrito[],
  paleta: Record<string, [string, string]>,
  software: boolean,
) {
  const grupo = new T.Group();
  type Pivote = { eje: number; lado: number };
  const piezas = new Map<
    string,
    {
      geos: T.BufferGeometry[];
      mat: T.MeshStandardMaterial;
      rueda?: Pivote;
      canal: number;
      aro: boolean;
      volante: boolean;
    }
  >();
  modelo.updateMatrixWorld(true);
  modelo.traverse((o) => {
    if (!(o instanceof T.Mesh)) return;
    const mat = o.material as T.MeshStandardMaterial;
    const nombre = (o.parent?.name ?? "") + " " + o.name;
    const rueda = /Delantera|Trasera/.test(nombre)
      ? {
          eje: nombre.includes("Delantera") ? -1.53 : 1.63,
          lado: nombre.includes("izquierda") ? -1 : 1,
        }
      : undefined;
    const aro = mat.name.endsWith("Goma");
    const volante = nombre.includes("Volante");
    const canal = mat.name.includes("Carrocería")
      ? 0
      : mat.name.includes("Acento")
        ? 1
        : mat.name.includes("Casco")
          ? 2
          : -1;
    let geo = o.geometry.clone().applyMatrix4(o.matrixWorld);
    if (software) {
      if (geo.index) {
        const origen = geo;
        geo = origen.toNonIndexed();
        origen.dispose();
      }
      for (const atributo of Object.keys(geo.attributes))
        if (atributo !== "position" && atributo !== "normal")
          geo.deleteAttribute(atributo);
      if (!aro && canal < 0) {
        const tonos = new Float32Array(geo.getAttribute("position").count * 3);
        const difuso =
          mat.map && mat.name.endsWith("Carbón")
            ? new T.Color("#24272b")
            : mat.color;
        for (let v = 0; v < tonos.length; v += 3) difuso.toArray(tonos, v);
        geo.setAttribute("color", new T.BufferAttribute(tonos, 3));
      }
    }
    const clave = [
      software ? (aro ? "aro" : canal) : mat.uuid,
      rueda?.eje,
      rueda?.lado,
      volante,
      ...Object.keys(geo.attributes).sort(),
    ].join("/");
    const p = piezas.get(clave) ?? {
      mat,
      rueda,
      canal,
      aro,
      volante,
      geos: [],
    };
    p.geos.push(geo);
    piezas.set(clave, p);
  });
  const lotes = [...piezas.values()].map((p) => {
    const g = mergeGeometries(p.geos)!;
    p.geos.forEach((geo) => geo.dispose());
    const { aro, canal } = p;
    const mat = software
      ? new T.MeshLambertMaterial({ vertexColors: !aro && canal < 0 })
      : p.mat.clone();
    if (canal >= 0 || aro) mat.color.set(0xffffff);
    const m = new T.InstancedMesh(g, mat, inscritos.length);
    m.instanceMatrix.setUsage(T.DynamicDrawUsage);
    m.frustumCulled = false;
    m.castShadow = true;
    m.receiveShadow = true;
    m.layers.set(1);
    const colores = inscritos.map((f) => {
      const librea = paleta[f.equipo] ?? ["#4785a8", "#d9e0cd"];
      return new T.Color(
        canal === 2
          ? f.dorsal % 2
            ? "#ecc64d"
            : "#82cad2"
          : canal === 0
            ? librea[0]
            : canal === 1
              ? librea[1]
              : 0xffffff,
      );
    });
    if (canal >= 0 || aro) {
      inscritos.forEach((_, i) => m.setColorAt(i, colores[i]));
      m.instanceColor!.setUsage(T.DynamicDrawUsage);
    }
    grupo.add(m);
    return {
      m,
      aro,
      colores,
      pivote: p.volante
        ? 4
        : p.rueda
          ? (p.rueda.eje < 0 ? 0 : 2) + (p.rueda.lado > 0 ? 1 : 0)
          : -1,
    };
  });
  let cantidad = 0;
  const indices = new Int16Array(inscritos.length).fill(-1),
    cubiertas: string[] = [];
  const tmp = new T.Matrix4(),
    carroceria = new T.Matrix4(),
    pivotes = Array.from({ length: 5 }, () => new T.Matrix4());
  return {
    grupo,
    comenzar() {
      cantidad = 0;
    },
    colocar(
      i: number,
      base: T.Matrix4,
      p: Pose,
      compuesto: string,
      cabeceo: number,
      balanceo: number,
    ) {
      const slot = cantidad++,
        distinto = indices[slot] !== i;
      const { rueda: separacion } = gesto(p.servicioFase);
      carroceria
        .copy(base)
        .multiply(tmp.makeRotationX(cabeceo))
        .multiply(tmp.makeRotationZ(balanceo));
      for (let k = 0; k < 4; k++) {
        const eje = k < 2 ? -1.53 : 1.63,
          lado = k % 2 ? 1 : -1,
          x = lado * 0.8;
        pivotes[k]
          .makeTranslation(x + lado * 0.52 * separacion, 0.365, eje)
          .multiply(tmp.makeRotationY(eje < 0 ? p.giro : 0))
          .multiply(tmp.makeRotationX((-p.distancia / 0.365) % (2 * Math.PI)))
          .multiply(tmp.makeTranslation(-x, -0.365, -eje))
          .premultiply(base);
      }
      pivotes[4]
        .makeTranslation(0, 0.81, -0.148)
        .multiply(tmp.makeRotationZ(2.45 * p.giro))
        .multiply(tmp.makeTranslation(0, -0.81, 0.148))
        .premultiply(carroceria);
      for (const { m, aro, colores, pivote } of lotes) {
        m.setMatrixAt(slot, pivote < 0 ? carroceria : pivotes[pivote]);
        if (
          m.instanceColor &&
          (distinto || (aro && cubiertas[slot] !== compuesto))
        ) {
          m.setColorAt(
            slot,
            aro ? (gomas[compuesto] ?? gomas.HARD) : colores[i],
          );
          m.instanceColor.needsUpdate = true;
        }
      }
      indices[slot] = i;
      cubiertas[slot] = compuesto;
      return carroceria;
    },
    terminar() {
      for (const { m } of lotes) {
        m.count = cantidad;
        if (cantidad) m.instanceMatrix.needsUpdate = true;
      }
    },
    dispose() {
      for (const { m } of lotes) {
        m.geometry.dispose();
        m.material.dispose();
        m.dispose();
      }
    },
  };
}
