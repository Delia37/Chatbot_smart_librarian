# from __future__ import annotations
# import json
# import re
# import tempfile
# from typing import Any, Dict, List
#
# import streamlit as st
# from openai import OpenAI, BadRequestError
# from audio_recorder_streamlit import audio_recorder
#
# from rag import retrieve
# from tools import get_summary_by_title
# from moderation import is_offensive
# from tts import list_voices, synthesize_wav
# import base64
# from datetime import datetime
# from copy import deepcopy
#
#
# # ---------------- Config ----------------
# ALLOWED_MODELS = ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4.1-nano"]
# DEFAULT_MODEL = "gpt-4.1-mini"
#
# st.set_page_config(page_title="Smart Librarian (RAG + Tool)", page_icon="📚")
# # --- Compact sidebar styles (optional) ---
# st.markdown(
#     """
#     <style>
#       section[data-testid="stSidebar"] .stSlider label,
#       section[data-testid="stSidebar"] label { font-size: 0.95rem; }
#       section[data-testid="stSidebar"] .stCaption { font-size: 0.85rem; }
#       section[data-testid="stSidebar"] .stButton button { padding: 0.4rem 0.7rem; }
#       section[data-testid="stSidebar"] .stSelectbox > label { margin-bottom: 0.2rem; }
#     </style>
#     """,
#     unsafe_allow_html=True,
# )
#
# st.markdown("""
# <style>
# /* Pretty card for the illustration section */
# .sl-cover-card{
#   border: 1px solid #eceff3;
#   background: linear-gradient(180deg, #fafcff 0%, #f7f9fc 100%);
#   border-radius: 14px;
#   padding: 14px 16px 12px;
#   margin-top: 6px;
#   box-shadow: 0 2px 10px rgba(0,0,0,0.03);
# }
#
# /* Tighten caption spacing inside the card */
# .sl-cover-card .small {
#   color: #6b7280;
#   font-size: 0.9rem;
#   margin-top: -2px;
#   margin-bottom: 8px;
# }
#
# /* Make radio look like small chips */
# .sl-cover-card [data-baseweb="radio"] > div {
#   flex-direction: row;
#   gap: 8px;
#   flex-wrap: wrap;
# }
# .sl-cover-card [data-baseweb="radio"] label{
#   border: 1px solid #e6e9ee;
#   background: #fff;
#   border-radius: 999px;
#   padding: 4px 10px;
# }
#
# /* Slight emphasis for selected chip text */
# .sl-cover-card [data-baseweb="radio"] input:checked + div p{
#   font-weight: 600;
# }
#
# /* Slightly nicer primary button weight */
# .sl-cover-card button[kind="secondary"] { font-weight: 600; }
# </style>
# """, unsafe_allow_html=True)
#
# def title_from_last_recommendation(messages: List[Dict[str, Any]]) -> str:
#     """Use the last recommended book title in the chat as the conversation title."""
#     from datetime import datetime
#     for m in reversed(messages):
#         if m.get("role") == "assistant":
#             title = m.get("extras", {}).get("title")
#             if title:
#                 return title
#     # Fallback if no recommendation yet
#     return "Book Chat " + datetime.now().strftime("%H:%M")
#
#
# # ---------------- Sidebar ----------------
# with st.sidebar:
#     st.markdown("### ⚙️ Settings")
#
#     # Model picker (short, with hint)
#     model = st.selectbox(
#         "Model",
#         ALLOWED_MODELS,
#         index=ALLOWED_MODELS.index(DEFAULT_MODEL),
#         help="Only small models are allowed here."
#     )
#     st.caption("Small models: 4o-mini · 4.1-mini · 4.1-nano")
#
#     # --- Audio (TTS) in a compact expander
#     with st.expander("🔊 Audio", expanded=False):
#         enable_tts = st.checkbox("Speak answers", value=False)
#
#         # Defaults so variables always exist
#         selected_voice_id = None
#         rate = 180
#         volume = 1.0
#
#         if enable_tts:
#             try:
#                 voice_ids, voice_labels = list_voices()
#             except Exception:
#                 voice_ids, voice_labels = [], []
#
#             if voice_ids:
#                 voice_choice = st.selectbox("Voice", voice_labels, index=0)
#                 selected_voice_id = voice_ids[voice_labels.index(voice_choice)]
#             else:
#                 st.caption("No system voices found (SAPI5/NSSpeech/eSpeak).")
#
#             c1, c2 = st.columns(2)
#             with c1:
#                 rate = st.slider("Rate", 120, 220, 180, 10, help="Words per minute")
#             with c2:
#                 volume = st.slider("Volume", 0.2, 1.0, 1.0, 0.1)
#
#     # --- Voice input in its own compact expander
#     with st.expander("🎙️ Voice input", expanded=False):
#         enable_voice = st.checkbox(
#             "Use microphone",
#             value=False,
#             help="Record a question and auto-transcribe it."
#         )
#
#     st.divider()
#     st.subheader("💬 Chats")
#
#     # New chat button at the top (single, unique key)
#     if st.button("🧹 New chat", key="new_chat_top"):
#         if st.session_state.get("chat"):
#             # Archive current chat with the *last recommended title* as name
#             from copy import deepcopy
#             from datetime import datetime
#             st.session_state.setdefault("conversations", {})
#             chat_id = datetime.now().strftime("%Y%m%d-%H%M%S")
#             # Uses your helper that picks the last recommended title
#             title = title_from_last_recommendation(st.session_state["chat"])
#             st.session_state["conversations"][chat_id] = {
#                 "title": title,
#                 "messages": deepcopy(st.session_state["chat"]),
#             }
#         # Start a fresh thread
#         st.session_state["chat"] = []
#         st.session_state["tts_audio_by_idx"] = {}
#         st.session_state["last_image_by_idx"] = {}
#         st.session_state["loaded_chat_id"] = None
#         st.rerun()
#
#     st.markdown("---")
#
#     # Saved chats list (unchanged behavior, cleaner labels)
#     convos = st.session_state.get("conversations", {})
#     if not convos:
#         st.caption("No saved chats yet.")
#     else:
#         for cid in sorted(convos.keys(), reverse=True):
#             title = convos[cid].get("title") or cid
#             cols = st.columns([1, 0.18])
#             with cols[0]:
#                 if st.button(title, key=f"load_{cid}"):
#                     from copy import deepcopy
#                     st.session_state["chat"] = deepcopy(convos[cid]["messages"])
#                     st.session_state["tts_audio_by_idx"] = {}
#                     st.session_state["last_image_by_idx"] = {}
#                     st.session_state["loaded_chat_id"] = cid
#                     st.rerun()
#             with cols[1]:
#                 if st.button("🗑️", key=f"del_{cid}"):
#                     del st.session_state["conversations"][cid]
#                     st.rerun()
#
# # ---------------- Header ----------------
# st.markdown(
#     """
#     <div style="text-align: center; margin-top: -30px; margin-bottom: 20px;">
#         <h1 style="font-size: 2.5rem; margin-bottom: 0;">📚 Smart Librarian</h1>
#         <p style="font-size: 1.2rem; color: gray; margin-top: 5px;">
#             What would you like to read today?
#         </p>
#     </div>
#     """,
#     unsafe_allow_html=True,
# )
#
# # ---------------- Helpers ----------------
# def build_context_from_hits(hits: List[Dict[str, Any]]) -> str:
#     titles = [h["metadata"]["title"] for h in hits]
#     return "\n".join(f"- {t}" for t in titles)
#
#
# def _try_chat_create(client: OpenAI, *, model: str, **kwargs):
#     """
#     Robust wrapper for chat.completions with friendly small-model aliases.
#     """
#     preferred = model
#     candidates = [preferred]
#     if "-202" in preferred:
#         candidates.append(preferred.split("-202")[0])
#     for alias in ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4.1-nano"]:
#         if alias not in candidates:
#             candidates.append(alias)
#
#     last_err = None
#     for m in dict.fromkeys(candidates):
#         try:
#             return client.chat.completions.create(model=m, **kwargs)
#         except BadRequestError as e:
#             last_err = e
#             if "model_not_found" in str(e):
#                 continue
#             raise
#     raise last_err if last_err else RuntimeError("No available small model for chat.completions.")
#
# # --- Guardrail: detect if the user is on the "books" topic
# _BOOK_KEYWORDS = {
#     # Core
#     "book", "books", "novel", "novels", "author", "authors", "genre", "genres",
#     "read", "reading", "recommend", "recommendation", "series", "literature",
#     "story", "stories", "tale", "plot", "chapter", "chapters",
#
#     # Popular genres
#     "fantasy", "romance", "sci-fi", "science fiction", "mystery", "thriller",
#     "dystopia", "classic", "young adult", "ya", "memoir", "nonfiction", "non-fiction",
#     "biography", "autobiography", "historical", "history", "adventure", "drama",
#     "poetry", "horror", "crime", "detective", "suspense", "mythology", "folklore",
#     "fairy tale", "fairy tales", "fable", "legend", "epic",
#
#     # Formats
#     "audiobook", "audiobooks", "ebook", "e-book", "paperback", "hardcover",
#     "manga", "comic", "comics", "graphic novel", "graphic novels",
#
#     # Subgenres / themes
#     "steampunk", "cyberpunk", "space opera", "urban fantasy", "magical realism",
#     "gothic", "noir", "paranormal", "supernatural", "apocalyptic", "post-apocalyptic",
#     "slice of life", "rom-com", "coming of age", "children’s", "kids", "middle grade",
#
#     # Book-related actions / objects
#     "library", "librarian", "bestseller", "prize", "award", "review", "reviews",
#     "recommend me", "suggest me", "goodreads"
# }
#
#
# def is_on_topic(text: str) -> bool:
#     t = (text or "").lower()
#     if any(k in t for k in _BOOK_KEYWORDS):
#         return True
#     # lightweight continuations that imply "more books like..."
#     if any(k in t for k in ["another", "more like", "similar", "same vibe", "next one", "continue"]):
#         return True
#     return False
#
#
# # --- Build short conversation memory to pass into the model each turn
# def build_history_context(chat: List[Dict[str, Any]], max_turns: int = 8) -> str:
#     """Summarize recent user requests and already suggested titles."""
#     if not chat:
#         return ""
#     recent = chat[-max_turns:]
#     user_reqs: List[str] = []
#     suggested: List[str] = []
#     for m in recent:
#         if m.get("role") == "user":
#             user_reqs.append(m.get("content", "").strip())
#         elif m.get("role") == "assistant":
#             t = m.get("extras", {}).get("title")
#             if t:
#                 suggested.append(t)
#     lines = []
#     if user_reqs:
#         lines.append("Recent user requests/preferences:\n- " + "\n- ".join(user_reqs))
#     if suggested:
#         lines.append("Books already suggested in this chat (avoid repeating):\n- " + "\n- ".join(dict.fromkeys(suggested)))
#     return "\n\n".join(lines)
#
#
# def call_llm_with_tool(candidates: List[str], user_query: str, model: str, history_context: str = "") -> Dict[str, Any]:
#     """
#     Chat Completions tool-call (required) + local fallback + final text.
#     """
#     client = OpenAI()
#
#     tools = [{
#         "type": "function",
#         "function": {
#             "name": "get_summary_by_title",
#             "description": "Return the full summary of a book for an exact title.",
#             "parameters": {
#                 "type": "object",
#                 "properties": {
#                     "title": {"type": "string", "description": "Exact title of the recommended book"}
#                 },
#                 "required": ["title"],
#                 "additionalProperties": False
#             }
#         }
#     }]
#
#     system_prompt = (
#         "You are Smart Librarian, a helpful assistant that ONLY talks about books.\n"
#         "Hard guardrails:\n"
#         " - If the user asks for anything unrelated to books/reading/recommendations, "
#         "   politely refuse and ask them to rephrase in terms of books.\n"
#         " - Always answer in English.\n"
#         " - Never invent tools. You MUST pick exactly ONE title from the provided candidates and then call "
#         "   get_summary_by_title with that exact title. Wait for the tool result, then write a brief recommendation.\n"
#     )
#     history_block = f"\n\nConversation memory:\n{history_context}\n" if history_context else ""
#
#     candidates_str = "\n".join(f"- {t}" for t in candidates)
#     user_prompt = (
#         f"{history_block}"
#         f"User request: {user_query}\n\n"
#         f"Candidate titles (choose EXACTLY one; prefer not to repeat from memory above):\n{candidates_str}"
#     )
#
#     messages = [
#         {"role": "system", "content": system_prompt},
#         {"role": "user",   "content": user_prompt},
#     ]
#
#     tool_used = False
#     chosen_title = None
#     detailed_summary = None
#
#     # 1) Force a real tool call
#     try:
#         first = _try_chat_create(
#             client,
#             model=model,
#             messages=messages,
#             tools=tools,
#             tool_choice="required",
#             parallel_tool_calls=False,
#             temperature=0.2,
#         )
#         msg = first.choices[0].message
#         tool_calls = getattr(msg, "tool_calls", None)
#
#         if tool_calls:
#             tcall = tool_calls[0]
#             if tcall.type == "function" and tcall.function and tcall.function.name == "get_summary_by_title":
#                 args_raw = tcall.function.arguments or "{}"
#                 try:
#                     args = json.loads(args_raw)
#                 except Exception:
#                     args = {}
#                 chosen_title = args.get("title")
#                 if isinstance(chosen_title, str) and chosen_title.strip():
#                     chosen_title = chosen_title.strip()
#                     detailed_summary = get_summary_by_title(chosen_title)  # 2) run local tool
#                     tool_used = True
#
#                     # 3) send tool result back for finalization
#                     messages.append({
#                         "role": "assistant",
#                         "content": msg.content or "",
#                         "tool_calls": [tcall],
#                     })
#                     messages.append({
#                         "role": "tool",
#                         "tool_call_id": tcall.id,
#                         "name": "get_summary_by_title",
#                         "content": detailed_summary or "Summary unavailable.",
#                     })
#     except BadRequestError:
#         pass
#
#     # Fallback: prompt-only JSON pick (no response_format)
#     if not tool_used:
#         json_system = (
#             "Return ONLY valid JSON. No prose. No markdown. "
#             "Shape exactly: {\"title\": \"<one of the provided candidate titles>\"}."
#         )
#         json_user = (
#             f"User request: {user_query}\n"
#             f"Pick exactly ONE title from this list and output ONLY JSON with a single 'title' key.\n"
#             f"Candidates: {candidates}"
#         )
#         sel = _try_chat_create(
#             client,
#             model=model,
#             messages=[
#                 {"role": "system", "content": json_system},
#                 {"role": "user",   "content": json_user},
#             ],
#             temperature=0,
#         )
#         raw = sel.choices[0].message.content or ""
#         m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
#         picked = None
#         if m:
#             try:
#                 picked = json.loads(m.group(0)).get("title")
#             except Exception:
#                 picked = None
#         norm = {c.strip(): c for c in candidates}
#         chosen_title = norm.get((picked or "").strip(), candidates[0] if candidates else None)
#         detailed_summary = get_summary_by_title(chosen_title) if chosen_title else "Summary unavailable."
#
#         # Build convo as if a tool had been called
#         messages = [
#             {"role": "system", "content": system_prompt},
#             {"role": "user",   "content": user_prompt},
#             {
#                 "role": "assistant",
#                 "content": f'I select the title: "{chosen_title}". Now calling get_summary_by_title.',
#             },
#             {
#                 "role": "tool",
#                 "tool_call_id": "local-fallback-1",
#                 "name": "get_summary_by_title",
#                 "content": detailed_summary or "Summary unavailable.",
#             },
#         ]
#
#     # 4) Final recommendation
#     final = _try_chat_create(
#         client,
#         model=model,
#         messages=messages + [
#             {
#                 "role": "assistant",
#                 "content": (
#                     "Please write a short recommendation (2–4 sentences) that explains why this book fits the user's request, "
#                     "and include key details from the summary."
#                 )
#             }
#         ],
#         temperature=0.5,
#     )
#     final_text = final.choices[0].message.content or f"I recommend **{chosen_title}**.\n\n{detailed_summary}"
#
#     debug_strategy = (
#         f"✅ Model tool call → get_summary_by_title(\"{chosen_title}\")"
#         if tool_used else
#         f"🤖 Local fallback → get_summary_by_title(\"{chosen_title}\")"
#     )
#
#     return {
#         "title": chosen_title,
#         "text": final_text,
#         "summary": detailed_summary,
#         "tool_used": tool_used,
#         "strategy": debug_strategy,
#     }
#
# def transcribe_audio_wav_bytes(audio_bytes: bytes, *, model: str = "whisper-1") -> str:
#     """
#     Send WAV/PCM bytes to OpenAI Whisper and return plain text.
#     """
#     client = OpenAI()
#     with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as f:
#         f.write(audio_bytes)
#         tmp_path = f.name
#     with open(tmp_path, "rb") as fh:
#         resp = client.audio.transcriptions.create(model=model, file=fh)
#     return (getattr(resp, "text", "") or "").strip()
#
# def generate_book_image(title: str, summary: str, size: str = "1024x1024"):
#     """
#     Generate an illustration for the book. Returns a dict:
#       {"url": <str>}  or  {"bytes": <png-bytes>}
#     Supports only allowed sizes.
#     """
#     assert size in {"1024x1024", "1024x1536", "1536x1024", "auto"}
#     client = OpenAI()
#
#     prompt = (
#         f"Create a detailed illustration that represents the book '{title}'. "
#         f"Main theme: {summary[:400]}. "
#         "Style like a tasteful book cover or concept art, not cartoonish."
#     )
#
#     resp = client.images.generate(
#         model="gpt-image-1",
#         prompt=prompt,
#         size=size,
#         n=1,
#     )
#     item = resp.data[0]
#
#     # Newer SDKs may return either a URL or base64
#     url = getattr(item, "url", None)
#     if url:
#         return {"url": url}
#
#     b64 = getattr(item, "b64_json", None)
#     if b64:
#         return {"bytes": base64.b64decode(b64)}
#
#     raise RuntimeError("No image content returned")
#
# # ---------------- Chat state ----------------
# st.session_state.setdefault("chat", [])           # list[{"role":"user"/"assistant","content":str,"extras":{...}}]
# st.session_state.setdefault("tts_audio_by_idx", {})   # per-message audio cache
# st.session_state.setdefault("last_image_by_idx", {})  # per-message image cache
# st.session_state.setdefault("conversations", {})   # id -> {"title": str, "messages": list}
# st.session_state.setdefault("loaded_chat_id", None)
#
# # Mic control
# st.session_state.setdefault("mic_lock", False)        # prevents double-consuming the same bytes
# st.session_state.setdefault("mic_key_version", 0)     # used to remount the recorder after use
#
# # ---------------- Turn handler ----------------
# def handle_user_turn(user_text: str):
#     """Process one user message: moderation → RAG → tool → assistant reply.
#        Appends both user and assistant messages to st.session_state['chat'].
#     """
#     user_text = (user_text or "").strip()
#     if not user_text:
#         return
#
#     # 0) Moderation
#     flagged, _ = is_offensive(user_text)
#     if flagged:
#         st.session_state["chat"].append({
#             "role": "assistant",
#             "content": "I’m here to help, but I can’t process messages containing inappropriate language. Please rephrase your request politely.",
#             "extras": {"safe": True}
#         })
#         return
#
#     # 0b) Domain guardrail (books only)
#     if not is_on_topic(user_text):
#         st.session_state["chat"].append({"role": "user", "content": user_text, "extras": {}})
#         st.session_state["chat"].append({
#             "role": "assistant",
#             "content": (
#                 "I’m scoped to **books only** (recommendations, authors, genres, summaries).\n"
#                 "Please rephrase your request in terms of books—for example: "
#                 "“recommend a dystopian novel about censorship” or “more books like *1984*”."
#             ),
#             "extras": {}
#         })
#         return
#
#     # 1) RAG
#     hits = retrieve(user_text, n_results=5)
#     if not hits:
#         st.session_state["chat"].append({
#             "role": "user", "content": user_text, "extras": {}
#         })
#         st.session_state["chat"].append({
#             "role": "assistant",
#             "content": "I couldn’t find relevant candidates. Try rephrasing your request.",
#             "extras": {}
#         })
#         return
#
#     candidates = [h["metadata"]["title"] for h in hits]
#
#     # 2) Tool calling + final rec
#     history_context = build_history_context(st.session_state["chat"], max_turns=8)
#     result = call_llm_with_tool(candidates, user_text, model, history_context=history_context)
#
#     # 3) Append user + assistant turns into history
#     st.session_state["chat"].append({
#         "role": "user",
#         "content": user_text,
#         "extras": {"candidates": candidates}
#     })
#
#     assistant_text = []
#     assistant_text.append("**Recommendation + Detailed summary**")
#     assistant_text.append(f"<small>Tool call: {'✅ used' if result.get('tool_used') else '❌ fallback'} · {result.get('strategy','')}</small>")
#     assistant_text.append("")  # spacing
#     assistant_text.append(result.get("text") or "")
#     if result.get("summary"):
#         assistant_text.append("")
#         assistant_text.append("**Full summary (from tool)**")
#         assistant_text.append(result["summary"])
#
#     st.session_state["chat"].append({
#         "role": "assistant",
#         "content": "\n\n".join(assistant_text),
#         "extras": {
#             "title": result.get("title"),
#             "summary": result.get("summary"),
#             "candidates": candidates
#         }
#     })
#
# def process_pending_turn(user_text: str):
#     """Process a pending user message that is already appended to chat.
#        Runs moderation → RAG → tool → assistant, and updates the last user turn with candidates.
#     """
#     user_text = (user_text or "").strip()
#     if not user_text:
#         return
#
#     # 0) Moderation
#     flagged, _ = is_offensive(user_text)
#     if flagged:
#         st.session_state["chat"].append({
#             "role": "assistant",
#             "content": "I’m here to help, but I can’t process messages containing inappropriate language. Please rephrase your request politely.",
#             "extras": {"safe": True}
#         })
#         return
#
#     # 0b) Domain guardrail (books only)
#     if not is_on_topic(user_text):
#         st.session_state["chat"].append({
#             "role": "assistant",
#             "content": (
#                 "I’m scoped to **books only** (recommendations, authors, genres, summaries).\n"
#                 "Please rephrase your request in terms of books—for example: "
#                 "“recommend a dystopian novel about censorship” or “more books like *1984*”."
#             ),
#             "extras": {}
#         })
#         return
#
#     # 1) RAG
#     hits = retrieve(user_text, n_results=5)
#     if not hits:
#         st.session_state["chat"].append({
#             "role": "assistant",
#             "content": "I couldn’t find relevant candidates. Try rephrasing your request.",
#             "extras": {}
#         })
#         return
#
#     candidates = [h["metadata"]["title"] for h in hits]
#
#     # attach candidates to the **last user message** (the one we just appended)
#     for idx in range(len(st.session_state["chat"]) - 1, -1, -1):
#         m = st.session_state["chat"][idx]
#         if m.get("role") == "user" and m.get("extras") is not None and m.get("content") == user_text:
#             m["extras"]["candidates"] = candidates
#             break
#
#     # 2) Tool calling + final rec
#     history_context = build_history_context(st.session_state["chat"], max_turns=8)
#     result = call_llm_with_tool(candidates, user_text, model, history_context=history_context)
#
#     # 3) Append assistant turn (identical to your current one)
#     assistant_text = []
#     assistant_text.append("**Recommendation + Detailed summary**")
#     #assistant_text.append(f"<small>Tool call: {'✅ used' if result.get('tool_used') else '❌ fallback'} · {result.get('strategy','')}</small>")
#     assistant_text.append("")  # spacing
#     assistant_text.append(result.get("text") or "")
#     if result.get("summary"):
#         assistant_text.append("")
#         assistant_text.append("**Short summary**")
#         assistant_text.append(result["summary"])
#
#     st.session_state["chat"].append({
#         "role": "assistant",
#         "content": "\n\n".join(assistant_text),
#         "extras": {
#             "title": result.get("title"),
#             "summary": result.get("summary"),
#             "candidates": candidates
#         }
#     })
#
# # ---------------- Render chat history ----------------
# for i, msg in enumerate(st.session_state["chat"]):
#     with st.chat_message("user" if msg["role"] == "user" else "assistant"):
#         # Show the user's message FIRST (like ChatGPT), then optional candidates
#         if msg["role"] == "user":
#             st.markdown(msg["content"])  # user's text at the top
#
#             cands = msg.get("extras", {}).get("candidates")
#             if cands:
#                 # put candidates below the user message, inside an expander
#                 with st.expander("RAG candidates", expanded=False):
#                     st.write("\n".join(f"- {t}" for t in cands))
#         else:
#             # assistant bubble (unchanged)
#             st.markdown(msg["content"], unsafe_allow_html=True)
#
#
#         # Per-assistant message controls: TTS + Image
#         if msg["role"] == "assistant":
#             extras = msg.get("extras", {})
#             title = extras.get("title")
#             summary = extras.get("summary") or ""
#
#             # TTS controls (use sidebar enable_tts, reuse your selected voice)
#             if enable_tts:
#                 with st.container():
#                     if st.button("🔊 Read this answer", key=f"tts_btn_{i}"):
#                         combined = msg["content"]
#                         audio_bytes = synthesize_wav(
#                             text=combined,
#                             voice_id=selected_voice_id,
#                             rate=rate,
#                             volume=volume,
#                         )
#                         st.session_state["tts_audio_by_idx"][i] = audio_bytes
#                         st.rerun()
#                     if i in st.session_state["tts_audio_by_idx"]:
#                         st.audio(st.session_state["tts_audio_by_idx"][i], format="audio/wav")
#                         st.download_button(
#                             "💾 Download WAV",
#                             st.session_state["tts_audio_by_idx"][i],
#                             file_name=f"answer_{i}.wav",
#                             mime="audio/wav",
#                             key=f"tts_dl_{i}",
#                         )
#
#             # Image generation controls (only if we have a title)
#             if title:
#                 st.divider()
#                 with st.container():
#                     st.markdown('<div class="sl-cover-card">', unsafe_allow_html=True)
#
#                     st.markdown("#### ✨ Create a cover-style illustration")
#                     st.markdown(
#                         f'<div class="small">Turn this recommendation into a visual. '
#                         f'Book: <strong>{title}</strong></div>',
#                         unsafe_allow_html=True
#                     )
#
#                     # Friendly aspect choices → map to size for your image API
#                     aspect = st.radio(
#                         "Aspect",
#                         ["Square (1:1)", "Poster (2:3)", "Banner (3:2)", "Auto"],
#                         horizontal=True,
#                         key=f"img_aspect_{i}",
#                     )
#
#                     size_map = {
#                         "Square (1:1)": "1024x1024",
#                         "Poster (2:3)": "1024x1536",
#                         "Banner (3:2)": "1536x1024",
#                         "Auto": "auto",
#                     }
#                     chosen_size = size_map.get(aspect, "1024x1024")
#
#                     # One clear CTA button (same placement as before)
#                     gen = st.button("🎨 Generate illustration", key=f"img_btn_{i}")
#
#                     st.markdown('</div>', unsafe_allow_html=True)
#
#                 if gen:
#                     with st.spinner("Painting your cover..."):
#                         try:
#                             img_obj = generate_book_image(title, summary, size=chosen_size)
#                             st.session_state["last_image_by_idx"][i] = img_obj
#                             st.rerun()
#                         except Exception as e:
#                             st.error(f"Image generation failed: {e}")
#
#                 # Show last generated image (unchanged)
#                 img_obj = st.session_state["last_image_by_idx"].get(i)
#                 if img_obj:
#                     if "url" in img_obj:
#                         st.image(img_obj["url"], caption=f"Illustration for {title}")
#                     elif "bytes" in img_obj:
#                         st.image(img_obj["bytes"], caption=f"Illustration for {title}")
#
# # ---------------- Chat input (two-phase submit) ----------------
# # 1) Read input
#
# prefill = st.session_state.pop("prefill_next", "")
# user_text = st.chat_input(placeholder="Type your message…", key="chat_input")
#
# # === Inline microphone (only if enabled in the sidebar) ===
# if enable_voice:
#     st.markdown("""
#     <style>
#       .mic-inline { position: fixed; right: 3.8rem; bottom: 1.35rem; z-index: 1000; }
#       .mic-inline button, .mic-inline div[role="button"] { transform: scale(0.90); }
#     </style>
#     """, unsafe_allow_html=True)
#
#     mic_holder = st.container()
#     with mic_holder:
#         st.markdown('<div class="mic-inline">', unsafe_allow_html=True)
#
#         mic_key = f"mic_inline_v{st.session_state['mic_key_version']}"
#         audio_bytes = audio_recorder(
#             pause_threshold=1.0,
#             sample_rate=16000,
#             text="",
#             key=mic_key,  # <— CHANGED: versioned key forces a fresh widget after we bump the version
#         )
#
#         st.markdown('</div>', unsafe_allow_html=True)
#
#     # Consume audio ONCE, then lock and remount recorder
#     if audio_bytes and not st.session_state.get("mic_lock"):
#         text = transcribe_audio_wav_bytes(audio_bytes)
#         if text:
#             st.session_state["mic_lock"] = True            # block further consumes of the same buffer
#             st.session_state["chat"].append({"role": "user", "content": text, "extras": {}})
#             st.session_state["pending_user"] = text
#
#             # bump key so the recorder remounts with an empty buffer on next run
#             st.session_state["mic_key_version"] += 1
#             st.rerun()
#
#
# # 2) If the user submitted text: append the user bubble immediately, queue processing, and rerun
# if user_text:
#     st.session_state["chat"].append({"role": "user", "content": user_text, "extras": {}})
#     st.session_state["pending_user"] = user_text
#     st.rerun()
# elif prefill:
#     st.caption(f"Prefilled from voice: {prefill}")
#     st.session_state["prefill_next"] = prefill  # keep visible
#
# # 3) If there is a pending user message, process it now (this run) and show spinner
# pending = st.session_state.pop("pending_user", None)
# if pending:
#     with st.spinner("Finding a great book..."):
#         process_pending_turn(pending)
#     # allow recorder to accept new clips
#     st.session_state["mic_lock"] = False
#     st.rerun()
# app.py
from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List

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


