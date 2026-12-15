import * as T from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import registro from "../../public/models/parque/registro.json";
import parcelas from "../../public/models/parque/detalle.json";

const disponibles = new Set(parcelas.map(([x, y]) => x + "-" + y));

function parcela(u0: number, v0: number, u1: number, v1: number) {
  const [[a, b, c], [d, e, f]] = registro.afin,
    det = a * e - b * d;
  const vertices: number[] = [],
    uvs: number[] = [];
  for (const [u, v] of [
    [u0, v0],
    [u0, v1],
    [u1, v1],
    [u1, v0],
  ]) {
    const x = u * registro.ancho - c,
      z = v * registro.alto - f;
    vertices.push((x * e - z * b) / det, 0, (z * a - x * d) / det);
    uvs.push(u, v);
  }
  const geo = new T.BufferGeometry();
  geo.setAttribute("position", new T.Float32BufferAttribute(vertices, 3));
  geo.setAttribute("uv", new T.Float32BufferAttribute(uvs, 2));
  geo.setIndex([0, 1, 2, 0, 2, 3]);
  return geo;
}

export function ortofotoInicial() {
  const material = new T.MeshBasicMaterial({
    side: T.DoubleSide,
    toneMapped: false,
  });
  const mesh = new T.Mesh(parcela(0, 0, 1, 1), material);
  mesh.layers.set(4);
  let cerrado = false;
  const lista = new T.TextureLoader()
    .loadAsync("/models/parque/parque-inicial.webp")
    .then((textura) => {
      if (cerrado) {
        textura.dispose();
        return;
      }
      textura.flipY = false;
      textura.colorSpace = T.SRGBColorSpace;
      material.map = textura;
      material.needsUpdate = true;
    });
  return {
    mesh,
    lista,
    dispose() {
      if (cerrado) return;
      cerrado = true;
      mesh.removeFromParent();
      mesh.geometry.dispose();
      material.map?.dispose();
      material.dispose();
    },
  };
}

