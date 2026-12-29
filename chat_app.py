"""MarkMax as a chat bot. Run: streamlit run chat_app.py"""
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

import database  # noqa: E402
from agents import llm_enabled  # noqa: E402
from chatbot import HELP, ChatBot, text  # noqa: E402
from pdf_reader import extract_pdf_text  # noqa: E402

st.set_page_config(page_title="MarkMax", page_icon="📚")
st.title("📚 MarkMax")

if "bot" not in st.session_state:
    try:
        database.initialize_database()
        st.session_state.bot = ChatBot(database.get_or_create_student("MarkMax Student"))
    except Exception as exc:
        st.error("Could not connect to MySQL. Check the server and .env, or run: python check_setup.py")
        st.code(str(exc))
        st.stop()
    st.session_state.messages = [("assistant", [text(HELP)])]

with st.sidebar:
    st.write("Gemini agents:", "Enabled" if llm_enabled() else "Off (offline mode)")


def show(role, blocks):
    with st.chat_message(role):
        for kind, content in blocks:
            if kind == "table":
                st.dataframe(content, width="stretch", hide_index=True)
            elif kind == "log":
                with st.expander("Critic reviews and agent log"):
                    st.markdown(content)
            elif kind == "brief":
                with st.expander("Extracted text"):
                    st.text(content)
            else:
                st.markdown(content)


for role, blocks in st.session_state.messages:
    show(role, blocks)

prompt = st.chat_input("Message MarkMax", accept_file=True, file_type=["pdf"])
if prompt:
    bot = st.session_state.bot
    said = prompt.text or "Uploaded a PDF brief"
    st.session_state.messages.append(("user", [text(said)]))
    show("user", [text(said)])
    with st.spinner("Working..."):
        try:
            if prompt.files:
                bot.pending = None
                answer = bot.read_brief(extract_pdf_text(prompt.files[0]))
            else:
                answer = bot.reply(prompt.text)
        except Exception as exc:
            bot.pending = None
            answer = [text(f"Something went wrong: {exc}")]
    st.session_state.messages.append(("assistant", answer))
    show("assistant", answer)
