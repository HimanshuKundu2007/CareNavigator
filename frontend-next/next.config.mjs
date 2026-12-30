/** @type {import('next').NextConfig} */
const isStaticExport = process.env.STATIC_EXPORT === '1';

const nextConfig = isStaticExport
  ? {
      output: 'export',
      images: { unoptimized: true },
    }
  : {
      async rewrites() {
        const apiOrigin = process.env.NEXT_PUBLIC_API_ORIGIN || 'http://127.0.0.1:8000';
        return [
          {
            source: '/api/:path*',
            destination: `${apiOrigin}/api/:path*`,
          },
        ];
      },
    };

export default nextConfig;
