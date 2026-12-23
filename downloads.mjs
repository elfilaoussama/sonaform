// Use public releases only. Never infer a Mac package from a Windows release.
const repository = 'elfilaoussama/sonaform'
const releasesURL = 'https://github.com/' + repository + '/releases'
const files = {
  windows: v => 'Sonaform-' + v + '-windows-x64-setup.exe',
  ubuntu: v => 'sonaform_' + v + '_amd64.deb',
  mac: v => 'Sonaform-' + v + '-macos.pkg',
  silicon: v => 'Sonaform-' + v + '-macos-arm64.dmg',
  intel: v => 'Sonaform-' + v + '-macos-x86_64.dmg'
}

export function newer(a, b) {
  if (!b) return true
  const left = a.split('.').map(Number)
  const right = b.split('.').map(Number)
  for (let i = 0; i < 3; i++) {
    if (left[i] !== right[i]) return left[i] > right[i]
  }
  return false
}

export function selectDownloads(releases) {
  const result = {}
  if (!Array.isArray(releases)) return result
  for (const r of releases) {
    if (r?.draft !== false || r.prerelease !== false || !r.published_at ||
        !Array.isArray(r.assets) || typeof r.tag_name !== 'string' ||
        !/^v(?:0|[1-9]\d{0,4})(?:\.(?:0|[1-9]\d{0,4})){2}$/.test(r.tag_name) ||
        r.html_url !== releasesURL + '/tag/' + r.tag_name) continue
    const version = r.tag_name.slice(1)
    for (const [platform, filename] of Object.entries(files)) {
      if (!newer(version, result[platform]?.version)) continue
      const name = filename(version)
      const url = releasesURL + '/download/' + r.tag_name + '/' + name
      const asset = r.assets.find(a => a?.name === name && a.state === 'uploaded' &&
        Number.isSafeInteger(a.size) && a.size > 0 && a.browser_download_url === url)
      if (!asset) continue
      result[platform] = {version, url, size: asset.size, details: r.html_url}
    }
  }
  return result
}

// Older releases have two images. Never infer Intel from the MacIntel
// platform string, which is also sent by browsers on Apple silicon.
export async function legacyMac(data) {
  if (data?.platform !== 'macOS' || !data.getHighEntropyValues) return null
  try {
    const {architecture} = await data.getHighEntropyValues(['architecture'])
    return architecture === 'arm' ? 'silicon' : architecture === 'x86' ? 'intel' : null
  } catch { return null }
}

export function setMacDownload(root, platform) {
  const card = root.querySelector('#mac-download')
  if (!card || card.dataset.universal || !['intel', 'silicon'].includes(platform)) return
  const image = root.querySelector('[data-platform="' + platform + '"]')
  if (!image || newer(card.dataset.version, image.dataset.version)) return
  card.href = image.href
  card.dataset.version = image.dataset.version
  card.querySelector('small').textContent = image.querySelector('small').textContent
}

let macPlatform = null
export function updateLinks(root, releases) {
  const selected = selectDownloads(releases)
  let latest = null
  for (const link of root.querySelectorAll('[data-platform]')) {
    const item = selected[link.dataset.platform]
    if (!item || newer(link.dataset.version, item.version)) continue
    link.href = item.url
    link.dataset.version = item.version
    link.querySelector('small').textContent = 'v' + item.version + ' (' +
      Math.round(item.size / 1000000) + ' MB)'
    if (newer(item.version, latest?.version)) latest = item
  }
  const card = root.querySelector('#mac-download')
  if (card && selected.mac && !newer(card.dataset.version, selected.mac.version)) {
    const pkg = selected.mac
    card.href = pkg.url
    card.dataset.universal = 'true'
    card.dataset.version = pkg.version
    card.querySelector('small').textContent = 'v' + pkg.version + ' (' +
      Math.round(pkg.size / 1000000) + ' MB)'
    root.querySelector('#mac-options').hidden = true
    if (newer(pkg.version, latest?.version)) latest = pkg
  } else if (macPlatform) setMacDownload(root, macPlatform)
  if (latest) {
    const notes = root.querySelector('#release-notes')
    if (notes.dataset.version && newer(notes.dataset.version, latest.version)) return
    notes.dataset.version = latest.version
    notes.href = latest.details
    notes.querySelector('span').textContent = 'What’s new in ' + latest.version
  }
}

// Store only public release metadata. Validate cached links like network responses.
const snapshotKey = 'sonaform.public-downloads.v1'
const interval = 5 * 60 * 1000
let known = []
let checking = false
let checkedAt = 0

export function snapshot(releases) {
  const chosen = selectDownloads(releases)
  const grouped = new Map()
  for (const item of Object.values(chosen)) {
    const tag = 'v' + item.version
    if (!grouped.has(tag)) grouped.set(tag, {
      tag_name: tag, html_url: item.details, draft: false, prerelease: false,
      published_at: true, assets: []
    })
    grouped.get(tag).assets.push({
      name: item.url.split('/').pop(), state: 'uploaded',
      size: item.size, browser_download_url: item.url
    })
  }
  return [...grouped.values()]
}

function restore() {
  try {
    const cached = JSON.parse(localStorage.getItem(snapshotKey))
    if (Array.isArray(cached)) known = snapshot([...known, ...cached])
  } catch { /* Storage can be disabled. */ }
  if (known.length) updateLinks(document, known)
}

async function refresh() {
  if (checking || document.hidden) return
  checking = true
  checkedAt = Date.now()
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 10000)
  try {
    const response = await fetch('https://api.github.com/repos/' + repository + '/releases?per_page=100', {
      credentials: 'omit', referrerPolicy: 'no-referrer', redirect: 'error',
      cache: 'no-cache', signal: controller.signal
    })
    if (!response.ok) return
    const releases = await response.json()
    if (!Array.isArray(releases)) return
    const fresh = snapshot(releases)
    if (!fresh.length) return
    // Keep older platform builds if a newer release only ships on one OS.
    known = snapshot([...fresh, ...known])
    updateLinks(document, known)
    localStorage.setItem(snapshotKey, JSON.stringify(known))
  } catch {
    // Retain the last validated links when offline, rate limited or storage is blocked.
  } finally {
    checking = false
    clearTimeout(timer)
  }
}

if (typeof document !== 'undefined') {
  restore()
  legacyMac(navigator.userAgentData).then(platform => {
    macPlatform = platform
    setMacDownload(document, platform)
  })
  refresh()
  const checkIfDue = () => {
    if (Date.now() - checkedAt >= interval) refresh()
  }
  setInterval(checkIfDue, 60000)
  document.addEventListener('visibilitychange', checkIfDue)
  window.addEventListener('online', refresh)
  window.addEventListener('pageshow', event => { if (event.persisted) checkIfDue() })
  window.addEventListener('storage', event => { if (event.key === snapshotKey) restore() })
}
