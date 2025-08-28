import streamlit as st

def inject_sidebar_tweaks() -> None:
    st.markdown(
        """
        <style>
          section[data-testid="stSidebar"] .stSlider label,
          section[data-testid="stSidebar"] label { font-size: 0.95rem; }
          section[data-testid="stSidebar"] .stCaption { font-size: 0.85rem; }
          section[data-testid="stSidebar"] .stButton button { padding: 0.4rem 0.7rem; }
          section[data-testid="stSidebar"] .stSelectbox > label { margin-bottom: 0.2rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )

def inject_cover_card_styles() -> None:
    st.markdown(
        """
        <style>
        .sl-cover-card{
          border: 1px solid #eceff3;
          background: linear-gradient(180deg, #fafcff 0%, #f7f9fc 100%);
          border-radius: 14px;
          padding: 14px 16px 12px;
          margin-top: 6px;
          box-shadow: 0 2px 10px rgba(0,0,0,0.03);
        }
        .sl-cover-card .small {
          color: #6b7280;
          font-size: 0.9rem;
          margin-top: -2px;
          margin-bottom: 8px;
        }
        .sl-cover-card [data-baseweb="radio"] > div {
          flex-direction: row;
          gap: 8px;
          flex-wrap: wrap;
        }
        .sl-cover-card [data-baseweb="radio"] label{
          border: 1px solid #e6e9ee;
          background: #fff;
          border-radius: 999px;
          padding: 4px 10px;
        }
        .sl-cover-card [data-baseweb="radio"] input:checked + div p{
          font-weight: 600;
        }
        .sl-cover-card button[kind="secondary"] { font-weight: 600; }
        </style>
        """,
        unsafe_allow_html=True,
    )

def inject_mic_inline_css() -> None:
    # Positions the recorder just to the left of Streamlit's send button,
    # fixed at the bottom (like ChatGPT), and slightly smaller.
    st.markdown(
        """
        <style>
          .mic-inline {
            position: fixed;
            right: 3.8rem;      /* just left of the send arrow */
            bottom: 1.35rem;    /* align with chat input */
            z-index: 1000;
            width: 34px;
            height: 34px;
            display: flex;
            align-items: center;
            justify-content: center;
            pointer-events: auto;
          }
          .mic-inline > div {
            transform: none !important;
            left: auto !important;
            margin: 0 !important;
          }
          .mic-inline svg,
          .mic-inline canvas,
          .mic-inline button,
          .mic-inline div[role="button"] {
            transform: scale(0.82) !important;  /* smaller mic */
          }
          @media (max-width: 640px) {
            .mic-inline { right: 3.2rem; bottom: 1.1rem; }
          }
        </style>
        """,
        unsafe_allow_html=True,
    )
