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
