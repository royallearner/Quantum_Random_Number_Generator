import streamlit as st
from qrng import generate_qrng_result, required_qubits

st.set_page_config(page_title="Quantum RNG", layout="wide")
st.session_state.setdefault("approach", "approach_2")

# 1. Header + IBM token popover
header_left, header_right = st.columns([4, 1], vertical_alignment="center")
with header_left:
    st.title("Quantum Random Number Generator")
with header_right:
    with st.popover("Add IBM Qiskit token"):
        st.text_input(
            "API Token",
            type="password",
            key="ibm_token",
            placeholder="Paste token...",
        )

# 2. Controls row: Range + Backend selector + Approach/Generate/Clear buttons
controls_left, controls_right = st.columns([3, 2], vertical_alignment="top")
with controls_left:
    r_label, r_min, r_to, r_max = st.columns([1.1, 1.5, 0.5, 1.5], vertical_alignment="center")
    with r_label:
        st.markdown("**Range:**")
    with r_min:
        min_val = st.number_input("Min", value=0, step=1, key="min_val", label_visibility="collapsed")
    with r_to:
        st.markdown("<div style='text-align:center'>to</div>", unsafe_allow_html=True)
    with r_max:
        max_val = st.number_input("Max", value=15, step=1, key="max_val", label_visibility="collapsed")

with controls_right:
    backend_options = ["Local Simulator (Aer / Statevector)"]
    if st.session_state.get("ibm_token"):
        backend_options.append("IBM Quantum (configured)")
    backend = st.selectbox("Select Backend :", options=backend_options, key="backend")

    app_col1, app_col2 = st.columns(2)
    with app_col1:
        if st.button(
            "Approach 1 (1 Qubit + Memory)",
            disabled=(min_val >= max_val),
            use_container_width=True,
            type="primary" if st.session_state["approach"] == "approach_1" else "secondary",
            key="app1_btn",
        ):
            st.session_state["approach"] = "approach_1"
            st.rerun()
    with app_col2:
        if st.button(
            "Approach 2 (Multi-Qubit)",
            disabled=(min_val >= max_val),
            use_container_width=True,
            type="primary" if st.session_state["approach"] == "approach_2" else "secondary",
            key="app2_btn",
        ):
            st.session_state["approach"] = "approach_2"
            st.rerun()

    act_col1, act_col2 = st.columns(2)
    with act_col1:
        generate_clicked = st.button(
            "Generate",
            type="primary",
            disabled=(min_val >= max_val),
            use_container_width=True,
            key="generate_btn",
        )
    with act_col2:
        if st.button("Clear", use_container_width=True, key="clear_btn"):
            st.session_state.pop("result", None)
            st.session_state.pop("num_qubits", None)

if min_val >= max_val:
    st.warning("Range **min** should be smaller than **max**.")

# 3. Execution with token & error guardrails
if generate_clicked:
    token = st.session_state.get("ibm_token")
    if backend.startswith("IBM") and not token:
        st.error("Please add your IBM Qiskit token in the top-right popover first.")
    else:
        try:
            spinner_msg = (
                "Selecting least-busy IBM backend and running circuit..."
                if backend.startswith("IBM")
                else "Running quantum circuit..."
            )
            with st.spinner(spinner_msg):
                result = generate_qrng_result(
                    min_val=int(min_val),
                    max_val=int(max_val),
                    backend_name=backend,
                    token=token,
                    approach=st.session_state["approach"],
                )
            st.session_state["result"] = result
            st.session_state["num_qubits"] = required_qubits(int(min_val), int(max_val))
        except Exception as exc:
            st.error(f"Generation failed: {exc}")

# 4. Output + two-column workspace
body_left, body_right = st.columns([3, 2], gap="medium")
result = st.session_state.get("result")

with body_left:
    output_box = st.container(border=True)
    with output_box:
        st.caption("Output")
        if result:
            st.markdown(f"### {result['number']}")
            st.caption(
                f"Qubits used: {st.session_state.get('num_qubits', '-')} | "
                f"Approach: {result.get('approach', '-')} | "
                f"Backend: {result.get('backend', backend)}"
            )
        else:
            st.markdown("### —")

    circuit_box = st.container(border=True, height=340)
    with circuit_box:
        st.caption("Dynamic circuit")
        if result and result.get("circuit_fig") is not None:
            st.pyplot(result["circuit_fig"], clear_figure=True)
        else:
            st.info("Circuit diagram will appear here once generated.")

with body_right:
    state_box = st.container(border=True, height=700)
    with state_box:
        st.caption("Quantum State and Bloch Sphere and other results")
        if result:
            st.caption("Bloch Spheres")
            if result.get("bloch_fig") is not None:
                st.pyplot(result["bloch_fig"], clear_figure=True)
            else:
                st.info("Bloch sphere is only computed for local Statevector simulator runs.")

            st.divider()

            st.caption("Counts")
            st.json(result.get("counts", {}))
        else:
            st.info("Statevector, probabilities, and Bloch sphere will render here.")