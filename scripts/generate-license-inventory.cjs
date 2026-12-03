const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')

const root = path.resolve(__dirname, '..')
const destination = path.resolve(process.argv[2] || path.join(root, 'release'), 'THIRD_PARTY_LICENSES.csv')
const lock = JSON.parse(fs.readFileSync(path.join(root, 'package-lock.json'), 'utf8'))
const licenseDirectory = path.join(path.dirname(destination), 'LICENSES')
fs.rmSync(licenseDirectory, { recursive: true, force: true })
fs.mkdirSync(licenseDirectory, { recursive: true })
const rows = [['ecosystem', 'name', 'version', 'license', 'license_text_files', 'metadata_path']]

function saveLicenseFiles(directory) {
  if (!fs.existsSync(directory)) return []
  const licenses = []
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    if (!entry.isFile() || !/^(LICENSE|LICENCE|COPYING|NOTICE)(\..*)?$/i.test(entry.name)) continue
    const contents = fs.readFileSync(path.join(directory, entry.name))
    const digest = createHash('sha256').update(contents).digest('hex')
    const filename = `${digest}.txt`
    if (!fs.existsSync(path.join(licenseDirectory, filename))) fs.writeFileSync(path.join(licenseDirectory, filename), contents)
    licenses.push(`LICENSES/${filename}`)
  }
  return licenses
}

for (const [location, item] of Object.entries(lock.packages || {})) {
  if (!location.startsWith('node_modules/')) continue
  const packagePath = path.join(root, location)
  rows.push(['npm', item.name || location.replace(/^node_modules\//, ''), item.version || '', item.license || 'UNKNOWN', saveLicenseFiles(packagePath).join('; '), location])
}

const pythonRoot = path.join(root, 'backend', '.venv')
const sitePackages = process.platform === 'win32'
  ? path.join(pythonRoot, 'Lib', 'site-packages')
  : fs.existsSync(path.join(pythonRoot, 'lib'))
    ? path.join(pythonRoot, 'lib', fs.readdirSync(path.join(pythonRoot, 'lib')).find(name => name.startsWith('python')), 'site-packages')
    : ''
if (sitePackages && fs.existsSync(sitePackages)) {
  for (const entry of fs.readdirSync(sitePackages).filter(name => name.endsWith('.dist-info'))) {
    const metadataPath = path.join(sitePackages, entry, 'METADATA')
    if (!fs.existsSync(metadataPath)) continue
    const metadata = fs.readFileSync(metadataPath, 'utf8')
    const name = metadata.match(/^Name: (.+)$/m)?.[1] || entry.replace(/\.dist-info$/, '')
    const version = metadata.match(/^Version: (.+)$/m)?.[1] || ''
    const expression = metadata.match(/^License-Expression: (.+)$/m)?.[1]
    const legacy = metadata.match(/^License: (.+)$/m)?.[1]
    const classifiers = [...metadata.matchAll(/^Classifier: License :: (.+)$/gm)].map(match => match[1])
    const license = expression || (legacy && !['UNKNOWN', ''].includes(legacy.trim()) ? legacy.trim() : classifiers.join('; ') || 'UNKNOWN')
    rows.push(['python', name, version, license, saveLicenseFiles(path.dirname(metadataPath)).join('; '), path.relative(root, metadataPath)])
  }
}

fs.mkdirSync(path.dirname(destination), { recursive: true })
const csv = rows.map(row => row.map(value => `"${String(value).replace(/"/g, '""')}"`).join(',')).join('\n') + '\n'
fs.writeFileSync(destination, csv, 'utf8')
const unknown = rows.filter(row => row[3] === 'UNKNOWN').length - 1
console.log(`Wrote ${rows.length - 1} dependency entries and ${fs.readdirSync(licenseDirectory).length} distinct license texts to ${destination}; ${unknown} require manual license metadata review.`)
if (unknown && process.argv.includes('--require-known')) process.exitCode = 1
