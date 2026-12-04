"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

export default function Circuito() {
  const host = useRef<HTMLDivElement>(null);
  const [estado, setEstado] = useState("Cargando el circuito…");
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
    scene.background = new THREE.Color(0xe9efe8);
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
    controls.maxZoom = 12;
    const draw = () => renderer.render(scene, camera);
    controls.addEventListener("change", draw);
    const resize = () => {
      const { clientWidth: w, clientHeight: h } = panel;
      const height = Math.max(1700, 3700 * h / w);
      camera.left = -height * w / h / 2;
      camera.right = -camera.left;
      camera.top = height / 2;
      camera.bottom = -camera.top;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
      draw();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(panel);
    let closed = false;
    function dispose(root: THREE.Object3D) {
      root.traverse(obj => {
        if (obj instanceof THREE.Mesh) {
          obj.geometry.dispose();
          for (const m of [obj.material].flat()) m.dispose();
        }
      });
    }
    new GLTFLoader().load("/models/monza_2024.glb", gltf => {
      if (closed) { dispose(gltf.scene); return; }
      scene.add(gltf.scene);
      setEstado("");
      resize();
    }, undefined, () => { if (!closed) setEstado("No se pudo cargar el modelo de Monza."); });
    resize();
    return () => {
      closed = true;
      observer.disconnect();
      controls.dispose();
      dispose(scene);
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, []);
  return <figure><div className="vista-monza" aria-label="Modelo tridimensional de Monza">
    <div ref={host} style={{ width: "100%", height: "100%" }} />
    {estado && <span role="status">{estado}</span>}</div>
    <figcaption>Trayectoria de Leclerc, vuelta 30. Arrastra para girar y usa el zoom para inspeccionar los pits.</figcaption>
  </figure>;
}
