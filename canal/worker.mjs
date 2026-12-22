// Worker independiente. Solo necesita un enlace KV llamado VERSIONES.
const ORIGIN = 'https://unifi.jonatancastro.com'
const REPO = 'jcastro/unifi-app-store'
const ISSUER = 'https://token.actions.githubusercontent.com'
const FLOW = REPO + '/.github/workflows/canal.yml@refs/heads/main'
const BOOT = /*INICIO*/null
const SEMVER = /^(0|[1-9]\d{0,6})\.(0|[1-9]\d{0,6})\.(0|[1-9]\d{0,6})$/
const SHA = /^[a-f0-9]{64}$/
const text = 'text/plain; charset=utf-8'
const html = 'text/html; charset=utf-8'
const zip = 'application/zip'
const response = (body, status = 200, type = text) => new Response(body, {
  status, headers: {'Content-Type': type, 'Cache-Control': 'private, no-store, no-transform',
    'X-Content-Type-Options': 'nosniff', 'Vary': 'Accept', 'Referrer-Policy': 'no-referrer',
    'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"}
})
const missing = () => response('No disponible.\n', 404)
const invalid = () => response('Versión no válida.\n', 409)
const valid = r => r && SEMVER.test(r.version) && SHA.test(r.sha)
const bytes = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0))
const decode = s => JSON.parse(new TextDecoder().decode(bytes(s)))

// GitHub firma la identidad y el destino exacto. No se guarda ningún token.
export async function allowed(req, path) {
  try {
    const value = req.headers.get('Authorization') || ''
    if (value.length > 12000 || !/^Bearer [\w-]+\.[\w-]+\.[\w-]+$/.test(value)) return false
    const [head, body, signature] = value.slice(7).split('.')
    const h = decode(head), c = decode(body), now = Date.now()/1000
    if (h.alg !== 'RS256' || typeof h.kid !== 'string' || h.crit || c.iss !== ISSUER ||
        c.aud !== ORIGIN + path || c.repository !== REPO || c.repository_id !== '1505980478' ||
        c.repository_owner_id !== '190036' || c.workflow_ref !== FLOW || c.ref !== 'refs/heads/main' ||
        !['workflow_run', 'workflow_dispatch', 'schedule'].includes(c.event_name) ||
        ![c.exp,c.nbf,c.iat].every(Number.isFinite) || c.exp <= now || c.exp > now + 900 ||
        c.nbf > now + 10 || c.iat > now + 10 || c.iat < now - 900) return false
    const res = await fetch(ISSUER + '/.well-known/jwks', {redirect:'error', cf:{cacheTtl:600}})
    if (!res.ok) return false
    const jwk = (await res.json()).keys.find(k => k.kid === h.kid && k.kty === 'RSA' && k.use === 'sig')
    if (!jwk) return false
    const alg = 'RSASSA-PKCS1-v1_5'
    const key = await crypto.subtle.importKey('jwk', jwk, {name:alg,hash:'SHA-256'}, false, ['verify'])
    return crypto.subtle.verify(alg, key, bytes(signature), new TextEncoder().encode(head + '.' + body))
  } catch { return false }
}

function script(r, path, test) {
  return BOOT.replace('@VERSION@',r.version).replace('@DIGEST@',r.sha)
    .replace('@URL@',ORIGIN+path+'/app.zip')
    .replace('@AUTH@',test ? 'printf "Authorization: Bearer %s\\n" "$UNIFI_ENSAYO" | ' : '')
    .replace('@CONFIG@',test ? '--header @- ' : '')
}

