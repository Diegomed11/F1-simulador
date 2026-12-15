"use client";

import { useEffect, useRef, useState } from "react";
import {
  Compuesto,
  Pista,
  Carrera,
  Resultado,
  Telemetria,
  neumatico,
  numero,
  pedir,
  pista,
  reloj,
} from "../../pitwall";
import Ritmo from "../../ritmo";

type Opciones = {
  parada_a: number;
  parada_b: number;
  repeticiones: number;
  semilla_mc: number;
};
const inicial: Carrera = {
  vueltas: 30,
  semilla: 42,
  tasa_incidentes: 0.15,
  pista_inicial: "seca",
  compuesto_inicial: "seco",
  decisiones: [],
};
const base: Opciones = {
  parada_a: 18,
  parada_b: 20,
  repeticiones: 5000,
  semilla_mc: 2026,
};

export default function Muro() {
  const [sesion, setSesion] = useState<Telemetria | null>(null);
  const [espera, setEspera] = useState("inicio");
  const [error, setError] = useState("");
  const [montar, setMontar] = useState<Compuesto>("intermedio");
  const [config, setConfig] = useState(inicial);
  const [opciones, setOpciones] = useState(base);
  const [resultado, setResultado] = useState<Resultado | null>(null);
  const modal = useRef<HTMLDialogElement>(null);
  const bloqueo = useRef(false);

  function actualizar(datos: Telemetria) {
    setSesion(datos);
    setResultado(null);
    try {
      sessionStorage.setItem(
        "pitwall.carrera.v1",
        JSON.stringify(datos.carrera),
      );
    } catch {
      /* La carrera también funciona si el navegador desactiva el almacenamiento. */
    }
    const desde = datos.estado?.vuelta ?? datos.carrera.vueltas;
    setOpciones((prev) => ({
      ...prev,
      parada_a: desde,
      parada_b: Math.min(desde + 2, datos.carrera.vueltas),
    }));
  }
  async function ejecutar(accion: string, llamada: () => Promise<void>) {
    if (bloqueo.current) return;
    bloqueo.current = true;
    setEspera(accion);
    setError("");
    try {
      await llamada();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "No se pudo completar la operación.",
      );
    } finally {
      bloqueo.current = false;
      setEspera("");
    }
  }
  const referencia = () =>
    ejecutar("inicio", async () => {
      actualizar(await pedir<Telemetria>("referencia"));
      modal.current?.close();
    });
  const retomar = () =>
    ejecutar("inicio", async () => {
      let guardada: unknown;
      try {
        guardada = JSON.parse(
          sessionStorage.getItem("pitwall.carrera.v1") ?? "null",
        );
      } catch {
        guardada = null;
      }
      actualizar(
        guardada
          ? await pedir<Telemetria>("carreras", guardada)
          : await pedir<Telemetria>("referencia"),
      );
    });
  useEffect(() => { void retomar(); }, []);
  const crear = () =>
    ejecutar("crear", async () => {
      actualizar(await pedir<Telemetria>("carreras", config));
      modal.current?.close();
    });
  const avanzar = (compuesto: Compuesto | null) =>
    ejecutar("avanzar", async () => {
      actualizar(
        await pedir<Telemetria>("vueltas", {
          carrera: sesion!.carrera,
          montar: compuesto,
        }),
      );
    });
  const comparar = () =>
    ejecutar("comparar", async () => {
      setResultado(
        await pedir<Resultado>("comparaciones", {
          carrera: sesion!.carrera,
          ...opciones,
        }),
      );
    });

  const ocupado = espera !== "";
  const estado = sesion?.estado;
  const historial = sesion?.historial ?? [];
  const ultima = historial.at(-1);
  const vuelta = estado?.vuelta ?? sesion?.carrera.vueltas;
  const comparaActiva = !!estado && !ocupado;
  const porcentaje = (p: number) => numero(100 * p, 2) + " %";
  return (
    <>
      <header className="cabecera">
        <div className="cab-interior">
          <a
            className="marca"
            href="#carrera"
            aria-label="F! simulador, muro de boxes"
          >
            <i aria-hidden="true" />
            <b>F! simulador</b>
          </a>
          <nav aria-label="Secciones del muro">
            <a href="#carrera">Carrera</a>
            <a href="#estrategia">Estrategia</a>
            <a href="#historial">Historial</a>
            <a href="/archivo/monza">Monza 2024</a>
            <a href="/monza/carrera">Dirigir la carrera</a>
          </nav>
        </div>
      </header>
      <main id="carrera">
        <div className="titulo">
          <div>
            <p className="circuito">Circuito F! simulador</p>
            <h1>Muro de boxes</h1>
          </div>
          <button
            className="secundario"
            onClick={() => {
              setError("");
              modal.current?.showModal();
            }}
            disabled={ocupado}
          >
            Configurar carrera
          </button>
        </div>
        {error && !modal.current?.open && (
          <div role="alert" className="aviso">
            {error}{" "}
            {!sesion && <button onClick={retomar}>Reintentar</button>}
          </div>
        )}
        {!sesion ? (
          <p role="status">
            {ocupado
              ? "Cargando telemetría…"
              : "Esperando conexión con el motor."}
          </p>
        ) : (
          <>
            <div className="paneles">
              <section
                className="telemetria"
                aria-label="Telemetría de carrera"
              >
                <div className="superior">
                  <div>
                    <p className="rotulo">
                      {estado ? "Vuelta en curso" : "Bandera a cuadros"}
                    </p>
                    <p className="contador" aria-live="polite">
                      {String(vuelta).padStart(2, "0")}{" "}
                      <small>/ {sesion.carrera.vueltas}</small>
                    </p>
                  </div>
                  <div className="reloj">
                    <span>Tiempo de carrera</span>
                    <strong>{reloj(ultima?.acumulado_s ?? 0)}</strong>
                  </div>
                </div>
                <div
                  className="progreso"
                  aria-label={`${historial.length} de ${sesion.carrera.vueltas} vueltas completadas`}
                >
                  {Array.from({ length: sesion.carrera.vueltas }, (_, i) => (
                    <i
                      key={i}
                      className={
                        i < historial.length
                          ? "hecho"
                          : estado && i === historial.length
                            ? "actual"
                            : ""
                      }
                    />
                  ))}
                </div>
                <div className="fila-grafica">
                  <h2>Ritmo por vuelta</h2>
                  <span>
                    {ultima
                      ? "Última  " + reloj(ultima.tiempo_s)
                      : "Tiempo por vuelta"}
                  </span>
                </div>
                {historial.length ? (
                  <Ritmo vueltas={historial} />
                ) : (
                  <p className="sin-grafica">
                    Completa la primera vuelta para ver su tiempo.
                  </p>
                )}
              </section>
              <section className="box">
                <div className="box-titulo">
                  <span className="bandera" aria-hidden="true" />
                  <h2>Orden de boxes</h2>
                </div>
                <dl className="lecturas">
                  <div>
                    <dt>Pista</dt>
                    <dd>{pista[estado?.pista ?? ultima!.pista]}</dd>
                  </div>
                  <div>
                    <dt>{estado ? "Juego actual" : "Juego en meta"}</dt>
                    <dd>{neumatico[estado?.compuesto ?? ultima!.compuesto]}</dd>
                  </div>
                  <div>
                    <dt>Edad del juego</dt>
                    <dd>{estado?.edad ?? ultima!.edad + 1} vueltas</dd>
                  </div>
                </dl>
                {estado ? (
                  <fieldset disabled={ocupado} className="mandos">
                    <label>
                      Neumático al parar
                      <select
                        value={montar}
                        onChange={(e) => setMontar(e.target.value as Compuesto)}
                      >
                        <option value="intermedio">Intermedio</option>
                        <option value="seco">Seco</option>
                      </select>
                    </label>
                    <button
                      className="primario"
                      onClick={() => avanzar(montar)}
                    >
                      Entrar a pits en la {vuelta}
                    </button>
                    <button
                      className="alternativo"
                      onClick={() => avanzar(null)}
                    >
                      Seguir en pista
                    </button>
                  </fieldset>
                ) : (
                  <p className="meta">
                    Carrera terminada · {reloj(ultima!.acumulado_s)}
                  </p>
                )}
              </section>
            </div>
            <section className="laboratorio" id="estrategia">
              <div className="seccion-titulo">
                <div>
                  <p className="circuito">Monte Carlo</p>
                  <h2>Comparar estrategias</h2>
                </div>
              </div>
              <p className="introduccion">
                {estado
                  ? "Prueba dos vueltas de parada para montar intermedios bajo los mismos futuros de carrera."
                  : "Configura otra carrera para comparar nuevas paradas."}
              </p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void comparar();
                }}
              >
                <fieldset className="opciones" disabled={!comparaActiva}>
                  {(
                    [
                      ["parada_a", "Parada A", vuelta!, sesion.carrera.vueltas],
                      ["parada_b", "Parada B", vuelta!, sesion.carrera.vueltas],
                      ["repeticiones", "Futuros", 2, 10000],
                      ["semilla_mc", "Semilla Monte Carlo", 0, 4294967295],
                    ] as const
                  ).map(([key, label, min, max]) => (
                    <label key={key}>
                      {label}
                      <input
                        required
                        type="number"
                        min={min}
                        max={max}
                        value={Number.isNaN(opciones[key]) ? "" : opciones[key]}
                        onChange={(e) => {
                          setResultado(null);
                          setOpciones({
                            ...opciones,
                            [key]: e.target.valueAsNumber,
                          });
                        }}
                      />
                    </label>
                  ))}
                  <button className="oscuro" type="submit">
                    {espera === "comparar" ? "Calculando…" : "Comparar paradas"}
                  </button>
                </fieldset>
              </form>
              {resultado && (
                <div className="resultado" role="status">
                  <div className="resultado-titulo">
                    <span>Diferencia media A − B</span>
                    <strong>{numero(resultado.delta_medio_s, 3)} s</strong>
                  </div>
                  <div>
                    <b>Intervalo del 95 % para la media</b>
                    <p>
                      {numero(resultado.ic95_media_s[0], 3)} a{" "}
                      {numero(resultado.ic95_media_s[1], 3)} s
                    </p>
                  </div>
                  <div>
                    <b>Victorias por parada</b>
                    <p>
                      A · {numero(resultado.conteos.gana_a)} (
                      {porcentaje(resultado.proporciones.gana_a)})<br />B ·{" "}
                      {numero(resultado.conteos.gana_b)} (
                      {porcentaje(resultado.proporciones.gana_b)})<br />
                      Empates · {numero(resultado.conteos.empate)}
                    </p>
                  </div>
                  <div>
                    <b>Tiempo medio total</b>
                    <p>
                      A · {numero(resultado.tiempo_medio_a_s, 3)} s<br />B ·{" "}
                      {numero(resultado.tiempo_medio_b_s, 3)} s
                    </p>
                  </div>
                </div>
              )}
            </section>
            <section id="historial">
              <div className="seccion-titulo">
                <h2>Historial de vueltas</h2>
                <span>{historial.length} completadas</span>
              </div>
              {historial.length ? (
                <div className="tabla">
                  <table>
                    <thead>
                      <tr>
                        {[
                          "Vuelta",
                          "Pista",
                          "Neumático",
                          "Sector 1",
                          "Sector 2",
                          "Sector 3",
                          "Tiempo total",
                          "Pits al final",
                          "Incidentes",
                        ].map((t) => (
                          <th key={t}>{t}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {[...historial].reverse().map((v) => (
                        <tr key={v.numero}>
                          <th>{v.numero}</th>
                          <td>{pista[v.pista]}</td>
                          <td>{neumatico[v.compuesto]}</td>
                          {v.sectores_s.map((s, i) => (
                            <td key={i}>{numero(s, 3)}</td>
                          ))}
                          <td>
                            <b>{reloj(v.tiempo_s)}</b>
                          </td>
                          <td>
                            {v.monta_al_final
                              ? neumatico[v.monta_al_final] +
                                " · " +
                                numero(v.transito_s + v.servicio_s, 3) +
                                " s"
                              : "—"}
                          </td>
                          <td>
                            {v.leves + v.graves}
                            {v.graves > 0 && " · neutralizada"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p>
                  Los tiempos por sector aparecen al completar la primera
                  vuelta.
                </p>
              )}
            </section>
          </>
        )}
      </main>
      <dialog ref={modal} aria-labelledby="config-titulo">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void crear();
          }}
        >
          <h2 id="config-titulo">Configurar carrera</h2>
          <fieldset disabled={ocupado} className="config-campos">
            <label>
              Vueltas de carrera
              <input
                required
                type="number"
                min="1"
                max="60"
                value={Number.isNaN(config.vueltas) ? "" : config.vueltas}
                onChange={(e) =>
                  setConfig({ ...config, vueltas: e.target.valueAsNumber })
                }
              />
            </label>
            <label>
              Semilla de carrera
              <input
                required
                type="number"
                min="0"
                max="4294967295"
                value={Number.isNaN(config.semilla) ? "" : config.semilla}
                onChange={(e) =>
                  setConfig({ ...config, semilla: e.target.valueAsNumber })
                }
              />
            </label>
            <label>
              Pista inicial
              <select
                value={config.pista_inicial}
                onChange={(e) =>
                  setConfig({
                    ...config,
                    pista_inicial: e.target.value as Pista,
                  })
                }
              >
                {Object.entries(pista).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Juego inicial
              <select
                value={config.compuesto_inicial}
                onChange={(e) =>
                  setConfig({
                    ...config,
                    compuesto_inicial: e.target.value as Compuesto,
                  })
                }
              >
                {Object.entries(neumatico).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Incidentes por vuelta
              <input
                required
                type="number"
                min="0"
                max="5"
                step="any"
                value={
                  Number.isNaN(config.tasa_incidentes)
                    ? ""
                    : config.tasa_incidentes
                }
                onChange={(e) =>
                  setConfig({
                    ...config,
                    tasa_incidentes: e.target.valueAsNumber,
                  })
                }
              />
            </label>
          </fieldset>
          {error && <p role="alert">{error}</p>}
          <div className="acciones-modal">
            <button className="primario" disabled={ocupado}>
              Comenzar desde la salida
            </button>
            <button
              type="button"
              className="secundario"
              disabled={ocupado}
              onClick={referencia}
            >
              Cargar vuelta 18 de referencia
            </button>
            <button
              type="button"
              className="alternativo"
              onClick={() => modal.current?.close()}
            >
              Cerrar
            </button>
          </div>
        </form>
      </dialog>
    </>
  );
}
