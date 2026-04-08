"""
╔══════════════════════════════════════════════════════════════════════════════╗
║   QUANTUM TEXT TELEPORTATION PROTOCOL (QTTP)                                ║
║   IBM Quantum Submission — Qiskit Implementation                            ║
║                                                                              ║
║   Authors  : [Your Name]                                                    ║
║   Research : Huffman-Compressed Quantum Teleportation for IoT Security      ║
║   Hardware : Compatible with IBM Quantum (ibm_brisbane, ibm_kyoto, etc.)    ║
║   Simulator: Also runs locally via Qiskit Aer (no account needed)           ║
╚══════════════════════════════════════════════════════════════════════════════╝

SETUP INSTRUCTIONS:
──────────────────
1. Install dependencies:
      pip install qiskit qiskit-aer qiskit-ibm-runtime matplotlib numpy

2. To run on LOCAL SIMULATOR (no account needed):
      python qttp_ibm_quantum.py --mode simulator --message "HELLO"

3. To run on REAL IBM QUANTUM HARDWARE:
   a) Create free account at https://quantum.ibm.com
   b) Copy your API token from the dashboard
   c) Run:
      python qttp_ibm_quantum.py --mode hardware --token YOUR_TOKEN --message "HI"

RESEARCH EXPERIMENTS (all automated):
──────────────────────────────────────
   python qttp_ibm_quantum.py --experiment noise_sweep
   python qttp_ibm_quantum.py --experiment eve_detection
   python qttp_ibm_quantum.py --experiment compression_analysis
   python qttp_ibm_quantum.py --experiment hardware_vs_simulator
"""

import argparse
import heapq
import json
import time
import warnings
from collections import Counter
from dataclasses import dataclass, field
from typing import Optional

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np

warnings.filterwarnings("ignore")

# ─── HUFFMAN CODEC ────────────────────────────────────────────────────────────

@dataclass(order=True)
class HuffmanNode:
    freq: int
    char: Optional[str] = field(default=None, compare=False)
    left: Optional["HuffmanNode"] = field(default=None, compare=False)
    right: Optional["HuffmanNode"] = field(default=None, compare=False)

def build_huffman_tree(text: str) -> HuffmanNode:
    freq = Counter(text)
    heap = [HuffmanNode(f, c) for c, f in freq.items()]
    heapq.heapify(heap)
    if len(heap) == 1:
        only = heapq.heappop(heap)
        return HuffmanNode(only.freq, None, only, None)
    while len(heap) > 1:
        l, r = heapq.heappop(heap), heapq.heappop(heap)
        heapq.heappush(heap, HuffmanNode(l.freq + r.freq, None, l, r))
    return heap[0]

def build_codes(node: HuffmanNode, prefix="", codes=None) -> dict:
    if codes is None:
        codes = {}
    if node is None:
        return codes
    if node.char is not None:
        codes[node.char] = prefix or "0"
        return codes
    build_codes(node.left,  prefix + "0", codes)
    build_codes(node.right, prefix + "1", codes)
    return codes

def huffman_encode(text: str):
    tree  = build_huffman_tree(text)
    codes = build_codes(tree)
    encoded = "".join(codes[c] for c in text)
    return encoded, codes

def huffman_decode(bits: str, codes: dict) -> str:
    rev = {v: k for k, v in codes.items()}
    buf = result = ""
    for b in bits:
        buf += b
        if buf in rev:
            result += rev[buf]
            buf = ""
    return result

# ─── QISKIT IMPORTS ───────────────────────────────────────────────────────────

def import_qiskit():
    """Import Qiskit modules with helpful error messages."""
    try:
        from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister
        from qiskit.circuit.library import HGate, CXGate, XGate, ZGate
        return QuantumCircuit, QuantumRegister, ClassicalRegister
    except ImportError:
        print("❌ Qiskit not found. Run: pip install qiskit qiskit-aer")
        raise

def get_simulator():
    try:
        from qiskit_aer import AerSimulator
        return AerSimulator()
    except ImportError:
        try:
            from qiskit.providers.aer import AerSimulator
            return AerSimulator()
        except ImportError:
            print("❌ Qiskit Aer not found. Run: pip install qiskit-aer")
            raise

# ─── QUANTUM TELEPORTATION CIRCUIT ───────────────────────────────────────────

