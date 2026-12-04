import * as T from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

// Tres pilotos de lluvia sobre las lentes modeladas en Blender y su reflejo en el suelo.
export function lucesLluvia(cantidad: number) {
  const placas: T.BufferGeometry[] = [];
  for (const [x, y, z, ancho, alto] of [
    [0, 0.32, 2.304, 0.42, 0.34],
    [-0.53, 0.675, 2.278, 0.17, 0.39],
    [0.53, 0.675, 2.278, 0.17, 0.39],
  ]) {
    const foco = new T.PlaneGeometry(ancho, alto).translate(x, y, z);
    foco.setAttribute("suelo", new T.Float32BufferAttribute([0, 0, 0, 0], 1));
    placas.push(foco);
  }
  const reflejo = new T.PlaneGeometry(0.64, 2.35)
    .rotateX(-Math.PI / 2)
    .translate(0, 0.038, 3.37);
  reflejo.setAttribute("suelo", new T.Float32BufferAttribute([1, 1, 1, 1], 1));
  placas.push(reflejo);
  const geo = mergeGeometries(placas)!;
  placas.forEach((p) => p.dispose());
  const fases = new T.InstancedBufferAttribute(
    new Float32Array(cantidad),
    1,
  ).setUsage(T.DynamicDrawUsage);
  geo.setAttribute("desfase", fases);
  const mat = new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    toneMapped: false,
    blending: T.AdditiveBlending,
    uniforms: { instante: { value: 0 }, humedad: { value: 0 } },
    vertexShader: `attribute float suelo,desfase; uniform float instante;
      varying float pavimento,pulso; varying vec2 coord;
      void main() {
        pavimento=suelo; coord=uv;
        pulso=.10+.90*smoothstep(-.12,.28,sin(instante*9.5+desfase));
        gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);
      }`,
    fragmentShader: `uniform float humedad; varying float pavimento,pulso; varying vec2 coord;
      void main() {
        vec2 d=coord*2.-1.;
        float centro=exp(-dot(d,d)*21.);
        float halo=exp(-dot(d,d)*5.);
        float reflejo=pow(max(0.,1.-abs(d.x)),2.2)*pow(coord.y,1.3);
        reflejo*=.61+.39*sin(57.*coord.y+7.*sin(13.*coord.x))*sin(129.*coord.y);
        float luz=mix(.75*centro+.36*halo,reflejo*.37*humedad,pavimento);
        gl_FragColor=vec4(1.,.047+.12*centro,.013,luz*pulso*humedad);
        #include <colorspace_fragment>
      }`,
  });
  const mesh = new T.InstancedMesh(geo, mat, cantidad);
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
  mesh.frustumCulled = false;
  mesh.layers.set(7);
  mesh.renderOrder = 3;
  let n = 0;
  return {
    mesh,
    coche(base: T.Matrix4, dorsal: number) {
      mesh.setMatrixAt(n, base);
      fases.setX(n++, dorsal * 2.4);
    },
    publicar(ms: number, agua: number) {
      mesh.count = n;
      mesh.visible = n > 0;
      if (n) {
        mesh.instanceMatrix.needsUpdate = true;
        fases.needsUpdate = true;
        mat.uniforms.instante.value = ms / 1000;
        mat.uniforms.humedad.value = T.MathUtils.smoothstep(agua, 0.08, 0.74);
      }
      n = 0;
    },
    dispose() {
      geo.dispose();
      mat.dispose();
      mesh.dispose();
    },
  };
}
