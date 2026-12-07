'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useState } from 'react';
import { Menu, X } from 'lucide-react';

const links = [
  { href: '/', label: 'Vue d’ensemble' },
  { href: '/dashboard', label: 'Villes et catégories' },
  { href: '/correlations', label: 'Corrélations' },
  { href: '/clustering', label: 'Clustering' },
  { href: '/forecast', label: 'Prévisions' },
  { href: '/comparison', label: 'Comparaison des modèles' },
  { href: '/analyses', label: 'Énergie et inflation' },
];

export default function Sidebar() {
  const path = usePathname();
  const [open, setOpen] = useState(false);

  const nav = (
    <ul className="flex flex-col gap-0.5">
      {links.map(({ href, label }) => {
        const active = href === '/' ? path === '/' : path.startsWith(href);
        return (
          <li key={href}>
            <Link
              href={href}
              onClick={() => setOpen(false)}
              aria-current={active ? 'page' : undefined}
              className={`block rounded-md px-3 py-2 text-[15px] transition-colors ${
                active ? 'bg-majorelle-soft text-majorelle font-medium' : 'text-muted hover:text-ink hover:bg-paper'
              }`}
            >
              {label}
            </Link>
          </li>
        );
      })}
    </ul>
  );

  const brand = (
    <Link href="/" className="block leading-tight" onClick={() => setOpen(false)}>
      <span className="font-condensed text-xl font-bold text-ink">IPC Maroc</span>
      <span className="block text-[13px] text-muted">Inflation, analyses et prévisions</span>
    </Link>
  );

  return (
    <>
      <header className="flex items-center justify-between border-b border-line bg-surface px-4 py-3 lg:hidden">
        {brand}
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          aria-label={open ? 'Fermer le menu' : 'Ouvrir le menu'}
          className="rounded-md p-2 text-ink hover:bg-paper"
        >
          {open ? <X size={22} /> : <Menu size={22} />}
        </button>
      </header>
      {open && <nav className="border-b border-line bg-surface px-3 py-3 lg:hidden">{nav}</nav>}

      <aside className="hidden lg:flex lg:sticky lg:top-0 lg:h-screen w-64 shrink-0 flex-col border-r border-line bg-surface px-4 py-8">
        <div className="px-3 mb-8">{brand}</div>
        <nav>{nav}</nav>
        <p className="mt-auto px-3 text-xs leading-relaxed text-muted">
          Données : Haut-Commissariat au Plan, IPC base 2017=100.
          <br />
          Projet d’Aya Lemzouri.
        </p>
      </aside>
    </>
  );
}
