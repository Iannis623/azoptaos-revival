import worker from '../worker/index.js'
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const sql=new DatabaseSync(':memory:')
sql.exec(readFileSync('drizzle/0000_rooms.sql','utf8'))
const DB={prepare(q) {
  const statement=sql.prepare(q)
  return {bind(...args){return {all:()=>({results:statement.all(...args)}),run:()=>({meta:statement.run(...args)})}}}
}, batch:arr=>arr.map(x=>x.run())}
const ip='93.184.216.34'
async function call(data,addr=ip) {
 const body=JSON.stringify(data)
 const req=new Request('https://example.test/v1/instances',body?{method:'POST',headers:{'CF-Connecting-IP':addr,'content-type':'application/json','content-length':String(body.length)},body}:undefined)
 return worker.fetch(req,{DB})
}
const row={name:'River',token:'c'.repeat(64),loginPort:40010,worldPort:40000,remove:false,address:'127.0.0.1'}
const list=async()=>await (await call()).json()
assert.deepEqual(await (await call({probe:true})).json(),{address:ip})
assert.deepEqual(await list(),[])
assert.equal((await call(row,'127.0.0.1')).status,422)
for (const item of [{loginPort:80},{worldPort:40010},{name:'a\nb'},{name:'x'.repeat(30)},{token:'no'}])
  assert.equal((await call({...row,...item})).status,400)
assert.equal((await call(row)).status,200)
assert.equal((await call({...row,token:'e'.repeat(64)})).status,409)
assert.equal((await call({...row,worldPort:41000})).status,409)
assert.equal((await call({...row,loginPort:40000,worldPort:40010})).status,409)
assert.equal((await call({...row,name:'Cliffs'})).status,200)
assert.deepEqual(await list(),[{name:'Cliffs',loginPort:40010,worldPort:40000,id:'az-93-184-216-34-40010',address:ip}])
await call({...row,remove:true,token:'e'.repeat(64)})
assert.equal((await list()).length,1)
await call({...row,remove:true})
assert.deepEqual(await list(),[])
for(let i=0;i<5;i++) assert.equal((await call({...row,loginPort:40010+i,worldPort:40000+i})).status,i<4?200:409)
for(let i=1;i<=29;i++) assert.equal((await call(row,'93.184.215.'+i)).status,i<29?200:409)
assert.equal((await list()).length,32)
const base=Date.now()
Date.now=()=>base+66000
assert.deepEqual(await list(),[])
assert.equal((await call({...row,token:'e'.repeat(64)})).status,200)
console.log('PASS directory lease, privacy, ownership, expiry, capacity and removal')
