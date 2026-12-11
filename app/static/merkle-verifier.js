/* TrustLedger v1 Merkle proofs: SHA-256 of concatenated ASCII hex, odd nodes duplicated. */
"use strict";
const digestOK = x => typeof x === "string" && /^[0-9a-f]{64}$/.test(x) && x.length === 64;
async function verifyInclusion(proof, anchor, expectedSeq, cryptoImpl = globalThis.crypto) {
  const invalid = {ok: false, computed: null};
  if (!proof || !anchor || proof.version !== 1 || !Number.isSafeInteger(proof.entries) ||
      !Number.isSafeInteger(proof.seq) || proof.seq !== expectedSeq || proof.seq < 1 ||
      proof.seq > proof.entries || proof.entries !== anchor.entries || proof.entries !== anchor.last_seq ||
      !digestOK(proof.leaf_hash) || !digestOK(anchor.merkle_root) || !Array.isArray(proof.siblings)) return invalid;
  let h = proof.leaf_hash, i = proof.seq - 1, width = proof.entries, k = 0;
  while (width > 1) {
    const sibling = proof.siblings[k++];
    if (!digestOK(sibling) || (width % 2 && i === width - 1 && sibling !== h)) return invalid;
    const pair = i % 2 ? sibling + h : h + sibling;
    const bytes = await cryptoImpl.subtle.digest("SHA-256", new TextEncoder().encode(pair));
    h = Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, "0")).join("");
    i = Math.floor(i / 2); width = Math.ceil(width / 2);
  }
  return {ok: k === proof.siblings.length && h === anchor.merkle_root, computed: h};
}
if (typeof module !== "undefined" && module.exports) module.exports = {verifyInclusion};

