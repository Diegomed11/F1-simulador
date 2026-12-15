"use client";

import { useEffect, useState } from "react";
import { numero, pedir, reloj } from "../../pitwall";
import Circuito from "../../monza/circuito";
import "../../monza/monza.css";

type Vuelta = { numero: number; sectores: (number | null)[]; tiempo: number; compuesto: string; carril: number | null };
type Resultado = { una: number[][]; dos: number[][]; delta: number; coste_boxes: number;
  observadas: { LEC: Vuelta[]; PIA: Vuelta[] }; error_vuelta: { LEC: number; PIA: number } };
const historico = { una: 15, primera: 16, segunda: 38 };
const formato = (n: number | null) => n === null ? "Sin registro" : numero(n, 3);

export default function Monza() {
  const [plan, setPlan] = useState(historico);
  const [solicitud, setSolicitud] = useState(historico);
  const [datos, setDatos] = useState<Resultado | null>(null);
  const [error, setError] = useState("");
  const [vuelta, setVuelta] = useState(30);
  useEffect(() => {
    let vigente = true;
    setDatos(null);
    setError("");
    pedir<Resultado>("monza", solicitud).then(r => { if (vigente) setDatos(r); })
      .catch(e => { if (vigente) setError(e.message); });
    return () => { vigente = false; };
  }, [solicitud]);
  const vueltaIdx = vuelta - 1;
  return <>
    <header className="cabecera"><div className="cab-interior"><a className="marca" href="/"><i /><b>F1 simulador</b></a>
      <nav><a href="/monza/carrera">Dirigir la carrera</a><a href="/archivo/monza/estrategias">Estrategias</a><a href="/archivo/laboratorio">Laboratorio</a></nav></div></header>
    <main className="monza">
      <div><p className="circuito">GP de Italia · 1 septiembre 2024</p><h1>Monza 2024</h1></div>
      <Circuito />
      <section><h2>La carrera real</h2>
        <p>53 vueltas. Leclerc ganó en 1:14:40.727. Piastri llegó 2.664 s después.</p>
        <div className="tabla"><table><thead><tr><th>Piloto</th><th>Tandas</th><th>Parada al final de vuelta</th><th>Tiempo en el carril</th></tr></thead>
        <tbody><tr><th>Leclerc</th><td>Medio → Duro</td><td>15</td><td>24.551 s</td></tr>
        <tr><th>Piastri</th><td>Medio → Duro → Duro</td><td>16 y 38</td><td>23.793 y 24.670 s</td></tr></tbody></table></div>
      </section>
      <section><h2>Una parada frente a dos</h2><p>Ambos planes comienzan con medios y montan duros nuevos en cada parada. El cálculo usa el mismo ritmo de coche para ambos.</p>
      <form onSubmit={e => { e.preventDefault(); setSolicitud({ ...plan }); }}>
        {([["una","Plan A · única parada"],["primera","Plan B · primera parada"],["segunda","Plan B · segunda parada"]] as const).map(([k,label]) =>
          <label key={k}>{label}<input required type="number" min={k==="segunda"?plan.primera+1:1} max={k==="primera"?51:52}
          value={Number.isNaN(plan[k])?"":plan[k]} onChange={e=>setPlan({...plan,[k]:e.target.valueAsNumber})}/></label>)}
        <button className="oscuro">Comparar estrategias</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {!datos && !error && <p role="status">Calculando…</p>}
      {datos && <div className="resultado" role="status"><div><b>Diferencia estimada A − B</b><h2>{formato(datos.delta)} s</h2>
      <p>{datos.delta < 0 ? "Ventaja de una parada" : datos.delta > 0 ? "Ventaja de dos paradas" : "Empate"}</p></div>
      <div><b>Tiempo estimado · 53 vueltas</b><p>A ({solicitud.una}) · {reloj(datos.una.flat().reduce((a,b)=>a+b,0))}<br/>
      B ({solicitud.primera}, {solicitud.segunda}) · {reloj(datos.dos.flat().reduce((a,b)=>a+b,0))}</p></div></div>}
      </section>
      {datos && <section><h2>Parciales por vuelta</h2>
        <label>Vuelta {vuelta} de 53<input type="range" min="1" max="53" value={vuelta} onChange={e=>setVuelta(+e.target.value)} /></label>
        <div className="tabla"><table><thead><tr>{["Registro","Neumático","S1 (s)","S2 (s)","S3 (s)","Vuelta (s)"].map(x=><th key={x}>{x}</th>)}</tr></thead>
        <tbody>{(["LEC","PIA"] as const).map(id => {const v=datos.observadas[id][vueltaIdx]; return <tr key={id}><th>{id} · real</th><td>{v.compuesto}</td>
          {v.sectores.map((s,i)=><td key={i}>{formato(s)}</td>)}<td>{formato(v.tiempo)}</td></tr>;})}
        {(["una","dos"] as const).map(k=>{const s=datos[k][vueltaIdx];return <tr key={k}><th>{k==="una"?"A":"B"} · estimado</th><td>{vuelta <= (k==="una"?solicitud.una:solicitud.primera)?"Medio":"Duro"}</td>
        {s.map((v,i)=><td key={i}>{formato(v)}</td>)}<td>{formato(s.reduce((a,b)=>a+b,0))}</td></tr>;})}</tbody></table></div>
        <p>Modelo ajustado con Sainz y Norris. Pérdida neta estimada por parada: {formato(datos.coste_boxes)} s. Error absoluto medio por vuelta con las estrategias históricas: Leclerc {formato(datos.error_vuelta.LEC)} s y Piastri {formato(datos.error_vuelta.PIA)} s. El tráfico, los adelantamientos y las neutralizaciones quedan fuera del cálculo.</p>
      </section>}
      <footer><a href="https://www.formula1.com/en/results/2024/races/1244/italy/race-result">Clasificación oficial</a> · <a href="https://www.formula1.com/en/results/2024/races/1244/italy/pit-stop-summary">Paradas oficiales</a> · <a href="https://api.openf1.org/v1/laps?session_key=9590&driver_number=16">Cronometraje de OpenF1</a></footer>
    </main></>;
}
