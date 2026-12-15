import { useRef, useState } from "react";
import { Icono } from "./graficos";
import "./calculos.css";

export type Procesos = {
  semilla: number;
  generador: { a: number; c: number; m: number };
  tasa_incidentes: number;
  prob_grave: number;
  poisson: { k: number; probabilidad: number; desde: number; hasta: number }[];
  ambiente: {
    vuelta: number;
    reloj_ms: number;
    u: number;
    leves: number;
    graves: number;
    gravedad: { u: number; grave: boolean }[];
  }[];
  markov: Record<
    string,
    {
      matriz: number[][];
      pasos: {
        vuelta: number;
        reloj_ms: number;
        u: number;
        origen: number;
        destino: number;
      }[];
    }
  >;
};

const numero = (valor: number) => valor.toFixed(6);
const limite = (valor: number) =>
  valor > 0.999999 ? valor.toFixed(11) : numero(valor);
const estados = ["Operativo", "Retirado"];
const porcentaje = (p: number) => (p * 100).toFixed(4) + " %";

function Tablas({
  datos,
  piloto,
  ms,
}: {
  datos: Procesos;
  piloto: string;
  ms: number;
}) {
  const pista = datos.ambiente.filter((f) => f.reloj_ms <= ms);
  const { matriz, pasos } = datos.markov[piloto];
  const vistos = pasos.filter((f) => f.reloj_ms <= ms);
  // Cada proceso tiene su propio reloj. Un doblado no comparte vuelta con el líder.
  const [vuelta, elegir] = useState(
    () => pista.findLast((f) => f.graves || f.leves)?.vuelta ?? pista.length,
  );
  const [propia, seguir] = useState(vistos.length);
  const fila = pista[vuelta - 1];
  const paso = vistos[propia - 1];
  const cantidad = fila.leves + fila.graves;
  const { a, c, m } = datos.generador;
  const intervalo = datos.poisson[cantidad];
  const total = pista.reduce((n, f) => n + f.leves + f.graves, 0);
  return (
    <>
      <div className="formula">
        <b>Congruencial lineal</b>
        <span>X₀ = {datos.semilla}</span>
        <span>
          Xₙ₊₁ = ({a} × Xₙ + {c}) mod {m}
        </span>
        <span>U = Xₙ₊₁ / {m}</span>
      </div>
      <div className="tablas">
        <section className="conteos">
          <h3>
            <Icono nombre="poisson" /> Poisson
          </h3>
          <p>Incidentes en una vuelta del líder. λ = {datos.tasa_incidentes}</p>
          <p className="ecuacion">
            P(N = k) = e<sup>−λ</sup> λ<sup>k</sup> / k!
          </p>
          <table aria-label="Distribución de Poisson">
            <thead>
              <tr>
                <th>k</th>
                <th>P(N = k)</th>
                <th>F(k)</th>
                <th>Vueltas observadas</th>
              </tr>
            </thead>
            <tbody>
              {datos.poisson.map((f) => (
                <tr key={f.k} data-elegida={cantidad === f.k}>
                  <th scope="row">{f.k}</th>
                  <td>
                    {f.probabilidad < 0.000001
                      ? f.probabilidad.toExponential(2)
                      : numero(f.probabilidad)}
                  </td>
                  <td>{limite(f.hasta)}</td>
                  <td>
                    {pista.filter((x) => x.leves + x.graves === f.k).length}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>
            Vueltas iniciadas <b>{pista.length}</b> · Media esperada{" "}
            <b>{(pista.length * datos.tasa_incidentes).toFixed(2)}</b> ·
            Incidentes <b>{total}</b>
          </p>
          <label>
            Vuelta del líder
            <select
              value={vuelta}
              onChange={(e) => elegir(Number(e.target.value))}
            >
              {pista.map((f) => (
                <option key={f.vuelta} value={f.vuelta}>
                  {f.vuelta} · {f.leves + f.graves}{" "}
                  {f.leves + f.graves === 1 ? "incidente" : "incidentes"}
                </option>
              ))}
            </select>
          </label>
          <div className="resultado-sorteo">
            <b>
              U = {fila.u * m} / {m} ≈ {limite(fila.u)}
            </b>
            <p>
              Primer k con U &lt; F(k) → <b>{cantidad}</b>
            </p>
            <p>
              {limite(intervalo.desde)} ≤ U &lt; {limite(intervalo.hasta)}
            </p>
            {fila.gravedad.map((g, i) => (
              <p key={i}>
                Bernoulli {i + 1} · {numero(g.u)} {g.grave ? "≥" : "<"}{" "}
                {1 - datos.prob_grave} → {g.grave ? "grave" : "leve"}
              </p>
            ))}
          </div>
        </section>
        <section className="cadena">
          <h3>
            <Icono nombre="markov" /> Markov · {piloto}
          </h3>
          <p>Estado mecánico al iniciar cada vuelta del coche.</p>
          <p className="ecuacion">p = {porcentaje(matriz[0][1])} por vuelta</p>
          <table aria-label="Matriz de transición">
            <thead>
              <tr>
                <th>De / a</th>
                {estados.map((e) => (
                  <th key={e}>{e}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {matriz.map((fila, i) => (
                <tr key={i}>
                  <th scope="row">{estados[i]}</th>
                  {fila.map((p, j) => (
                    <td
                      key={j}
                      data-elegida={paso?.origen === i && paso.destino === j}
                    >
                      {porcentaje(p)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p>
            Cada fila suma 100 %. El retiro por avería es absorbente. Un choque
            interrumpe la cadena sin sumar una avería.
          </p>
          <p>
            Sin choques, la probabilidad de seguir operativo tras{" "}
            {vistos.length} pasos es{" "}
            <b>
              (1 − p)<sup>{vistos.length}</sup> ={" "}
              {porcentaje(matriz[0][0] ** vistos.length)}
            </b>
            .
          </p>
          {paso ? (
            <>
              <p>Transiciones observadas de {piloto}</p>
              <ol className="pasos-cadena" aria-label="Historial mecánico">
                {vistos.map((f) => (
                  <li key={f.vuelta}>
                    <button
                      type="button"
                      aria-label={
                        "Vuelta " +
                        f.vuelta +
                        " de " +
                        piloto +
                        ", " +
                        estados[f.destino]
                      }
                      aria-pressed={propia === f.vuelta}
                      onClick={() => seguir(f.vuelta)}
                      data-retiro={f.destino === 1}
                    >
                      {f.vuelta}
                    </button>
                  </li>
                ))}
              </ol>
              <div className="resultado-sorteo">
                <b>
                  V{paso.vuelta} · {estados[paso.origen]} →{" "}
                  {estados[paso.destino]}
                </b>
                <p>
                  U ≈ {limite(paso.u)} {paso.destino === 1 ? "≥" : "<"} 1 − p ={" "}
                  {numero(matriz[0][0])}
                </p>
                <p>
                  {paso.destino === 1
                    ? "El coche se retira por avería."
                    : "El coche sigue operativo."}
                </p>
              </div>
            </>
          ) : (
            <p>El coche salió antes del primer sorteo mecánico.</p>
          )}
        </section>
      </div>
    </>
  );
}

export function Calculos({
  datos,
  piloto,
  ms,
  pausar,
}: {
  datos: Procesos | null;
  piloto: string;
  ms: number;
  pausar: () => void;
}) {
  const dialogo = useRef<HTMLDialogElement>(null);
  const [abierto, mostrar] = useState(false);
  return (
    <>
      <button
        type="button"
        className="ver-calculos"
        disabled={!datos}
        title={
          datos
            ? "Pausar y consultar las tablas"
            : "Inicia la carrera para consultar los sorteos"
        }
        onClick={() => {
          pausar();
          mostrar(true);
          dialogo.current?.showModal();
        }}
      >
        <svg
          aria-hidden="true"
          width="19"
          height="19"
          viewBox="0 0 20 20"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
        >
          <rect x="2" y="3" width="16" height="14" rx="2" />
          <path d="M2 8h16M2 12h16M8 8v9" />
        </svg>
        Ver cálculos
      </button>
      <dialog
        className="calculos"
        ref={dialogo}
        aria-labelledby="titulo-calculos"
        onClose={() => mostrar(false)}
      >
        <header>
          <h2 id="titulo-calculos">Cálculos de la carrera</h2>
          <button type="button" onClick={() => dialogo.current?.close()}>
            Cerrar
          </button>
        </header>
        {abierto && datos && <Tablas datos={datos} piloto={piloto} ms={ms} />}
      </dialog>
    </>
  );
}
