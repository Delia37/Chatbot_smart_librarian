from __future__ import annotations

from copy import deepcopy

import streamlit as st
from audio_recorder_streamlit import audio_recorder

# ---- project modules (from the refactor) ----
from config import ALLOWED_MODELS, DEFAULT_MODEL, SESSION_KEYS
from styles import inject_sidebar_tweaks, inject_cover_card_styles, inject_mic_inline_css
from pipeline import (
    title_from_last_recommendation,
    handle_user_turn,
    process_pending_turn,
)
from services import (
    transcribe_wav_bytes as transcribe_audio_wav_bytes,
    generate_book_image,
)
from tts import list_voices, synthesize_wav
from constants import ASPECT_TO_SIZE


# ==============================
# Page setup + base styles
# ==============================
st.set_page_config(page_title="Smart Librarian (RAG + Tool)", page_icon="📚")
inject_sidebar_tweaks()
inject_cover_card_styles()


# ==============================
# Session state init
# ==============================
st.session_state.setdefault(SESSION_KEYS["chat"], [])
st.session_state.setdefault(SESSION_KEYS["tts_audio_by_idx"], {})
st.session_state.setdefault(SESSION_KEYS["last_image_by_idx"], {})
st.session_state.setdefault(SESSION_KEYS["conversations"], {})
st.session_state.setdefault(SESSION_KEYS["loaded_chat_id"], None)
st.session_state.setdefault(SESSION_KEYS["mic_lock"], False)
st.session_state.setdefault(SESSION_KEYS["mic_key_version"], 0)
st.session_state.setdefault(SESSION_KEYS["pending_user"], None)


# ==============================
# Sidebar
# ==============================
with st.sidebar:
    st.markdown("### ⚙️ Settings")

    model = st.selectbox(
        "Model",
        ALLOWED_MODELS,
        index=ALLOWED_MODELS.index(DEFAULT_MODEL),
        help="Only small models are allowed here.",
    )
    st.caption("Small models: 4o-mini · 4.1-mini · 4.1-nano")

    # --- Audio (TTS)
    with st.expander("🔊 Audio", expanded=False):
        enable_tts = st.checkbox("Speak answers", value=False)

        selected_voice_id = None
        rate = 180
        volume = 1.0

        if enable_tts:
            try:
                voice_ids, voice_labels = list_voices()
            except Exception:
                voice_ids, voice_labels = [], []

            if voice_ids:
                voice_choice = st.selectbox("Voice", voice_labels, index=0)
                selected_voice_id = voice_ids[voice_labels.index(voice_choice)]
            else:
                st.caption("No system voices found (SAPI5/NSSpeech/eSpeak).")

            c1, c2 = st.columns(2)
            with c1:
                rate = st.slider("Rate", 120, 220, 180, 10, help="Words per minute")
            with c2:
                volume = st.slider("Volume", 0.2, 1.0, 1.0, 0.1)

    # --- Voice input
    with st.expander("🎙️ Voice input", expanded=False):
        enable_voice = st.checkbox(
            "Use microphone",
            value=False,
            help="Record a question and auto-transcribe it.",
        )

    st.divider()
    st.subheader("💬 Chats")

    # New chat button
    if st.button("🧹 New chat", key="new_chat_top"):
        if st.session_state[SESSION_KEYS["chat"]]:
            chat_id = st.time_input(
                label="",
                value=None,
                label_visibility="collapsed",
            )  # just forces a rerender node to avoid key collisions; value not used
            chat_id = st.session_state.get("loaded_chat_id") or st.session_state.get(
                "last_archive_id"
            )
            # create a fresh id
            import datetime as _dt

            chat_id = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
            st.session_state.setdefault(SESSION_KEYS["conversations"], {})
            title = title_from_last_recommendation(st.session_state[SESSION_KEYS["chat"]])
            st.session_state[SESSION_KEYS["conversations"]][chat_id] = {
                "title": title,
                "messages": deepcopy(st.session_state[SESSION_KEYS["chat"]]),
            }
            st.session_state["last_archive_id"] = chat_id

        # Reset thread
        st.session_state[SESSION_KEYS["chat"]] = []
        st.session_state[SESSION_KEYS["tts_audio_by_idx"]] = {}
        st.session_state[SESSION_KEYS["last_image_by_idx"]] = {}
        st.session_state[SESSION_KEYS["loaded_chat_id"]] = None
        st.rerun()

    st.markdown("---")

    # Saved chats
    convos = st.session_state.get(SESSION_KEYS["conversations"], {})
    if not convos:
        st.caption("No saved chats yet.")
    else:
        for cid in sorted(convos.keys(), reverse=True):
            title = convos[cid].get("title") or cid
            cols = st.columns([1, 0.18])
            with cols[0]:
                if st.button(title, key=f"load_{cid}"):
                    st.session_state[SESSION_KEYS["chat"]] = deepcopy(
                        convos[cid]["messages"]
                    )
                    st.session_state[SESSION_KEYS["tts_audio_by_idx"]] = {}
                    st.session_state[SESSION_KEYS["last_image_by_idx"]] = {}
                    st.session_state[SESSION_KEYS["loaded_chat_id"]] = cid
                    st.rerun()
            with cols[1]:
                if st.button("🗑️", key=f"del_{cid}"):
                    del st.session_state[SESSION_KEYS["conversations"]][cid]
                    st.rerun()


