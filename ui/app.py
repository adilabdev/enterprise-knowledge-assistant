import httpx
import streamlit as st

API_URL = "http://127.0.0.1:8000"
DEPARTMENTS = {"Genel": "genel", "İK": "ik", "BT": "bt", "Finans": "finans"}


def ask(question, department):
    try:
        response = httpx.post(
            f"{API_URL}/ask",
            json={"question": question, "department": department},
            timeout=180,
        )
    except httpx.HTTPError:
        return {"role": "assistant", "text": "API'ye ulaşılamıyor. Sunucu çalışıyor mu?"}
    if response.status_code != 200:
        return {"role": "assistant", "text": f"Hata ({response.status_code}): {response.text[:200]}"}
    body = response.json()
    return {"role": "assistant", "text": body["text"], "citations": body["citations"]}


def render(message):
    with st.chat_message(message["role"]):
        st.write(message["text"])
        for citation in message.get("citations", []):
            st.caption(f"[{citation['number']}] {citation['doc_id']} / {citation['heading']}")


st.set_page_config(page_title="Kurumsal Bilgi Asistanı")
st.title("Kurumsal Bilgi Asistanı")

label = st.sidebar.selectbox("Departman (demo)", list(DEPARTMENTS))
st.sidebar.warning("Demo: departman seçimi kimlik doğrulama değildir.")
department = DEPARTMENTS[label]

if st.session_state.get("department") != department:
    st.session_state.department = department
    st.session_state.messages = []

for message in st.session_state.messages:
    render(message)

question = st.chat_input("Sorunuzu yazın")
if question:
    user_message = {"role": "user", "text": question}
    st.session_state.messages.append(user_message)
    render(user_message)
    with st.spinner("Cevap hazırlanıyor..."):
        reply = ask(question, department)
    st.session_state.messages.append(reply)
    render(reply)