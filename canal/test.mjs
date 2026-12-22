import {test} from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'

const worker = execFileSync('python3',['-IB',fileURLToPath(new URL('compilar.py',import.meta.url))])
const {serve} = await import('data:text/javascript;base64,'+worker.toString('base64'))
const url = 'https://unifi.jonatancastro.com'
const sha = 'a'.repeat(64)
const release = '/estable/1.4.11/'+sha
const preview = '/ensayo/1.4.11/'+sha

function fixture() {
  const values = new Map(), expires = new Map()
  const kv = {
    async get(k,kind) {
      if (!values.has(k)) return null
      if (kind==='json') return JSON.parse(values.get(k))
      return new Response(values.get(k)).body
    },
    async put(k,v,opts) {
      if (opts?.expirationTtl) expires.set(k,opts.expirationTtl)
      values.set(k,typeof v==='string' ? v : await new Response(v).text())
    }
  }
  const get = (path,method='GET',ok=false,headers={})=>{
    const params = method==='PUT'?{method,body:'ZIP',headers:{'content-length':'3'}}:{method,headers}
    return serve(new Request(url+path,params),kv,ok ? async()=>true:undefined)
  }
  return {values,expires,get}
}

test('la espera no instala nada ni muestra archivos de prueba',async()=>{
  const {get}=fixture()
  const shell=await (await get('/')).text()
  assert.match(shell,/Aún no hay una versión estable/)
  assert.doesNotMatch(shell,/curl|app.zip/)
  assert.deepEqual(await (await get('/version.json')).json(),{estable:null})
  assert.match(await (await get('/','GET',false,{accept:'text/html'})).text(),/EN PREPARACIÓN/)
  for(const name of ['/main','/v1.4.11','/app.zip',release+'/app.zip',preview+'/inicio.sh'])
    assert.equal((await get(name)).status,404)
})

test('ensayo privado temporal, sin promoción ni lectura anónima',async()=>{
  const {values,expires,get}=fixture()
  assert.equal((await get(preview+'/app.zip','PUT')).status,404)
  assert.equal((await get(preview+'/app.zip','PUT',true)).status,200)
  assert.equal(expires.get(preview),900)
  assert.equal((await get(preview+'/app.zip')).status,404)
  assert.equal((await get(preview+'/activar','POST',true)).status,404)
  assert.equal((await get(release+'/activar','POST',true)).status,404)
  assert.equal(values.has('estable'),false)
  const script=await(await get(preview+'/inicio.sh','GET',true)).text()
  assert.match(script,/UNIFI_ENSAYO/)
  assert.ok(script.includes(url+preview+'/app.zip'))
  execFileSync('bash',['-n'],{input:script})
})

test('se publica de forma explícita y una versión anterior no sustituye a la activa',async()=>{
  const {values,get}=fixture()
  await get(release+'/app.zip','PUT',true)
  assert.equal((await get(release+'/app.zip')).status,404)
  assert.equal((await get(release+'/activar','POST')).status,404)
  assert.equal((await get(release+'/activar','POST',true)).status,200)
  assert.equal(await (await get(release+'/app.zip')).text(),'ZIP')
  const sh=await (await get('/')).text()
  assert.ok(sh.includes(url+release+'/app.zip'))
  assert.match(sh,/sha256sum/)
  assert.doesNotMatch(sh,/Bearer|@[A-Z]+@/)
  execFileSync('bash',['-n'],{input:sh})
  assert.equal((await get(release+'/app.zip','PUT',true)).status,409)
  for(const v of ['1.4.9','1.4.11']) {
    const path='/estable/'+v+'/'+'b'.repeat(64)
    await get(path+'/app.zip','PUT',true)
    assert.equal((await get(path+'/activar','POST',true)).status,409)
  }
  assert.deepEqual(JSON.parse(values.get('estable')),{version:'1.4.11',sha})
})

test('el dominio, la versión y los métodos deben coincidir',async()=>{
  const {get}=fixture()
  for (const bad of [release.replace('1.4.11','1.4.11-beta'),release.replace('1.4.11','1.4.011'),'/stable/1.4.11/'+sha])
    assert.equal((await get(bad+'/app.zip','PUT',true)).status,404)
  assert.equal((await get('/','POST',true)).status,404)
  assert.equal((await get('/?trial=1')).status,404)
  assert.equal((await serve(new Request('https://example.org/'),{})).status,404)
})

test('preparar la 1.4.12 mantiene la 1.4.11 hasta activar y el enlace queda igual', async()=>{
  const {get} = fixture()
  const next = '/estable/1.4.12/'+'c'.repeat(64)
  for(const path of [release,next]) {
    assert.equal((await get(path+'/app.zip','PUT',true)).status,200)
    if(path===next) {
      assert.ok((await (await get('/')).text()).includes(release+'/app.zip'))
      assert.equal((await get(next+'/app.zip')).status,404)
    }
    assert.equal((await get(path+'/activar','POST',true)).status,200)
    const launcher = await (await get('/')).text()
    assert.ok(launcher.includes(path+'/app.zip'))
    assert.equal(launcher,await (await get('/install.sh')).text())
    assert.equal((await get(path+'/app.zip')).status,200)
  }
  assert.equal((await get(release+'/app.zip')).status,404)
  assert.equal((await get(preview+'/app.zip')).status,404)
  assert.match(await (await get('/','GET',false,{accept:'text/html'})).text(),/ESTABLE · 1\.4\.12/)
})
