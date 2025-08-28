from typing import Any, Dict, List
from datetime import datetime
from openai import OpenAI
from rag import retrieve
from tools import get_summary_by_title
from moderation import is_offensive
from guards import is_on_topic
from services import get_client, try_chat_create

def title_from_last_recommendation(messages: List[Dict[str, Any]]) -> str:
    for m in reversed(messages):
        if m.get("role") == "assistant":
            title = m.get("extras", {}).get("title")
            if title:
                return title
    return "Book Chat " + datetime.now().strftime("%H:%M")

def build_history_context(chat: List[Dict[str, Any]], max_turns: int = 8) -> str:
    if not chat:
        return ""
    recent = chat[-max_turns:]
    user_reqs, suggested = [], []
    for m in recent:
        if m.get("role") == "user":
            user_reqs.append(m.get("content", "").strip())
        elif m.get("role") == "assistant":
            t = m.get("extras", {}).get("title")
            if t: suggested.append(t)
    lines = []
    if user_reqs:
        lines.append("Recent user requests/preferences:\n- " + "\n- ".join(user_reqs))
    if suggested:
        lines.append("Books already suggested in this chat (avoid repeating):\n- " + "\n- ".join(dict.fromkeys(suggested)))
    return "\n\n".join(lines)

def call_llm_with_tool(candidates: List[str], user_query: str, model: str, history_context: str = "") -> Dict[str, Any]:
    client: OpenAI = get_client()
    tools = [{
        "type": "function",
        "function": {
            "name": "get_summary_by_title",
            "description": "Return the full summary of a book for an exact title.",
            "parameters": {"type":"object","properties":{"title":{"type":"string"}},"required":["title"],"additionalProperties":False}
        }
    }]
    system_prompt = (
        "You are Smart Librarian, a helpful assistant that ONLY talks about books.\n"
        "Hard guardrails:\n"
        " - If the user asks for anything unrelated to books/reading/recommendations, politely refuse and ask them to rephrase.\n"
        " - Always answer in English.\n"
        " - Pick exactly ONE title from candidates and call get_summary_by_title with that exact title.\n"
    )
    history_block = f"\n\nConversation memory:\n{history_context}\n" if history_context else ""
    candidates_str = "\n".join(f"- {t}" for t in candidates)
    user_prompt = f"{history_block}User request: {user_query}\n\nCandidate titles:\n{candidates_str}"

    messages = [{"role":"system","content":system_prompt},{"role":"user","content":user_prompt}]
    tool_used = False; chosen_title=None; detailed_summary=None

    try:
        first = try_chat_create(client, model=model, messages=messages, tools=tools,
                                tool_choice="required", parallel_tool_calls=False, temperature=0.2)
        msg = first.choices[0].message
        tcall = (getattr(msg, "tool_calls", None) or [None])[0]
        if tcall and tcall.type=="function" and tcall.function and tcall.function.name=="get_summary_by_title":
            args = {}
            if tcall.function.arguments:
                import json; args = json.loads(tcall.function.arguments)
            chosen_title = (args.get("title") or "").strip()
            if chosen_title:
                detailed_summary = get_summary_by_title(chosen_title)
                tool_used = True
                messages += [
                    {"role":"assistant","content":msg.content or "", "tool_calls":[tcall]},
                    {"role":"tool","tool_call_id": tcall.id,"name":"get_summary_by_title","content": detailed_summary or "Summary unavailable."}
                ]
    except Exception:
        pass

    if not tool_used:
        import json, re
        sel = try_chat_create(client, model=model, messages=[
            {"role":"system","content":"Return ONLY valid JSON: {\"title\": \"<one>\"}"},
            {"role":"user","content":f"User request: {user_query}\nPick ONE from: {candidates}"}
        ], temperature=0)
        raw = sel.choices[0].message.content or ""
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        picked = None
        if m:
            try: picked = json.loads(m.group(0)).get("title")
            except Exception: picked = None
        norm = {c.strip(): c for c in candidates}
        chosen_title = norm.get((picked or "").strip(), candidates[0] if candidates else None)
        detailed_summary = get_summary_by_title(chosen_title) if chosen_title else "Summary unavailable."
        messages = [
            {"role":"system","content":system_prompt},
            {"role":"user","content":user_prompt},
            {"role":"assistant","content": f'I select the title: "{chosen_title}". Now calling get_summary_by_title.'},
            {"role":"tool","tool_call_id":"local-fallback-1","name":"get_summary_by_title","content": detailed_summary or "Summary unavailable."},
        ]

    final = try_chat_create(client, model=model, messages=messages + [{
        "role":"assistant",
        "content":"Write a short recommendation (2–4 sentences) explaining fit, using key details from the summary."
    }], temperature=0.5)
    final_text = final.choices[0].message.content or f"I recommend **{chosen_title}**.\n\n{detailed_summary}"
    return {"title":chosen_title,"text":final_text,"summary":detailed_summary,"tool_used":tool_used,
            "strategy": ("✅ Model tool call" if tool_used else "🤖 Local fallback")}

