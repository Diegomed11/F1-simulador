"use client";

import { useEffect, useState } from "react";
import { pedir, reloj } from "../../../pitwall";
import Repeticion from "../../../monza/repeticion";
import type { Cruce, Inscrito } from "../../../monza/trayectorias";
import "../../../monza/monza.css";

type Orden = { vuelta: number; compuesto: string; piloto?: string };
type Plan = { ordenes: Orden[]; adaptar_lluvia: boolean };
type Config = {
  piloto: string;
  ambito: string;
  semilla: number;
  clima: string;
  tasa_incidentes: number;
  desde: number;
  a: Plan;
  b: Plan;
};
type Resultado = {
  puesto: number | null;
  puesto_real: number | null;
  vueltas: number;
  pista_ms: number;
  causa_retiro: string | null;
  vuelta_retiro: number | null;
};
type Decision = {
  piloto: string;
  vuelta: number;
  reloj_ms: number;
  superficie: string;
  compuesto: string;
  edad: number;
  juego: number;
  delante: string | null;
  gap_s: number | null;
  seguir_s: number;
  parar_s: number;
  horizonte: number;
  motivo: string;
  montar: string | null;
  cola_prevista_s: number;
  trafico_previsto_s: number;
  neutralizada: boolean;
  riesgo_por_vuelta: number;
  puesto_en_linea: number;
  alternativa: string | null;
};
type Carrera = {
  incidentes_graves?:{piloto:string;reloj_ms:number}[];
  inscritos: Inscrito[];
  cruces: Cruce[];
  resultado: Record<string, Resultado>;
  decisiones: Decision[];
  cambios: {
    gana: string;
    pierde: string;
    vuelta: number;
    sector: number;
    contexto: string;
  }[];
  duelos: {
    piloto: string;
    rival: string;
    pasa: boolean;
    vuelta: number;
    sector: number;
  }[];
  seleccion: string[];
  semilla: number;
  ambiente: {
    vuelta: number;
    superficie: string;
    leves: number;
    graves: number;
  }[];
};
type Desglose = {
  p_ganar: number;
  p_mejorar: number;
  puestos_medios: number;
  distribucion: Record<string, Record<string, number>>;
};
type Comparacion = {
  repeticiones: number;
  politicas: Record<"A" | "B", Desglose>;
  pares: Record<string, number>;
  corte_ms: number;
};
type Explica = {
  observado: Decision;
  compatibles: string[];
  compatible: boolean;
  turtle: string;
};
const inicial: Config = {
  piloto: "LEC",
  ambito: "piloto",
  semilla: 42,
  clima: "seco",
  tasa_incidentes: 0.08,
  desde: 1,
  a: { ordenes: [{ vuelta: 15, compuesto: "HARD" }], adaptar_lluvia: true },
  b: {
    ordenes: [
      { vuelta: 16, compuesto: "HARD" },
      { vuelta: 38, compuesto: "HARD" },
    ],
    adaptar_lluvia: true,
  },
};
const gomas: Record<string, string> = {
  SOFT: "Blando",
  MEDIUM: "Medio",
  HARD: "Duro",
  INTERMEDIATE: "Intermedio",
};
const puesto = (n: number | null) => (n === null ? "NC" : "P" + n);
const porcentaje = (p: number) => (100 * p).toFixed(1) + " %";

