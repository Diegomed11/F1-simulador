"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { pedir } from "../pitwall";
import Repeticion from "./repeticion";
import type { Cruce, Inscrito } from "./trayectorias";
import "./monza.css";

type Coche = Inscrito & { inicial: string; salida: number[] };
type Aviso = {
  reloj_ms: number;
  tipo: string;
  titulo: string;
  detalle: string;
};
type Orden = {
  piloto: string;
  compuesto: string;
  vuelta: number;
  reloj_ms: number;
};
type Resultado = {
  pista_ms: number;
  puesto: number | null;
  puesto_real: number | null;
  causa_retiro: string | null;
};
type Carrera = {
  semilla: number;
  cruces: Cruce[];
  ambiente: { vuelta: number; superficie: string }[];
  avisos: Aviso[];
  ordenes: Orden[];
  seleccion: string[];
  resultado: Record<string, Resultado>;
};
const gomas = {
  HARD: "Duros",
  MEDIUM: "Medios",
  SOFT: "Blandos",
  INTERMEDIATE: "Intermedios",
  SEGUIR: "Seguir en pista",
};
const equipos: Record<string, string> = {
  "McLaren Mercedes": "McLaren",
  "Red Bull Racing Honda RBPT": "Red Bull",
  "Aston Martin Aramco Mercedes": "Aston Martin",
  "Alpine Renault": "Alpine",
  "Haas Ferrari": "Haas",
  "RB Honda RBPT": "RB",
  "Williams Mercedes": "Williams",
  "Kick Sauber Ferrari": "Kick Sauber",
};
const minuto = (ms: number) =>
  Math.floor(ms / 60000) +
  ":" +
  String(Math.floor(ms / 1000) % 60).padStart(2, "0");
const posicion = (p: number | null) => (p ? "P" + p : "NC");

