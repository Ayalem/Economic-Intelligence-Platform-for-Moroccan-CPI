import { IBM_Plex_Sans, IBM_Plex_Sans_Condensed } from 'next/font/google';
import './globals.css';
import Sidebar from '@/components/Sidebar';

const plex = IBM_Plex_Sans({ subsets: ['latin'], weight: ['400', '500', '600'], variable: '--font-plex' });
const plexCondensed = IBM_Plex_Sans_Condensed({
  subsets: ['latin'], weight: ['500', '600', '700'], variable: '--font-plex-condensed',
});

export const metadata = {
  title: { default: 'IPC Maroc — inflation et prévisions', template: '%s · IPC Maroc' },
  description:
    "Analyse et prévision de l'indice des prix à la consommation au Maroc (HCP) : tendances, corrélations, clustering et comparaison rigoureuse de modèles.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="fr" className={`${plex.variable} ${plexCondensed.variable}`}>
      <body className="min-h-screen lg:flex">
        <Sidebar />
        <main className="flex-1 min-w-0 px-4 py-8 sm:px-8 lg:px-12 lg:py-12">
          <div className="mx-auto max-w-[1200px]">{children}</div>
        </main>
      </body>
    </html>
  );
}
