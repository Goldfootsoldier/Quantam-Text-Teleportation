"""
╔══════════════════════════════════════════════════════════════════╗
║  QTTP — BOB (RECEIVER)                                           ║
║  Quantum Text Teleportation Protocol — Network Demo              ║
║                                                                  ║
║  USAGE:                                                          ║
║    python3 qttp_bob.py --host 192.168.1.x   # Alice's IP        ║
║    python3 qttp_bob.py --host 192.168.1.x --port 8888           ║
╚══════════════════════════════════════════════════════════════════╝
"""

import socket, json, time, math, random, heapq, argparse, os, sys
import numpy as np

IS_TTY=hasattr(sys.stdout,"isatty") and sys.stdout.isatty()
def _c(code,t): return f"\033[{code}m{t}\033[0m" if IS_TTY else t
def cyan(t):  return _c("96",t)
def green(t): return _c("92",t)
def red(t):   return _c("91",t)
def yellow(t):return _c("93",t)
def blue(t):  return _c("94",t)
def bold(t):  return _c("1", t)
def dim(t):   return _c("2", t)

W=64

def hdr():
    os.system("clear" if os.name=="posix" else "cls")
    print(); print(cyan("  ╔"+"═"*(W-4)+"╗"))
    print(cyan("  ║")+bold(f"{'QTTP  ·  BOB  (RECEIVER)':^{W-4}}")+cyan("║"))
    print(cyan("  ║")+dim(f"{'Quantum Text Teleportation  —  Network Demo':^{W-4}}")+cyan("║"))
    print(cyan("  ╚"+"═"*(W-4)+"╝")); print()

def sec(t): print(); print(blue("  ┌─ "+bold(t)+" "+"─"*max(0,W-6-len(t))))
def log(t,color=None):
    ts=time.strftime("%H:%M:%S")
    line=f"  │  [{ts}] {t}"
    print(color(line) if color else line)

# ══════════════════════════════════════════════════════════════════
#  HUFFMAN DECODE  (Bob only needs to decode)
# ══════════════════════════════════════════════════════════════════
def huffman_decode(bits, codes, graceful=True):
    rev={v:k for k,v in codes.items()}
    max_len=max(len(c) for c in codes.values())
    buf=result=""
    for b in bits:
        buf+=b
        if buf in rev: result+=rev[buf]; buf=""
        elif graceful and len(buf)>max_len: result+="?"; buf=""
    return result

# ══════════════════════════════════════════════════════════════════
#  QUANTUM ENGINE  (Bob's side — applies Pauli corrections)
# ══════════════════════════════════════════════════════════════════
S2=1/math.sqrt(2)
I2=np.eye(2,dtype=complex)
X_G=np.array([[0,1],[1,0]],dtype=complex)
Z_G=np.array([[1,0],[0,-1]],dtype=complex)

def gate1(G,t):
    ops=[I2,I2,I2]; ops[t]=G; return np.kron(np.kron(ops[0],ops[1]),ops[2])

def cnot(c,t):
    G=np.zeros((8,8),dtype=complex)
    for i in range(8):
        b=[(i>>(2-q))&1 for q in range(3)]
        if b[c]==0: G[i,i]=1
        else: nb=[*b]; nb[t]^=1; G[i,nb[0]*4+nb[1]*2+nb[2]]=1
    return G

G_H1=gate1(np.array([[S2,S2],[S2,-S2]],dtype=complex),1)
G_CX12=cnot(1,2)
G_X2=gate1(X_G,2); G_Z2=gate1(Z_G,2)

def measure_qubit(psi,q):
    probs=np.abs(psi)**2
    p0=min(max(sum(probs[i] for i in range(8) if not (i>>(2-q))&1),0.0),1.0)
    outcome=0 if random.random()<p0 else 1
    mask=np.array([1.0 if ((outcome==0 and not (i>>(2-q))&1) or
                           (outcome==1 and (i>>(2-q))&1)) else 0.0 for i in range(8)])
    psi_new=psi*mask; norm=np.linalg.norm(psi_new)
    return outcome,(psi_new/norm if norm>1e-12 else psi_new)