def build_teleportation_circuit(bit: int, apply_eve: bool = False, noise_level: float = 0.0):
    """
    Build a 3-qubit quantum teleportation circuit for a single bit.

    Qubit layout:
        q[0] = data qubit (Alice's message bit)
        q[1] = Alice's half of Bell pair
        q[2] = Bob's half of Bell pair

    Classical bits:
        c[0] = Alice's measurement of q[0] → controls Bob's Z correction
        c[1] = Alice's measurement of q[1] → controls Bob's X correction
        c[2] = Bob's final measurement (recovered bit)

    Circuit stages:
        1. State preparation    : encode bit into q[0]
        2. Bell pair creation   : entangle q[1] and q[2]
        3. [Eve intercept]      : optional eavesdropper simulation
        4. Bell measurement     : Alice measures q[0], q[1]
        5. Classical correction : Bob applies X and/or Z based on c[0], c[1]
        6. Final measurement    : Bob measures q[2]
    """
    QuantumCircuit, QuantumRegister, ClassicalRegister = import_qiskit()

    qr = QuantumRegister(3, "q")
    cr = ClassicalRegister(3, "c")
    qc = QuantumCircuit(qr, cr)

    # ── Stage 1: Prepare data qubit ──────────────────────────────────────────
    if bit == 1:
        qc.x(qr[0])  # |0⟩ → |1⟩
    qc.barrier(label="State Prep")

    # ── Stage 2: Create Bell pair (q1 ⊗ q2) ─────────────────────────────────
    qc.h(qr[1])          # Hadamard: |0⟩ → |+⟩
    qc.cx(qr[1], qr[2])  # CNOT: |+0⟩ → |Φ+⟩ = (|00⟩+|11⟩)/√2
    qc.barrier(label="Bell Pair |Φ+⟩")

    # ── Stage 3: Eve's intercept-resend attack (optional) ────────────────────
    if apply_eve:
        # Eve measures Bob's qubit and resends — breaks entanglement
        qc.measure(qr[2], cr[2])
        qc.reset(qr[2])
        # Eve resends based on her measurement (50% chance of error)
        qc.x(qr[2]).c_if(cr[2], 1)
        qc.barrier(label="Eve Intercept")

    # ── Stage 4: Alice's Bell measurement ────────────────────────────────────
    qc.cx(qr[0], qr[1])  # CNOT with data qubit controlling q1
    qc.h(qr[0])           # Hadamard rotates to Bell basis
    qc.measure(qr[0], cr[0])  # m0 → controls Z on Bob
    qc.measure(qr[1], cr[1])  # m1 → controls X on Bob
    qc.barrier(label="Bell Measurement")

    # ── Stage 5: Bob's conditional Pauli corrections ─────────────────────────
    # If m1 = 1: apply X (bit-flip) to q2
    qc.x(qr[2]).c_if(cr[1], 1)
    # If m0 = 1: apply Z (phase-flip) to q2
    qc.z(qr[2]).c_if(cr[0], 1)
    qc.barrier(label="Pauli Corrections")

    # ── Stage 6: Bob measures reconstructed qubit ────────────────────────────
    qc.measure(qr[2], cr[2])

    return qc

def run_teleportation_bit(bit: int, backend, shots: int = 1024,
                           apply_eve: bool = False, noise_model=None) -> dict:
    """Run teleportation for a single bit and return statistics."""
    from qiskit import transpile

    qc = build_teleportation_circuit(bit, apply_eve)
    compiled = transpile(qc, backend, optimization_level=1)

    kwargs = {"shots": shots}
    if noise_model:
        kwargs["noise_model"] = noise_model

    job    = backend.run(compiled, **kwargs)
    counts = job.result().get_counts()

    # c[2] is Bob's recovered bit (rightmost in Qiskit's bitstring ordering)
    recovered_0 = sum(v for k, v in counts.items() if k[0] == "0")  # Bob got 0
    recovered_1 = sum(v for k, v in counts.items() if k[0] == "1")  # Bob got 1
    total = recovered_0 + recovered_1

    recovered_bit = 0 if recovered_0 >= recovered_1 else 1
    fidelity      = (recovered_0 if bit == 0 else recovered_1) / total

    return {
        "sent"         : bit,
        "recovered"    : recovered_bit,
        "fidelity"     : fidelity,
        "counts"       : counts,
        "correct"      : recovered_bit == bit,
        "shots"        : shots,
    }