if (typeof document !== "undefined") {
  const el = id => document.getElementById("merkle-" + id);
  const form = el("form");
  if (form) {
    const pick = el("anchor"), seq = el("seq"), file = el("file"), run = el("run"), tamper = el("tamper");
    let saved = null, busy = false;
    const repo = "https://raw.githubusercontent.com/Saipranav0816/trustledger/";
    // First EXPO anchor pinned to its publication commit. Later anchors use the named branch
    // unless an auditor supplies a separately retained copy.
    const pins = {"2026-12-11-58-c8fa76a0dcc2.json": "7d47b8abcc31ed08e26d6e607254c6de0a1560cf"};
    function step(message) {
      const li = document.createElement("li"); li.textContent = message; el("steps").appendChild(li);
    }
    function status(title, message, tone) {
      el("result").hidden = false; el("status").textContent = title; el("message").textContent = message;
      el("result").style.background = tone === "good" ? "var(--ok-soft)" : tone === "bad" ? "var(--bad-soft)" : "";
    }
    function reset() {
      saved = null; tamper.disabled = true; el("result").hidden = true;
      el("detail").hidden = true; el("steps").replaceChildren(); const v=el("visual");if(v){v.hidden=true;v.replaceChildren();}
    }
    function bounds() {
      const n = Number(pick.selectedOptions[0]?.dataset.count || 0);
      seq.max = String(n); if (Number(seq.value) > n || Number(seq.value) < 1) seq.value = String(Math.min(25,n));
      run.disabled = !n; reset();
    }
    async function json(url, external = false) {
      const response = await fetch(url, {cache:"no-store", credentials: external ? "omit" : "same-origin", signal:AbortSignal.timeout(20000)});
      if (!response.ok) throw new Error("HTTP " + response.status + " from " + (external ? "GitHub" : "proof API"));
      return response.json();
    }
    function details(proof, anchor, result, source, url) {
      el("detail").hidden = false; el("leaf").textContent = proof.leaf_hash;
      el("computed").textContent = result.computed || "Invalid proof structure";
      el("root").textContent = anchor.merkle_root; el("source").textContent = source;
      el("github").hidden = !url; if (url) el("github").href = url;
      el("save-proof").disabled = !saved; el("save-anchor").disabled = !saved;
      const visual=el("visual");if(visual){visual.replaceChildren();visual.hidden=false;
        function node(label,hash,match){const n=document.createElement("div");n.className="ex-merkle-node";if(match!==undefined)n.dataset.match=String(match);const b=document.createElement("b");b.textContent=label;const c=document.createElement("code");c.textContent=String(hash||"Unavailable");n.append(b,c);visual.append(n)}
        function arrow(){const a=document.createElement("span");a.className="ex-merkle-arrow";a.textContent="↓";a.setAttribute("aria-hidden","true");visual.append(a)}
        node("Selected leaf",proof.leaf_hash);let index=Number(proof.seq)-1;for(const [k,sibling] of (Array.isArray(proof.siblings)?proof.siblings:[]).entries()){arrow();node("Level "+(k+1)+" · "+(index%2?"left":"right")+" sibling",sibling);index=Math.floor(index/2)}arrow();node("Computed root",result.computed,result.ok);node("Trusted root",anchor.merkle_root,result.ok);
      }
    }
    function saveJson(name, data) {
      const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)], {type:"application/json"}));
      const a = document.createElement("a"); a.href = url; a.download = name; a.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
    }
    pick.addEventListener("change", bounds); seq.addEventListener("input", reset); file.addEventListener("change", reset);
    bounds();
    form.addEventListener("submit", async e => {
      e.preventDefault(); if (busy) return;
      reset(); const name = pick.value, number = Number(seq.value), chosen = file.files[0];
      if (!/^[0-9]{4}-[0-9]{2}-[0-9]{2}(?:-[0-9]+-[0-9a-f]{12})?\.json$/.test(name) ||
          !Number.isSafeInteger(number) || number < 1 || number > Number(seq.max)) return;
      busy = true; run.disabled = true; pick.disabled = seq.disabled = file.disabled = true;
      status("Verifying…", "Fetching the proof and a separately sourced anchor.", "neutral");
      try {
        if (!globalThis.crypto?.subtle) throw new Error("Web Crypto requires HTTPS or localhost");
        const proof = await json("/api/anchors/" + encodeURIComponent(name) + "/proof/" + number);
        step("Received proof for record #" + number + " from the live ledger API.");
        let anchor, source, url = null;
        if (chosen) {
          if (chosen.size > 65536) throw new Error("Anchor file is too large");
          anchor = JSON.parse(await chosen.text()); source = "Your separately supplied file: " + chosen.name;
        } else {
          const rev = pins[name] || "expo-final";
          url = repo + rev + "/anchors/" + encodeURIComponent(name);
          anchor = await json(url, true);
          source = pins[name] ? "GitHub publication commit " + rev : "GitHub expo-final branch (mutable reference)";
        }
        step("Loaded trusted root from " + source + ".");
        const result = await verifyInclusion(proof, anchor, number);
        step("Calculated SHA-256 inclusion path locally in your browser (" + (Array.isArray(proof.siblings) ? proof.siblings.length : 0) + " sibling hashes).");
        saved = {proof, anchor, source, url, number};
        details(proof, anchor, result, source, url);
        if (result.ok) {
          status("PASS · Record hash verified", "Record #" + number + " belongs to the supplied published snapshot.", "good");
          tamper.disabled = false;
        } else status("FAIL · Proof does not match", "The supplied proof cannot reproduce the trusted root.", "bad");
      } catch (err) {
        status("Verification unavailable", "Could not complete verification: " + err.message + ". If GitHub is unreachable, upload a separately obtained anchor JSON. No pass is assumed.", "neutral");
      } finally { busy = false; run.disabled = false; pick.disabled = seq.disabled = file.disabled = false; }
    });
    tamper.addEventListener("click", async () => {
      if (!saved || busy) return;
      busy = true; tamper.disabled = true; run.disabled = true; pick.disabled = seq.disabled = file.disabled = true;
      const original = saved;
      try {
        const proof = {...original.proof, leaf_hash: (original.proof.leaf_hash[0] === "0" ? "1" : "0") + original.proof.leaf_hash.slice(1)};
        const result = await verifyInclusion(proof, original.anchor, original.number);
        el("steps").replaceChildren(); step("Changed one character in a local copy of the leaf hash."); step("Recomputed the proof against the unchanged trusted root.");
        details(proof, original.anchor, result, original.source, original.url);
        el("save-proof").disabled = true;
        status(result.ok ? "Unexpected simulation result" : "FAIL · Simulated tampering detected", "Simulation only. The original ledger and anchor remain unchanged. Verify again to restore the live result.", result.ok ? "neutral" : "bad");
      } catch (err) { status("Simulation unavailable", err.message, "neutral"); }
      finally { busy = false; run.disabled = false; pick.disabled = seq.disabled = file.disabled = false; }
    });
    el("save-proof").addEventListener("click",()=>{if(saved)saveJson("proof.json",saved.proof);});
    el("save-anchor").addEventListener("click",()=>{if(saved)saveJson("trusted-anchor.json",saved.anchor);});
  }
}
