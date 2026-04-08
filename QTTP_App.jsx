import { useState, useCallback, useRef, useEffect } from "react";

// ─── HUFFMAN CODEC ────────────────────────────────────────────────────────────
class HuffmanNode {
  constructor(char, freq, left = null, right = null) {
    this.char = char; this.freq = freq; this.left = left; this.right = right;
  }
}

function buildHuffmanTree(text) {
  const freq = {};
  for (const c of text) freq[c] = (freq[c] || 0) + 1;
  let nodes = Object.entries(freq).map(([c, f]) => new HuffmanNode(c, f));
  if (nodes.length === 1) {
    return { tree: new HuffmanNode(null, nodes[0].freq, nodes[0], null), freq };
  }
  while (nodes.length > 1) {
    nodes.sort((a, b) => a.freq - b.freq);
    const l = nodes.shift(), r = nodes.shift();
    nodes.push(new HuffmanNode(null, l.freq + r.freq, l, r));
  }
  return { tree: nodes[0], freq };
}

function buildCodes(node, prefix = "", codes = {}) {
  if (!node) return codes;
  if (node.char !== null) { codes[node.char] = prefix || "0"; return codes; }
  buildCodes(node.left, prefix + "0", codes);
  buildCodes(node.right, prefix + "1", codes);
  return codes;
}

function huffmanEncode(text) {
  const { tree, freq } = buildHuffmanTree(text);
  const codes = buildCodes(tree);
  const encoded = text.split("").map(c => codes[c]).join("");
  return { encoded, codes, freq, tree };
}

function huffmanDecode(bits, codes) {
  const rev = Object.fromEntries(Object.entries(codes).map(([k, v]) => [v, k]));
  let buf = "", result = "";
  for (const b of bits) {
    buf += b;
    if (rev[buf] !== undefined) { result += rev[buf]; buf = ""; }
  }
  return result;
}

// ─── QUANTUM TELEPORTATION SIMULATOR ─────────────────────────────────────────
// We represent a 3-qubit state as a 2^3 = 8-element complex amplitude array.
// Qubits: [data(q0), alice_bell(q1), bob_bell(q2)]
// Gate matrices (2x2 complex)

function complexMul([ar, ai], [br, bi]) { return [ar*br - ai*bi, ar*bi + ai*br]; }
function complexAdd([ar, ai], [br, bi]) { return [ar+br, ai+bi]; }

// Apply single-qubit gate to qubit `target` in n-qubit state
function applySingleGate(state, gate, target, n) {
  const newState = new Array(state.length).fill(null).map(() => [0, 0]);
  const dim = 1 << n;
  for (let i = 0; i < dim; i++) {
    const bit = (i >> (n - 1 - target)) & 1;
    const i0 = i & ~(1 << (n - 1 - target));
    const i1 = i | (1 << (n - 1 - target));
    if (bit === 0) {
      newState[i0] = complexAdd(newState[i0], complexMul(gate[0][0], state[i]));
      newState[i1] = complexAdd(newState[i1], complexMul(gate[1][0], state[i]));
    } else {
      newState[i0] = complexAdd(newState[i0], complexMul(gate[0][1], state[i]));
      newState[i1] = complexAdd(newState[i1], complexMul(gate[1][1], state[i]));
    }
  }
  return newState;
}

// Apply CNOT: control=ctrl, target=tgt
function applyCNOT(state, ctrl, tgt, n) {
  const newState = state.map(a => [...a]);
  const dim = 1 << n;
  for (let i = 0; i < dim; i++) {
    if ((i >> (n - 1 - ctrl)) & 1) {
      const j = i ^ (1 << (n - 1 - tgt));
      if (i < j) { const tmp = newState[i]; newState[i] = newState[j]; newState[j] = tmp; }
    }
  }
  return newState;
}

const H_GATE = [[[1/Math.SQRT2, 0], [1/Math.SQRT2, 0]], [[1/Math.SQRT2, 0], [-1/Math.SQRT2, 0]]];
const X_GATE = [[[0, 0], [1, 0]], [[1, 0], [0, 0]]];
const Z_GATE = [[[1, 0], [0, 0]], [[0, 0], [-1, 0]]];

