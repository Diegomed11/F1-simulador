"use client";

import { useEffect, useRef } from "react";
import type { Vuelta } from "./pitwall";

export default function Ritmo({ vueltas }: { vueltas: Vuelta[] }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const trazar = () => {
      const g = canvas.getContext("2d");
      if (!g) return;
      const { width: w, height: h } = canvas.getBoundingClientRect();
      const escala = window.devicePixelRatio || 1;
      canvas.width = Math.round(w * escala);
      canvas.height = Math.round(h * escala);
      g.setTransform(escala, 0, 0, escala, 0, 0);
      const ini = 40,
        fin = w - 14,
        alto = h - 22;
      const datos = vueltas.slice(-20);
      const tiempos = datos.map((v) => v.tiempo_s);
      const min = Math.floor((Math.min(...tiempos) - 1) / 5) * 5;
      const max = Math.ceil((Math.max(...tiempos) + 1) / 5) * 5;
      const x = (i: number) =>
        ini + ((fin - ini) * i) / Math.max(1, datos.length - 1);
      const y = (t: number) => alto - ((alto - 12) * (t - min)) / (max - min);
      g.font = "12px Barlow, sans-serif";
      for (let i = 0; i <= 3; i++) {
        const valor = min + ((max - min) * i) / 3;
        g.fillStyle = "#b5c1d9";
        g.fillText(valor.toFixed(0) + " s", 0, y(valor) + 4);
        g.strokeStyle = "#40506c";
        g.setLineDash([3, 5]);
        g.beginPath();
        g.moveTo(ini, y(valor));
        g.lineTo(fin, y(valor));
        g.stroke();
      }
      g.setLineDash([]);
      const linea = new Path2D();
      datos.forEach((v, i) =>
        i
          ? linea.lineTo(x(i), y(v.tiempo_s))
          : linea.moveTo(x(i), y(v.tiempo_s)),
      );
      const area = new Path2D(linea);
      area.lineTo(x(datos.length - 1), alto);
      area.lineTo(ini, alto);
      area.closePath();
      const relleno = g.createLinearGradient(0, 0, 0, alto);
      relleno.addColorStop(0, "rgba(149,188,255,0.34)");
      relleno.addColorStop(1, "rgba(149,188,255,0)");
      g.fillStyle = relleno;
      g.fill(area);
      g.strokeStyle = "#abd0ff";
      g.lineWidth = 2.8;
      g.stroke(linea);
      datos.forEach((v, i) => {
        g.fillStyle = v.monta_al_final ? "#ffb565" : "#b9d8ff";
        g.beginPath();
        g.arc(x(i), y(v.tiempo_s), v.monta_al_final ? 4 : 2.5, 0, 2 * Math.PI);
        g.fill();
        if (
          i === 0 ||
          i === datos.length - 1 ||
          (i % 5 === 0 && i < datos.length - 2)
        ) {
          g.fillStyle = "#c5d0e2";
          g.textAlign = "center";
          g.fillText("V" + v.numero, x(i), h - 3);
          g.textAlign = "left";
        }
      });
    };
    const observador = new ResizeObserver(trazar);
    observador.observe(canvas);
    trazar();
    return () => observador.disconnect();
  }, [vueltas]);
  return (
    <canvas
      className="grafica"
      ref={ref}
      role="img"
      aria-label="Tiempo en segundos de las últimas vueltas completadas. Valores exactos en Historial."
    />
  );
}
