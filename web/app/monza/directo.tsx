"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { pedir } from "../pitwall";
import Repeticion from "./repeticion";
import type { Cruce, Inscrito } from "./trayectorias";
import "./monza.css";
import "./simulador.css";

type Coche = Inscrito & { inicial: string; salida: number[]; riesgo: number };
type Carrera = {
  semilla: number;
  tasa_incidentes: number;
  cruces: Cruce[];
  ambiente: {
    vuelta: number;
    superficie: string;
    leves: number;
    graves: number;
  }[];
  avisos: { reloj_ms: number; tipo: string; titulo: string; piloto?: string }[];
  resultado: Record<
    string,
    {
      pista_ms: number;
      puesto: number | null;
      causa_retiro: string | null;
    }
  >;
};

const clave = "pitwall.monza.seco.v2";
const demostracion = 1552;
type Progreso = {
  semilla: number;
  ms: number;
  piloto: string;
  velocidad: number;
};

function recuperar(): Progreso | null {
  try {
    const p = JSON.parse(localStorage.getItem(clave) ?? "null");
    if (
      Number.isInteger(p?.semilla) &&
      p.semilla >= 0 &&
      p.semilla < 2 ** 32 &&
      Number.isFinite(p.ms) &&
      p.ms >= 0 &&
      typeof p.piloto === "string" &&
      [1, 16, 64].includes(p.velocidad)
    )
      return p;
  } catch {
    /* El almacenamiento puede estar desactivado. */
  }
  return null;
}

function Modelos({
  carrera,
  piloto,
  ms,
  vuelta,
  final,
}: {
  carrera: Carrera | null;
  piloto: Coche;
  ms: number;
  vuelta: number;
  final: boolean;
}) {
  // Solo se publican los eventos que el reloj ya alcanzó.
  const vistas = carrera?.ambiente.slice(0, vuelta) ?? [];
  const leves = vistas.reduce((n, a) => n + a.leves, 0);
  const graves = vistas.reduce((n, a) => n + a.graves, 0);
  const avisos = carrera?.avisos.filter((a) => a.reloj_ms <= ms) ?? [];
  const averias = avisos.filter((a) => a.tipo === "averia").length;
  const resultado = carrera?.resultado[piloto.piloto];
  const causa =
    resultado && resultado.pista_ms <= ms ? resultado.causa_retiro : null;
  const tasa = carrera?.tasa_incidentes;
  const riesgo = (piloto.riesgo * 100).toFixed(3);
  const ganador =
    final && carrera
      ? Object.keys(carrera.resultado).find(
          (p) => carrera.resultado[p].puesto === 1,
        )
      : null;
  const eventos = avisos
    .filter((a) => ["incidente", "choque", "averia"].includes(a.tipo))
    .reverse();
  return (
    <aside className="modelos" aria-label="Procesos de la simulación">
      <div className="titulo-direccion">
        <i aria-hidden="true" />
        Dirección de Carrera
      </div>
      <div className="proceso poisson">
        <h2>
          <span aria-hidden="true">λ</span> Poisson
        </h2>
        <div className="dato">
          <b>{leves + graves}</b>{" "}
          {leves + graves === 1 ? "incidente" : "incidentes"}
        </div>
        <p>
          {tasa == null ? (
            "Se sortean los incidentes de cada vuelta."
          ) : (
            <>
              λ = {tasa} por vuelta del líder
              <br />
              Media en 53 vueltas · {(53 * tasa).toFixed(2)}
            </>
          )}
        </p>
        <div className="desglose">
          <span>
            Leves <b>{leves}</b>
          </span>
          <span>
            Graves <b>{graves}</b>
          </span>
        </div>
      </div>
      <div className="proceso markov">
        <h2>
          <span aria-hidden="true">→</span> Markov
        </h2>
        <div className="dato">
          <b>{averias}</b> {averias === 1 ? "avería" : "averías"}
        </div>
        <p>
          <strong>{piloto.piloto}</strong> ·{" "}
          {causa === "accidente"
            ? "Retiro por choque"
            : causa === "averia_mecanica"
              ? "Retiro por avería"
              : resultado && resultado.pista_ms <= ms
                ? "En meta"
                : "Operativo"}
        </p>
        <p>Riesgo por vuelta · {riesgo}&nbsp;%</p>
        <div className="transicion">
          Operativo <span>→</span> Retirado
        </div>
      </div>
      <div className="sucesos" aria-live="polite">
        <h2>{ganador ? "Ganador · " + ganador : "Eventos de carrera"}</h2>
        {!eventos.length ? (
          <p>
            {carrera
              ? "Sin incidentes ni averías."
              : "Aquí aparecerán los incidentes y las averías al iniciar la carrera."}
          </p>
        ) : (
          <ol>
            {eventos.map((e) => (
              <li key={e.reloj_ms + e.titulo} data-tipo={e.tipo}>
                <time>
                  {Math.floor(e.reloj_ms / 60000)}:
                  {String(Math.floor(e.reloj_ms / 1000) % 60).padStart(2, "0")}
                </time>
                <span>
                  <small>{e.tipo === "averia" ? "Markov" : "Poisson"}</small>
                  {e.titulo}
                </span>
              </li>
            ))}
          </ol>
        )}
      </div>
    </aside>
  );
}

