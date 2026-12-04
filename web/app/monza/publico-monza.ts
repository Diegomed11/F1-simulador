import * as T from "three";

type Grupo = { caja: T.Box3; lejos: T.Mesh; cerca: T.Group };
export function publicoMonza(
  raiz: T.Object3D,
  software: boolean,
  listo: () => void,
) {
  const originales: T.InstancedMesh[] = [];
  raiz.updateMatrixWorld(true);
  raiz.traverse((o) => {
    if (
      o instanceof T.InstancedMesh &&
      !Array.isArray(o.material) &&
      Number.isInteger(o.material.userData.publico)
    )
      originales.push(o);
  });
  const grupos: Grupo[] = [];
  const clones: T.InstancedMesh[] = [];
  const montaje = new T.Group();
  let cerrado = false;
  const atlas = new T.TextureLoader().load(
    "/models/parque/aficion.webp",
    () => {
      if (cerrado) return;
      const material = new T.MeshBasicMaterial({
        map: atlas,
        side: T.DoubleSide,
        alphaTest: 0.38,
      });
      const porZona = new Map<string, Map<T.InstancedMesh, T.Matrix4[]>>();
      const p = new T.Vector3();
      for (const o of originales) {
        for (let i = 0; i < o.count; i++) {
          const m = new T.Matrix4();
          o.getMatrixAt(i, m);
          m.premultiply(o.matrixWorld);
          p.setFromMatrixPosition(m);
          const clave = Math.floor(p.x / 95) + "/" + Math.floor(p.z / 95);
          const porTipo =
            porZona.get(clave) ?? new Map<T.InstancedMesh, T.Matrix4[]>();
          const asistentes = porTipo.get(o) ?? [];
          asistentes.push(m);
          porTipo.set(o, asistentes);
          porZona.set(clave, porTipo);
        }
        o.visible = false;
      }
      for (const tipos of porZona.values()) {
        const posiciones: number[] = [],
          uv: number[] = [],
          idx: number[] = [],
          cerca = new T.Group();
        for (const [o, asistentes] of tipos) {
          const variante = (o.material as T.Material).userData
            .publico as number;
          if (!software) {
            const detalle = new T.InstancedMesh(
              o.geometry,
              o.material,
              asistentes.length,
            );
            asistentes.forEach((m, i) => detalle.setMatrixAt(i, m));
            detalle.computeBoundingSphere();
            detalle.receiveShadow = true;
            cerca.add(detalle);
            clones.push(detalle);
          }
          for (const m of asistentes) {
            for (const lado of [0, 1]) {
              const k = variante + 18 * lado,
                x = (k % 6) / 6,
                y = 1 - Math.floor(k / 6) / 6;
              const base = posiciones.length / 3;
              for (const [u, v] of [
                [0, 0],
                [1, 0],
                [1, 1],
                [0, 1],
              ]) {
                const horizontal = (u - 0.5) * 1.17;
                p.set(
                  lado ? 0 : horizontal,
                  (v - 0.5) * 1.17 + 0.51,
                  lado ? horizontal : 0,
                ).applyMatrix4(m);
                posiciones.push(p.x, p.y, p.z);
                uv.push(x + u / 6, y - (1 - v) / 6);
              }
              idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
            }
          }
        }
        const geo = new T.BufferGeometry();
        geo.setAttribute(
          "position",
          new T.Float32BufferAttribute(posiciones, 3),
        );
        geo.setAttribute("uv", new T.Float32BufferAttribute(uv, 2));
        geo.setIndex(idx);
        geo.computeBoundingBox();
        const lejos = new T.Mesh(geo, material);
        lejos.name = "Tribuna distante";
        cerca.visible = false;
        montaje.add(lejos, cerca);
        grupos.push({ caja: geo.boundingBox!, lejos, cerca });
      }
      raiz.add(montaje);
      listo();
    },
  );
  atlas.colorSpace = T.SRGBColorSpace;
  return {
    actualizar(p: T.Vector3) {
      if (software) return;
      for (const g of grupos) {
        const usar3D = g.caja.distanceToPoint(p) < (g.cerca.visible ? 54 : 46);
        g.cerca.visible = usar3D;
        g.lejos.visible = !usar3D;
      }
    },
    dispose() {
      cerrado = true;
      atlas.dispose();
      clones.forEach((o) => o.dispose());
    },
  };
}
