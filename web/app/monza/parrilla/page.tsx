"use client";

import { useEffect, useState } from "react";
import { pedir, reloj } from "../../pitwall";
import "../monza.css";

type Paso = {
  piloto: string; vuelta: number; sector: number; reloj_ms: number; parcial_ms: number;
  puesto_cruce: number; gap_cruce_ms: number; compuesto: string; edad: number;
  contexto: string; carril_ms: number; estado: string;
};
type Cambio = { vuelta: number; sector: number; gana: string; pierde: string; contexto: string };
type Carrera = { cruces: Paso[]; cambios: Cambio[] };
type Fila = {
  piloto: string; puesto_4a: number | null; puesto_sim: number | null;
  vueltas_4a: number; vueltas_sim: number; brecha_4a_ms: number | null;
  brecha_sim_ms: number | null; error_brecha_ms: number | null;
};
type Datos = { observado: Carrera; simulado: Carrera; comparacion: Fila[] };
const nombres: Record<string, string> = {
  entrada_pits: "Entrada a pits", salida_pits: "Salida de pits", pista: "En pista",
  salida: "Salida", pits: "Ciclo de pits", ajuste_final: "Ajuste final",
  HARD: "Duro", MEDIUM: "Medio", SOFT: "Blando",
};
const segundos = (ms: number) => (ms / 1000).toFixed(3);
function brecha(ms: number | null, vueltas: number, puesto: number | null) {
  if (puesto === null) return "Retirado · V" + vueltas;
  if (ms === null) return "−" + (53 - vueltas) + " v.";
  return ms === 0 ? "Ganador" : "+" + segundos(ms) + " s";
}

export default function Parrilla() {
  const [datos, setDatos] = useState<Datos | null>(null);
  const [error, setError] = useState("");
  const [modo, setModo] = useState<"observado" | "simulado">("observado");
  const [linea, setLinea] = useState(66);
  useEffect(() => {
    let vigente = true;
    pedir<Datos>("parrilla").then(r => { if (vigente) setDatos(r); })
      .catch(e => { if (vigente) setError(e.message); });
    return () => { vigente = false; };
  }, []);
  const vuelta = Math.ceil(linea / 3);
  const sector = (linea - 1) % 3 + 1;
  const carrera = datos?.[modo];
  const pasos = carrera?.cruces.filter(x => x.vuelta === vuelta && x.sector === sector) ?? [];
  const cambios = carrera?.cambios.filter(x => x.vuelta === vuelta && x.sector === sector) ?? [];
  const sanciones = carrera?.cambios.filter(x => x.contexto === "ajuste_final") ?? [];
  return <>
    <header className="cabecera"><div className="cab-interior"><a className="marca" href="/"><i/><b>PitWall</b></a>
      <nav><a href="/monza">Monza 2024</a></nav></div></header>
    <main className="monza">
      <div><p className="circuito">Monza 2024 · Carrera en seco</p><h1>Reloj de parrilla</h1></div>
      {error && <p role="alert">{error}</p>}
      {!error && !datos && <p role="status">Cargando cruces de sector…</p>}
      {datos && <>
        <section><h2>Orden de paso</h2>
          <p>Elige una línea de cronometraje para ver quién llegó primero y con qué diferencia.</p>
          <label>Reloj<select value={modo} onChange={e => setModo(e.target.value as typeof modo)}>
            <option value="observado">Histórico · 4A</option><option value="simulado">Simulado · ritmo 4B</option>
          </select></label>
          <label>Vuelta {vuelta} · Sector {sector}<input type="range" min={1} max={159} value={linea}
            onChange={e => setLinea(Number(e.target.value))}/></label>
          <p><b>Cambios en este sector</b></p>
          {cambios.length ? <ul>{cambios.map(c =>
            <li key={c.gana+c.pierde}>{nombres[c.contexto]} · {c.gana} quedó por delante de {c.pierde}</li>)}</ul>
            : <p>Se conservó el orden entre los coches comparables.</p>}
          <div className="tabla"><table><thead><tr>{["Paso","Piloto","Acumulado","Brecha","Parcial","Neumático · edad","Situación"].map(x=><th key={x}>{x}</th>)}</tr></thead>
            <tbody>{pasos.map(p=><tr key={p.piloto}><td>{p.puesto_cruce}</td><th>{p.piloto}</th>
              <td>{reloj(p.reloj_ms/1000)}</td><td>+{segundos(p.gap_cruce_ms)} s</td><td>{segundos(p.parcial_ms)} s</td>
              <td>{nombres[p.compuesto]} · {p.edad} v.</td><td>{nombres[p.contexto]}{p.carril_ms ? " · "+segundos(p.carril_ms)+" s en carril" : ""}
                {p.estado === "retirado" ? " · Último cruce antes del abandono" : p.estado === "meta" ? " · Meta" : ""}</td></tr>)}</tbody>
          </table></div>
          <p>Los cambios indican inversiones entre cruces. Una maniobra concreta dentro del sector requiere telemetría adicional.</p>
        </section>
        <section><h2>Clasificación y brechas</h2>
          <p>Ambos relojes usan la salida, las paradas y el abandono de Tsunoda de 2024. La simulación usa el ritmo libre esperado desde la vuelta 2. Cada brecha toma como referencia al ganador de su carrera.</p>
          <div className="tabla"><table><thead><tr>{["Piloto","4A","Simulación","Brecha 4A","Brecha simulada","Error de brecha"].map(x=><th key={x}>{x}</th>)}</tr></thead>
          <tbody>{datos.comparacion.map(f=><tr key={f.piloto}><th>{f.piloto}</th><td>{f.puesto_4a ?? "NC"}</td><td>{f.puesto_sim ?? "NC"}</td>
            <td>{brecha(f.brecha_4a_ms,f.vueltas_4a,f.puesto_4a)}</td><td>{brecha(f.brecha_sim_ms,f.vueltas_sim,f.puesto_sim)}</td>
            <td>{f.error_brecha_ms === null ? "—" : segundos(f.error_brecha_ms)+" s"}</td></tr>)}</tbody></table></div>
          <p>Ajustes que cambiaron el orden final en el reloj seleccionado: {sanciones.map(c=>c.gana+" por delante de "+c.pierde).join(", ") || "ninguno"}.</p>
        </section>
      </>}
    </main></>;
}
