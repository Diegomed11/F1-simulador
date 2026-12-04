type Superficies = { superficie: string }[] | undefined;

function transicion(
  anterior: number,
  actual: number,
  desde: number,
  tiempo: number,
  duracion: number,
) {
  const fase = Math.max(0, Math.min(1, (tiempo - desde) / duracion));
  return anterior + (actual - anterior) * fase * fase * (3 - 2 * fase);
}

export function aguaEnPista(
  superficies: Superficies,
  pasos: number[],
  tiempo: number,
) {
  const vuelta = Math.max(
    0,
    Math.min(52, pasos.filter((t) => t <= tiempo).length - 1),
  );
  const mojado = (n: number) =>
    superficies?.[n]?.superficie === "mojada"
      ? 1
      : superficies?.[n]?.superficie === "humeda"
        ? 0.48
        : 0;
  function precipitacion(n: number) {
    const actual = mojado(n);
    if (actual !== 0.48) return actual;
    // La transición mojada → húmeda modela el secado. Una superficie húmeda tras seco representa llovizna.
    let previo = n - 1;
    while (previo >= 0 && mojado(previo) === 0.48) previo--;
    return mojado(previo) === 1 ? 0 : 0.43;
  }
  const anterior = Math.max(0, vuelta - 1),
    desde = pasos[vuelta] ?? 0;
  const agua = mojado(vuelta),
    aguaAnterior = mojado(anterior),
    lluvia = precipitacion(vuelta),
    lluviaAnterior = precipitacion(anterior);
  return {
    agua: transicion(
      aguaAnterior,
      agua,
      desde,
      tiempo,
      agua > aguaAnterior ? 9000 : 22000,
    ),
    lluvia: transicion(
      lluviaAnterior,
      lluvia,
      desde,
      tiempo,
      lluvia > lluviaAnterior ? 2600 : 3800,
    ),
  };
}