# ─── FULL TEXT TELEPORTATION ──────────────────────────────────────────────────

def teleport_message(message: str, backend, shots: int = 256,
                      apply_eve: bool = False, noise_model=None,
                      verbose: bool = True) -> dict:
    """
    Full QTTP pipeline:
      message → Huffman encode → teleport each bit → Huffman decode → result
    """
    print(f"\n{'═'*60}")
    print(f"  QUANTUM TEXT TELEPORTATION PROTOCOL")
    print(f"  Message  : '{message}'")
    print(f"  Eve      : {'ACTIVE ⚠' if apply_eve else 'Inactive'}")
    print(f"  Shots/bit: {shots}")
    print(f"{'═'*60}")

    # Step 1: Huffman encode
    t0 = time.time()
    encoded_bits, codes = huffman_encode(message)
    raw_bits  = len(message) * 8
    comp_bits = len(encoded_bits)
    savings   = (raw_bits - comp_bits) / raw_bits * 100

    print(f"\n  [1] HUFFMAN ENCODING")
    print(f"      Prefix codes : {json.dumps(codes, indent=10)}")
    print(f"      Encoded bits : {encoded_bits}")
    print(f"      Raw size     : {raw_bits} bits  →  Compressed: {comp_bits} bits")
    print(f"      Qubit saving : {savings:.1f}%")

    # Step 2: Teleport each bit
    print(f"\n  [2] QUANTUM TELEPORTATION  ({comp_bits} qubits)")
    bit_results = []
    for i, b in enumerate(encoded_bits):
        res = run_teleportation_bit(int(b), backend, shots, apply_eve, noise_model)
        bit_results.append(res)
        status = "✓" if res["correct"] else "✗"
        if verbose:
            print(f"      bit[{i:03d}] sent={b} recv={res['recovered']} "
                  f"fidelity={res['fidelity']:.3f} {status}")

    # Step 3: Reconstruct
    recovered_bits = "".join(str(r["recovered"]) for r in bit_results)
    try:
        recovered_text = huffman_decode(recovered_bits, codes)
    except Exception:
        recovered_text = "[DECODE ERROR — bit errors too high]"

    avg_fidelity = np.mean([r["fidelity"] for r in bit_results])
    bit_error_rate = 1 - avg_fidelity
    elapsed = time.time() - t0

    print(f"\n  [3] RESULT")
    print(f"      Sent     : '{message}'")
    print(f"      Received : '{recovered_text}'")
    print(f"      Fidelity : {avg_fidelity*100:.2f}%")
    print(f"      BER      : {bit_error_rate*100:.2f}%")
    print(f"      Time     : {elapsed:.2f}s")
    print(f"      Match    : {'✓ PERFECT' if recovered_text == message else '✗ ERRORS'}")

    return {
        "message"        : message,
        "recovered"      : recovered_text,
        "encoded_bits"   : encoded_bits,
        "codes"          : codes,
        "bit_results"    : bit_results,
        "avg_fidelity"   : avg_fidelity,
        "bit_error_rate" : bit_error_rate,
        "qubit_savings"  : savings,
        "elapsed"        : elapsed,
        "success"        : recovered_text == message,
    }

# ─── RESEARCH EXPERIMENTS ─────────────────────────────────────────────────────

