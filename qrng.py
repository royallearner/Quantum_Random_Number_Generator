import math
import matplotlib.pyplot as plt
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit.visualization import plot_bloch_multivector
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2 as Sampler


def required_qubits(min_val: int, max_val: int) -> int:
    span = max_val - min_val + 1
    return max(1, math.ceil(math.log2(span)))


def build_qrng_circuit(num_qubits: int) -> QuantumCircuit:
    qc = QuantumCircuit(num_qubits, num_qubits)
    qc.h(range(num_qubits))
    qc.barrier()
    qc.measure(range(num_qubits), range(num_qubits))
    return qc


def map_bits_to_range(bitstring: str, min_val: int, span: int) -> int | None:
    value = int(bitstring, 2)
    if value >= span:
        return None
    return min_val + value


def _extract_bitarray(pub_result):
    data = pub_result.data
    if hasattr(data, "c"):
        return data.c
    for value in data.values():
        if hasattr(value, "get_counts"):
            return value
    raise RuntimeError("Could not find classical register measurement data in Sampler result.")


def generate_qrng_result(
    min_val: int,
    max_val: int,
    backend_name: str,
    token: str | None = None,
    approach: str = "approach_2",
    max_attempts: int = 100,
) -> dict:
    n_qubits = required_qubits(min_val, max_val)
    span = max_val - min_val + 1

    circuit_qubits = 1 if approach == "approach_1" else n_qubits
    qc = build_qrng_circuit(circuit_qubits)
    circuit_fig = qc.draw(output="mpl", idle_wires=False)

    accepted_number: int | None = None
    merged_counts: dict[str, int] = {}
    bloch_fig = None
    resolved_backend = backend_name

    try:
        if backend_name.startswith("IBM"):
            if not token:
                raise ValueError("IBM Qiskit token is required for IBM Quantum backend.")

            service = QiskitRuntimeService(token=token)
            backend = service.least_busy(operational=True, simulator=False)
            resolved_backend = backend.name

            pm = generate_preset_pass_manager(backend=backend, optimization_level=1)
            isa_qc = pm.run(qc)
            sampler = Sampler(mode=backend)

            if approach == "approach_1":
                # Submit a single batch of shots so we do not queue repeatedly on hardware.
                shots = max(n_qubits, n_qubits * 8)
                job = sampler.run([isa_qc], shots=shots)
                pub_result = job.result()[0]
                bit_array = _extract_bitarray(pub_result)
                merged_counts = dict(bit_array.get_counts())

                # Reconstruct bitstrings from ordered shot samples when available.
                bitstrings: list[str] = []
                if hasattr(bit_array, "array"):
                    raw_shots = bit_array.array
                    # Pack each shot's measured bits into a string of length n_qubits
                    flat_bits = [
                        str(int(b))
                        for shot in raw_shots
                        for b in (shot.tolist() if hasattr(shot, "tolist") else [shot])
                    ]
                    for i in range(0, len(flat_bits) - n_qubits + 1, n_qubits):
                        bitstrings.append("".join(flat_bits[i : i + n_qubits]))

                if not bitstrings:
                    bitstrings = [
                        bits.strip()
                        for bits, cnt in merged_counts.items()
                        for _ in range(cnt)
                    ]

                for bits in bitstrings[:max_attempts]:
                    mapped = map_bits_to_range(bits, min_val, span)
                    if mapped is not None:
                        accepted_number = mapped
                        break

                if accepted_number is None and bitstrings:
                    accepted_number = min_val + (int(bitstrings[0], 2) % span)
            else:
                shots = max(16, max_attempts)
                job = sampler.run([isa_qc], shots=shots)
                pub_result = job.result()[0]
                bit_array = _extract_bitarray(pub_result)
                merged_counts = dict(bit_array.get_counts())

                for bits, cnt in merged_counts.items():
                    for _ in range(cnt):
                        mapped = map_bits_to_range(bits.strip(), min_val, span)
                        if mapped is not None:
                            accepted_number = mapped
                            break
                    if accepted_number is not None:
                        break

                if accepted_number is None and merged_counts:
                    fallback_bits = next(iter(merged_counts.keys())).strip()
                    accepted_number = min_val + (int(fallback_bits, 2) % span)
        else:
            simulator = AerSimulator()
            resolved_backend = "Local Simulator (Aer / Statevector)"

            if approach == "approach_1":
                for _ in range(max_attempts):
                    job = simulator.run(qc, shots=n_qubits, memory=True)
                    result = job.result()
                    memory = result.get_memory()
                    bitstring = "".join(b.strip() for b in memory)
                    merged_counts[bitstring] = merged_counts.get(bitstring, 0) + 1

                    mapped = map_bits_to_range(bitstring, min_val, span)
                    if mapped is not None:
                        accepted_number = mapped
                        break

                if accepted_number is None and merged_counts:
                    fallback_bits = next(iter(merged_counts.keys()))
                    accepted_number = min_val + (int(fallback_bits, 2) % span)
            else:
                for _ in range(max_attempts):
                    job = simulator.run(qc, shots=1)
                    counts = job.result().get_counts()
                    for bitstring, count in counts.items():
                        merged_counts[bitstring] = merged_counts.get(bitstring, 0) + count
                    sampled_bits = next(iter(counts.keys()))
                    mapped = map_bits_to_range(sampled_bits, min_val, span)
                    if mapped is not None:
                        accepted_number = mapped
                        break

                if accepted_number is None and merged_counts:
                    fallback_bits = next(iter(merged_counts.keys()))
                    accepted_number = min_val + (int(fallback_bits, 2) % span)

            pre_meas_qc = qc.remove_final_measurements(inplace=False)
            state = Statevector.from_instruction(pre_meas_qc)
            bloch_fig = plot_bloch_multivector(state)

        if accepted_number is None:
            raise RuntimeError("No quantum measurement counts were returned.")

    except Exception:
        plt.close(circuit_fig)
        if bloch_fig is not None:
            plt.close(bloch_fig)
        raise

    return {
        "number": accepted_number,
        "approach": approach,
        "backend": resolved_backend,
        "circuit_fig": circuit_fig,
        "bloch_fig": bloch_fig,
        "counts": merged_counts,
    }