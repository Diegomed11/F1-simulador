import * as T from "three";

// Una nube de gotas por rueda trasera. El tiempo de carrera también inmoviliza el efecto en pausa.
export function estelasMonza(cantidad: number) {
  const pos: number[] = [],
    uv: number[] = [],
    semilla: number[] = [],
    lado: number[] = [],
    ids: number[] = [];
  for (let j = 0; j < 24; j++) {
    const i = 4 * j;
    pos.push(-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0);
    uv.push(0, 0, 1, 0, 1, 1, 0, 1);
    for (let k = 0; k < 4; k++) {
      semilla.push((j + 0.5) / 24);
      lado.push(j % 2 ? 1 : -1);
    }
    ids.push(i, i + 1, i + 2, i, i + 2, i + 3);
  }
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
  g.setAttribute("uv", new T.Float32BufferAttribute(uv, 2));
  g.setAttribute("fase", new T.Float32BufferAttribute(semilla, 1));
  g.setAttribute("banda", new T.Float32BufferAttribute(lado, 1));
  g.setIndex(ids);
  const mat = new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: { segundos: { value: 0 }, agua: { value: 0 } },
    vertexShader: `attribute float fase,banda; uniform float segundos,agua;
    varying vec2 vUv; varying float densidad,tipo,ruido;
    void main(){
      float v=instanceColor.r,averia=instanceColor.g,accidente=instanceColor.b;
      tipo=max(averia,accidente*.5);
      float especial=step(.001,tipo);
      float vida=fract(fase+segundos*mix(1.10,.54,especial)+float(gl_InstanceID)*.1234);
      float azar=fract(sin(fase*319.7)*13754.2);
      float distancia=mix(vida*mix(3.,14.,v),vida*(1.8+v*5.),especial);
      float viento=sin(vida*3.+fase*61.)*vida;
      vec3 local=vec3(banda*(.77+vida*(.9+azar))+viento*.45,
        .20+vida*vida*mix(1.8,4.6,especial)+azar*.24,1.71+distancia);
      vec4 mv=modelViewMatrix*instanceMatrix*vec4(local,1.);
      float tam=mix(.25,3.1+azar,vida)*mix(.7+v,1.30,especial);
      mv.xy+=position.xy*tam;
      densidad=mix(agua*smoothstep(.08,.65,v)*.29,max(averia,accidente)*.42,especial)
        *smoothstep(0.,.12,vida)*(1.-vida);
      ruido=azar;vUv=uv;gl_Position=projectionMatrix*mv;
    }`,
    fragmentShader: `varying vec2 vUv; varying float densidad,tipo,ruido;
    void main(){vec2 p=vUv-.5;float r=length(p)*2.;
      float orla=.84+.10*sin(atan(p.y,p.x)*5.+ruido*9.);
      float alpha=(1.-smoothstep(.13,orla,r))*densidad;if(alpha<.006)discard;
      vec3 tono=tipo>.6?vec3(.42,.45,.47):tipo>.001?vec3(.59,.52,.43):vec3(.74,.84,.89);
      gl_FragColor=vec4(tono,alpha);
      #include <colorspace_fragment>
    }`,
  });
  const mesh = new T.InstancedMesh(g, mat, cantidad);
  mesh.layers.set(1);
  mesh.frustumCulled = false;
  mesh.renderOrder = 2;
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
  const color = new T.Color();
  for (let i = 0; i < cantidad; i++) mesh.setColorAt(i, color.setRGB(0, 0, 0));
  let n = 0;
  return {
    mesh,
    comenzar() {
      n = 0;
    },
    coche(m: T.Matrix4, velocidad: number, averia: number, accidente: number) {
      mesh.setMatrixAt(n, m);
      mesh.setColorAt(
        n,
        color.setRGB(Math.min(1, velocidad / 62), averia, accidente),
      );
      n++;
    },
    publicar(t: number, agua: number) {
      mesh.count = n;
      mesh.visible = n > 0;
      if (n) {
        mesh.instanceMatrix.needsUpdate = true;
        mesh.instanceColor!.needsUpdate = true;
      }
      mat.uniforms.segundos.value = t / 1000;
      mat.uniforms.agua.value = agua;
    },
    dispose() {
      g.dispose();
      mat.dispose();
      mesh.dispose();
    },
  };
}