export default function Directo() {
  const [parrilla, setParrilla] = useState<Coche[]>([]);
  const [carrera, setCarrera] = useState<Carrera | null>(null);
  const [guardado, setGuardado] = useState<Progreso | null>(null);
  const [fallo, setFallo] = useState("");
  const [intento, setIntento] = useState(0);
  const [ocupado, setOcupado] = useState(false);
  const enviando = useRef(false);
  useEffect(() => {
    let aqui = true;
    const p = recuperar();
    setFallo("");
    Promise.all([
      pedir<Coche[]>("coches-monza"),
      p ? pedir<Carrera>("iniciar-monza", { semilla: p.semilla }) : null,
    ])
      .then(([coches, previa]) => {
        if (!aqui) return;
        setGuardado(p);
        setCarrera(previa);
        setParrilla(coches);
      })
      .catch((e) => {
        if (aqui) setFallo(e.message);
      });
    return () => {
      aqui = false;
    };
  }, [intento]);

  const salida = useMemo<Cruce[]>(
    () =>
      parrilla.map((p) => ({
        piloto: p.piloto,
        vuelta: 1,
        sector: 1,
        parcial_ms: p.salida[0],
        reloj_ms: p.salida[0],
        compuesto: p.inicial,
        estado: "en_carrera",
        contexto: "salida",
        carril_ms: 0,
      })),
    [parrilla],
  );
  const impactos = useMemo(
    () =>
      carrera?.avisos.flatMap((a) =>
        a.tipo === "choque" && a.piloto
          ? [{ piloto: a.piloto, reloj_ms: a.reloj_ms }]
          : [],
      ),
    [carrera],
  );

  async function iniciar(repetir = false) {
    if (enviando.current) return;
    enviando.current = true;
    setOcupado(true);
    setFallo("");
    try {
      const nueva = await pedir<Carrera>(
        "iniciar-monza",
        carrera && !repetir ? {} : { semilla: demostracion },
      );
      setGuardado(null);
      setCarrera(nueva);
    } catch (e) {
      setFallo(
        e instanceof Error ? e.message : "No se pudo iniciar la carrera.",
      );
    } finally {
      enviando.current = false;
      setOcupado(false);
    }
  }
  return (
    <div className="sala-monza simulador">
      <header className="cabecera">
        <div className="cab-interior">
          <div className="marca">
            <i />
            <b>PitWall</b>
          </div>
          <div className="sesion">
            Demostración · Riesgo elevado{" "}
            <span>Semilla {carrera?.semilla ?? demostracion}</span>
          </div>
        </div>
      </header>
      <main className="monza gran-premio">
        <div className="cab-gp">
          <p className="circuito">AUTODROMO NAZIONALE MONZA</p>
          <h1>
            Gran Premio de Italia <span>2024</span>
            <i className="bandera-italia" aria-label="Italia" />
          </h1>
        </div>
        {fallo && (
          <p role="alert">
            {fallo}{" "}
            {!parrilla.length && (
              <button onClick={() => setIntento((i) => i + 1)}>
                Reintentar
              </button>
            )}
          </p>
        )}
        {parrilla.length ? (
          <Repeticion
            inscritos={parrilla}
            cruces={carrera?.cruces ?? salida}
            ambiente={carrera?.ambiente}
            incidencias={carrera?.resultado}
            impactos={impactos}
            pilotoInicial={
              parrilla.find((p) => p.piloto === guardado?.piloto)?.piloto ??
              "PER"
            }
            directo={{
              semilla: carrera?.semilla ?? null,
              iniciar,
              iniciando: ocupado,
              avisos: carrera?.avisos,
              restaurar: guardado,
              guardar: (ms, piloto, velocidad) => {
                if (!carrera) return;
                try {
                  localStorage.setItem(
                    clave,
                    JSON.stringify({
                      semilla: carrera.semilla,
                      ms,
                      piloto,
                      velocidad,
                    }),
                  );
                } catch {
                  /* La carrera puede continuar sin almacenamiento. */
                }
              },
              panel: (ms, vuelta, piloto, final) => (
                <Modelos
                  carrera={carrera}
                  ms={ms}
                  vuelta={vuelta}
                  final={final}
                  piloto={parrilla.find((p) => p.piloto === piloto)!}
                />
              ),
            }}
          />
        ) : (
          !fallo && (
            <div className="cargando-monza entrada-parque" role="status">
              <b>Preparando Monza…</b>
            </div>
          )
        )}
      </main>
    </div>
  );
}