def experiment_noise_sweep(backend, message="QTTP"):
    """
    EXPERIMENT 1: Fidelity vs Noise Level
    Sweep depolarizing noise from 0% to 40% and plot fidelity decay.
    This replicates a key figure from quantum hardware benchmarking papers.
    """
    print("\n🔬 EXPERIMENT: Fidelity vs Noise Sweep")
    try:
        from qiskit_aer.noise import NoiseModel, depolarizing_error
    except ImportError:
        from qiskit.providers.aer.noise import NoiseModel, depolarizing_error

    noise_levels = np.linspace(0, 0.4, 10)
    fidelities   = []
    encoded, _   = huffman_encode(message)
    test_bit     = int(encoded[0])  # test with first bit

    for p in noise_levels:
        nm = NoiseModel()
        nm.add_all_qubit_quantum_error(depolarizing_error(p, 1), ["h", "x", "z"])
        nm.add_all_qubit_quantum_error(depolarizing_error(p * 1.5, 2), ["cx"])
        res = run_teleportation_bit(test_bit, backend, shots=512, noise_model=nm)
        fidelities.append(res["fidelity"])
        print(f"   noise={p:.2f}  fidelity={res['fidelity']:.3f}")

    # Plot
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(noise_levels * 100, fidelities, "o-", color="#3b82f6", linewidth=2, markersize=7)
    ax.axhline(0.5, color="#ef4444", linestyle="--", alpha=0.5, label="Random guess (0.5)")
    ax.fill_between(noise_levels * 100, fidelities, 0.5,
                    where=[f > 0.5 for f in fidelities], alpha=0.1, color="#3b82f6")
    ax.set_xlabel("Depolarizing Noise Level (%)", fontsize=12)
    ax.set_ylabel("Teleportation Fidelity", fontsize=12)
    ax.set_title("QTTP: Fidelity vs Decoherence Noise\n(Research Figure 1)", fontsize=13)
    ax.set_ylim(0.3, 1.05)
    ax.legend(); ax.grid(alpha=0.2)
    plt.tight_layout()
    plt.savefig("experiment_noise_sweep.png", dpi=150)
    print("   → Saved: experiment_noise_sweep.png")
    plt.show()
    return dict(zip(noise_levels.tolist(), fidelities))

def experiment_eve_detection(backend, message="SECURE", trials=20):
    """
    EXPERIMENT 2: Eve Detection Rate
    Show that eavesdropping statistically elevates the error rate.
    Run N trials with Eve active and N without, compare distributions.
    """
    print("\n🔬 EXPERIMENT: Eve Detection")
    encoded, _ = huffman_encode(message)
    test_bit   = int(encoded[0])

    legit_fids, eve_fids = [], []
    for i in range(trials):
        r_legit = run_teleportation_bit(test_bit, backend, shots=256)
        r_eve   = run_teleportation_bit(test_bit, backend, shots=256, apply_eve=True)
        legit_fids.append(r_legit["fidelity"])
        eve_fids.append(r_eve["fidelity"])
        print(f"   trial {i+1:02d}: legit={r_legit['fidelity']:.3f}  eve={r_eve['fidelity']:.3f}")

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(legit_fids, bins=8, alpha=0.7, color="#10b981", label=f"No Eve (μ={np.mean(legit_fids):.3f})")
    ax.hist(eve_fids,   bins=8, alpha=0.7, color="#ef4444", label=f"Eve Active (μ={np.mean(eve_fids):.3f})")
    ax.set_xlabel("Fidelity per Trial", fontsize=12)
    ax.set_ylabel("Frequency", fontsize=12)
    ax.set_title("QTTP: Eavesdropper Detection via Fidelity Distribution\n(Research Figure 2)", fontsize=13)
    ax.legend(); ax.grid(alpha=0.2)
    plt.tight_layout()
    plt.savefig("experiment_eve_detection.png", dpi=150)
    print(f"\n   Legit  mean fidelity : {np.mean(legit_fids):.4f}")
    print(f"   Eve    mean fidelity : {np.mean(eve_fids):.4f}")
    print(f"   Δ (detection signal) : {np.mean(legit_fids)-np.mean(eve_fids):.4f}")
    print("   → Saved: experiment_eve_detection.png")
    plt.show()

