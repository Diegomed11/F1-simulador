"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import {
  cargadorMonza,
  encuadrarMapa,
  ambienteParque,
  capasParque,
  mesaEstudio,
} from "./escena-monza";
import { leerRutas } from "./trayectorias";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

export default function Circuito() {
  const host = useRef<HTMLDivElement>(null);
  const [estado, setEstado] = useState("Cargando el circuito…");
  const visitar = useRef<(nombre: string) => void>(() => {});
  const [toma, setToma] = useState("Circuito completo");
  useEffect(() => {
    const panel = host.current!;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true });
    } catch {
      setEstado("La vista 3D requiere WebGL. La comparación sigue disponible.");
      return;
    }
    panel.appendChild(renderer.domElement);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#263d41");
    const luz = ambienteParque(renderer, scene);
    scene.add(mesaEstudio());
    const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 12000);
    camera.position.set(4400, 5400, 800);
    scene.add(new THREE.HemisphereLight(0xffffff, 0xc3ccbc, 2));
    const sun = new THREE.DirectionalLight(0xfff3d6, 2);
    sun.position.set(400, 1600, 500);
    scene.add(sun);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enablePan = false;
    controls.maxPolarAngle = Math.PI * 0.44;
    controls.minZoom = 0.75;
    controls.maxZoom = 25;
    const draw = () => renderer.render(scene, camera);
    controls.addEventListener("change", draw);
    let vista = "Circuito completo",
      rutas: ReturnType<typeof leerRutas> | undefined,
      mov = 0;
    const resize = () => {
      const { clientWidth: w, clientHeight: h } = panel;
      const rot = camera.position.clone().sub(controls.target);
      encuadrarMapa(camera, w, h);
      if (vista !== "Circuito completo")
        camera.position.copy(controls.target).add(rot);
      controls.update();
      renderer.setSize(w, h);
      draw();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(panel);
    let closed = false;
    function dispose(root: THREE.Object3D) {
      root.traverse((obj) => {
        if (obj instanceof THREE.Mesh) {
          obj.geometry.dispose();
          for (const m of [obj.material].flat()) m.dispose();
        }
      });
    }
    visitar.current = (nombre) => {
      if (!rutas) return;
      cancelAnimationFrame(mov);
      vista = nombre;
      const target =
        nombre === "Circuito completo"
          ? new THREE.Vector3()
          : nombre === "Boxes"
            ? rutas.pits.posicion(rutas.box).p
            : rutas.sectores[0].posicion(nombre === "Recta de meta" ? 65 : 1020)
                .p;
      const cerca = nombre !== "Circuito completo",
        desde = controls.target.clone(),
        pos = camera.position.clone(),
        zoom = camera.zoom;
      const base = new THREE.OrthographicCamera();
      encuadrarMapa(base, panel.clientWidth, panel.clientHeight);
      const destino = cerca
        ? target.clone().add(new THREE.Vector3(240, 165, 160))
        : base.position;
      const inicio = performance.now();
      const anim = (t: number) => {
        const f = Math.min(1, (t - inicio) / 600),
          k = f * f * (3 - 2 * f);
        camera.layers.set(cerca ? 0 : 2);
        controls.target.lerpVectors(desde, target, k);
        camera.position.lerpVectors(pos, destino, k);
        camera.near = cerca ? 0.8 : 1;
        camera.zoom =
          zoom + ((cerca ? (nombre === "Boxes" ? 19 : 9) : 1) - zoom) * k;
        camera.updateProjectionMatrix();
        controls.update();
        draw();
        if (f < 1) mov = requestAnimationFrame(anim);
      };
      mov = requestAnimationFrame(anim);
    };
    cargadorMonza().load(
      "/models/monza_2024.glb",
      (gltf) => {
        if (closed) {
          dispose(gltf.scene);
          return;
        }
        scene.add(gltf.scene);
        capasParque(gltf.scene);
        camera.layers.set(2);
        rutas = leerRutas(gltf.scene);
        setEstado("");
        resize();
      },
      undefined,
      () => {
        if (!closed) setEstado("No se pudo cargar el modelo de Monza.");
      },
    );
    resize();
    return () => {
      closed = true;
      cancelAnimationFrame(mov);
      luz.dispose();
      observer.disconnect();
      controls.dispose();
      dispose(scene);
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, []);
  return (
    <figure>
      <div className="vista-monza" aria-label="Modelo tridimensional de Monza">
        <div ref={host} style={{ width: "100%", height: "100%" }} />
        {estado && <span role="status">{estado}</span>}
      </div>
      <div className="lugares-monza">
        {["Circuito completo", "Recta de meta", "Primera chicana", "Boxes"].map(
          (x) => (
            <button
              key={x}
              aria-pressed={x === toma}
              onClick={() => {
                setToma(x);
                visitar.current(x);
              }}
            >
              {x}
            </button>
          ),
        )}
      </div>
      <figcaption>
        Arrastra para girar el circuito. Usa la rueda o dos dedos para
        acercarte.
      </figcaption>
    </figure>
  );
}
