const {test} = require("node:test");
const assert = require("node:assert/strict");
const {webcrypto} = require("node:crypto");
const {execFileSync} = require("node:child_process");
const {verifyInclusion} = require("../app/static/merkle-verifier.js");
const fixtures = JSON.parse(execFileSync("python", ["-c", `
import hashlib,json
from verify import merkle_root,inclusion_proof
rows=[]
for n in (1,2,3,5,8,17,58):
    hashes=[hashlib.sha256(str(i).encode()).hexdigest() for i in range(n)]
    anchor=dict(entries=n,last_seq=n,merkle_root=merkle_root(hashes))
    for seq in range(1,n+1):
        rows.append([inclusion_proof(hashes,seq),anchor])
print(json.dumps(rows))
`],{encoding:"utf8"}));
test("browser verifier matches Python for every fixture, rejects mutations",async()=>{
  for (const [p,a] of fixtures) {
    assert.equal((await verifyInclusion(p,a,p.seq,webcrypto)).ok,true);
    const changed=(p.leaf_hash[0]==="0"?"1":"0")+p.leaf_hash.slice(1);
    for(const q of [{...p,leaf_hash:changed},{...p,siblings:[...p.siblings,"0".repeat(64)]},{...p,entries:p.entries+1}])
      assert.equal((await verifyInclusion(q,a,p.seq,webcrypto)).ok,false);
    assert.equal((await verifyInclusion(p,a,p.seq+1,webcrypto)).ok,false);
    assert.equal((await verifyInclusion(p,{...a,merkle_root:"0".repeat(64)},p.seq,webcrypto)).ok,false);
  }
});
