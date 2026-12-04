export default async function handler(request, response) {
  if (request.method !== 'GET') {
    response.setHeader('Allow', 'GET')
    return response.status(405).json({ error: 'Method not allowed' })
  }
  try {
    const result = await fetch('https://api.github.com/repos/Dhruvi0708/RecallX/releases/latest', {
      headers: { Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' },
      signal: AbortSignal.timeout(5000),
    })
    if (result.status === 404) {
      response.setHeader('Cache-Control', 's-maxage=120, stale-while-revalidate=600')
      return response.status(200).json({ available: false, message: 'No stable desktop release has been published yet.' })
    }
    if (!result.ok) throw new Error(`GitHub Releases returned ${result.status}`)
    const release = await result.json()
    const assets = Array.isArray(release.assets) ? release.assets : []
    const checksumAsset = assets.find(asset => asset.name === 'SHA256SUMS.txt')
    const windows = assets.find(asset => /^RecallX-.*-Windows-x64\.exe$/i.test(asset.name))
    const linuxAppImage = assets.find(asset => /^RecallX-.*-Linux-x64\.AppImage$/i.test(asset.name))
    const linuxDeb = assets.find(asset => /^RecallX-.*-Linux-x64\.deb$/i.test(asset.name))
    const macIntel = assets.find(asset => /macOS-x64\.(dmg|zip)$/i.test(asset.name))
    const macArm = assets.find(asset => /macOS-arm64\.(dmg|zip)$/i.test(asset.name))
    let windowsSha256 = null
    if (checksumAsset && windows) {
      const checksumResponse = await fetch(checksumAsset.browser_download_url, { signal: AbortSignal.timeout(5000) })
      if (checksumResponse.ok) {
        const sums = await checksumResponse.text()
        windowsSha256 = sums.split(/\r?\n/).find(line => line.trim().endsWith(`  ${windows.name}`))?.split(/\s+/)[0] || null
      }
    }
    response.setHeader('Cache-Control', 's-maxage=600, stale-while-revalidate=3600')
    return response.status(200).json({
      available: true, version: release.tag_name, name: release.name || release.tag_name,
      publishedAt: release.published_at, prerelease: Boolean(release.prerelease), notesUrl: release.html_url,
      windows: windows ? { name: windows.name, size: windows.size, url: windows.browser_download_url, sha256: windowsSha256 } : null,
      linux: { appImage: linuxAppImage?.browser_download_url || null, deb: linuxDeb?.browser_download_url || null },
      macOS: { intel: macIntel?.browser_download_url || null, appleSilicon: macArm?.browser_download_url || null },
    })
  } catch {
    response.setHeader('Cache-Control', 's-maxage=60, stale-while-revalidate=300')
    return response.status(503).json({ error: 'Release information is temporarily unavailable.' })
  }
}