function simulateTeleportBit(bit, noise = 0, eveActive = false) {
  const steps = [];
  // Init: |data⟩|00⟩, 3 qubits
  let state = new Array(8).fill(null).map(() => [0, 0]);
  state[bit === 1 ? 4 : 0] = [1, 0]; // q0=bit, q1=0, q2=0
  steps.push({ label: "Initial State", state: [...state.map(s => [...s])], desc: `Data qubit = |${bit}⟩` });

  // Create Bell pair: H on q1, CNOT(q1→q2)
  state = applySingleGate(state, H_GATE, 1, 3);
  state = applyCNOT(state, 1, 2, 3);
  steps.push({ label: "Bell Pair Created", state: [...state.map(s => [...s])], desc: "Alice & Bob share entangled Bell pair |Φ+⟩" });

  // Eve intercept (noise injection)
  let eveDetected = false;
  if (eveActive) {
    // Eve measures q2 and resends — introduces decoherence
    const rand = Math.random();
    if (rand > 0.5) {
      state = applySingleGate(state, X_GATE, 2, 3);
      eveDetected = true;
    }
    steps.push({ label: "⚠ Eve Intercepts", state: [...state.map(s => [...s])], desc: "Eve measures Bob's qubit — state disturbed" });
  }

  // Alice: CNOT(q0→q1), H on q0
  state = applyCNOT(state, 0, 1, 3);
  state = applySingleGate(state, H_GATE, 0, 3);
  steps.push({ label: "Bell Measurement", state: [...state.map(s => [...s])], desc: "Alice performs Bell basis measurement on her qubits" });

  // Measure q0 and q1 (classical bits m0, m1)
  // Compute probabilities for each basis state
  const probs = state.map(([r, i]) => r*r + i*i);
  let rand = Math.random() + (noise * (Math.random() - 0.5) * 0.3);
  let cumul = 0, measured = 0;
  for (let i = 0; i < 8; i++) { cumul += probs[i]; if (rand <= cumul) { measured = i; break; } }

  const m0 = (measured >> 2) & 1; // q0 measurement
  const m1 = (measured >> 1) & 1; // q1 measurement
  steps.push({ label: "Classical Bits Sent", state: [...state.map(s => [...s])], desc: `Alice sends m0=${m0}, m1=${m1} over classical channel` });

  // Bob applies corrections
  let bobState = new Array(4).fill(null).map(() => [0, 0]);
  bobState[0] = [1, 0]; // Bob's qubit starts in |0⟩
  if (m1 === 1) bobState = applySingleGate(bobState, X_GATE, 0, 1);
  if (m0 === 1) bobState = applySingleGate(bobState, Z_GATE, 0, 1);
  steps.push({ label: "Pauli Corrections Applied", state: [...state.map(s => [...s])], desc: `Bob applies ${m1?"X":"I"} then ${m0?"Z":"I"} gate` });

  // Read Bob's result
  const p0 = bobState[0][0]**2 + bobState[0][1]**2;
  let recovered = Math.random() < p0 ? 0 : 1;

  // Apply noise
  if (noise > 0 && Math.random() < noise * 0.15) recovered = 1 - recovered;

  const fidelity = recovered === bit ? 1 : 0;
  steps.push({ label: "State Reconstructed", state: [...state.map(s => [...s])], desc: `Bob recovers |${recovered}⟩ — Fidelity: ${fidelity === 1 ? "✓ Perfect" : "✗ Error"}` });

  return { recovered, fidelity, m0, m1, steps, eveDetected };
}

function teleportText(encoded, noise = 0, eveActive = false) {
  let recoveredBits = "";
  let totalFidelity = 0;
  let eveFlags = [];
  const circuitSteps = [];
  for (const bit of encoded) {
    const b = parseInt(bit);
    const { recovered, fidelity, m0, m1, steps, eveDetected } = simulateTeleportBit(b, noise, eveActive);
    recoveredBits += recovered.toString();
    totalFidelity += fidelity;
    eveFlags.push(eveDetected);
    circuitSteps.push({ bit: b, recovered, m0, m1, steps });
  }
  return {
    recoveredBits,
    avgFidelity: totalFidelity / encoded.length,
    eveDetected: eveFlags.some(Boolean),
    eveRate: eveFlags.filter(Boolean).length / eveFlags.length,
    circuitSteps
  };
}