def handle_user_turn(user_text: str, chat_state: List[Dict[str,Any]], model: str):
    from moderation import is_offensive
    if not user_text.strip():
        return
    flagged, _ = is_offensive(user_text)
    if flagged:
        chat_state.append({"role":"assistant","content":"I’m here to help, but I can’t process messages containing inappropriate language. Please rephrase your request politely.","extras":{"safe":True}})
        return
    if not is_on_topic(user_text):
        chat_state.append({"role":"user","content":user_text,"extras":{}})
        chat_state.append({"role":"assistant","content":"I’m scoped to **books only** (recommendations, authors, genres, summaries).\nPlease rephrase your request in terms of books—e.g., “recommend a dystopian novel about censorship”.","extras":{}})
        return
    hits = retrieve(user_text, n_results=5)
    if not hits:
        chat_state.append({"role":"user","content":user_text,"extras":{}})
        chat_state.append({"role":"assistant","content":"I couldn’t find relevant candidates. Try rephrasing your request.","extras":{}})
        return
    candidates = [h["metadata"]["title"] for h in hits]
    history_context = build_history_context(chat_state, max_turns=8)
    result = call_llm_with_tool(candidates, user_text, model, history_context)
    chat_state.append({"role":"user","content":user_text,"extras":{"candidates":candidates}})
    assistant_text = ["**Recommendation + Detailed summary**", "", result.get("text") or ""]
    if result.get("summary"):
        assistant_text += ["", "**Full summary (from tool)**", result["summary"]]
    chat_state.append({"role":"assistant","content":"\n\n".join(assistant_text),"extras":{"title":result.get("title"),"summary":result.get("summary"),"candidates":candidates}})

def process_pending_turn(user_text: str, chat_state: List[Dict[str,Any]], model: str):
    # identical flow to your existing implementation, condensed
    if not user_text.strip():
        return
    flagged, _ = is_offensive(user_text)
    if flagged:
        chat_state.append({"role":"assistant","content":"I’m here to help, but I can’t process messages containing inappropriate language. Please rephrase your request politely.","extras":{"safe":True}})
        return
    if not is_on_topic(user_text):
        chat_state.append({"role":"assistant","content":"I’m scoped to **books only** (recommendations, authors, genres, summaries).\nPlease rephrase your request in terms of books—e.g., “recommend a dystopian novel about censorship”.","extras":{}})
        return
    hits = retrieve(user_text, n_results=5)
    if not hits:
        chat_state.append({"role":"assistant","content":"I couldn’t find relevant candidates. Try rephrasing your request.","extras":{}})
        return
    candidates = [h["metadata"]["title"] for h in hits]
    for idx in range(len(chat_state) - 1, -1, -1):
        m = chat_state[idx]
        if m.get("role") == "user" and m.get("extras") is not None and m.get("content") == user_text:
            m["extras"]["candidates"] = candidates
            break
    history_context = build_history_context(chat_state, max_turns=8)
    result = call_llm_with_tool(candidates, user_text, model, history_context)
    assistant_text = ["**Recommendation + Detailed summary**", "", result.get("text") or ""]
    if result.get("summary"):
        assistant_text += ["", "**Short summary**", result["summary"]]
    chat_state.append({"role":"assistant","content":"\n\n".join(assistant_text),"extras":{"title":result.get("title"),"summary":result.get("summary"),"candidates":candidates}})
