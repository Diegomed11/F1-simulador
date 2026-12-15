const trazos = {
  iniciar: "M6 4 20 12 6 20Z",
  pausa: "M5 4h4v16H5zM15 4h4v16h-4z",
  repetir: "M3 10a9 9 0 1 1 2 8M3 4v6h6",
  camara: "M3 6h12v12H3zM15 10l6-4v12l-6-4",
  mapa: "M2 5l7-2 6 3 7-2v15l-7 2-6-3-7 2zM9 3v15M15 6v15",
  velocidad: "M2 17a10 10 0 1 1 20 0M12 16l5-6M4 11l2 1M12 7v2M18 15h2M4 20h16",
  reloj:
    "M20 14a8 8 0 1 1-16 0 8 8 0 1 1 16 0M10 2h4M12 6V2M18 8l2-2M12 10v5l3 1",
  parrilla: "M3 4h7v4H3zM14 10h7v4h-7zM3 16h7v4H3z",
  poisson: "M3 20V5M9 20V9M15 20v-6M21 20v-2",
  markov:
    "M8 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0M22 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0M22 19a3 3 0 1 1-6 0 3 3 0 1 1 6 0M8 12h3l3-7h2M11 12l3 7h2",
  registro: "M2 12h5l3-8 4 16 3-8h5",
  bandera: "M5 21V3c5-3 9 3 15 0v10c-6 3-10-3-15 0",
  ampliar: "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5",
  reducir: "M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5",
  acercar: "M5 12h14M12 5v14",
  alejar: "M5 12h14",
  girar: "M21 10a9 9 0 1 0-2 8M21 4v6h-6",
  centrar: "M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M12 1v6M12 17v6M1 12h6M17 12h6",
};

export function Icono({ nombre }: { nombre: keyof typeof trazos }) {
  const solido = nombre === "iniciar" || nombre === "pausa";
  return (
    <svg
      aria-hidden="true"
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill={solido ? "currentColor" : "none"}
      stroke="currentColor"
      strokeWidth={nombre === "poisson" ? 3 : 2}
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      <path d={trazos[nombre]} />
    </svg>
  );
}

// Perfil de un monoplaza en los dos colores de cada escudería.
export function Monoplaza({
  colores: [carroceria, detalle],
}: {
  colores: [string, string];
}) {
  return (
    <svg className="monoplaza" aria-hidden="true" viewBox="0 0 88 26">
      <path
        d="M2 5h11v10l10-4 7-8h6l9 8 12 1 27 7h2v4H5z"
        fill={carroceria}
        stroke="#211b2c"
        strokeWidth=".8"
      />
      <path
        d="M2 5h11v3H2zM20 16h28l10-3 7 2-18 5H20zM78 19h9v4h-9z"
        fill={detalle}
      />
      <path
        d="M40 10h14l4 5M20 22h57"
        stroke="#241e29"
        strokeWidth="2"
        fill="none"
      />
      {[14, 70].map((x) => (
        <g key={x}>
          <circle cx={x} cy="17" r="9" fill="#211e24" />
          <circle cx={x} cy="17" r="5.5" fill="#423f47" stroke="#dad6d5" />
          <circle cx={x} cy="17" r="2" fill="#19181c" />
        </g>
      ))}
    </svg>
  );
}

export function Identidad() {
  return (
    <div className="identidad">
      <div className="firma" aria-label="F1 simulador" role="img">
        <svg aria-hidden="true" viewBox="0 0 74 42" fill="currentColor">
          <path d="M1 41 13 8Q15.5 1 23 1H51L47 12H25L23 17H43L39 27H19L14 41Z" />
          <path
            fill="var(--cereza)"
            d="M53 7 65 1H73L61 32H69L66 41H36L39 32H48L55 14L49 17Z"
          />
        </svg>
        <span>simulador</span>
      </div>
      <h1>
        <i className="bandera-italia" aria-hidden="true" />
        Gran Premio de Italia <span>2024</span>
      </h1>
      <div className="sede">
        <div>
          <b>Monza</b>
          <small>5.793 km por vuelta</small>
        </div>
        {/* Trazado simplificado de los tres sectores de guias_monza.json. */}
        <svg
          viewBox="0 0 111 67"
          aria-hidden="true"
          fill="none"
          strokeWidth="4"
          strokeLinejoin="round"
          strokeLinecap="round"
        >
          <path
            d="M28 4 69 7 72 10 78 8Q97 6 98 20L100 42 103 45 107 59Q107 62 102 62L93 63Q91 63 90 62L80 45 61 23 56 22 50 19 6 14Q0 13 5 6Q10 1 28 4Z"
            stroke="currentColor"
          />
          <path d="m26 4 20 1.5" stroke="var(--cereza)" />
          <path d="M27 0 26 8" stroke="var(--cereza)" strokeWidth="2" />
        </svg>
      </div>
      <button
        type="button"
        className="info-circuito"
        aria-label="Créditos del circuito"
        title="Créditos del circuito"
        popoverTarget="creditos-monza"
      >
        <svg
          width="18"
          height="18"
          viewBox="0 0 20 20"
          aria-hidden="true"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
        >
          <circle cx="10" cy="10" r="8.3" />
          <path d="M10 9v5M10 6v.5" strokeLinecap="round" />
        </svg>
      </button>
      <div id="creditos-monza" popover="auto">
        <h2>Créditos del circuito</h2>
        <p>
          <a
            href="https://geoportale.agea.gov.it/legal-notes"
            target="_blank"
            rel="noreferrer"
          >
            Ortofoto © AGEA 2024
          </a>{" "}
          ·{" "}
          <a
            href="https://creativecommons.org/licenses/by/4.0/"
            target="_blank"
            rel="noreferrer"
          >
            CC BY 4.0
          </a>
        </p>
        <p>Imagen recortada y ajustada al trazado de Monza.</p>
        <button
          type="button"
          popoverTarget="creditos-monza"
          popoverTargetAction="hide"
        >
          Cerrar
        </button>
      </div>
    </div>
  );
}

export function Semaforo() {
  return (
    <svg aria-hidden="true" className="semaforo" viewBox="0 0 220 62">
      <path
        d="M1 7h218M1 20h218M1 7l15 13L31 7l15 13L61 7M159 7l15 13 15-13 15 13 15-13"
        stroke="#bdb3c0"
        strokeWidth="1.6"
        fill="none"
      />
      <rect x="47" y="3" width="126" height="20" rx="3" fill="var(--tinta)" />
      <path stroke="#aca1af" strokeWidth="2" d="M54 10h112M54 16h112" />
      {[0, 1, 2, 3, 4].map((i) => (
        <g key={i} transform={"translate(" + (51 + 24 * i) + " 20)"}>
          <rect width="22" height="40" rx="5" fill="var(--tinta)" />
          <circle cx="11" cy="11" r="6" fill="#5d5062" />
          <circle
            cx="11"
            cy="28"
            r="6"
            fill="#fe426a"
            style={{ animationDelay: i * 100 + "ms" }}
          />
        </g>
      ))}
    </svg>
  );
}