def experiment_compression_analysis():
    """
    EXPERIMENT 3: Huffman Compression Across Text Types
    Plot qubit savings for different kinds of messages.
    No quantum hardware needed — pure classical analysis.
    """
    print("\n🔬 EXPERIMENT: Huffman Compression Analysis")
    test_cases = {
        "Single char repeated" : "AAAAAAAAAA",
        "Short word"           : "QUANTUM",
        "Sentence"             : "SECURE QUANTUM CHANNEL",
        "High entropy"         : "ABCDEFGHIJ",
        "IoT sensor data"      : "T023H067P101",
        "IP address"           : "192168001001",
    }

    labels, raw_sizes, comp_sizes, savings = [], [], [], []
    for name, text in test_cases.items():
        bits, codes = huffman_encode(text)
        raw  = len(text) * 8
        comp = len(bits)
        save = (raw - comp) / raw * 100
        labels.append(name); raw_sizes.append(raw)
        comp_sizes.append(comp); savings.append(save)
        print(f"   {name:28s}: {raw:4d} → {comp:4d} bits  ({save:.1f}% saved)")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))
    x = np.arange(len(labels))
    ax1.bar(x - 0.2, raw_sizes,  0.4, label="Raw (ASCII)", color="#334155")
    ax1.bar(x + 0.2, comp_sizes, 0.4, label="Huffman Compressed", color="#3b82f6")
    ax1.set_xticks(x); ax1.set_xticklabels(labels, rotation=20, ha="right", fontsize=8)
    ax1.set_ylabel("Bit Count"); ax1.set_title("Qubit Reduction via Huffman Compression")
    ax1.legend(); ax1.grid(axis="y", alpha=0.2)

    colors = ["#10b981" if s > 20 else "#f59e0b" if s > 0 else "#ef4444" for s in savings]
    ax2.barh(labels, savings, color=colors)
    ax2.axvline(0, color="white", linewidth=0.5)
    ax2.set_xlabel("Qubit Savings (%)")
    ax2.set_title("Qubit Savings per Message Type")
    ax2.grid(axis="x", alpha=0.2)

    plt.tight_layout()
    plt.savefig("experiment_compression.png", dpi=150)
    print("   → Saved: experiment_compression.png")
    plt.show()

def experiment_circuit_depth_scaling(backend):
    """
    EXPERIMENT 4: Circuit Depth vs Message Length
    Show how circuit complexity grows with message size.
    """
    print("\n🔬 EXPERIMENT: Circuit Depth Scaling")
    from qiskit import transpile

    messages = ["A", "HI", "QTTP", "HELLO", "QUANTUM", "SECURE MSG"]
    depths, qubit_counts, char_counts = [], [], []

    for msg in messages:
        bits, _ = huffman_encode(msg)
        # Build and transpile one teleportation circuit to get depth
        qc = build_teleportation_circuit(0)
        compiled = transpile(qc, backend, optimization_level=1)
        total_depth = compiled.depth() * len(bits)
        depths.append(total_depth)
        qubit_counts.append(len(bits))
        char_counts.append(len(msg))
        print(f"   '{msg:12s}': {len(msg)} chars → {len(bits):3d} qubits → depth ~{total_depth}")

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(char_counts, qubit_counts, "s--", color="#7c3aed", label="Qubits required", linewidth=2)
    ax2 = ax.twinx()
    ax2.plot(char_counts, depths, "o-", color="#f59e0b", label="Total circuit depth", linewidth=2)
    ax.set_xlabel("Message Length (characters)", fontsize=12)
    ax.set_ylabel("Qubits Required", color="#7c3aed", fontsize=11)
    ax2.set_ylabel("Total Circuit Depth", color="#f59e0b", fontsize=11)
    ax.set_title("QTTP Scaling: Circuit Complexity vs Message Length\n(Research Figure 4)", fontsize=13)
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, loc="upper left")
    ax.grid(alpha=0.2)
    plt.tight_layout()
    plt.savefig("experiment_scaling.png", dpi=150)
    print("   → Saved: experiment_scaling.png")
    plt.show()

# ─── IBM QUANTUM HARDWARE RUNNER ──────────────────────────────────────────────

def get_ibm_backend(token: str, message_length: int):
    """Connect to IBM Quantum and pick the least-busy suitable backend."""
    try:
        from qiskit_ibm_runtime import QiskitRuntimeService
    except ImportError:
        print("❌ Run: pip install qiskit-ibm-runtime")
        raise

    print("\n  Connecting to IBM Quantum...")
    service = QiskitRuntimeService(channel="ibm_quantum", token=token)
    service.save_account(token=token, channel="ibm_quantum", overwrite=True)

    # Need at least 3 qubits; prefer least busy
    backends = service.backends(
        filters=lambda b: b.configuration().n_qubits >= 3
                          and not b.configuration().simulator
                          and b.status().operational
    )
    backend = min(backends, key=lambda b: b.status().pending_jobs)
    print(f"  ✓ Selected backend: {backend.name}")
    print(f"    Qubits available : {backend.configuration().n_qubits}")
    print(f"    Pending jobs     : {backend.status().pending_jobs}")
    return backend

