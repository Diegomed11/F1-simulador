import * as T from "three";
import type { leerRutas } from "./trayectorias";

const colores = ["#ffbd70", "#62daca", "#9cbcff"];
export function cartografiaMonza(
  host: HTMLElement,
  rutas: ReturnType<typeof leerRutas>,
) {
  const canvas = document.createElement("canvas");
  canvas.className = "cartografia";
  canvas.setAttribute("aria-hidden", "true");
  host.append(canvas);
  const ctx = canvas.getContext("2d")!;
  let visible = true;
  const marcas: [string, number, number][] = [
    ["Rettifilo", 0, 1004],
    ["Roggia", 1, 370],
    ["Lesmo", 1, 924],
    ["Ascari", 2, 281],
    ["Parabolica", 2, 1580],
  ];
  const puntoMeta = rutas.sectores[0].posicion(0).p;
  const sentido = rutas.sectores.map((via, i) => {
    const { p, direccion } = via.posicion([570, 1240, 810][i]);
    return [p, p.clone().addScaledVector(direccion, 10)];
  });
  const anclas = marcas.map(([nombre, sector, d]) => ({
    texto: "S" + (sector + 1) + "  " + nombre,
    color: colores[sector],
    zoom: 0,
    p: rutas.sectores[sector].posicion(d).p,
  }));
  anclas.push(
    {
      texto: "Entrada a boxes",
      color: "#ead6a0",
      zoom: 2.2,
      p: rutas.pits.posicion(0).p,
    },
    {
      texto: "Salida de boxes",
      color: "#ead6a0",
      zoom: 2.2,
      p: rutas.pits.posicion(rutas.pits.longitud).p,
    },
  );
  for (const [equipo, metros] of Object.entries(rutas.boxes)) {
    const equipoCorto = equipo.startsWith("Aston")
      ? "Aston Martin"
      : equipo.startsWith("Red Bull")
        ? "Red Bull"
        : equipo.startsWith("Kick")
          ? "Kick Sauber"
          : equipo.split(" ")[0];
    anclas.push({
      texto: equipoCorto,
      color: "#ead6a0",
      zoom: 21,
      p: rutas.pits.posicion(metros).p,
    });
  }
  const trazas = rutas.sectores.map((via) =>
    Array.from({ length: Math.ceil(via.longitud / 9) + 1 }, (_, idx) => {
      const { p, direccion } = via.posicion(Math.min(idx * 9, via.longitud));
      // La guía queda a un lado. El asfalto y la trazada siguen visibles.
      p.x += direccion.z * 6.7;
      p.z -= direccion.x * 6.7;
      return p;
    }),
  );
  const temp = new T.Vector3();
  function pintar(cam: T.OrthographicCamera) {
    const w = host.clientWidth,
      h = host.clientHeight;
    if (!w || !h) return;
    const dpr = Math.min(window.devicePixelRatio, 2);
    if (
      canvas.width !== Math.round(w * dpr) ||
      canvas.height !== Math.round(h * dpr)
    ) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const xy = (p: T.Vector3) => {
      temp.copy(p).project(cam);
      return [(1 + temp.x) * 0.5 * w, (1 - temp.y) * 0.5 * h];
    };
    // El eje horizontal de la cámara ortográfica mantiene su medida en metros aunque cambie la inclinación.
    const metrosPorPixel = (cam.right - cam.left) / (w * cam.zoom);
    const meta = metrosPorPixel * (w < 440 ? 49 : 69),
      potencia = 10 ** Math.floor(Math.log10(meta));
    const metros =
      [1, 2, 5, 10]
        .map((x) => x * potencia)
        .filter((x) => x <= meta)
        .at(-1) ?? potencia;
    const largo = metros / metrosPorPixel,
      izq = 10,
      yEscala = w < 620 ? 57 : Math.min(225, Math.max(138, w * 0.19)) / 2.1 + 34;
    const origen = xy(new T.Vector3()),
      norte = xy(new T.Vector3(-0.0038, 0, -1));
    const bearing =
      Math.atan2(norte[1] - origen[1], norte[0] - origen[0]) + Math.PI / 2;
    ctx.fillStyle = "rgba(17,35,38,.83)";
    ctx.beginPath();
    ctx.roundRect(izq, yEscala - 14, largo + 36, 26, 5);
    ctx.fill();
    ctx.save();
    ctx.translate(izq + 12, yEscala);
    ctx.rotate(bearing);
    ctx.fillStyle = "#f2f4d9";
    ctx.beginPath();
    ctx.moveTo(0, -8);
    ctx.lineTo(4.2, 5);
    ctx.lineTo(0, 2.8);
    ctx.lineTo(-4.2, 5);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
    const xEscala = izq + 26;
    ctx.fillStyle = "#edf1df";
    ctx.font = "600 10px Barlow,Arial,sans-serif";
    ctx.textBaseline = "middle";
    ctx.fillText(
      metros >= 1000 ? metros / 1000 + " km" : metros + " m",
      xEscala,
      yEscala - 4,
    );
    ctx.strokeStyle = "#d7dfca";
    ctx.lineWidth = 1.25;
    ctx.beginPath();
    ctx.moveTo(xEscala, yEscala + 2);
    ctx.lineTo(xEscala, yEscala + 5);
    ctx.lineTo(xEscala + largo, yEscala + 5);
    ctx.lineTo(xEscala + largo, yEscala + 2);
    ctx.stroke();
    if (!visible) return;
    // En los primeros planos el material y las marcas físicas ocupan toda la calzada.
    const opacidad = Math.max(0, Math.min(0.67, (cam.zoom - 1) * 0.7, (5 - cam.zoom) / 3.4));
    if (opacidad)
      trazas.forEach((puntos, sector) => {
        ctx.beginPath();
        puntos.forEach((p, i) => {
          const [x, y] = xy(p);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.lineJoin = "round";
        ctx.lineCap = "round";
        ctx.strokeStyle = "#163132";
        ctx.lineWidth = w < 500 ? 3 : 3.5;
        ctx.globalAlpha = opacidad * 0.78;
        ctx.stroke();
        ctx.strokeStyle = colores[sector];
        ctx.lineWidth = w < 500 ? 1.5 : 2.1;
        ctx.globalAlpha = opacidad;
        ctx.stroke();
        const [x, y] = xy(sentido[sector][0]);
        const [dx, dy] = xy(sentido[sector][1]);
        ctx.save();
        ctx.translate(x, y);
        ctx.rotate(Math.atan2(dy - y, dx - x));
        ctx.beginPath();
        ctx.moveTo(-4, -3.3);
        ctx.lineTo(1.5, 0);
        ctx.lineTo(-4, 3.3);
        ctx.strokeStyle = "#172d30";
        ctx.lineWidth = 4.5;
        ctx.stroke();
        ctx.strokeStyle = colores[sector];
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.restore();
      });
    ctx.globalAlpha = 1;
    const usados: number[][] = [[izq, yEscala - 14, largo + 36]];
    if (cam.zoom < 10) {
      const [x, y] = xy(puntoMeta);
      ctx.strokeStyle = "#172d30";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x + 1, y - 1);
      ctx.lineTo(x + 6, y - 15);
      ctx.stroke();
      for (let fila = 0; fila < 2; fila++)
        for (let col = 0; col < 4; col++) {
          ctx.fillStyle = (fila + col) % 2 === 0 ? "#f5f6ed" : "#172d30";
          ctx.fillRect(x + 6 + col * 2.6, y - 15 + fila * 2.5, 2.7, 2.6);
        }
      usados.push([x + 4, y - 15, 13]);
    }
    ctx.font = "600 12px Barlow, Arial, sans-serif";
    if (cam.zoom > 2.2 && cam.zoom < 21) {
      ctx.beginPath();
      ctx.setLineDash([4, 4]);
      ctx.strokeStyle = "rgba(255,230,166,.87)";
      ctx.lineWidth = 1.25;
      rutas.pits.puntos.forEach((p, i) => {
        const [x, y] = xy(p);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.stroke();
      ctx.setLineDash([]);
    }
    for (const { texto, color, zoom, p } of anclas) {
      if (cam.zoom < zoom) continue;
      const [x, y] = xy(p);
      if (x < 5 || x > w - 5 || y < 5 || y > h - 5) continue;
      const ancho = Math.ceil(ctx.measureText(texto).width) + 14,
        alto = 20;
      const candidatos = [
        [x + 11, y - 26],
        [x - ancho - 11, y - 26],
        [x + 11, y + 7],
        [x - ancho - 11, y + 7],
      ];
      const hueco = candidatos.find(
        ([ax, ay]) =>
          ax >= 5 &&
          ax + ancho < w - 5 &&
          ay >= 7 &&
          ay + alto < h - 12 &&
          !(ax + ancho > w - 190 && ay > h - 108) &&
          !(ax + ancho > w - 100 && ay < 56) &&
          !usados.some(
            ([bx, by, bw]) =>
              ax < bx + bw + 4 &&
              ax + ancho > bx - 4 &&
              ay < by + alto + 3 &&
              ay + alto > by - 3,
          ),
      );
      if (!hueco) continue;
      const [px, py] = hueco;
      usados.push([px, py, ancho]);
      const anclaje = px > x ? px : px + ancho;
      ctx.strokeStyle = "#e4ede5ba";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(anclaje, py + alto / 2);
      ctx.stroke();
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(x, y, 2.2, 0, 2 * Math.PI);
      ctx.fill();
      ctx.fillStyle = "rgba(16,32,37,.87)";
      ctx.beginPath();
      ctx.roundRect(px, py, ancho, alto, 4);
      ctx.fill();
      ctx.fillStyle = color;
      ctx.fillRect(px + 2, py + 4, 2, alto - 8);
      ctx.fillStyle = "#f2f5e9";
      ctx.textBaseline = "middle";
      ctx.fillText(texto, px + 7, py + alto / 2 + 0.4);
    }
  }
  return {
    pintar,
    mostrar(v: boolean) {
      visible = v;
    },
    dispose() {
      canvas.remove();
    },
  };
}
