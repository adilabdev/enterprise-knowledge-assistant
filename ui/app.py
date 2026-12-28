import httpx
import os
import streamlit as st

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")

def login(username, password):
    try:
        response = httpx.post(
            f"{API_URL}/auth/login",
            json={"username": username, "password": password},
            timeout=30,
        )
    except httpx.HTTPError:
        return None, "API'ye ulaşılamıyor. Sunucu çalışıyor mu?"
    if response.status_code == 401:
        return None, "Kullanıcı adı veya parola hatalı."
    if response.status_code != 200:
        return None, f"Giriş başarısız ({response.status_code})."
    return response.json(), None


def ask(question, token):
    try:
        response = httpx.post(
            f"{API_URL}/ask",
            json={"question": question},
            headers={"Authorization": f"Bearer {token}"},
            timeout=180,
        )
    except httpx.HTTPError:
        return {"role": "assistant", "text": "API'ye ulaşılamıyor. Sunucu çalışıyor mu?"}
    if response.status_code == 401:
        return None
    if response.status_code != 200:
        return {"role": "assistant", "text": f"Hata ({response.status_code}): {response.text[:200]}"}
    body = response.json()
    return {"role": "assistant", "text": body["text"], "citations": body["citations"]}


def render(message):
    with st.chat_message(message["role"]):
        st.write(message["text"])
        for citation in message.get("citations", []):
            st.caption(f"[{citation['number']}] {citation['doc_id']} / {citation['heading']}")


def sign_out(notice=None):
    st.session_state.session = None
    st.session_state.messages = []
    if notice:
        st.session_state.notice = notice
    st.rerun()


st.set_page_config(page_title="Kurumsal Bilgi Asistanı")
st.title("Kurumsal Bilgi Asistanı")

if "session" not in st.session_state:
    st.session_state.session = None
    st.session_state.messages = []

session = st.session_state.session

if session is None:
    if st.session_state.get("notice"):
        st.warning(st.session_state.pop("notice"))
    with st.form("login"):
        username = st.text_input("Kullanıcı adı")
        password = st.text_input("Parola", type="password")
        submitted = st.form_submit_button("Giriş yap")
    if submitted:
        result, error = login(username, password)
        if error:
            st.error(error)
        else:
            st.session_state.session = result
            st.session_state.messages = []
            st.rerun()
    st.stop()

st.sidebar.write(f"Kullanıcı: {session['username']}")
st.sidebar.write(f"Departman: {session['department']}")
if st.sidebar.button("Çıkış yap"):
    sign_out()

for message in st.session_state.messages:
    render(message)

question = st.chat_input("Sorunuzu yazın")
if question:
    user_message = {"role": "user", "text": question}
    st.session_state.messages.append(user_message)
    render(user_message)
    with st.spinner("Cevap hazırlanıyor..."):
        reply = ask(question, session["access_token"])
    if reply is None:
        sign_out("Oturum süresi doldu, lütfen yeniden giriş yapın.")
    st.session_state.messages.append(reply)
    render(reply)