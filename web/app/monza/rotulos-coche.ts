import * as T from "three";
import type { Inscrito } from "./trayectorias";

export const equiposCortos: Record<string, string> = {
  "McLaren Mercedes": "McLaren",
  "Red Bull Racing Honda RBPT": "Red Bull",
  "Aston Martin Aramco Mercedes": "Aston Martin",
  "Alpine Renault": "Alpine",
  "Haas Ferrari": "Haas",
  "RB Honda RBPT": "RB",
  "Williams Mercedes": "Williams",
  "Kick Sauber Ferrari": "Kick Sauber",
};

// Una única textura contiene los dorsales y rótulos de la parrilla. Las calcas siguen la superficie de cada panel.
export function rotulosMonza(inscritos: Inscrito[]) {
  const cols = 4,
    filas = Math.ceil(inscritos.length / cols),
    lado = 256;
  const lienzo = document.createElement("canvas");
  lienzo.width = cols * lado;
  lienzo.height = filas * lado;
  const ctx = lienzo.getContext("2d")!;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.lineJoin = "round";
  const teselas = new Float32Array(inscritos.length * 2);
  inscritos.forEach((f, i) => {
    const col = i % cols,
      fila = Math.floor(i / cols);
    teselas.set([col, filas - fila - 1], 2 * i);
    ctx.save();
    ctx.translate(col * lado, fila * lado);
    ctx.strokeStyle = "#262a2e";
    ctx.fillStyle = "#fff9e8";
    function letra(
      txt: string,
      fuente: string,
      y: number,
      ancho: number,
      borde: number,
    ) {
      ctx.font = fuente;
      ctx.lineWidth = borde;
      ctx.strokeText(txt, 128, y, ancho);
      ctx.fillText(txt, 128, y, ancho);
    }
    letra(String(f.dorsal), "italic 900 102px Arial", 62, 192, 8);
    letra(
      (equiposCortos[f.equipo] ?? f.equipo).toUpperCase(),
      "900 41px Arial",
      156,
      236,
      5,
    );
    letra(f.piloto + "  " + f.dorsal, "italic 900 43px Arial", 221, 224, 5);
    ctx.restore();
  });
  const puntos: number[] = [],
    uvs: number[] = [],
    caras: number[] = [];
  function paño(v: number[][], uv: number[][]) {
    const i = puntos.length / 3;
    puntos.push(...v.flat());
    uvs.push(...uv.flat());
    caras.push(i, i + 1, i + 2, i, i + 2, i + 3);
  }
  const uv = (u: number, y: number) => [u, 1 - y / 256];
  paño(
    [
      [-0.22, 0.714, -0.89],
      [0.22, 0.714, -0.89],
      [0.22, 0.657, -1.25],
      [-0.22, 0.657, -1.25],
    ],
    [uv(0, 0), uv(1, 0), uv(1, 119), uv(0, 119)],
  );
  // El alerón se eleva en los extremos. Conservar su perfil evita que las letras floten.
  function ala(t: number, frente: boolean) {
    const a = Math.abs(t),
      c = 0.2 * (1 - 0.2 * a),
      z = 2.245 - 0.04 * a * a;
    return [
      t * 0.54,
      0.863 + 0.089 * a ** 4 + (frente ? 0.61 : 0.31) * 0.079 + 0.004,
      z + (frente ? -0.27 : 0.37) * c,
    ];
  }
  for (let k = 0; k < 12; k++) {
    const a = -0.92 + (1.84 * k) / 12,
      b = -0.92 + (1.84 * (k + 1)) / 12;
    paño(
      [ala(a, true), ala(b, true), ala(b, false), ala(a, false)],
      [
        uv(k / 12, 127),
        uv((k + 1) / 12, 127),
        uv((k + 1) / 12, 185),
        uv(k / 12, 185),
      ],
    );
  }
  for (const s of [-1, 1]) {
    // Flancos exteriores de los pontones. Se leen en el sentido de marcha de cada costado.
    const u0 = s < 0 ? 0 : 1,
      u1 = 1 - u0;
    paño(
      [
        [s * 0.799, 0.66, -0.07],
        [s * 0.783, 0.641, 0.51],
        [s * 0.803, 0.444, 0.51],
        [s * 0.825, 0.457, -0.07],
      ],
      [uv(u0, 193), uv(u1, 193), uv(u1, 251), uv(u0, 251)],
    );
  }
  const geo = new T.BufferGeometry();
  geo.setIndex(caras);
  geo.setAttribute("position", new T.Float32BufferAttribute(puntos, 3));
  geo.setAttribute("uv", new T.Float32BufferAttribute(uvs, 2));
  geo.setAttribute("tesela", new T.InstancedBufferAttribute(teselas, 2));
  const tex = new T.CanvasTexture(lienzo);
  tex.colorSpace = T.SRGBColorSpace;
  tex.anisotropy = 4;
  const mat = new T.MeshBasicMaterial({
    map: tex,
    alphaTest: 0.18,
    depthWrite: false,
    side: T.DoubleSide,
    polygonOffset: true,
    polygonOffsetFactor: -2,
  });
  mat.onBeforeCompile = (s) => {
    s.vertexShader =
      "attribute vec2 tesela;\n" +
      s.vertexShader.replace(
        "#include <uv_vertex>",
        "#include <uv_vertex>\n vMapUv=(vMapUv+tesela)/vec2(" +
          cols +
          ".0," +
          filas +
          ".0);",
      );
  };
  const mesh = new T.InstancedMesh(geo, mat, inscritos.length);
  mesh.layers.set(1);
  mesh.frustumCulled = false;
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
  const oculto = new T.Matrix4().makeScale(0, 0, 0);
  return {
    mesh,
    colocar(i: number, base: T.Matrix4 | null) {
      mesh.setMatrixAt(i, base ?? oculto);
    },
    actualizar() {
      mesh.instanceMatrix.needsUpdate = true;
    },
    dispose() {
      mesh.dispose();
      geo.dispose();
      tex.dispose();
      mat.dispose();
    },
  };
}