# ─── CLI ENTRYPOINT ───────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="QTTP — Quantum Text Teleportation Protocol",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python qttp_ibm_quantum.py --mode simulator --message "QUANTUM"
  python qttp_ibm_quantum.py --mode simulator --message "HELLO" --eve
  python qttp_ibm_quantum.py --mode hardware --token YOUR_TOKEN --message "HI"
  python qttp_ibm_quantum.py --experiment noise_sweep
  python qttp_ibm_quantum.py --experiment eve_detection
  python qttp_ibm_quantum.py --experiment compression_analysis
  python qttp_ibm_quantum.py --experiment circuit_scaling
        """
    )
    parser.add_argument("--mode",       choices=["simulator","hardware"], default="simulator")
    parser.add_argument("--message",    default="QUANTUM", help="Message to teleport (uppercase)")
    parser.add_argument("--token",      default=None,      help="IBM Quantum API token")
    parser.add_argument("--shots",      type=int, default=256, help="Shots per qubit (simulator only)")
    parser.add_argument("--eve",        action="store_true",   help="Activate Eve eavesdropper")
    parser.add_argument("--experiment", choices=[
        "noise_sweep","eve_detection","compression_analysis","circuit_scaling"
    ], help="Run a research experiment instead of a single transmission")
    parser.add_argument("--draw",       action="store_true",   help="Draw and save circuit diagram")
    args = parser.parse_args()

    message = args.message.upper()

    # ── Draw circuit diagram ─────────────────────────────────────────────────
    if args.draw:
        QuantumCircuit, _, _ = import_qiskit()
        qc = build_teleportation_circuit(1)
        print("\nQuantum Circuit (for bit=1):")
        print(qc.draw("text"))
        try:
            fig = qc.draw("mpl", style="bw")
            fig.savefig("qttp_circuit.png", dpi=150, bbox_inches="tight")
            print("Circuit saved to qttp_circuit.png")
        except Exception:
            pass
        return

    # ── Get backend ──────────────────────────────────────────────────────────
    if args.mode == "hardware":
        if not args.token:
            print("❌ --token required for hardware mode")
            print("   Get your token at: https://quantum.ibm.com → Account settings")
            return
        backend = get_ibm_backend(args.token, len(message))
    else:
        backend = get_simulator()
        print(f"  ✓ Using local Aer simulator")

    # ── Research experiments ─────────────────────────────────────────────────
    if args.experiment == "noise_sweep":
        experiment_noise_sweep(backend, message)
    elif args.experiment == "eve_detection":
        experiment_eve_detection(backend, message)
    elif args.experiment == "compression_analysis":
        experiment_compression_analysis()
    elif args.experiment == "circuit_scaling":
        experiment_circuit_depth_scaling(backend)
    else:
        # ── Single transmission ──────────────────────────────────────────────
        result = teleport_message(
            message, backend,
            shots=args.shots,
            apply_eve=args.eve,
            verbose=True
        )

        # Save circuit diagram for the first bit
        try:
            encoded, _ = huffman_encode(message)
            qc = build_teleportation_circuit(int(encoded[0]), args.eve)
            print("\n  Quantum Circuit (first bit):")
            print(qc.draw("text"))
            fig = qc.draw("mpl", style="bw")
            fig.savefig("qttp_circuit.png", dpi=150, bbox_inches="tight")
            print("  Circuit diagram saved to qttp_circuit.png")
        except Exception as e:
            print(f"  (Circuit diagram skipped: {e})")

        # Summary JSON
        summary = {
            "protocol"       : "QTTP v1.0",
            "message"        : result["message"],
            "recovered"      : result["recovered"],
            "success"        : result["success"],
            "avg_fidelity"   : round(result["avg_fidelity"], 4),
            "bit_error_rate" : round(result["bit_error_rate"], 4),
            "qubit_savings"  : round(result["qubit_savings"], 2),
            "qubits_used"    : len(result["encoded_bits"]),
            "classical_bits" : len(result["encoded_bits"]) * 2,
            "eve_active"     : args.eve,
            "backend"        : str(backend),
        }
        print(f"\n  SUMMARY JSON:")
        print(json.dumps(summary, indent=4))

if __name__ == "__main__":
    main()