export default function Directo() {
  const [parrilla, setParrilla] = useState<Coche[]>([]),
    [carrera, setCarrera] = useState<Carrera | null>(null);
  const [piloto, setPiloto] = useState("LEC"),
    [ambito, setAmbito] = useState("piloto"),
    [coche, setCoche] = useState("LEC");
  const [goma, setGoma] = useState("HARD"),
    [vuelta, setVuelta] = useState("");
  const [tiempo, setTiempo] = useState(0),
    [ocupado, setOcupado] = useState(false),
    [fallo, setFallo] = useState(""),
    [intento, setIntento] = useState(0);
  const enviando = useRef(false);
  const reloj = useRef(0),
    limiteOrden = useRef(Infinity);
  useEffect(() => {
    let aqui = true;
    setFallo("");
    pedir<Coche[]>("coches-monza")
      .then((x) => {
        if (aqui) setParrilla(x);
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
  const seleccionado = parrilla.find((p) => p.piloto === piloto);
  const mensajes = useMemo(
    () => carrera?.avisos.filter((x) => x.reloj_ms <= tiempo).reverse() ?? [],
    [carrera, tiempo],
  );
  const ultimo = mensajes[0],
    final = carrera?.resultado[coche],
    terminado = final && tiempo >= final.pista_ms;
  const finCarrera = carrera && tiempo >= carrera.cruces.at(-1)!.reloj_ms;
  const plan = carrera?.ordenes.filter((o) => o.piloto === coche).at(-1);
  async function enviar(inicio: boolean) {
    if (enviando.current) return;
    enviando.current = true;
    setOcupado(true);
    setFallo("");
    try {
      if (inicio) {
        const nueva = await pedir<Carrera>("iniciar-monza", { piloto, ambito });
        setCoche(piloto);
        setVuelta("");
        setTiempo(0);
        setCarrera(nueva);
      } else if (carrera) {
        const instante = Math.floor(reloj.current);
        // Sólo una entrada cuyo sector 3 aún no empezó puede cambiar. Hasta allí los dos futuros coinciden.
        limiteOrden.current =
          carrera.cruces.find(
            (x) =>
              x.piloto === coche &&
              x.sector === 2 &&
              x.reloj_ms > instante &&
              (!vuelta || x.vuelta === Number(vuelta)),
          )?.reloj_ms ?? Infinity;
        const nueva = await pedir<Carrera>("orden-monza", {
          piloto,
          ambito,
          semilla: carrera.semilla,
          anteriores: carrera.ordenes,
          reloj_ms: instante,
          coche,
          compuesto: goma,
          vuelta: vuelta ? Number(vuelta) : null,
        });
        setCarrera(nueva);
        setVuelta("");
      }
    } catch (e) {
      setFallo(
        e instanceof Error ? e.message : "No se pudo contactar con el muro.",
      );
    } finally {
      limiteOrden.current = Infinity;
      enviando.current = false;
      setOcupado(false);
    }
  }
  const panel = (
    <aside className="direccion-carrera" aria-label="Dirección de Carrera">
      <h2>
        <i aria-hidden="true" />
        Dirección de Carrera
      </h2>
      <div
        className="orden-radio"
        role="status"
        aria-live="polite"
        aria-atomic="true"
        data-tipo={ultimo?.tipo ?? "parrilla"}
      >
        <small>
          {ultimo
            ? "RADIO · " + minuto(ultimo.reloj_ms)
            : carrera
              ? "BANDERA VERDE"
              : "ANTES DE LA SALIDA"}
        </small>
        <b>
          {ultimo?.titulo ??
            (carrera ? "Carrera en marcha" : "Parrilla formada")}
        </b>
        <p>
          {ultimo?.detalle ??
            (carrera
              ? "La salida está en curso."
              : "Elige a quién dirigir y da la salida.")}
        </p>
      </div>
      {!carrera || finCarrera ? (
        <div className="opciones-muro">
          <label>
            Dirigir
            <select value={ambito} onChange={(e) => setAmbito(e.target.value)}>
              <option value="piloto">Un piloto</option>
              <option value="equipo">Un equipo</option>
            </select>
          </label>
          <label>
            {ambito === "equipo" ? "Equipo" : "Piloto"}
            <select
              value={piloto}
              onChange={(e) => {
                setPiloto(e.target.value);
                setCoche(e.target.value);
              }}
            >
              {parrilla
                .filter(
                  (p, i, a) =>
                    ambito !== "equipo" ||
                    p.piloto === piloto ||
                    (p.equipo !== seleccionado?.equipo &&
                      a.findIndex((q) => q.equipo === p.equipo) === i),
                )
                .map((p) => (
                  <option key={p.piloto} value={p.piloto}>
                    {ambito === "piloto" ? p.piloto + " · " : ""}
                    {equipos[p.equipo] ?? p.equipo}
                  </option>
                ))}
            </select>
          </label>
          <p className="plan-radio">
            Plan de salida <b>V15 · Duros</b>
          </p>
        </div>
      ) : (
        <form
          className="opciones-muro"
          onSubmit={(e) => {
            e.preventDefault();
            void enviar(false);
          }}
        >
          <h3>Estrategia</h3>
          <label>
            Coche a dirigir
            <select value={coche} onChange={(e) => setCoche(e.target.value)}>
              {carrera.seleccion.map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </label>
          {!terminado && (
            <>
              <label>
                Orden de boxes
                <select value={goma} onChange={(e) => setGoma(e.target.value)}>
                  {Object.entries(gomas).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Vuelta de entrada
                <input
                  type="number"
                  min={1}
                  max={52}
                  step={1}
                  placeholder="Próxima disponible"
                  value={vuelta}
                  onChange={(e) => setVuelta(e.target.value)}
                />
              </label>
              <button className="transmitir" disabled={ocupado}>
                {ocupado ? "Transmitiendo…" : "Enviar orden"}
              </button>
              <p className="plan-radio">
                {plan ? "Última orden" : "Plan de salida"}{" "}
                <b>
                  {plan
                    ? "V" +
                      plan.vuelta +
                      " · " +
                      gomas[plan.compuesto as keyof typeof gomas]
                    : "V15 · Duros"}
                </b>
              </p>
            </>
          )}
        </form>
      )}
      {terminado && !finCarrera && (
        <p className="resultado-radio">
          <b>
            {coche} · {final.causa_retiro ? "Abandono" : "Meta"}
          </b>
          <br />
          {posicion(final.puesto_real)} en Monza 2024
        </p>
      )}
      {finCarrera && (
        <div className="historial-radio">
          <h3>Resultado de tu carrera</h3>
          <ol>
            {carrera.seleccion.map((p) => {
              const r = carrera.resultado[p];
              return (
                <li key={p}>
                  <strong>{p}</strong>
                  <span>
                    {posicion(r.puesto)} · Monza 2024 {posicion(r.puesto_real)}
                    {r.puesto === 1
                      ? " · Victoria"
                      : r.puesto &&
                          (r.puesto_real === null || r.puesto < r.puesto_real)
                        ? " · Mejora de puesto"
                        : ""}
                  </span>
                </li>
              );
            })}
          </ol>
        </div>
      )}
      {fallo && (
        <p role="alert" className="error-radio">
          {fallo}
        </p>
      )}
      {carrera && (
        <div className="historial-radio">
          <h3>
            Mensajes <small>{mensajes.length}</small>
          </h3>
          <ol>
            {mensajes.map((m, i) => (
              <li key={m.reloj_ms + "-" + i}>
                <time>{minuto(m.reloj_ms)}</time>
                <span>{m.titulo}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </aside>
  );
  return (
    <div className="sala-monza">
      <header className="cabecera">
        <div className="cab-interior">
          <a href="/" className="marca">
            <i />
            <b>PitWall</b>
          </a>
          <nav aria-label="Navegación principal">
            <a href="/" aria-current="page">
              Carrera
            </a>
            <a href="/monza/estrategias">Estrategias</a>
            <a href="/monza">Circuito</a>
            <a href="/laboratorio">Laboratorio</a>
          </nav>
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
        {parrilla.length ? (
          <Repeticion
            inscritos={parrilla}
            cruces={carrera?.cruces ?? salida}
            ambiente={carrera?.ambiente}
            pilotoInicial={piloto}
            directo={{
              semilla: carrera?.semilla ?? null,
              iniciar: () => void enviar(true),
              iniciando: ocupado && !carrera,
              publicar: setTiempo,
              reloj,
              limiteOrden,
              panel,
            }}
          />
        ) : (
          <div className="cargando-monza" role="status">
            {fallo ? (
              <>
                <p>{fallo}</p>
                <button onClick={() => setIntento((i) => i + 1)}>
                  Volver a cargar la parrilla
                </button>
              </>
            ) : (
              "Preparando la parrilla de Monza…"
            )}
          </div>
        )}
      </main>
    </div>
  );
}
