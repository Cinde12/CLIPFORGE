import type { Metadata } from 'next';
import './globals.css';
export const metadata: Metadata = { title: 'CLIPFORGE — AI Video Clipping Studio', description: 'Ubah video panjang menjadi klip pendek untuk Shorts, Reels, dan TikTok.' };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="id"><body>{children}</body></html>; }
