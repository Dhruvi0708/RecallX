export default function handler(request, response) {
  const host = request.headers['x-forwarded-host'] || request.headers.host
  const protocol = request.headers['x-forwarded-proto'] || 'https'
  response.setHeader('Content-Type', 'text/plain; charset=utf-8')
  response.setHeader('Cache-Control', 's-maxage=86400, stale-while-revalidate=604800')
  response.status(200).send(`User-agent: *\nAllow: /\nSitemap: ${protocol}://${host}/sitemap.xml\n`)
}