export function prepararOrtofoto(
  raiz: T.Object3D,
  render: T.WebGLRenderer,
  redibujar: () => void,
  detalleEnPista = true,
) {
  const materiales = new Set<T.MeshBasicMaterial>();
  const originales = new Set<T.Material>();
  const grupos = new Map<
    string,
    { caja: T.Box3; materiales: T.MeshBasicMaterial[] }
  >();
  const texturas = new Map<string, T.Texture>();
  const pendientes = new Set<string>(),
    fallidas = new Set<string>();
  let activas = new Set<string>(),
    cerrado = false;
  const anisotropia = Math.min(12, render.capabilities.getMaxAnisotropy());
  const frustum = new T.Frustum(),
    matriz = new T.Matrix4();
  const ultimoCentro = new T.Vector3(Infinity, 0, Infinity);
  const granos = detalleEnPista
    ? new T.TextureLoader().load("/models/parque/suelo-detalle.png", () => {
        if (!cerrado) redibujar();
      })
    : undefined;
  if (granos) {
    granos.wrapS = granos.wrapT = T.RepeatWrapping;
    granos.anisotropy = anisotropia;
  }
  const cesped: T.IUniform<T.Texture | undefined> = { value: granos },
    arido: T.IUniform<T.Texture | undefined> = { value: granos },
    superficiesListas = { value: 0 };
  let base: T.Texture | undefined;
  const oclusores: T.BufferGeometry[] = [];
  const zBuffer = new T.MeshBasicMaterial({
    colorWrite: false,
    depthWrite: true,
    side: T.DoubleSide,
  });
  const suelo = new T.Group();
  suelo.name = "Suelo fotográfico a pie de pista";
  suelo.scale.y = 0.001;
  suelo.position.y = -0.14;
  raiz.updateMatrixWorld(true);
  raiz.traverse((o) => {
    if (!(o instanceof T.Mesh)) return;
    o.layers.set(4);
    if (o.userData.monumento) o.layers.enable(0);
    if (o.userData.oculta_coches || o.userData.centro_cubierta) {
      const geo = o.geometry.clone().applyMatrix4(o.matrixWorld);
      for (const atributo of Object.keys(geo.attributes))
        if (atributo !== "position") geo.deleteAttribute(atributo);
      geo.clearGroups();
      oclusores.push(geo);
    }
    const original = o.material;
    const map: T.Texture | undefined = original.map ?? original.emissiveMap;
    if (!map) return;
    originales.add(original);
    const m = new T.MeshBasicMaterial({ map, toneMapped: false });
    m.side = T.DoubleSide;
    o.material = m;
    materiales.add(m);
    base = map;
    map.anisotropy = anisotropia;
    let materialSuelo: T.MeshBasicMaterial | undefined;
    if (o.userData.parcela) {
      const [col, fila] = o.userData.parcela;
      const g = parcela(col / 7, fila / 8, (col + 1) / 7, (fila + 1) / 8);
      materialSuelo = granos ? m.clone() : m;
      if (granos) {
        materialSuelo.onBeforeCompile = (programa) => {
          programa.uniforms.microSuelo = { value: granos };
          programa.uniforms.cesped = cesped;
          programa.uniforms.arido = arido;
          programa.uniforms.superficiesListas = superficiesListas;
          programa.vertexShader =
            "varying vec3 posParque;\n" +
            programa.vertexShader.replace(
              "#include <worldpos_vertex>",
              "#include <worldpos_vertex>\n posParque=(modelMatrix*vec4(transformed,1.)).xyz;",
            );
          programa.fragmentShader =
            "varying vec3 posParque; uniform sampler2D microSuelo,cesped,arido; uniform float superficiesListas;\n" +
            programa.fragmentShader.replace(
              "#include <map_fragment>",
              `
            #include <map_fragment>
            float cercania=1.-smoothstep(45.,210.,distance(cameraPosition,posParque));
            vec3 baseSuelo=diffuseColor.rgb;
            float hierba=smoothstep(.01,.10,baseSuelo.g-baseSuelo.b)*smoothstep(-.025,.065,baseSuelo.g-baseSuelo.r);
            float grava=smoothstep(.17,.52,dot(baseSuelo,vec3(.25,.60,.15)))*(1.-hierba);
            vec3 muestra=texture2D(microSuelo,posParque.xz*.39).rgb-.5;
            vec3 escala=texture2D(microSuelo,mat2(.67,.74,-.74,.67)*posParque.xz*.085).rgb-.5;
            vec3 pesos=vec3(hierba,grava,1.-hierba-grava);
            float relieve=dot(muestra+escala*.30,pesos);
            // La ortofoto determina dónde hay hierba o tierra y conserva la luz de las copas.
            // A pocos metros se distinguen las fibras y los áridos de los dos materiales escaneados.
            float luz=dot(baseSuelo,vec3(.25,.60,.15));
            vec3 pasto=texture2D(cesped,posParque.xz*.225).rgb;
            vec3 piedras=texture2D(arido,mat2(.91,.41,-.41,.91)*posParque.xz*.30).rgb;
            float yPasto=dot(pasto,vec3(.25,.60,.15));
            float yPiedra=dot(piedras,vec3(.25,.60,.15));
            pasto*=clamp((luz*.50+.071)/max(.001,yPasto*.51+.037),.44,1.8);
            piedras*=clamp((luz*.56+.19)/max(.001,yPiedra*.50+.12),.45,1.52);
            float mezcla=cercania*superficiesListas;
            diffuseColor.rgb=mix(baseSuelo,pasto,hierba*mezcla*.87);
            diffuseColor.rgb=mix(diffuseColor.rgb,piedras,grava*mezcla*.61);
            diffuseColor.rgb*=1.+cercania*relieve*.94;
          `,
            );
        };
        materiales.add(materialSuelo);
      }
      const plano = new T.Mesh(g, materialSuelo);
      plano.layers.set(0);
      plano.name = "Suelo · " + o.name;
      plano.matrixAutoUpdate = false;
      suelo.add(plano);
    }
    const uv = o.geometry.getAttribute("uv");
    // Las cubiertas que atraviesan un límite conservan la ortofoto continua.
    let clave = o.userData.parcela?.join("-");
    if (!clave && o.userData.centro_cubierta && uv) {
      const i = Math.floor(7 * o.userData.centro_cubierta[0]),
        j = Math.floor(8 * o.userData.centro_cubierta[1]);
      if (
        Array.from({ length: uv.count }, (_, k) => k).every(
          (k) =>
            Math.floor(7 * uv.getX(k)) === i &&
            Math.floor(8 * uv.getY(k)) === j,
        )
      )
        clave = i + "-" + j;
    }
    if (!clave || !disponibles.has(clave)) return;
    const grupo = grupos.get(clave) ?? { caja: new T.Box3(), materiales: [] };
    grupo.materiales.push(m);
    if (materialSuelo && materialSuelo !== m)
      grupo.materiales.push(materialSuelo);
    grupo.caja.expandByObject(o);
    grupos.set(clave, grupo);
  });
  raiz.add(suelo);
  if (oclusores.length) {
    const geo = mergeGeometries(oclusores)!;
    oclusores.forEach((g) => g.dispose());
    const techo = new T.Mesh(geo, zBuffer);
    techo.layers.set(6);
    techo.renderOrder = -1;
    raiz.add(techo);
  }
  originales.forEach((m) => m.dispose());
  function colocar(clave: string, textura: T.Texture | undefined) {
    if (textura)
      grupos.get(clave)?.materiales.forEach((m) => {
        m.map = textura;
      });
  }
  const blanco = new T.Color(0xffffff),
    lluvia = new T.Color(0xbacbd7);
  function cambiarParcelas(nuevas: Set<string>) {
    for (const clave of activas) if (!nuevas.has(clave)) colocar(clave, base);
    activas = nuevas;
    for (const clave of activas) {
      const textura = texturas.get(clave);
      if (textura) {
        colocar(clave, textura);
        continue;
      }
      if (pendientes.has(clave) || fallidas.has(clave)) continue;
      pendientes.add(clave);
      new T.TextureLoader().load(
        "/models/parque/detalle-" + clave + ".webp",
        (t) => {
          pendientes.delete(clave);
          if (cerrado) {
            t.dispose();
            return;
          }
          const [i, j] = clave.split("-").map(Number);
          t.flipY = false;
          t.colorSpace = T.SRGBColorSpace;
          t.anisotropy = anisotropia;
          // El cargador glTF usa UV con origen superior izquierdo.
          t.repeat.set(7, 8);
          t.offset.set(-i, -j);
          texturas.set(clave, t);
          if (activas.has(clave)) {
            colocar(clave, t);
            redibujar();
          }
        },
        undefined,
        () => {
          pendientes.delete(clave);
          fallidas.add(clave);
        },
      );
    }
    for (const [clave, t] of texturas)
      if (texturas.size > 8 && !activas.has(clave)) {
        t.dispose();
        texturas.delete(clave);
      }
  }
  return {
    superficie(m: T.MeshStandardMaterial) {
      if (!granos || !m.map) return;
      if (m.name === "PW · Césped") cesped.value = m.map;
      if (m.name === "PW · Grava") arido.value = m.map;
      if (cesped.value !== granos && arido.value !== granos)
        superficiesListas.value = 1;
    },
    actualizar(cam: T.OrthographicCamera) {
      ultimoCentro.set(Infinity, 0, Infinity);
      const nuevas = new Set<string>();
      if (cam.zoom > 2.6) {
        frustum.setFromProjectionMatrix(
          matriz.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse),
        );
        for (const [clave, p] of grupos)
          if (frustum.intersectsBox(p.caja)) nuevas.add(clave);
      }
      cambiarParcelas(nuevas);
    },
    actualizarPista(pos: T.Vector3) {
      if (!detalleEnPista || ultimoCentro.distanceToSquared(pos) < 44 ** 2)
        return;
      ultimoCentro.copy(pos);
      const nuevas = new Set<string>();
      for (const [clave, p] of grupos)
        if (p.caja.distanceToPoint(pos) < 195) nuevas.add(clave);
      cambiarParcelas(nuevas);
    },
    lluvia(agua: number) {
      for (const m of materiales) m.color.copy(blanco).lerp(lluvia, agua);
    },
    dispose() {
      cerrado = true;
      zBuffer.dispose();
      granos?.dispose();
      texturas.forEach((t) => t.dispose());
      base?.dispose();
    },
  };
}
