import { NextRequest, NextResponse } from 'next/server';

function validYouTubeUrl(raw: string) {
  try {
    const url = new URL(raw);
    const host = url.hostname.toLowerCase().replace(/^www\./, '');
    if (!['youtube.com', 'm.youtube.com', 'youtu.be', 'youtube-nocookie.com'].includes(host)) return false;
    if (host === 'youtu.be') return url.pathname.length > 1;
    return Boolean(url.searchParams.get('v') || /^\/(shorts|embed|live)\/[^/]+/.test(url.pathname));
  } catch {
    return false;
  }
}

export async function GET(request: NextRequest) {
  const videoUrl = request.nextUrl.searchParams.get('url')?.trim();
  if (!videoUrl || !validYouTubeUrl(videoUrl)) {
    return NextResponse.json({ error: 'Masukkan URL YouTube yang valid.' }, { status: 400 });
  }

  try {
    const endpoint = `https://www.youtube.com/oembed?url=${encodeURIComponent(videoUrl)}&format=json`;
    const response = await fetch(endpoint, {
      headers: { 'User-Agent': 'CLIPFORGE/1.0 (+video metadata via YouTube oEmbed)' },
      next: { revalidate: 300 },
    });
    if (!response.ok) {
      return NextResponse.json({ error: 'Metadata video tidak dapat diakses. Pastikan video bersifat publik dan URL benar.' }, { status: 422 });
    }
    const data = await response.json();
    return NextResponse.json({
      title: data.title,
      author: data.author_name,
      authorUrl: data.author_url,
      thumbnailUrl: data.thumbnail_url,
      thumbnailWidth: data.thumbnail_width,
      thumbnailHeight: data.thumbnail_height,
      provider: 'YouTube',
      metadataSource: 'YouTube oEmbed',
    });
  } catch {
    return NextResponse.json({ error: 'Gagal mengambil metadata YouTube. Periksa koneksi lalu coba lagi.' }, { status: 502 });
  }
}
