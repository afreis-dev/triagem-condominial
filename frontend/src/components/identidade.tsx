import type { ReactNode, SVGProps } from "react";

type PropsIcone = SVGProps<SVGSVGElement>;

function Icone({
  children,
  viewBox = "0 0 24 24",
  strokeWidth = 1.8,
  ...props
}: PropsIcone & { children: ReactNode }) {
  return (
    <svg
      viewBox={viewBox}
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      {children}
    </svg>
  );
}

export function IconeLogo(props: PropsIcone) {
  return (
    <Icone viewBox="0 0 40 40" strokeWidth={2.8} {...props}>
      <rect x="8" y="6" width="17" height="28" rx="2" />
      <path d="M25 16h7v18h-7" />
      <path d="M13 12h3M13 18h3M13 24h3" />
      <path d="M14 34v-5h5v5" />
    </Icone>
  );
}

export function IconePorta(props: PropsIcone) {
  return (
    <Icone {...props}>
      <path d="M4 21V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v17" />
      <path d="M16 21h4V10" />
      <path d="M11 12v.5" />
      <path d="M2 21h20" />
    </Icone>
  );
}

export function IconeChamados(props: PropsIcone) {
  return (
    <Icone {...props}>
      <path d="M3 8a2 2 0 0 0 0 4v5a1 1 0 0 0 1 1h16a1 1 0 0 0 1-1v-5a2 2 0 0 0 0-4V5a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1Z" />
      <path d="M14 4v14" strokeDasharray="2 2" />
    </Icone>
  );
}

export function IconeCondominio(props: PropsIcone) {
  return (
    <Icone {...props}>
      <rect x="4" y="3" width="10" height="18" rx="1" />
      <path d="M14 9h5a1 1 0 0 1 1 1v11" />
      <path d="M7 7h1M10 7h1M7 11h1M10 11h1M7 15h1M10 15h1" />
      <path d="M2 21h20" />
    </Icone>
  );
}

export function IconePrioridade(props: PropsIcone) {
  return (
    <Icone {...props}>
      <path d="M4 6h16M7 12h10M10 18h4" />
    </Icone>
  );
}

export function IconeInserir(props: PropsIcone) {
  return (
    <Icone {...props}>
      <path d="M12 5v14M5 12h14" />
    </Icone>
  );
}

export function IconeAprovar(props: PropsIcone) {
  return (
    <Icone strokeWidth={2} {...props}>
      <path d="M4 12l5 5L20 6" />
    </Icone>
  );
}

export function IconeAtualizar(props: PropsIcone) {
  return (
    <Icone {...props}>
      <path d="M20 11a8 8 0 1 0-2 5.3" />
      <path d="M20 4v7h-7" />
    </Icone>
  );
}

export function IconeVoltar(props: PropsIcone) {
  return (
    <Icone strokeWidth={2} {...props}>
      <path d="M15 5l-7 7 7 7" />
    </Icone>
  );
}

export function IconeLigar(props: PropsIcone) {
  return (
    <Icone strokeWidth={2} {...props}>
      <path d="M5 4h4l2 5-3 2a11 11 0 0 0 5 5l2-3 5 2v4a2 2 0 0 1-2 2A17 17 0 0 1 3 6a2 2 0 0 1 2-2" />
    </Icone>
  );
}
