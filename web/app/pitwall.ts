export type Compuesto = "seco" | "intermedio";
export type Pista = "seca" | "humeda" | "mojada";
export type Carrera = {
  vueltas: number;
  semilla: number;
  tasa_incidentes: number;
  pista_inicial: Pista;
  compuesto_inicial: Compuesto;
  decisiones: (Compuesto | null)[];
};
export type Estado = {
  vuelta: number;
  pista: Pista;
  compuesto: Compuesto;
  edad: number;
  acumulado_s: number;
  paradas_previas: number;
};
export type Vuelta = {
  numero: number;
  pista: Pista;
  compuesto: Compuesto;
  edad: number;
  leves: number;
  graves: number;
  sectores_s: number[];
  monta_al_final: Compuesto | null;
  transito_s: number;
  servicio_s: number;
  tiempo_s: number;
  acumulado_s: number;
};
export type Telemetria = {
  carrera: Carrera;
  estado: Estado | null;
  historial: Vuelta[];
};
type Reparto = { gana_a: number; gana_b: number; empate: number };
export type Resultado = {
  tiempo_medio_a_s: number;
  tiempo_medio_b_s: number;
  delta_medio_s: number;
  ic95_media_s: [number, number];
  conteos: Reparto;
  proporciones: Reparto;
};
export const pista = { seca: "Seca", humeda: "Húmeda", mojada: "Mojada" };
export const neumatico = { seco: "Seco", intermedio: "Intermedio" };
export const numero = (n: number, dec = 0) =>
  n.toLocaleString("es-MX", {
    minimumFractionDigits: dec,
    maximumFractionDigits: dec,
  });
export function reloj(segundos: number) {
  const ms = Math.round(segundos * 1000);
  return `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, "0")}.${String(ms % 1000).padStart(3, "0")}`;
}
export async function pedir<T>(recurso: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api/${recurso}`, {
    method: body === undefined ? "GET" : "POST",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(
      typeof error.detail === "string"
        ? error.detail
        : "La solicitud no se pudo completar. Revisa los valores e inténtalo de nuevo.",
    );
  }
  return res.json();
}