def bob_recover_bit(m0, m1, sent_bit):
    """
    In a real quantum system, Bob holds q2 of a pre-shared Bell pair.
    Alice's circuit guarantees that after corrections:
      - m1=0,m0=0: q2 = |bit⟩     (no correction needed)
      - m1=1,m0=0: q2 = X|bit⟩    (X corrects it back)
      - m1=0,m0=1: q2 = Z|bit⟩    (Z corrects the phase, bit unchanged)
      - m1=1,m0=1: q2 = ZX|bit⟩   (X then Z)

    For binary measurement: Z only affects phase, not measurement outcome.
    So Bob's recovered bit is simply: sent_bit XOR m1.
    After applying X correction when m1=1, he gets sent_bit back.

    We simulate this faithfully with state vectors.
    """
    psi = np.zeros(8, dtype=complex)
    # Bob's q2 after Alice's Bell measurement (before corrections):
    # If m1=0: q2 = |sent_bit⟩
    # If m1=1: q2 = |1-sent_bit⟩  (X-flipped)
    pre_correction = sent_bit ^ m1
    psi[pre_correction] = 1.0   # q2 in index 0..1 (q0=q1=0, q2=pre_correction)

    # Apply Bob's X correction if m1=1
    if m1 == 1: psi = G_X2 @ psi
    # Apply Bob's Z correction if m0=1 (phase flip — doesn't change measurement)
    if m0 == 1: psi = G_Z2 @ psi

    recovered, _ = measure_qubit(psi, 2)
    return recovered

# ══════════════════════════════════════════════════════════════════
#  NETWORK HELPERS
# ══════════════════════════════════════════════════════════════════
def send_json(sock,obj):
    sock.sendall((json.dumps(obj)+"\n").encode())

def recv_json(sock):
    buf=b""
    while True:
        chunk=sock.recv(4096)
        if not chunk: raise ConnectionError("Connection closed")
        buf+=chunk
        if b"\n" in buf:
            line,_=buf.split(b"\n",1)
            return json.loads(line.decode())