# ==============================
# Header
# ==============================
st.markdown(
    """
    <div style="text-align: center; margin-top: -30px; margin-bottom: 20px;">
        <h1 style="font-size: 2.5rem; margin-bottom: 0;">📚 Smart Librarian</h1>
        <p style="font-size: 1.2rem; color: gray; margin-top: 5px;">
            What would you like to read today?
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ==============================
# Chat history + per-message controls
# ==============================
chat = st.session_state[SESSION_KEYS["chat"]]
tts_cache = st.session_state[SESSION_KEYS["tts_audio_by_idx"]]
img_cache = st.session_state[SESSION_KEYS["last_image_by_idx"]]

for i, msg in enumerate(chat):
    with st.chat_message("user" if msg["role"] == "user" else "assistant"):
        if msg["role"] == "user":
            st.markdown(msg["content"])
            cands = msg.get("extras", {}).get("candidates")
            if cands:
                with st.expander("RAG candidates", expanded=False):
                    st.write("\n".join(f"- {t}" for t in cands))
        else:
            st.markdown(msg["content"], unsafe_allow_html=True)

        # Per-assistant message controls
        if msg["role"] == "assistant":
            extras = msg.get("extras", {})
            title = extras.get("title")
            summary = extras.get("summary") or ""

            # TTS controls
            if 'enable_tts' in locals() and enable_tts:
                if st.button("🔊 Read this answer", key=f"tts_btn_{i}"):
                    audio_bytes = synthesize_wav(
                        text=msg["content"],
                        voice_id=locals().get("selected_voice_id"),
                        rate=locals().get("rate", 180),
                        volume=locals().get("volume", 1.0),
                    )
                    tts_cache[i] = audio_bytes
                    st.rerun()
                if i in tts_cache:
                    st.audio(tts_cache[i], format="audio/wav")
                    st.download_button(
                        "💾 Download WAV",
                        tts_cache[i],
                        file_name=f"answer_{i}.wav",
                        mime="audio/wav",
                        key=f"tts_dl_{i}",
                    )

            # Illustration card (only when we have a chosen title)
            if title:
                st.divider()
                with st.container():
                    st.markdown('<div class="sl-cover-card">', unsafe_allow_html=True)
                    st.markdown("#### ✨ Create a cover-style illustration")
                    st.markdown(
                        f'<div class="small">Turn this recommendation into a visual. '
                        f'Book: <strong>{title}</strong></div>',
                        unsafe_allow_html=True,
                    )

                    aspect = st.radio(
                        "Aspect",
                        list(ASPECT_TO_SIZE.keys()),
                        horizontal=True,
                        key=f"img_aspect_{i}",
                    )
                    chosen_size = ASPECT_TO_SIZE.get(aspect, "1024x1024")

                    gen = st.button("🎨 Generate illustration", key=f"img_btn_{i}")
                    st.markdown("</div>", unsafe_allow_html=True)

                if gen:
                    with st.spinner("Painting your cover..."):
                        try:
                            img_obj = generate_book_image(
                                title, summary, size=chosen_size
                            )
                            img_cache[i] = img_obj
                            st.rerun()
                        except Exception as e:
                            st.error(f"Image generation failed: {e}")

                # Show last image for this assistant turn
                img_obj = img_cache.get(i)
                if img_obj:
                    if "url" in img_obj:
                        st.image(img_obj["url"], caption=f"Illustration for {title}")
                    elif "bytes" in img_obj:
                        st.image(img_obj["bytes"], caption=f"Illustration for {title}")


# ==============================
# Chat input (two-phase submit)
# ==============================
prefill = st.session_state.pop("prefill_next", "")
user_text = st.chat_input(placeholder="Type your message…", key="chat_input")

# Inline mic near the input (fixed at bottom)
if 'enable_voice' in locals() and enable_voice:
    inject_mic_inline_css()
    mic_holder = st.container()
    with mic_holder:
        st.markdown('<div class="mic-inline">', unsafe_allow_html=True)
        mic_key = f"mic_inline_v{st.session_state[SESSION_KEYS['mic_key_version']]}"
        audio_bytes = audio_recorder(
            pause_threshold=1.0,
            sample_rate=16000,
            text="",
            key=mic_key,
        )
        st.markdown("</div>", unsafe_allow_html=True)

    if audio_bytes and not st.session_state[SESSION_KEYS["mic_lock"]]:
        text = transcribe_audio_wav_bytes(audio_bytes)
        if text:
            st.session_state[SESSION_KEYS["mic_lock"]] = True
            chat.append({"role": "user", "content": text, "extras": {}})
            st.session_state[SESSION_KEYS["pending_user"]] = text
            st.session_state[SESSION_KEYS["mic_key_version"]] += 1
            st.rerun()

# Immediate append when user submits
if user_text:
    chat.append({"role": "user", "content": user_text, "extras": {}})
    st.session_state[SESSION_KEYS["pending_user"]] = user_text
    st.rerun()
elif prefill:
    st.caption(f"Prefilled from voice: {prefill}")
    st.session_state["prefill_next"] = prefill

# Process the pending message now
pending = st.session_state.pop(SESSION_KEYS["pending_user"], None)
if pending:
    with st.spinner("Finding a great book..."):
        process_pending_turn(pending, chat, model)
    st.session_state[SESSION_KEYS["mic_lock"]] = False
    st.rerun()


