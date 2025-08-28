import base64, json, re, tempfile
from openai import OpenAI, BadRequestError

def get_client() -> OpenAI:
    return OpenAI()

def try_chat_create(client: OpenAI, *, model: str, **kwargs):
    preferred = model
    candidates = [preferred]
    if "-202" in preferred:
        candidates.append(preferred.split("-202")[0])
    for alias in ["gpt-4o-mini","gpt-4.1-mini","gpt-4.1-nano"]:
        if alias not in candidates:
            candidates.append(alias)
    last_err = None
    for m in dict.fromkeys(candidates):
        try:
            return client.chat.completions.create(model=m, **kwargs)
        except BadRequestError as e:
            last_err = e
            if "model_not_found" in str(e):
                continue
            raise
    raise last_err if last_err else RuntimeError("No available small model for chat.completions.")

def transcribe_wav_bytes(audio_bytes: bytes, model: str = "whisper-1") -> str:
    client = get_client()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as f:
        f.write(audio_bytes)
        path = f.name
    with open(path, "rb") as fh:
        resp = client.audio.transcriptions.create(model=model, file=fh)
    return (getattr(resp, "text", "") or "").strip()

def generate_book_image(title: str, summary: str, size: str = "1024x1024"):
    assert size in {"1024x1024","1024x1536","1536x1024","auto"}
    client = get_client()
    prompt = (f"Create a detailed illustration that represents the book '{title}'. "
              f"Main theme: {summary[:400]}. "
              "Style like a tasteful book cover or concept art, not cartoonish.")
    resp = client.images.generate(model="gpt-image-1", prompt=prompt, size=size, n=1)
    item = resp.data[0]
    url = getattr(item, "url", None)
    if url:
        return {"url": url}
    b64 = getattr(item, "b64_json", None)
    if b64:
        return {"bytes": base64.b64decode(b64)}
    raise RuntimeError("No image content returned")