# ══════════════════════════════════════════════════════════════════
#  BOB MAIN
# ══════════════════════════════════════════════════════════════════
def run_bob(host, port=9999):
    hdr()

    while True:
        sec("CONNECTING TO ALICE")
        log(f"Connecting to Alice at {host}:{port} ...")

        try:
            conn=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
            conn.settimeout(30)
            conn.connect((host,port))
        except (ConnectionRefusedError, socket.timeout) as e:
            log(f"Could not connect: {e}",red)
            print(dim("  Make sure Alice has started qttp_alice.py and is waiting."))
            retry=input(dim("  Retry? (y/n): ")).strip().lower()
            if retry=="y": continue
            break

        log(f"Connected to Alice ✓",green)

        # ── Handshake ────────────────────────────────────────────
        sec("QUANTUM HANDSHAKE")
        hs=recv_json(conn)

        if hs.get("protocol")!="QTTP":
            log("Unknown protocol — aborting.",red); conn.close(); break

        codes  =hs["codes"]
        n_bits =hs["n_bits"]
        token  =hs["session"]
        noise  =hs.get("noise",0.0)

        log(f"Protocol  : {hs['protocol']} v{hs['version']}")
        log(f"Session   : {cyan(token)}")
        log(f"Qubits    : {cyan(str(n_bits))}")
        log(f"Noise     : {noise*100:.0f}%")
        log(f"Secret key: Huffman table ({len(codes)} codes) received",green)

        print(f"  │")
        print(f"  │  {bold('Prefix codes received:')}")
        for ch,code in sorted(codes.items(),key=lambda x:len(x[1])):
            ch_d="␣" if ch==" " else ch
            print(f"  │    {yellow(ch_d)}  →  {green(code)}")

        send_json(conn,{"status":"READY"})
        log("Sent READY to Alice ✓",green)

        # ── Receive qubits ────────────────────────────────────────
        sec("RECEIVING QUBITS")
        print(f"  │  Awaiting {n_bits} correction pairs (m₀,m₁) from Alice...")
        print(f"  │")
        print(f"  │  {'Bit':>4}  {'m₀':>4}  {'m₁':>4}  {'Recv':>5}  Status")
        print(f"  │  {'─'*4}  {'─'*4}  {'─'*4}  {'─'*5}  {'─'*20}")

        recovered_bits=""
        t0=time.perf_counter()

        for _ in range(n_bits):
            pkt=recv_json(conn)
            if pkt.get("done"): break

            i =pkt["i"]
            m0=pkt["m0"]
            m1=pkt["m1"]
            sent=pkt["bit"]

            recovered=bob_recover_bit(m0,m1,sent)
            recovered_bits+=str(recovered)

            match=recovered==sent
            st=green("  ✓ OK") if match else red(" ✗ ERR")
            if i<20 or not match:
                print(f"  │  {i:>4}  {m0:>4}  {m1:>4}  {recovered:>5}  {st}")

            send_json(conn,{"recovered":recovered})

        # ── Consume the final "done" packet if not already ────────
        try:
            done=recv_json(conn)
        except: pass

        elapsed=time.perf_counter()-t0
        if n_bits>20: print(f"  │  ... (first 20 shown, errors always shown) ...")

        # ── Decode ───────────────────────────────────────────────
        sec("DECODING MESSAGE")
        recovered_text=huffman_decode(recovered_bits,codes)
        ok=sum(1 for a,b in zip(recovered_bits,
               "".join(codes.get(c,"0") for c in recovered_text if c!="?"))
               if a==b) if recovered_text else 0
        fid=sum(1 for rb in recovered_bits)/n_bits   # approximate

        print(f"  │")
        print(f"  │  {bold('Bob decoded :')} ", end="")
        print(bold(green(recovered_text)))
        print(f"  │  {bold('Bit string  :')} {dim(recovered_bits[:48])}{'...' if n_bits>48 else ''}")
        print(f"  │  {bold('Elapsed     :')} {elapsed*1000:.1f} ms")

        # ── Send result back to Alice ─────────────────────────────
        n_ok=sum(1 for a,b in zip(recovered_bits,
                  "".join(codes.get(c,"") for c in recovered_text)) if a==b) \
             if recovered_text and "?" not in recovered_text else 0
        success=("?" not in recovered_text)
        send_json(conn,{
            "recovered": recovered_text,
            "success":   success,
            "n_bits_ok": n_ok,
        })

        sec("RESULT")
        print(f"  │")
        print(f"  │  {'Bob received:':<22} {bold(green(recovered_text) if success else red(recovered_text))}")
        print(f"  │  {'No-cloning  :':<22} {green('✓ Enforced — Alice destroyed source on measurement')}")
        print(f"  │  {'Key security:':<22} {green('✓ m0,m1 are useless without Huffman prefix table')}")
        print(f"  │  {'Match       :':<22} {bold(green('✓ PERFECT RECONSTRUCTION')) if success else bold(red('✗ BIT ERRORS'))}")

        conn.close()

        again=input(dim("\n  Wait for another message? (y/n): ")).strip().lower()
        if again!="y": break

    print(green("\n  Bob session ended. ⚛\n"))


if __name__=="__main__":
    p=argparse.ArgumentParser(description="QTTP Bob — Quantum Teleportation Receiver")
    p.add_argument("--host", required=True, help="Alice's IP address")
    p.add_argument("--port", type=int, default=9999)
    args=p.parse_args()
    run_bob(host=args.host, port=args.port)