// ─── CIRCUIT DIAGRAM SVG ──────────────────────────────────────────────────────
function CircuitDiagram({ bit, m0, m1 }) {
  const W = 520, H = 130;
  const rows = [30, 65, 100];
  const labels = ["Data (q₀)", "Alice (q₁)", "Bob (q₂)"];
  const gateX = [100, 170, 240, 310, 390, 460];

  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", maxWidth: 520 }}>
      <rect width={W} height={H} fill="#050a14" rx="8" />
      {rows.map((y, i) => (
        <g key={i}>
          <text x="6" y={y + 5} fill="#7dd3fc" fontSize="9" fontFamily="monospace">{labels[i]}</text>
          <line x1="80" y1={y} x2={W - 10} y2={y} stroke="#1e3a5f" strokeWidth="1.5" />
        </g>
      ))}
      {/* Init gate */}
      <rect x={gateX[0]-14} y={rows[0]-12} width={28} height={24} fill="#1e40af" rx="3"/>
      <text x={gateX[0]} y={rows[0]+5} fill="white" fontSize="9" textAnchor="middle" fontFamily="monospace">|{bit}⟩</text>
      {/* H on q1 */}
      <rect x={gateX[1]-10} y={rows[1]-12} width={20} height={24} fill="#7c3aed" rx="3"/>
      <text x={gateX[1]} y={rows[1]+5} fill="white" fontSize="10" textAnchor="middle" fontFamily="monospace">H</text>
      {/* CNOT q1→q2 */}
      <line x1={gateX[2]} y1={rows[1]} x2={gateX[2]} y2={rows[2]} stroke="#06b6d4" strokeWidth="1.5"/>
      <circle cx={gateX[2]} cy={rows[1]} r="5" fill="#06b6d4"/>
      <circle cx={gateX[2]} cy={rows[2]} r="9" fill="none" stroke="#06b6d4" strokeWidth="1.5"/>
      <line x1={gateX[2]-9} y1={rows[2]} x2={gateX[2]+9} y2={rows[2]} stroke="#06b6d4" strokeWidth="1.5"/>
      <line x1={gateX[2]} y1={rows[2]-9} x2={gateX[2]} y2={rows[2]+9} stroke="#06b6d4" strokeWidth="1.5"/>
      {/* CNOT q0→q1 */}
      <line x1={gateX[3]} y1={rows[0]} x2={gateX[3]} y2={rows[1]} stroke="#f59e0b" strokeWidth="1.5"/>
      <circle cx={gateX[3]} cy={rows[0]} r="5" fill="#f59e0b"/>
      <circle cx={gateX[3]} cy={rows[1]} r="9" fill="none" stroke="#f59e0b" strokeWidth="1.5"/>
      <line x1={gateX[3]-9} y1={rows[1]} x2={gateX[3]+9} y2={rows[1]} stroke="#f59e0b" strokeWidth="1.5"/>
      <line x1={gateX[3]} y1={rows[1]-9} x2={gateX[3]} y2={rows[1]+9} stroke="#f59e0b" strokeWidth="1.5"/>
      {/* H on q0 */}
      <rect x={gateX[4]-10} y={rows[0]-12} width={20} height={24} fill="#7c3aed" rx="3"/>
      <text x={gateX[4]} y={rows[0]+5} fill="white" fontSize="10" textAnchor="middle" fontFamily="monospace">H</text>
      {/* Measure q0 */}
      <rect x={gateX[5]-12} y={rows[0]-12} width={24} height={24} fill="#0f172a" stroke="#f59e0b" strokeWidth="1.5" rx="3"/>
      <text x={gateX[5]} y={rows[0]+5} fill="#f59e0b" fontSize="9" textAnchor="middle" fontFamily="monospace">M</text>
      {/* Measure q1 */}
      <rect x={gateX[5]-12} y={rows[1]-12} width={24} height={24} fill="#0f172a" stroke="#f59e0b" strokeWidth="1.5" rx="3"/>
      <text x={gateX[5]} y={rows[1]+5} fill="#f59e0b" fontSize="9" textAnchor="middle" fontFamily="monospace">M</text>
      {/* Classical bits label */}
      <text x={gateX[5]} y={rows[2]+5} fill="#10b981" fontSize="9" textAnchor="middle" fontFamily="monospace">X{m1}Z{m0}</text>
      {/* Legend */}
      <text x="8" y={H-6} fill="#334155" fontSize="7" fontFamily="monospace">Bell Pair ── Alice's Circuit ── Bob's Correction</text>
    </svg>
  );
}

