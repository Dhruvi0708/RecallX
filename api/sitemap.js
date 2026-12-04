export default function handler(request, response) {
  const host = request.headers['x-forwarded-host'] || request.headers.host
  const protocol = request.headers['x-forwarded-proto'] || 'https'
  const origin = `${protocol}://${host}`
  const routes = ['/', '/features', '/download', '/demo', '/docs', '/roadmap', '/changelog', '/privacy', '/contribute']
  const urls = routes.map(route => `<url><loc>${origin}${route}</loc></url>`).join('')
  response.setHeader('Content-Type', 'application/xml; charset=utf-8')
  response.setHeader('Cache-Control', 's-maxage=86400, stale-while-revalidate=604800')
  response.status(200).send(`<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${urls}</urlset>`)
}
