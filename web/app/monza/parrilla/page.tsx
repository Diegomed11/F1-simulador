"use client";

import { useEffect, useState } from "react";
import { pedir, reloj } from "../../pitwall";
import Repeticion from "../repeticion";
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
  equipo: string; dorsal: number; cajon: number; p_por_vuelta: number; fiabilidad_por_vuelta: number;
  fallas_previas: number; vueltas_en_riesgo_previas: number;
  causa_retiro_sim: string | null; vuelta_retiro_sim: number | null;
  puesto_tasa_comun: number | null; causa_retiro_comun: string | null; vuelta_retiro_comun: number | null;
  vueltas_4a: number; vueltas_sim: number; brecha_4a_ms: number | null;
  brecha_sim_ms: number | null; error_brecha_ms: number | null;
};
type Datos = { fiabilidad: string; semilla: number; observado: Carrera; simulado: Carrera; comparacion: Fila[] };
const nombres: Record<string, string> = {
  entrada_pits: "Entrada a pits", salida_pits: "Salida de pits", pista: "En pista",
  salida: "Salida", pits: "Ciclo de pits", ajuste_final: "Ajuste final",
  HARD: "Duro", MEDIUM: "Medio", SOFT: "Blando",
};
const segundos = (ms: number) => (ms / 1000).toFixed(3);
function retiro(causa: string | null, vuelta: number | null) {
  if (!causa) return "—";
  return (causa === "averia_mecanica" ? "Avería" : "Abandono histórico") + " · V" + vuelta;
}
function brecha(ms: number | null, vueltas: number, puesto: number | null) {
  if (puesto === null) return "Retirado · " + vueltas + " v. completadas";
  if (ms === null) return "−" + (53 - vueltas) + " v.";
  return ms === 0 ? "Ganador" : "+" + segundos(ms) + " s";
}

export default function Parrilla() {
  const [datos, setDatos] = useState<Datos | null>(null);
  const [error, setError] = useState("");
  const [modo, setModo] = useState<"observado" | "simulado">("simulado");
  const [fiabilidad, setFiabilidad] = useState("coches");
  const [semilla, setSemilla] = useState("42");
  const [consulta, setConsulta] = useState({ fiabilidad: "coches", semilla: 42 });
  const aplicado = datos?.fiabilidad === consulta.fiabilidad && datos?.semilla === consulta.semilla;
  const [linea, setLinea] = useState(66);
  useEffect(() => {
    let vigente = true;
    setError("");
    const parametros = new URLSearchParams({ fiabilidad: consulta.fiabilidad, semilla: String(consulta.semilla) });
    pedir<Datos>("parrilla?" + parametros).then(r => { if (vigente) setDatos(r); })
      .catch(e => { if (vigente) setError(e.message); });
    return () => { vigente = false; };
  }, [consulta]);
  const vuelta = Math.ceil(linea / 3);
  const sector = (linea - 1) % 3 + 1;
  const carrera = datos?.[modo];
  const pasos = carrera?.cruces.filter(x => x.vuelta === vuelta && x.sector === sector) ?? [];
  const cambios = carrera?.cambios.filter(x => x.vuelta === vuelta && x.sector === sector) ?? [];
  const sanciones = carrera?.cambios.filter(x => x.contexto === "ajuste_final") ?? [];
  return <>
    <header className="cabecera"><div className="cab-interior"><a className="marca" href="/"><i/><b>PitWall</b></a>
      <nav><a href="/monza/carrera">Dirigir la carrera</a><a href="/monza">Monza 2024</a></nav></div></header>
    <main className="monza">
      <div><p className="circuito">Monza 2024 · Carrera en seco</p><h1>Reloj de parrilla</h1></div>
      <section><h2>Fiabilidad mecánica</h2>
        <form onSubmit={e => {
          e.preventDefault();
          setModo("simulado");
          setConsulta({ fiabilidad, semilla: Number(semilla) });
        }}>
          <label>Tasa de abandono<select value={fiabilidad} onChange={e => setFiabilidad(e.target.value)}>
            <option value="coches">Propia de cada coche</option>
            <option value="equipos">Comparar con la tasa de cada constructor</option>
            <option value="sin_fallas">Reproducir la carrera sin averías simuladas</option>
          </select></label>
          <label>Semilla<input type="number" min={0} max={4294967295} step={1} required value={semilla}
            onChange={e => setSemilla(e.target.value)} /></label>
          <button className="oscuro">Aplicar al reloj simulado</button>
        </form>
        <p>La tasa de cada coche combina sus averías y vueltas con ese constructor antes de Monza y el historial del equipo. Cada dorsal tiene su propio sorteo. Conserva la semilla para comparar corridas.</p>
      </section>
      {error && <p role="alert">{error}</p>}
      {!error && !aplicado && <p role="status">Cargando cruces de sector…</p>}
      {datos && aplicado && !error && <>
        <Repeticion cruces={datos[modo].cruces} inscritos={datos.comparacion}/>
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
          <p>La probabilidad de avería se aplica al inicio de cada vuelta del reloj simulado. Tsunoda conserva su retiro histórico si llega a completar V7. Las brechas se miden respecto del ganador de cada carrera.</p>
          <p>Semilla {datos.semilla} · Averías mecánicas en esta corrida: {datos.comparacion.filter(f => f.causa_retiro_sim === "averia_mecanica").length}.</p>
          <div className="tabla"><table><thead><tr>{["Piloto","Coche","4A","Simulación","Brecha 4A","Brecha simulada","Error de brecha","Fiabilidad por vuelta","Avería por vuelta","Averías / vueltas en riesgo antes de Monza","Retiro simulado"].map(x=><th key={x}>{x}</th>)}<th>Referencia de parrilla · misma semilla</th></tr></thead>
          <tbody>{datos.comparacion.map(f=><tr key={f.piloto}><th>{f.piloto}</th><td>#{f.dorsal} · {f.equipo}</td><td>{f.puesto_4a ?? "NC"}</td><td>{f.puesto_sim ?? "NC"}</td>
            <td>{brecha(f.brecha_4a_ms,f.vueltas_4a,f.puesto_4a)}</td><td>{brecha(f.brecha_sim_ms,f.vueltas_sim,f.puesto_sim)}</td>
            <td>{f.error_brecha_ms === null ? "—" : segundos(f.error_brecha_ms)+" s"}</td><td>{(100*f.fiabilidad_por_vuelta).toFixed(4)} %</td><td>{(100*f.p_por_vuelta).toFixed(4)} %</td>
            <td>{f.vueltas_en_riesgo_previas ? f.fallas_previas + " / " + f.vueltas_en_riesgo_previas : "Debut · referencia del equipo"}</td>
            <td>{retiro(f.causa_retiro_sim, f.vuelta_retiro_sim)}</td>
            <td>{f.puesto_tasa_comun !== null ? "P" + f.puesto_tasa_comun : retiro(f.causa_retiro_comun, f.vuelta_retiro_comun)}</td></tr>)}</tbody></table></div>
          <p>Ajustes que cambiaron el orden final en el reloj seleccionado: {sanciones.map(c=>c.gana+" por delante de "+c.pierde).join(", ") || "ninguno"}.</p>
        </section>
      </>}
    </main></>;
}