function page(r) {
  const section = r
    ? '<span>ESTABLE · '+r.version+'</span><h1>Instala en tu UniFi</h1><p>Guarda una copia de seguridad. En UniFi Network, abre Dispositivos → tu router → Ajustes → Debug. Revisa el instalador antes de pegar este comando.</p><pre>curl -fsS '+ORIGIN+' | bash</pre><p>Elige las aplicaciones y confirma la instalación en el asistente. Los cambios por consola pueden afectar a la garantía.</p><a href="/install.sh">Ver instalador</a> · <a href="/version.json">Versión y SHA-256</a>'
    : '<span>EN PREPARACIÓN</span><h1>UniFi App Store</h1><p>El instalador de AdGuard Home y Tailscale estará disponible aquí cuando se publique la primera versión estable.</p>'
  return '<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>UniFi App Store</title><style>body{margin:0 auto;padding:14vh 7vw;max-width:660px;background:#0b1524;color:#edf6ff;font:18px/1.6 system-ui}span,a{color:#69ddc9}span{font:bold 14px monospace;letter-spacing:.13em}h1{font-size:clamp(34px,6vw,58px);letter-spacing:-.05em;line-height:1.04}p{color:#c3d4ea}pre{padding:18px;background:#172b44;white-space:pre-wrap;overflow-wrap:anywhere;border-radius:10px;font-size:16px}footer{margin-top:4rem;font-size:14px;color:#92aacc}</style><main>'+section+'</main><footer>Proyecto independiente de Jonatan Castro · Sin afiliación con Ubiquiti</footer></html>'
}

function newer(a,b) {
  const x = a.split('.').map(Number), y = b.split('.').map(Number)
  for (let i=0;i<3;i++) if (x[i]!==y[i]) return x[i]>y[i]
  return false
}

export async function serve(req, kv, verify = allowed) {
  const u = new URL(req.url), m = req.method, p = u.pathname
  if (u.origin !== ORIGIN || u.search) return missing()
  const read = m === 'GET' || m === 'HEAD'
  if (read && ['/', '/install.sh', '/version.json'].includes(p)) {
    const r = await kv.get('estable','json')
    if (r && !valid(r)) return invalid()
    if (p === '/version.json') return response(JSON.stringify({estable:r}),200,'application/json')
    if (p === '/' && (req.headers.get('Accept') || '').includes('text/html')) return response(page(r),200,html)
    if (!r) return response("# UniFi App Store\nprintf '%s\\n' 'Aún no hay una versión estable. No se ha instalado nada.' >&2\nfalse\n")
    return response(script(r,'/estable/'+r.version+'/'+r.sha,false))
  }
  const match = /^\/(ensayo|estable)\/([\d.]+)\/([a-f0-9]{64})\/(app\.zip|inicio\.sh|activar)$/.exec(p)
  if (!match) return missing()
  const [,channel,version,sha,op] = match, r = {version,sha}
  if (!valid(r)) return missing()
  const test = channel === 'ensayo', path = '/'+channel+'/'+version+'/'+sha
  if (!test && read && op === 'app.zip') {
    const current = await kv.get('estable','json')
    if (current?.sha===sha && current.version===version) {
      const file = await kv.get(path,'stream')
      return file ? response(file,200,zip) : missing()
    }
  }
  if (!await verify(req,path)) return missing()
  if (m === 'PUT' && op === 'app.zip') {
    const size = Number(req.headers.get('Content-Length'))
    if (!(size>0 && size<=25*1024*1024) || !req.body) return response('Tamaño incorrecto',413)
    if (!test && (await kv.get('estable','json'))?.sha === sha) return invalid()
    await kv.put(path, req.body, test ? {expirationTtl:900} : {})
    return response('OK')
  }
  if (read && op === 'app.zip') {
    const file = await kv.get(path,'stream')
    return file ? response(file,200,zip) : missing()
  }
  if (read && op === 'inicio.sh') return response(script(r,path,true))
  // La acción descarga, verifica y ensaya el paquete antes de activar la versión.
  if (!test && m === 'POST' && op === 'activar') {
    const prev = await kv.get('estable','json')
    if (prev && (!valid(prev) || !newer(version,prev.version))) return invalid()
    const file = await kv.get(path,'stream')
    if (!file) return missing()
    await file.cancel()
    await kv.put('estable',JSON.stringify(r))
    return response('OK')
  }
  return missing()
}

export default {
  async fetch(req,env) {
    try { return await serve(req,env.VERSIONES) }
    catch { return response('Descarga temporalmente no disponible.\n',503) }
  }
}