function Editor({
  letra,
  plan,
  cambiar,
  equipo,
}: {
  letra: string;
  plan: Plan;
  cambiar: (p: Plan) => void;
  equipo: Inscrito[];
}) {
  function editar(i: number, campo: Partial<Orden>) {
    cambiar({
      ...plan,
      ordenes: plan.ordenes.map((o, j) => (j === i ? { ...o, ...campo } : o)),
    });
  }
  return (
    <fieldset className="plan">
      <legend>Plan {letra}</legend>
      {plan.ordenes.map((o, i) => (
        <div className="orden" key={i}>
          <label>
            Vuelta
            <input
              aria-label={`Plan ${letra}, vuelta de parada ${i + 1}`}
              type="number"
              min={1}
              max={52}
              required
              value={o.vuelta || ""}
              onChange={(e) => editar(i, { vuelta: +e.target.value })}
            />
          </label>
          <label>
            Montar
            <select
              value={o.compuesto}
              onChange={(e) => editar(i, { compuesto: e.target.value })}
            >
              {Object.entries(gomas).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          {equipo.length > 1 && (
            <label>
              Orden para
              <select
                value={o.piloto ?? ""}
                onChange={(e) =>
                  editar(i, { piloto: e.target.value || undefined })
                }
              >
                <option value="">Ambos coches</option>
                {equipo.map((p) => (
                  <option key={p.piloto}>{p.piloto}</option>
                ))}
              </select>
            </label>
          )}
          <button
            type="button"
            aria-label={`Quitar parada ${i + 1} del plan ${letra}`}
            onClick={() =>
              cambiar({
                ...plan,
                ordenes: plan.ordenes.filter((_, j) => j !== i),
              })
            }
          >
            ×
          </button>
        </div>
      ))}
      <button
        type="button"
        onClick={() =>
          cambiar({
            ...plan,
            ordenes: [
              ...plan.ordenes,
              {
                vuelta: Math.min(52, (plan.ordenes.at(-1)?.vuelta ?? 0) + 15),
                compuesto: "HARD",
              },
            ],
          })
        }
      >
        Añadir parada
      </button>
      <label className="en-linea">
        <input
          type="checkbox"
          checked={plan.adaptar_lluvia}
          onChange={(e) =>
            cambiar({ ...plan, adaptar_lluvia: e.target.checked })
          }
        />
        Adaptar el neumático al clima
      </label>
    </fieldset>
  );
}

export default function MuroMonza() {
  const [config, setConfig] = useState(inicial),
    [aplicada, setAplicada] = useState(inicial);
  const [politica, setPolitica] = useState<"A" | "B">("A"),
    [activa, setActiva] = useState<"A" | "B">("A");
  const [datos, setDatos] = useState<Carrera | null>(null),
    [error, setError] = useState(""),
    [ocupado, setOcupado] = useState(false);
  const [mc, setMc] = useState<Comparacion | null>(null),
    [reps, setReps] = useState(24),
    [objetivo, setObjetivo] = useState<"p_ganar" | "p_mejorar">("p_ganar");
  const [vuelta, setVuelta] = useState(15),
    [consulta, setConsulta] = useState("LEC"),
    [exp, setExp] = useState<Explica | null>(null),
    [falloGrafo, setFalloGrafo] = useState("");
  useEffect(() => {
    let actual = true;
    pedir<Carrera>("gran-premio", inicial)
      .then((r) => {
        if (actual) setDatos(r);
      })
      .catch((e) => {
        if (actual) setError(e.message);
      });
    return () => {
      actual = false;
    };
  }, []);
  useEffect(() => {
    if (!datos) return;
    let actual = true;
    setExp(null);
    setFalloGrafo("");
    if (
      !datos.decisiones.some(
        (d) => d.piloto === consulta && d.vuelta === vuelta,
      )
    ) {
      setFalloGrafo("El coche ya había terminado al abrir esta vuelta.");
      return;
    }
    pedir<Explica>("decision-monza", {
      ...aplicada,
      politica: activa,
      consultar_piloto: consulta,
      vuelta,
    })
      .then((r) => {
        if (actual) setExp(r);
      })
      .catch((e) => {
        if (actual) setFalloGrafo(e.message);
      });
    return () => {
      actual = false;
    };
  }, [datos, aplicada, activa, vuelta, consulta]);
  const todos = datos?.inscritos ?? [],
    escuderia = todos.find((f) => f.piloto === config.piloto)?.equipo;
  const elegidos = todos.filter(
    (f) =>
      f.piloto === config.piloto ||
      (config.ambito === "equipo" && f.equipo === escuderia),
  );
  const campo = <K extends keyof Config>(k: K, v: Config[K]) =>
    setConfig((c) => ({ ...c, [k]: v }));
  function cambiarSeleccion(k: "ambito" | "piloto", v: string) {
    const limpiar = (p: Plan) => ({
      ...p,
      ordenes: p.ordenes.filter((o) => !o.piloto),
    });
    setConfig((c) => ({ ...c, [k]: v, a: limpiar(c.a), b: limpiar(c.b) }));
  }
  async function ejecutar(comparar: boolean) {
    setOcupado(true);
    setError("");
    try {
      if (
        !comparar ||
        !datos ||
        JSON.stringify(config) !== JSON.stringify(aplicada) ||
        politica !== activa
      ) {
        const corrida = await pedir<Carrera>("gran-premio", {
          ...config,
          politica,
        });
        setDatos(corrida);
        setAplicada(config);
        setActiva(politica);
        setConsulta(config.piloto);
      }
      setMc(null);
      if (comparar)
        setMc(
          await pedir<Comparacion>("estrategias-monza", {
            ...config,
            repeticiones: reps,
          }),
        );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setOcupado(false);
    }
  }
  const d = exp?.observado;
  return (
    <>
      <header className="cabecera">
        <div className="cab-interior">
          <a href="/" className="marca">
            <i />
            <b>F! simulador</b>
          </a>
          <nav>
            <a href="#estrategias">Estrategia</a>
            <a href="/archivo/laboratorio">Laboratorio</a>
            <a href="/">Carrera en directo</a>
            <a href="/archivo/monza">Circuito</a>
          </nav>
        </div>
      </header>
      <main className="monza gran-premio">
        <div>
          <p className="circuito">FORMULA 1 · GRAN PREMIO DE ITALIA 2024</p>
          <h1>
            Estrategias de Monza
            <span className="bandera-italia" aria-label="Italia" />
          </h1>
        </div>
        {error && <p role="alert">{error}</p>}
        {!datos && !error && (
          <div className="cargando-monza" role="status">
            Preparando la parrilla de Monza…
          </div>
        )}
        {datos && (
          <Repeticion
            key={aplicada.piloto + "-" + activa}
            cruces={datos.cruces}
            inscritos={datos.inscritos}
            pilotoInicial={aplicada.piloto}
            ambiente={datos.ambiente}
            incidencias={datos.resultado}
            impactos={datos.incidentes_graves}
          />
        )}
        <section id="estrategias">
          <h2>Dirigir la carrera</h2>
          <form
            className="estrategias"
            onSubmit={(e) => {
              e.preventDefault();
              const boton = (e.nativeEvent as SubmitEvent)
                .submitter as HTMLButtonElement;
              void ejecutar(boton.value === "comparar");
            }}
          >
            <fieldset disabled={ocupado || !datos} className="sin-borde">
              <div className="mandos">
                <label>
                  Piloto
                  <select
                    value={config.piloto}
                    onChange={(e) => cambiarSeleccion("piloto", e.target.value)}
                  >
                    {todos.map((f) => (
                      <option key={f.piloto} value={f.piloto}>
                        {f.piloto} · #{f.dorsal}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Dirigir
                  <select
                    aria-label="Dirigir"
                    value={config.ambito}
                    onChange={(e) => cambiarSeleccion("ambito", e.target.value)}
                  >
                    <option value="piloto">Un piloto</option>
                    <option value="equipo">Los dos coches del equipo</option>
                  </select>
                </label>
                <label>
                  Superficie
                  <select
                    value={config.clima}
                    onChange={(e) => campo("clima", e.target.value)}
                  >
                    <option value="seco">Seco</option>
                    <option value="variable">Húmedo con transiciones</option>
                  </select>
                </label>
                <label>
                  Semilla
                  <input
                    type="number"
                    required
                    min={0}
                    max={4294967295}
                    value={config.semilla}
                    onChange={(e) => campo("semilla", +e.target.value)}
                  />
                </label>
                <label>
                  Incidentes por vuelta del líder
                  <input
                    type="number"
                    min={0}
                    max={2}
                    step=".01"
                    value={config.tasa_incidentes}
                    onChange={(e) => campo("tasa_incidentes", +e.target.value)}
                  />
                </label>
              </div>
              <div className="planes">
                <Editor
                  letra="A"
                  plan={config.a}
                  cambiar={(p) => campo("a", p)}
                  equipo={elegidos}
                />
                <Editor
                  letra="B"
                  plan={config.b}
                  cambiar={(p) => campo("b", p)}
                  equipo={elegidos}
                />
              </div>
              <div className="mandos">
                <label>
                  Ramificar en vuelta
                  <input
                    type="number"
                    required
                    min={1}
                    max={53}
                    value={config.desde}
                    onChange={(e) => campo("desde", +e.target.value)}
                  />
                </label>
                <label>
                  Plan a reproducir
                  <select
                    value={politica}
                    onChange={(e) => setPolitica(e.target.value as "A" | "B")}
                  >
                    <option>A</option>
                    <option>B</option>
                  </select>
                </label>
                <label>
                  Futuros emparejados
                  <input
                    type="number"
                    required
                    min={2}
                    max={128}
                    value={reps}
                    onChange={(e) => setReps(+e.target.value)}
                  />
                </label>
                <button className="oscuro" value="correr">
                  Correr el plan
                </button>
                <button value="comparar">Comparar A y B</button>
              </div>
              <p>
                El plan A fija lo ocurrido hasta la vuelta de decisión. Desde
                ese instante puedes cambiar las órdenes en B y comparar ambos
                planes con los mismos sorteos de clima, ritmo, incidentes y
                fiabilidad.
              </p>
            </fieldset>
          </form>
          {ocupado && <p role="status">Simulando la parrilla…</p>}
        </section>
        {mc && (
          <section>
            <h2>Comparación de estrategias</h2>
            <label>
              Objetivo
              <select
                value={objetivo}
                onChange={(e) => setObjetivo(e.target.value as typeof objetivo)}
              >
                <option value="p_ganar">Ganar la carrera</option>
                <option value="p_mejorar">Mejorar el puesto real</option>
              </select>
            </label>
            <p>
              {mc.politicas.A[objetivo] === mc.politicas.B[objetivo]
                ? "Empate en esta muestra"
                : "Mejor frecuencia observada con el plan " +
                  (mc.politicas.A[objetivo] > mc.politicas.B[objetivo]
                    ? "A"
                    : "B")}{" "}
              · {mc.repeticiones} futuros.
            </p>
            <div className="tabla">
              <table>
                <thead>
                  <tr>
                    <th>Plan</th>
                    <th>Victoria</th>
                    <th>Mejora frente a 2024</th>
                    <th>Suma media de puestos</th>
                  </tr>
                </thead>
                <tbody>
                  {(["A", "B"] as const).map((l) => (
                    <tr key={l}>
                      <th>{l}</th>
                      <td>{porcentaje(mc.politicas[l].p_ganar)}</td>
                      <td>{porcentaje(mc.politicas[l].p_mejorar)}</td>
                      <td>{mc.politicas[l].puestos_medios.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p>
              Por suma de puestos, A gana {mc.pares.A ?? 0} pares, B gana{" "}
              {mc.pares.B ?? 0} y empatan {mc.pares.empate ?? 0}. NC cuenta como
              puesto 21.
            </p>
            <details>
              <summary>Distribución de puestos por coche</summary>
              {(["A", "B"] as const).map((l) =>
                Object.entries(mc.politicas[l].distribucion).map(
                  ([p, dist]) => (
                    <p key={l + p}>
                      Plan {l} · {p} ·{" "}
                      {Object.entries(dist)
                        .map(([pos, n]) => pos + " (" + n + ")")
                        .join(", ")}
                    </p>
                  ),
                ),
              )}
            </details>
          </section>
        )}
        {datos && (
          <>
            <section>
              <h2>Clasificación de la corrida</h2>
              <p>
                Plan {activa} · Semilla {datos.semilla} ·{" "}
                {datos.duelos.filter((x) => x.pasa).length} inversiones en
                duelos modelados.
              </p>
              <div className="tabla">
                <table>
                  <thead>
                    <tr>
                      {[
                        "Piloto",
                        "Puesto",
                        "Monza 2024",
                        "Vueltas",
                        "Reloj de pista",
                        "Estado",
                      ].map((x) => (
                        <th key={x}>{x}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(datos.resultado)
                      .sort(
                        ([, a], [, b]) =>
                          (a.puesto ?? 21) - (b.puesto ?? 21) ||
                          b.vueltas - a.vueltas,
                      )
                      .map(([p, r]) => (
                        <tr key={p}>
                          <th>{p}</th>
                          <td>{puesto(r.puesto)}</td>
                          <td>{puesto(r.puesto_real)}</td>
                          <td>{r.vueltas}</td>
                          <td>{reloj(r.pista_ms / 1000)}</td>
                          <td>
                            {r.causa_retiro === "averia_mecanica"
                              ? "Avería"
                              : r.causa_retiro === "accidente"
                                ? "Accidente"
                                : "Meta"}
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </section>
            <section>
              <h2>Decisión por vuelta</h2>
              <div className="mandos">
                <label>
                  Consultar coche
                  <select
                    value={consulta}
                    onChange={(e) => setConsulta(e.target.value)}
                  >
                    {todos.map((f) => (
                      <option key={f.piloto}>{f.piloto}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Vuelta de decisión
                  <input
                    type="number"
                    min={1}
                    max={53}
                    value={vuelta}
                    onChange={(e) => setVuelta(+e.target.value)}
                  />
                </label>
              </div>
              {falloGrafo && <p role="status">{falloGrafo}</p>}
              {exp && d && (
                <>
                  <p>
                    <b>{d.motivo}</b> ·{" "}
                    {d.montar ? "Montar " + gomas[d.montar] : "Seguir en pista"}{" "}
                    · {reloj(d.reloj_ms / 1000)}
                  </p>
                  <p>
                    P{d.puesto_en_linea} al pasar por la línea, con{" "}
                    {(100 * d.riesgo_por_vuelta).toFixed(4)} % de riesgo
                    mecánico por vuelta. Juego {d.juego},{" "}
                    {gomas[d.compuesto].toLowerCase()} de {d.edad} vueltas.
                    Pista {d.superficie}
                    {d.neutralizada ? " bajo neutralización" : ""}.{" "}
                    {d.delante
                      ? d.delante + " por delante a " + d.gap_s + " s."
                      : "Primer coche en cruzar esta línea."}
                  </p>
                  <p>
                    Según la ontología, la pista admite{" "}
                    {exp.compatibles
                      .map((k) => gomas[k].toLowerCase())
                      .join(", ")}
                    .{" "}
                    {d.horizonte > 0 && (
                      <>
                        Quedan {d.horizonte} vueltas. Con la superficie actual,
                        seguir cuesta {d.seguir_s.toFixed(2)} s hasta meta y
                        montar {gomas[d.alternativa!].toLowerCase()} cuesta{" "}
                        {d.parar_s.toFixed(2)} s. Cola prevista{" "}
                        {d.cola_prevista_s} s y recargo por tráfico{" "}
                        {d.trafico_previsto_s} s.
                      </>
                    )}
                  </p>
                  <details>
                    <summary>Ver grafo RDF de esta decisión</summary>
                    <pre className="grafo">{exp.turtle}</pre>
                  </details>
                </>
              )}
              <details>
                <summary>Incidentes y cambios de puesto en V{vuelta}</summary>
                {datos.ambiente
                  .filter((e) => e.vuelta === vuelta)
                  .map((e) => (
                    <p key={e.vuelta}>
                      Al abrir el líder esta vuelta hubo {e.leves} incidentes
                      leves y {e.graves} graves.
                    </p>
                  ))}
                <ul>
                  {datos.cambios
                    .filter((e) => e.vuelta === vuelta)
                    .map((e) => (
                      <li key={e.sector + e.gana + e.pierde}>
                        S{e.sector} · {e.gana} quedó delante de {e.pierde} ·{" "}
                        {e.contexto === "pits"
                          ? "ciclo de pits"
                          : e.contexto === "salida"
                            ? "salida"
                            : "en pista"}
                        .
                      </li>
                    ))}
                  {Object.entries(datos.resultado)
                    .filter(([, r]) => r.vuelta_retiro === vuelta)
                    .map(([p, r]) => (
                      <li key={p}>
                        {p} abandonó por{" "}
                        {r.causa_retiro === "accidente"
                          ? "accidente"
                          : "avería mecánica"}
                        .
                      </li>
                    ))}
                </ul>
              </details>
            </section>
          </>
        )}
      </main>
    </>
  );
}
