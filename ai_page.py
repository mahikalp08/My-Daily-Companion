"""ai_page.py - Streamlit page for the agentic planning assistant."""

import os

import streamlit as st

import agent


def _get_api_key():
    key = st.session_state.get("agent_api_key") or os.getenv("GROQ_API_KEY")
    if not key:
        try:
            key = st.secrets.get("GROQ_API_KEY")
        except Exception:
            key = None
    return key


def render():
    st.title("🤖 AI Agent")
    st.write(
        "Chat with a planning agent that can read your tasks, reminders and "
        "routines, plan your days, and propose changes. **Nothing is changed "
        "until you approve it.**"
    )

    # ---- session state ----
    st.session_state.setdefault("agent_messages", [])   # API history
    st.session_state.setdefault("agent_display", [])    # what the UI shows
    st.session_state.setdefault("agent_pending", [])    # proposed actions

    # ---- API key ----
    api_key = _get_api_key()
    if not api_key:
        st.warning("No API key found.")
        entered = st.text_input(
            "Groq API key (kept only for this session)", type="password"
        )
        if entered:
            st.session_state["agent_api_key"] = entered
            st.rerun()
        st.caption(
            "Or set the GROQ_API_KEY environment variable, or add it to "
            ".streamlit/secrets.toml."
        )
        return

    # ---- quick prompts ----
    cols = st.columns(3)
    quick = None
    if cols[0].button("📅 Plan my day", use_container_width=True):
        quick = "Plan my day today around my existing reminders and routines."
    if cols[1].button("⚠️ Handle overdue tasks", use_container_width=True):
        quick = "Look at my overdue tasks and help me recover. Propose a catch-up plan."
    if cols[2].button("🗓️ Plan my week", use_container_width=True):
        quick = "Look at my pending tasks and spread them sensibly across this week."

    if st.button("🧹 Clear conversation"):
        st.session_state["agent_messages"] = []
        st.session_state["agent_display"] = []
        st.session_state["agent_pending"] = []
        st.rerun()

    # ---- chat history ----
    for entry in st.session_state["agent_display"]:
        with st.chat_message(entry["role"]):
            st.markdown(entry["text"])
            if entry.get("trace"):
                with st.expander("What the agent did"):
                    for line in entry["trace"]:
                        st.write(line)

    # ---- pending approvals ----
    pending = st.session_state["agent_pending"]
    if pending:
        st.divider()
        st.subheader("✋ Waiting for your approval")

        for i, action in enumerate(pending):
            c1, c2, c3 = st.columns([6, 1, 1])
            c1.markdown(action["label"])
            if c2.button("✅", key=f"approve_{i}", help="Approve"):
                result = agent.execute_action(action["name"], action["args"])
                note = f"[Approved] {action['label']} -> {result}"
                st.session_state["agent_messages"].append(
                    {"role": "user", "content": note}
                )
                st.session_state["agent_pending"].pop(i)
                st.rerun()
            if c3.button("❌", key=f"reject_{i}", help="Reject"):
                st.session_state["agent_messages"].append(
                    {"role": "user", "content": f"[Rejected] {action['label']}"}
                )
                st.session_state["agent_pending"].pop(i)
                st.rerun()

        if st.button("✅ Approve all", use_container_width=True):
            for action in pending:
                result = agent.execute_action(action["name"], action["args"])
                st.session_state["agent_messages"].append(
                    {"role": "user",
                     "content": f"[Approved] {action['label']} -> {result}"}
                )
            st.session_state["agent_pending"] = []
            st.rerun()

    # ---- input ----
    user_text = st.chat_input("Ask the agent, e.g. 'Plan tomorrow and add a study block'")
    user_text = user_text or quick

    if user_text:
        st.session_state["agent_display"].append(
            {"role": "user", "text": user_text}
        )
        st.session_state["agent_messages"].append(
            {"role": "user", "content": user_text}
        )

        with st.spinner("Agent is thinking..."):
            try:
                reply, trace = agent.run_agent(
                    st.session_state["agent_messages"],
                    api_key,
                    st.session_state["agent_pending"],
                )
            except Exception as exc:
                reply, trace = f"Sorry, the agent failed: {exc}", []

        st.session_state["agent_display"].append(
            {"role": "assistant", "text": reply, "trace": trace}
        )
        st.rerun()
