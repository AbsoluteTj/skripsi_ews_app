import os
import sys
import streamlit as st

ROOT_DIR = os.path.abspath(os.path.dirname(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from services.auth_service import login_user

st.set_page_config(
    page_title="EWS AKADEMIK - SMK Plus Khoiriyah Hasyim",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    [data-testid="stAppViewContainer"] {
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
    }
    [data-testid="stHeader"] {
        background: transparent;
    }
    .main .block-container {
        padding-top: 3.5rem;
        padding-bottom: 3rem;
        max-width: 480px;
    }
    .brand-header {
        text-align: center;
        margin-bottom: 1.5rem;
    }
    .brand-badge {
        display: inline-block;
        background-color: #334155;
        color: #94A3B8;
        font-size: 0.75rem;
        font-weight: 600;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        padding: 0.25rem 0.75rem;
        border-radius: 9999px;
        margin-bottom: 0.75rem;
    }
    .brand-title {
        color: #F8FAFC;
        font-size: 1.85rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        margin: 0;
    }
    .brand-subtitle {
        color: #94A3B8;
        font-size: 0.95rem;
        margin-top: 0.35rem;
    }
    div[data-testid="stFormSubmitButton"] > button {
        background-color: #F97316 !important;
        color: #FFFFFF !important;
        font-weight: 600 !important;
        border: none !important;
        border-radius: 8px !important;
        padding: 0.65rem 1rem !important;
        width: 100% !important;
        letter-spacing: 0.025em !important;
        transition: all 0.2s ease-in-out !important;
    }
    div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #EA580C !important;
        box-shadow: 0 4px 14px rgba(249, 115, 22, 0.45) !important;
    }
    .footer-note {
        text-align: center;
        color: #64748B;
        font-size: 0.8rem;
        margin-top: 1.5rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_dashboard_target(role: str) -> str:
    if role == "Admin":
        return "pages/1_Admin_Dashboard.py"
    elif role in ["Guru", "Wali Kelas"]:
        return "pages/2_Guru_Dashboard.py"
    elif role == "Wali Murid":
        return "pages/3_Wali_Dashboard.py"
    return "pages/2_Guru_Dashboard.py"


def redirect_user(role: str):
    target = get_dashboard_target(role)
    target_path = os.path.join(ROOT_DIR, target)
    if os.path.exists(target_path):
        st.switch_page(target)
    else:
        st.info(f"Target navigasi peran **{role}**: `{target}`")


def main():
    if "logged_in" not in st.session_state:
        st.session_state["logged_in"] = False
        st.session_state["user"] = None

    logo_path = os.path.join(ROOT_DIR, "assets", "logo.png")
    if os.path.exists(logo_path):
        c_left, c_mid, c_right = st.columns([1, 1, 1])
        with c_mid:
            st.image(logo_path, use_container_width=True)

    st.markdown(
        """
        <div class="brand-header">
            <span class="brand-badge">SISTEM MONITORING DINI</span>
            <h1 class="brand-title">EWS AKADEMIK</h1>
            <p class="brand-subtitle">SMK Plus Khoiriyah Hasyim</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state.get("logged_in") and st.session_state.get("user"):
        user = st.session_state["user"]
        role = user.get("role", "User")
        st.success(
            f"Anda sedang login sebagai **{user.get('nama_lengkap', user.get('username'))}** ({role})."
        )
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Lanjut ke Dashboard", use_container_width=True, type="primary"):
                redirect_user(role)
        with col2:
            if st.button("Logout / Ganti Akun", use_container_width=True):
                st.session_state["logged_in"] = False
                st.session_state["user"] = None
                st.rerun()
        return

    with st.form("login_form", clear_on_submit=False):
        username = st.text_input(
            "Username / Kode Akun",
            placeholder="Masukkan username atau kode akun",
            help="Gunakan akun terdaftar di sistem EWS Akademik",
        )
        password = st.text_input(
            "Password",
            type="password",
            placeholder="Masukkan password Anda",
        )
        submit = st.form_submit_button("MASUK KE SISTEM", use_container_width=True)

    if submit:
        if not username.strip() or not password.strip():
            st.error("Username dan Password wajib diisi.")
            return

        user_data = login_user(username, password)
        if user_data:
            st.session_state["logged_in"] = True
            st.session_state["user"] = user_data
            role = user_data.get("role", "User")
            st.success(f"Login berhasil! Selamat datang, {user_data.get('nama_lengkap')}.")
            redirect_user(role)
        else:
            st.error("Kredensial tidak valid. Silakan periksa kembali Username dan Password Anda.")

    st.markdown(
        """
        <p class="footer-note">
            Early Warning System Akademik &copy; 2026 SMK Plus Khoiriyah Hasyim
        </p>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
