# Quantum Random Number Generator (QRNG)

A modular Streamlit web application that generates random integers within a user-defined range using Qiskit and Qiskit Aer. It separates UI state and layout (`app.py`) from quantum circuit construction, sampling, and visualization (`qrng.py`), and includes a stubbed path for IBM Quantum execution.

## What Is a Quantum Random Number Generator (QRNG)?

A **Quantum Random Number Generator (QRNG)** derives entropy from inherently non-deterministic quantum phenomena rather than software algorithms. In this project, each target qubit is prepared in an equal superposition using a Hadamard (`H`) gate:

$$|+\rangle = \frac{1}{\sqrt{2}}(|0\rangle + |1\rangle)$$

Measuring the state collapses it probabilistically to `0` or `1`. When combined with **rejection sampling** (discarding mapped values outside `max_val - min_val + 1`), the resulting integers map uniformly across `[min_val, max_val]`.

## QRNG vs. Classical Randomness

| Aspect | Classical PRNG (Algorithmic) | Classical TRNG (Hardware Noise) | QRNG (This Project) |
| :--- | :--- | :--- | :--- |
| **Entropy source** | Deterministic math / seeds (e.g., Mersenne Twister, Xorshift) | Thermal noise, ring oscillators, timing jitter | Quantum superposition and measurement collapse |
| **Predictability** | Deterministic if seed and internal state are known | Hard to predict, though modeling/bias can occur | Fundamentally non-deterministic (subject to hardware/calibration limits) |
| **Reproducibility** | Repeatable with the same seed | Not repeatable | Not repeatable (local simulator still relies on classical host RNG) |
| **Throughput & cost** | Very fast, cheap, zero hardware overhead | Moderate, inexpensive dedicated chips | Slower, higher overhead (especially on remote quantum hardware) |

## Applications of QRNGs

* **Cryptography & security:** Generating session keys, TLS nonces, IVs, and asymmetric key pairs where predictability is a vulnerability.
* **Monte Carlo & scientific simulations:** Sampling high-dimensional integrals, financial risk models, and physical systems.
* **Lotteries, gaming & auditing:** Verifiable, unbiased draws and statistical sampling.
* **Protocol testing & research:** Benchmarking randomness extractors, bias/rejection-sampling behavior, and backend noise profiles.

## Project Architecture & Implementation

```text
qrng_app/
├── .gitignore
├── app.py
├── qrng.py
├── README.md
└── requirements.txt
```

### `app.py` (Frontend, State & Guardrails)
* Configures a wide Streamlit layout and persists `approach`, `result`, `num_qubits`, and `ibm_token` in `st.session_state`.
* Provides a top-right popover for pasting an IBM Qiskit API token (which unlocks the IBM Quantum backend option in the selector).
* Validates `min_val < max_val`, disables generation on invalid ranges, blocks IBM runs without a token, and catches engine exceptions with `st.error`.
* Supports toggling between **Approach 1** and **Approach 2**, running via **Generate**, and resetting state via **Clear**.
* Renders the output card (value, qubit count, approach, and backend name), the circuit diagram, Bloch sphere plots, and shot counts.

### `qrng.py` (Quantum Engine & Visualization)
* `required_qubits(min_val, max_val)`: Computes $\max(1, \lceil \log_2(\text{span}) \rceil)$ for $\text{span} = \text{max\_val} - \text{min\_val} + 1$.
* `build_qrng_circuit(num_qubits)`: Builds an `H` -> `barrier` -> `measure` circuit.
* `map_bits_to_range(bitstring, min_val, span)`: Implements rejection sampling (`None` if `value >= span`, else `min_val + value`), with a bounded retry loop (`max_attempts`) and a modulo fallback if all attempts are rejected.
* **Approach 1 (`approach_1`) — Single Qubit + Shot Memory:** Runs a 1-qubit circuit with `shots = n_qubits` and `memory=True`, concatenates per-shot bits into a bitstring, and maps to the range.
* **Approach 2 (`approach_2`) — Multi-Qubit Circuit:** Runs an `n_qubits` circuit and maps measured bitstrings directly via rejection sampling.
* **Visualization & backend stub:** Generates Matplotlib circuit figures and Bloch multivector figures from the pre-measurement `Statevector` on the local `AerSimulator`. Selecting an IBM backend validates the token and raises `NotImplementedError` until `QiskitRuntimeService` is wired up.

## Setup & Running

1. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Start the app:

   ```bash
   streamlit run app.py
   ```

## Current Limitations

* **IBM Quantum execution is stubbed:** `generate_qrng_result` does not yet submit jobs via `QiskitRuntimeService`.
* **Bloch sphere scaling:** Multi-qubit Bloch plots can get cramped when `required_qubits` is large (for example, 8–10+ qubits).
* **Figure lifecycle:** Returned Matplotlib figures are passed to `st.pyplot(..., clear_figure=True)`; if you expand batch runs or long sessions, audit `matplotlib.pyplot.close()` calls to prevent memory growth.