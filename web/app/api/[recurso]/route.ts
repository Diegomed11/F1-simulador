import { NextRequest } from "next/server";

type Contexto = { params: Promise<{ recurso: string }> };
const metodos: Record<string, string> = {
  monza: "POST",
  "gran-premio": "POST",
  "coches-monza":"GET",
  "iniciar-monza":"POST",
  "orden-monza":"POST",
  "estrategias-monza": "POST",
  "decision-monza": "POST",
  parrilla: "GET",
  referencia: "GET",
  carreras: "POST",
  vueltas: "POST",
  comparaciones: "POST",
};

async function enviar(request: NextRequest, { params }: Contexto) {
  const { recurso } = await params;
  if (!Object.hasOwn(metodos, recurso))
    return new Response(null, { status: 404 });
  if (metodos[recurso] !== request.method)
    return new Response(null, { status: 405 });
  const origen = process.env.PITWALL_API_URL ?? "http://127.0.0.1:8000";
  try {
    const url = new URL(`/api/${recurso}`, origen);
    if (recurso === "parrilla") url.search = request.nextUrl.search;
    const upstream = await fetch(url, {
      method: request.method,
      headers: { "Content-Type": "application/json" },
      body: request.method === "POST" ? await request.text() : undefined,
      cache: "no-store",
      signal: AbortSignal.timeout(120000),
    });
    return new Response(upstream.body, {
      status: upstream.status,
      headers: {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
      },
    });
  } catch {
    return Response.json(
      {
        detail:
          "No se pudo conectar con el motor. Comprueba que FastAPI está en marcha y vuelve a intentar.",
      },
      { status: 503 },
    );
  }
}

export { enviar as GET, enviar as POST };
