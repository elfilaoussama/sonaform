// Use public releases only. Never infer a Mac package from a Windows release.
const repository = 'elfilaoussama/sonaform'
const releasesURL = 'https://github.com/' + repository + '/releases'
const files = {
  windows: v => 'Sonaform-' + v + '-windows-x64-setup.exe',
  ubuntu: v => 'sonaform_' + v + '_amd64.deb',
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

export function updateLinks(root, releases) {
  const selected = selectDownloads(releases)
  let latest = null
  for (const link of root.querySelectorAll('[data-platform]')) {
    const item = selected[link.dataset.platform]
    if (!item || newer(link.dataset.version, item.version)) continue
    link.href = item.url
    link.dataset.version = item.version
    link.querySelector('small').textContent = 'v' + item.version + ' · ' +
      Math.round(item.size / 1000000) + ' MB'
    if (newer(item.version, latest?.version)) latest = item
  }
  if (latest) {
    const notes = root.querySelector('#release-notes')
    if (notes.dataset.version && newer(notes.dataset.version, latest.version)) return
    notes.dataset.version = latest.version
    notes.href = latest.details
    notes.textContent = 'What’s new in ' + latest.version + ' ↗'
  }
}

let checking = false
let checkedAt = 0
async function refresh() {
  if (checking || document.hidden) return
  checking = true
  checkedAt = Date.now()
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 8000)
  try {
    const response = await fetch('https://api.github.com/repos/' + repository + '/releases?per_page=30', {
      credentials: 'omit', referrerPolicy: 'no-referrer', redirect: 'error',
      cache: 'no-cache', signal: controller.signal
    })
    if (response.ok) updateLinks(document, await response.json())
  } catch {
    // The page already contains working download links for offline or rate-limited visitors.
  } finally {
    checking = false
    clearTimeout(timer)
  }
}

if (typeof document !== 'undefined') {
  refresh()
  setInterval(refresh, 15 * 60 * 1000)
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && Date.now() - checkedAt > 5 * 60 * 1000) refresh()
  })
  window.addEventListener('pageshow', event => { if (event.persisted) refresh() })
}
