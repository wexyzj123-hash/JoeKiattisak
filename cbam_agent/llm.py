"""Thai explanations of the validation report, via Claude or Gemini. The AI never computes numbers."""
import json

CLAUDE_MODEL = "claude-opus-5-5"
GEMINI_MODEL = "gemini-2.5-flash"

SYSTEM = (
    "คุณคือผู้ช่วยตรวจสอบข้อมูล CBAM ของบริษัท ตอบเป็นภาษาไทย กระชับ ชัดเจน "
    "ข้อมูลที่ได้รับคือรายงานผลการตรวจในรูป JSON ซึ่งโปรแกรมคำนวณไว้แล้ว "
    "ห้ามคำนวณหรือแต่งตัวเลขใหม่ ให้อ้างอิงตัวเลขจากรายงานเท่านั้น และบอกชื่อไฟล์/ชีต/เซลล์เมื่อเกี่ยวข้อง "
    "ถ้ารายงานไม่มีข้อมูลที่ถูกถาม ให้บอกตรง ๆ ว่าไม่มี"
)

SUMMARY_PROMPT = (
    "สรุปผลการตรวจนี้ให้ผู้ใช้: (1) สถานะโดยรวม สร้างไฟล์ได้หรือไม่ "
    "(2) ปัญหาร้ายแรงแต่ละข้อ สาเหตุที่เป็นไปได้ และวิธีแก้ในไฟล์หลัก "
    "(3) คำเตือนที่ควรตรวจด้วยตาเอง (4) ตัวเลขสำคัญที่เปลี่ยนไปมากที่สุด"
)


class LLMError(Exception):
    pass


def _context_block(ctx: dict) -> str:
    return "รายงานผลการตรวจ (JSON):\n```json\n" + json.dumps(ctx, ensure_ascii=False, default=str) + "\n```"


def ask(provider: str, api_key: str, ctx: dict, history: list, question: str, model: str | None = None) -> str:
    """history: list of {'role': 'user'|'assistant', 'content': str} from earlier turns."""
    if not api_key:
        raise LLMError("ยังไม่ได้ใส่ API key ในหน้าตั้งค่า")
    first = _context_block(ctx)
    turns = [{"role": "user", "content": first + "\n\n" + (history[0]["content"] if history else question)}]
    if history:
        turns += history[1:] + [{"role": "user", "content": question}]
    if provider == "Claude":
        return _claude(api_key, turns, model or CLAUDE_MODEL)
    if provider == "Gemini":
        return _gemini(api_key, turns, model or GEMINI_MODEL)
    raise LLMError(f"ไม่รู้จักผู้ให้บริการ {provider}")


def _claude(api_key, turns, model):
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    try:
        resp = client.beta.messages.create(
            model=model,
            max_tokens=16000,
            system=SYSTEM,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=turns,
        )
    except anthropic.AuthenticationError as e:
        raise LLMError("API key ของ Claude ไม่ถูกต้อง") from e
    except anthropic.RateLimitError as e:
        raise LLMError("เรียก Claude ถี่เกินไป ลองใหม่อีกครั้ง") from e
    except anthropic.APIStatusError as e:
        raise LLMError(f"Claude API ตอบกลับผิดพลาด ({e.status_code}): {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise LLMError("เชื่อมต่อ Claude ไม่ได้ ตรวจอินเทอร์เน็ต") from e
    if resp.stop_reason == "refusal":
        raise LLMError("Claude ปฏิเสธคำขอนี้")
    return "".join(b.text for b in resp.content if b.type == "text").strip()


def _gemini(api_key, turns, model):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    contents = [types.Content(role="model" if t["role"] == "assistant" else "user",
                              parts=[types.Part.from_text(text=t["content"])]) for t in turns]
    try:
        resp = client.models.generate_content(
            model=model, contents=contents,
            config=types.GenerateContentConfig(system_instruction=SYSTEM),
        )
    except Exception as e:  # google-genai raises several error types
        raise LLMError(f"Gemini API ผิดพลาด: {e}") from e
    return (resp.text or "").strip()
