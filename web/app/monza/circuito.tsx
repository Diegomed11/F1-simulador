"use client";

import { useEffect, useRef, useState } from "react";
import * as T from "three";
import { cargarMaqueta, capaMaqueta, mesa } from "./maqueta";
import {
  explorarMonza,
  destinos,
  type Destino,
  type MandoMapa,
} from "./explorar-monza";
import { cargarRutas } from "./trayectorias";
import { mapaLigero } from "./mapa-ligero";

export default function Circuito() {
  const host = useRef<HTMLDivElement>(null),
    mando = useRef<MandoMapa | null>(null);
  const [estado, setEstado] = useState("Cargando el circuito…"),
    [toma, setToma] = useState<Destino | "">("Todo Monza");
  const [zoom, setZoom] = useState(1);
  useEffect(() => {
    const panel = host.current!,
      abortar = new AbortController();
    const indicar = (z: number, d: Destino | "") => {
      setZoom(z);
      setToma(d);
    };
    let renderer: T.WebGLRenderer | undefined,
      camara: ReturnType<typeof explorarMonza> | undefined;
    let parque: T.Object3D | undefined;
    let frame = 0,
      observador: ResizeObserver | undefined;
    let sinWebGL = false;
    function ligero() {
      if (abortar.signal.aborted || sinWebGL) return;
      sinWebGL = true;
      camara?.dispose();
      camara = undefined;
      observador?.disconnect();
      renderer?.domElement.remove();
      mapaLigero(
        panel,
        abortar.signal,
        () => ({
          inscritos: [],
          porPiloto: new Map(),
          tiempo: 0,
          piloto: "",
          humedad: 0,
        }),
        () => "#fff",
        new Map(),
        mando,
        indicar,
      )
        .then(() => {
          if (!abortar.signal.aborted) setEstado("");
        })
        .catch(() => {
          if (!abortar.signal.aborted)
            setEstado("No se pudo cargar el circuito.");
        });
    }
    try {
      renderer = new T.WebGLRenderer({ antialias: true });
    } catch {
      ligero();
    }
    if (renderer) {
      const motor = renderer;
      panel.append(motor.domElement);
      motor.setPixelRatio(Math.min(devicePixelRatio, 1.75));
      motor.domElement.addEventListener(
        "webglcontextlost",
        (e) => {
          e.preventDefault();
          ligero();
        },
        { signal: abortar.signal },
      );
      const escena = new T.Scene();
      escena.background = new T.Color(mesa);
      const cam = new T.OrthographicCamera();
      cam.layers.set(capaMaqueta);
      const luz = new T.HemisphereLight(0xf0f5ff, 0x726950, 1.5);
      luz.layers.enable(capaMaqueta);
      escena.add(luz);
      const sol = new T.DirectionalLight(0xffe5bf, 2.2);
      sol.position.set(-300, 800, 400);
      sol.layers.enable(capaMaqueta);
      escena.add(sol);
      function dibujar() {
        if (abortar.signal.aborted || sinWebGL || frame) return;
        frame = requestAnimationFrame(() => {
          frame = 0;
          motor.render(escena, cam);
        });
      }
      Promise.all([cargarRutas(abortar.signal), cargarMaqueta()])
        .then(([rutas, maqueta]) => {
          if (abortar.signal.aborted || sinWebGL) {
            liberar(maqueta);
            return;
          }
          parque = maqueta;
          escena.add(parque);
          camara = explorarMonza(cam, panel, rutas, dibujar, indicar);
          mando.current = camara;
          const resize = () => {
            motor.setSize(panel.clientWidth, panel.clientHeight);
            camara?.resize();
            dibujar();
          };
          observador = new ResizeObserver(resize);
          observador.observe(panel);
          resize();
          setEstado("");
        })
        .catch(ligero);
    }
    function liberar(root: T.Object3D) {
      root.traverse((o) => {
        if (!(o instanceof T.Mesh)) return;
        o.geometry.dispose();
        for (const m of [o.material].flat()) {
          m.map?.dispose();
          m.dispose();
        }
      });
    }
    return () => {
      abortar.abort();
      observador?.disconnect();
      cancelAnimationFrame(frame);
      camara?.dispose();
      if (parque) liberar(parque);
      renderer?.dispose();
      renderer?.domElement.remove();
      mando.current = null;
    };
  }, []);
  return (
    <figure>
      <div
        className="vista-monza atlas-monza"
        aria-label="Modelo tridimensional de Monza"
      >
        <div
          ref={host}
          tabIndex={0}
          className="lienzo exploracion"
          aria-label="Explorar la pista"
          onPointerDown={(e) => e.currentTarget.focus({ preventScroll: true })}
        />
        {estado && <span role="status">{estado}</span>}
      </div>
      <div className="lugares-monza">
        {destinos
          .filter((d) => d !== "Seguir piloto")
          .map((d) => (
            <button
              key={d}
              aria-pressed={toma === d}
              onClick={() => mando.current?.enfocar(d)}
            >
              {d}
            </button>
          ))}
        <button
          onClick={() => mando.current?.ampliar(1.6)}
          disabled={zoom >= 80}
          aria-label="Acercar mapa"
        >
          +
        </button>
        <button
          onClick={() => mando.current?.ampliar(1 / 1.6)}
          disabled={zoom <= 1}
          aria-label="Alejar mapa"
        >
          −
        </button>
        <button onClick={() => mando.current?.inclinar()}>
          Cambiar inclinación
        </button>
      </div>
      <figcaption>
        Arrastra para mover el mapa. Gira con el botón derecho y acerca la vista
        con la rueda o dos dedos.
      </figcaption>
    </figure>
  );
}