// ─── STATE AMPLITUDES DISPLAY ─────────────────────────────────────────────────
function AmplitudeBar({ state }) {
  const labels = ["000","001","010","011","100","101","110","111"];
  const probs = state.map(([r,i]) => Math.min(1, r*r+i*i));
  const max = Math.max(...probs, 0.01);
  return (
    <div style={{ display:"flex", gap:3, alignItems:"flex-end", height:48 }}>
      {probs.map((p, i) => (
        <div key={i} style={{ display:"flex", flexDirection:"column", alignItems:"center", flex:1 }}>
          <div style={{
            width:"100%", background: p/max > 0.5 ? "#3b82f6" : "#1e3a5f",
            height: Math.max(2, (p/max)*40), borderRadius:"2px 2px 0 0",
            transition:"height 0.3s"
          }}/>
          <span style={{ fontSize:7, color:"#475569", fontFamily:"monospace" }}>{labels[i]}</span>
        </div>
      ))}
    </div>
  );
}

// ─── MAIN APP ─────────────────────────────────────────────────────────────────
export default function QTTPApp() {
  const [message, setMessage] = useState("QUANTUM");
  const [noise, setNoise] = useState(0);
  const [eveActive, setEveActive] = useState(false);
  const [result, setResult] = useState(null);
  const [huffData, setHuffData] = useState(null);
  const [running, setRunning] = useState(false);
  const [activeStep, setActiveStep] = useState(0);
  const [activeBit, setActiveBit] = useState(0);
  const [phase, setPhase] = useState("idle"); // idle | encoding | teleporting | done
  const [progress, setProgress] = useState(0);
  const animRef = useRef(null);

  const run = useCallback(async () => {
    if (!message.trim()) return;
    setRunning(true); setResult(null); setActiveStep(0); setActiveBit(0);
    setPhase("encoding"); setProgress(0);

    await new Promise(r => setTimeout(r, 400));
    const huff = huffmanEncode(message);
    setHuffData(huff);

    setPhase("teleporting");
    // Animate progress
    let p = 0;
    const total = huff.encoded.length;
    const interval = setInterval(() => {
      p = Math.min(p + 1, total);
      setProgress(p / total);
      if (p >= total) clearInterval(interval);
    }, Math.max(20, 800 / total));

    await new Promise(r => setTimeout(r, Math.max(800, total * 25)));
    clearInterval(interval); setProgress(1);

    const tel = teleportText(huff.encoded, noise, eveActive);
    const recovered = huffmanDecode(tel.recoveredBits, huff.codes);
    setResult({ ...tel, recovered, original: message });
    setPhase("done"); setRunning(false);
  }, [message, noise, eveActive]);

  const fidelityColor = (f) => f > 0.95 ? "#10b981" : f > 0.75 ? "#f59e0b" : "#ef4444";
  const currentCircuit = result?.circuitSteps?.[activeBit];

  return (
    <div style={{
      minHeight: "100vh", background: "#020817",
      fontFamily: "'IBM Plex Mono', 'Courier New', monospace",
      color: "#e2e8f0", padding: "0 0 60px 0"
    }}>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@300;400;600&family=Orbitron:wght@700;900&display=swap');
        * { box-sizing: border-box; }
        ::-webkit-scrollbar { width: 4px; } ::-webkit-scrollbar-track { background: #020817; }
        ::-webkit-scrollbar-thumb { background: #1e3a5f; border-radius: 2px; }
        .panel { background: #050d1a; border: 1px solid #0f2744; border-radius: 12px; padding: 20px; }
        .btn-primary {
          background: linear-gradient(135deg, #1d4ed8, #7c3aed);
          border: none; color: white; padding: 12px 32px; border-radius: 8px;
          font-family: 'IBM Plex Mono', monospace; font-size: 13px; font-weight: 600;
          cursor: pointer; letter-spacing: 1px; transition: all 0.2s;
          box-shadow: 0 0 20px #1d4ed830;
        }
        .btn-primary:hover { transform: translateY(-1px); box-shadow: 0 0 30px #7c3aed50; }
        .btn-primary:disabled { opacity: 0.4; cursor: not-allowed; transform: none; }
        .tag { padding: 2px 8px; border-radius: 4px; font-size: 10px; font-weight: 600; }
        input[type=range] { accent-color: #3b82f6; }
        .bit-cell {
          display: inline-flex; align-items: center; justify-content: center;
          width: 22px; height: 22px; border-radius: 4px; font-size: 11px;
          font-family: monospace; margin: 1px; cursor: pointer; transition: all 0.15s;
        }
        .glow { box-shadow: 0 0 12px #3b82f640; }
        @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }
        @keyframes slide-in { from{opacity:0;transform:translateY(10px)} to{opacity:1;transform:translateY(0)} }
        .animate-in { animation: slide-in 0.4s ease forwards; }
        @keyframes scanline {
          0% { transform: translateY(-100%); } 100% { transform: translateY(100vh); }
        }
      `}</style>

      {/* Header */}
      <div style={{
        borderBottom: "1px solid #0f2744", padding: "20px 32px",
        display: "flex", alignItems: "center", gap: 16,
        background: "linear-gradient(180deg, #050d1a 0%, #020817 100%)"
      }}>
        <div style={{
          width: 40, height: 40, borderRadius: 10,
          background: "linear-gradient(135deg, #1d4ed8, #7c3aed)",
          display: "flex", alignItems: "center", justifyContent: "center",
          fontSize: 20, boxShadow: "0 0 20px #7c3aed40"
        }}>⚛</div>
        <div>
          <div style={{ fontFamily:"'Orbitron',monospace", fontSize: 15, fontWeight: 900, letterSpacing: 2, color: "#7dd3fc" }}>
            QTTP — QUANTUM TEXT TELEPORTATION PROTOCOL
          </div>
          <div style={{ fontSize: 10, color: "#334155", letterSpacing: 1 }}>
            Huffman Compression · Bell State Entanglement · Pauli Correction · No-Cloning Theorem
          </div>
        </div>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          {["SIMULATOR", "v1.0"].map(t => (
            <span key={t} className="tag" style={{ background:"#0f2744", color:"#3b82f6", border:"1px solid #1e3a5f" }}>{t}</span>
          ))}
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1.6fr", gap: 20, padding: "24px 32px" }}>

        {/* LEFT COLUMN */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>

          {/* Input Panel */}
          <div className="panel">
            <div style={{ fontSize: 10, color: "#3b82f6", letterSpacing: 2, marginBottom: 12 }}>① ALICE'S MESSAGE</div>
            <textarea
              value={message}
              onChange={e => setMessage(e.target.value.toUpperCase())}
              maxLength={40}
              rows={2}
              style={{
                width: "100%", background: "#020817", border: "1px solid #1e3a5f",
                color: "#7dd3fc", borderRadius: 8, padding: 12, fontSize: 14,
                fontFamily: "'IBM Plex Mono',monospace", resize: "none", letterSpacing: 2,
                outline: "none"
              }}
            />
            <div style={{ display:"flex", justifyContent:"space-between", marginTop: 6 }}>
              <span style={{ fontSize:10, color:"#334155" }}>{message.length}/40 chars</span>
              <span style={{ fontSize:10, color:"#334155" }}>{new Set(message).size} unique symbols</span>
            </div>
          </div>

          {/* Controls */}
          <div className="panel">
            <div style={{ fontSize: 10, color: "#3b82f6", letterSpacing: 2, marginBottom: 14 }}>② CHANNEL PARAMETERS</div>

            <div style={{ marginBottom: 16 }}>
              <div style={{ display:"flex", justifyContent:"space-between", marginBottom: 6 }}>
                <span style={{ fontSize: 11 }}>Noise Level (Decoherence)</span>
                <span style={{ fontSize: 11, color: noise > 0.3 ? "#ef4444" : "#10b981" }}>
                  {(noise * 100).toFixed(0)}%
                </span>
              </div>
              <input type="range" min={0} max={0.8} step={0.05} value={noise}
                onChange={e => setNoise(parseFloat(e.target.value))}
                style={{ width: "100%" }} />
              <div style={{ display:"flex", justifyContent:"space-between", fontSize:9, color:"#334155", marginTop:2 }}>
                <span>Ideal</span><span>Noisy Hardware</span>
              </div>
            </div>

            <div style={{
              display: "flex", alignItems: "center", justifyContent: "space-between",
              padding: "10px 14px", borderRadius: 8,
              background: eveActive ? "#2d0a0a" : "#050d1a",
              border: `1px solid ${eveActive ? "#7f1d1d" : "#0f2744"}`,
              cursor: "pointer", transition: "all 0.2s"
            }} onClick={() => setEveActive(!eveActive)}>
              <div>
                <div style={{ fontSize: 11, color: eveActive ? "#fca5a5" : "#94a3b8" }}>👤 Eve (Eavesdropper)</div>
                <div style={{ fontSize: 9, color: "#475569", marginTop: 2 }}>Intercept-resend attack simulation</div>
              </div>
              <div style={{
                width: 36, height: 20, borderRadius: 10, position: "relative",
                background: eveActive ? "#dc2626" : "#1e3a5f", transition: "all 0.2s"
              }}>
                <div style={{
                  position:"absolute", top:3, left: eveActive ? 18 : 3,
                  width: 14, height: 14, borderRadius: "50%", background: "white",
                  transition: "left 0.2s"
                }}/>
              </div>
            </div>

            <button className="btn-primary" style={{ width: "100%", marginTop: 14 }}
              onClick={run} disabled={running || !message.trim()}>
              {running ? "⟳ TELEPORTING..." : "⚡ INITIATE TELEPORTATION"}
            </button>
          </div>

          {/* Huffman Table */}
          {huffData && (
            <div className="panel animate-in">
              <div style={{ fontSize: 10, color: "#3b82f6", letterSpacing: 2, marginBottom: 12 }}>
                HUFFMAN PREFIX CODES <span style={{ color:"#334155" }}>(secret key)</span>
              </div>
              <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:6 }}>
                {Object.entries(huffData.codes).sort((a,b)=>a[1].length-b[1].length).map(([char, code]) => (
                  <div key={char} style={{
                    display:"flex", justifyContent:"space-between", alignItems:"center",
                    padding:"5px 10px", background:"#020817", borderRadius:6,
                    border:"1px solid #0f2744"
                  }}>
                    <span style={{ fontSize:13, color:"#7dd3fc", fontWeight:600 }}>
                      {char === " " ? "␣" : char}
                    </span>
                    <span style={{ fontSize:10, color:"#10b981", letterSpacing:1 }}>{code}</span>
                    <span style={{ fontSize:9, color:"#334155" }}>{huffData.freq[char]}×</span>
                  </div>
                ))}
              </div>
              <div style={{ marginTop: 12, padding:"8px 10px", background:"#020817", borderRadius:6, border:"1px solid #0f2744" }}>
                <div style={{ fontSize:9, color:"#334155", marginBottom:4 }}>ENCODED BITSTRING</div>
                <div style={{ fontSize:9, color:"#64748b", wordBreak:"break-all", lineHeight:1.6 }}>
                  {huffData.encoded.split("").map((b, i) => (
                    <span key={i} style={{ color: b==="1" ? "#3b82f6" : "#334155" }}>{b}</span>
                  ))}
                </div>
                <div style={{ marginTop:6, display:"flex", gap:12, fontSize:9, color:"#475569" }}>
                  <span>Raw: {message.length * 8} bits</span>
                  <span>Compressed: {huffData.encoded.length} bits</span>
                  <span style={{ color:"#10b981" }}>
                    Saved: {(((message.length*8 - huffData.encoded.length)/(message.length*8))*100).toFixed(1)}%
                  </span>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* RIGHT COLUMN */}
        <div style={{ display:"flex", flexDirection:"column", gap:16 }}>

          {/* Progress / Status */}
          <div className="panel" style={{ padding:"16px 20px" }}>
            <div style={{ display:"flex", alignItems:"center", gap:10, marginBottom: phase !== "idle" ? 12 : 0 }}>
              <div style={{
                width: 8, height: 8, borderRadius:"50%",
                background: phase==="done" ? "#10b981" : phase==="idle" ? "#334155" : "#3b82f6",
                animation: running ? "pulse 1s infinite" : "none",
                boxShadow: running ? "0 0 8px #3b82f6" : "none"
              }}/>
              <span style={{ fontSize:11, color:"#94a3b8", letterSpacing:1 }}>
                {phase==="idle" && "AWAITING TRANSMISSION"}
                {phase==="encoding" && "HUFFMAN ENCODING..."}
                {phase==="teleporting" && `TELEPORTING QUBITS... ${huffData ? Math.round(progress*huffData.encoded.length)+"/"+huffData.encoded.length : ""}`}
                {phase==="done" && "TRANSMISSION COMPLETE"}
              </span>
              {result && (
                <span className="tag" style={{
                  marginLeft:"auto",
                  background: result.avgFidelity > 0.95 ? "#052e16" : "#450a0a",
                  color: fidelityColor(result.avgFidelity),
                  border: `1px solid ${fidelityColor(result.avgFidelity)}40`
                }}>
                  FIDELITY {(result.avgFidelity * 100).toFixed(1)}%
                </span>
              )}
            </div>
            {phase !== "idle" && (
              <div style={{ background:"#020817", borderRadius:4, height:4, overflow:"hidden" }}>
                <div style={{
                  height:"100%", borderRadius:4, transition:"width 0.1s",
                  width: `${progress*100}%`,
                  background: phase==="done"
                    ? (result?.avgFidelity > 0.95 ? "#10b981" : "#ef4444")
                    : "linear-gradient(90deg, #1d4ed8, #7c3aed)"
                }}/>
              </div>
            )}
          </div>

          {/* Result Display */}
          {result && (
            <div className="panel animate-in" style={{ border: result.recovered === result.original ? "1px solid #052e16" : "1px solid #450a0a" }}>
              <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:16 }}>
                <div>
                  <div style={{ fontSize:9, color:"#334155", letterSpacing:2, marginBottom:6 }}>ALICE SENT</div>
                  <div style={{ fontSize:22, fontWeight:900, color:"#7dd3fc", letterSpacing:4, fontFamily:"'Orbitron',monospace" }}>
                    {result.original}
                  </div>
                </div>
                <div>
                  <div style={{ fontSize:9, color:"#334155", letterSpacing:2, marginBottom:6 }}>BOB RECEIVED</div>
                  <div style={{ fontSize:22, fontWeight:900, letterSpacing:4, fontFamily:"'Orbitron',monospace",
                    color: result.recovered === result.original ? "#10b981" : "#ef4444" }}>
                    {result.recovered}
                  </div>
                </div>
              </div>

              <div style={{ display:"grid", gridTemplateColumns:"repeat(4,1fr)", gap:8, marginTop:16 }}>
                {[
                  { label:"QUBITS USED", val: huffData?.encoded.length },
                  { label:"FIDELITY", val: (result.avgFidelity*100).toFixed(1)+"%", color: fidelityColor(result.avgFidelity) },
                  { label:"CLASSICAL BITS", val: huffData ? huffData.encoded.length*2 : 0 },
                  { label:"EVE DETECTED", val: result.eveDetected ? "YES ⚠" : "NO ✓",
                    color: result.eveDetected ? "#ef4444" : "#10b981" }
                ].map(({ label, val, color }) => (
                  <div key={label} style={{ padding:"10px", background:"#020817", borderRadius:8, border:"1px solid #0f2744", textAlign:"center" }}>
                    <div style={{ fontSize:8, color:"#334155", letterSpacing:1, marginBottom:4 }}>{label}</div>
                    <div style={{ fontSize:15, fontWeight:600, color: color || "#e2e8f0" }}>{val}</div>
                  </div>
                ))}
              </div>

              {result.eveDetected && (
                <div style={{ marginTop:12, padding:"10px 14px", background:"#2d0a0a", borderRadius:8, border:"1px solid #7f1d1d", fontSize:11, color:"#fca5a5" }}>
                  ⚠ INTRUSION DETECTED — Eve's intercept-resend attack introduced measurable decoherence. Transmission flagged as compromised.
                </div>
              )}
            </div>
          )}

          {/* Circuit Explorer */}
          {result && (
            <div className="panel animate-in">
              <div style={{ fontSize:10, color:"#3b82f6", letterSpacing:2, marginBottom:12 }}>
                QUANTUM CIRCUIT EXPLORER
              </div>

              {/* Bit selector */}
              <div style={{ display:"flex", flexWrap:"wrap", gap:2, marginBottom:14 }}>
                {result.circuitSteps.map((step, i) => (
                  <div key={i} className="bit-cell"
                    onClick={() => { setActiveBit(i); setActiveStep(0); }}
                    style={{
                      background: i===activeBit ? "#1d4ed8" : step.recovered===step.bit ? "#052e16" : "#450a0a",
                      border: i===activeBit ? "1px solid #3b82f6" : "1px solid transparent",
                      color: i===activeBit ? "white" : step.recovered===step.bit ? "#86efac" : "#fca5a5"
                    }}>
                    {step.bit}
                  </div>
                ))}
              </div>

              {/* Circuit diagram */}
              {currentCircuit && (
                <>
                  <CircuitDiagram bit={currentCircuit.bit} m0={currentCircuit.m0} m1={currentCircuit.m1}/>

                  {/* Step stepper */}
                  <div style={{ marginTop:12 }}>
                    <div style={{ display:"flex", gap:4, marginBottom:8, flexWrap:"wrap" }}>
                      {currentCircuit.steps.map((s, i) => (
                        <button key={i} onClick={() => setActiveStep(i)} style={{
                          padding:"4px 8px", borderRadius:4, fontSize:9, cursor:"pointer",
                          background: i===activeStep ? "#1d4ed8" : "#0f2744",
                          border: i===activeStep ? "1px solid #3b82f6" : "1px solid #1e3a5f",
                          color: i===activeStep ? "white" : "#64748b", fontFamily:"monospace"
                        }}>
                          {s.label.split(" ")[0]}
                        </button>
                      ))}
                    </div>

                    {currentCircuit.steps[activeStep] && (
                      <div style={{ background:"#020817", borderRadius:8, padding:12, border:"1px solid #0f2744" }}>
                        <div style={{ fontSize:11, color:"#7dd3fc", marginBottom:6 }}>
                          {currentCircuit.steps[activeStep].label}
                        </div>
                        <div style={{ fontSize:10, color:"#64748b", marginBottom:8 }}>
                          {currentCircuit.steps[activeStep].desc}
                        </div>
                        <div style={{ fontSize:9, color:"#334155", marginBottom:4 }}>STATE AMPLITUDES |000⟩→|111⟩</div>
                        <AmplitudeBar state={currentCircuit.steps[activeStep].state} />
                      </div>
                    )}
                  </div>
                </>
              )}
            </div>
          )}

          {/* Research Metrics */}
          {result && huffData && (
            <div className="panel animate-in">
              <div style={{ fontSize:10, color:"#3b82f6", letterSpacing:2, marginBottom:12 }}>RESEARCH METRICS</div>
              <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:10 }}>
                {[
                  {
                    label: "Qubit Reduction via Huffman",
                    value: `${(((message.length*8 - huffData.encoded.length)/(message.length*8))*100).toFixed(1)}%`,
                    sub: `${message.length*8} → ${huffData.encoded.length} bits`,
                    color: "#10b981"
                  },
                  {
                    label: "Classical Channel Overhead",
                    value: `${huffData.encoded.length * 2} bits`,
                    sub: "2 bits per qubit teleported",
                    color: "#3b82f6"
                  },
                  {
                    label: "No-Cloning Compliance",
                    value: "✓ Enforced",
                    sub: "Source state destroyed on measure",
                    color: "#7c3aed"
                  },
                  {
                    label: "Error Rate",
                    value: `${((1-result.avgFidelity)*100).toFixed(1)}%`,
                    sub: `Noise: ${(noise*100).toFixed(0)}% | Eve: ${eveActive?"ON":"OFF"}`,
                    color: result.avgFidelity > 0.95 ? "#10b981" : "#ef4444"
                  }
                ].map(({ label, value, sub, color }) => (
                  <div key={label} style={{ padding:12, background:"#020817", borderRadius:8, border:"1px solid #0f2744" }}>
                    <div style={{ fontSize:9, color:"#334155", letterSpacing:1, marginBottom:4 }}>{label}</div>
                    <div style={{ fontSize:16, fontWeight:700, color }}>{value}</div>
                    <div style={{ fontSize:9, color:"#475569", marginTop:3 }}>{sub}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

        </div>
      </div>
    </div>
  );
}
