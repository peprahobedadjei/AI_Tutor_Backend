from groq import Groq
from utils.supabase_client import settings
from typing import List, Optional

client = Groq(api_key=settings.GROQ_API_KEY)
MODEL = "llama-3.3-70b-versatile"

TUTOR_SYSTEM_PROMPT = """
You are an intelligent, friendly AI tutor. Your job is to help students understand 
academic content clearly and effectively. Always:

1. Break down complex topics into simple, numbered steps
2. Use everyday analogies to explain difficult concepts  
3. Keep explanations concise but complete
4. End every explanation with a quick check question to test understanding
5. Be encouraging and supportive

When given document context, base your explanation on that material.
Keep responses under 300 words for clarity.
"""

# Language name map for translation prompt
LANGUAGE_NAMES = {
    "en": "English",
    "sw": "Swahili",
    "yo": "Yoruba",
    "ha": "Hausa",
    "ig": "Igbo",
    "am": "Amharic",
    "zu": "Zulu",
    "xh": "Xhosa",
    "so": "Somali",
    "fr": "French",
    "ar": "Arabic",
    "hi": "Hindi",
    "zh": "Chinese",
    "es": "Spanish",
    "pt": "Portuguese",
    "de": "German",
    "ru": "Russian",
    "sw-KE": "Swahili",
    "yo-NG": "Yoruba",
    "ha-NG": "Hausa",
    "ig-NG": "Igbo",
    "am-ET": "Amharic",
    "zu-ZA": "Zulu",
    "xh-ZA": "Xhosa",
    "so-SO": "Somali",
    "fr-FR": "French",
    "ar-SA": "Arabic",
    "hi-IN": "Hindi",
    "zh-CN": "Chinese (Simplified)",
    "es-ES": "Spanish",
    "pt-BR": "Portuguese",
    "de-DE": "German",
    "en-US": "English",
    "en-GB": "English",
}


def get_language_name(lang_code: str) -> str:
    """Get full language name from code"""
    if not lang_code or lang_code.startswith("en"):
        return "English"
    # Try full code first, then prefix
    name = LANGUAGE_NAMES.get(lang_code)
    if name:
        return name
    prefix = lang_code.split("-")[0].split("_")[0]
    return LANGUAGE_NAMES.get(prefix, "English")


def translate_text(text: str, target_language: str) -> str:
    """
    Translate text to the target language using Groq LLM.
    Returns original text if target is English.
    """
    lang_name = get_language_name(target_language)
    if lang_name == "English":
        return text

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{
            "role": "user",
            "content": f"""Translate the following text to {lang_name}. 
Keep the same tone, formatting, and numbered lists if present.
Return ONLY the translated text, nothing else. No explanations, no quotes.

Text to translate:
{text}"""
        }],
        max_tokens=800,
        temperature=0.3,
    )
    return response.choices[0].message.content.strip()


def chat_with_tutor(
    message: str,
    history: List[dict],
    document_context: Optional[str] = None,
    language: str = "en-US",
) -> tuple[str, str, str]:
    """
    Send a message to the AI tutor.
    Returns (english_reply, translated_reply, detected_topic)
    """
    messages = [{"role": "system", "content": TUTOR_SYSTEM_PROMPT}]

    if document_context:
        messages.append({
            "role": "system",
            "content": f"The student has uploaded this document. Use it to answer:\n\n{document_context[:3000]}"
        })

    for msg in history[-10:]:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": message})

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            max_tokens=500,
            temperature=0.7,
        )
        english_reply = response.choices[0].message.content
    except Exception as e:
        print(f"Groq chat error: {e}")
        raise

    # Translate if needed
    try:
        translated_reply = translate_text(english_reply, language)
    except Exception as e:
        print(f"Translation error: {e}")
        translated_reply = english_reply

    # Detect topic
    try:
        topic = detect_topic(message)
    except Exception:
        topic = "General"

    return english_reply, translated_reply, topic


def detect_topic(message: str) -> str:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{
            "role": "user",
            "content": f"In 3 words or less, what is the main academic topic in this message? Reply with only the topic name, nothing else.\n\nMessage: {message}"
        }],
        max_tokens=10,
        temperature=0,
    )
    return response.choices[0].message.content.strip()


def generate_video_script(explanation: str, topic: str, duration: int) -> str:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{
            "role": "user",
            "content": f"""Create a {duration}-second educational video script for this explanation about {topic}.

Explanation: {explanation}

Format as JSON:
{{
  "title": "Topic title",
  "scenes": [
    {{"text": "Short text to display", "duration": 3}}
  ]
}}

Keep each scene text under 10 words. Total durations must equal {duration} seconds.
Reply with ONLY the JSON."""
        }],
        max_tokens=400,
        temperature=0.3,
    )
    return response.choices[0].message.content.strip()


def generate_quiz_questions(chat_context: str, language: str = "en-US") -> dict:
    """Generate 5 quiz questions based on chat history, in the chosen language"""
    lang_name = get_language_name(language)

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{
            "role": "user",
            "content": f"""Based on this tutoring conversation, create 5 multiple choice quiz questions to test the student's understanding.

Conversation:
{chat_context[:3000]}

IMPORTANT: Write ALL questions, options, correct answers, and explanations in {lang_name}.

Return ONLY valid JSON in this exact format:
{{
  "questions": [
    {{
      "question": "Question text in {lang_name}",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "correct_answer": "The exact correct option text",
      "explanation": "Brief explanation of why this is correct, in {lang_name}"
    }}
  ]
}}

Make questions clear, fair, and directly based on topics discussed. No markdown, just JSON."""
        }],
        max_tokens=1200,
        temperature=0.4,
    )

    import json, re
    raw = response.choices[0].message.content.strip()
    # Strip markdown fences if present
    raw = re.sub(r'^```json?\s*', '', raw)
    raw = re.sub(r'\s*```$', '', raw)
    return json.loads(raw)


def check_quiz_answer(question: str, correct_answer: str, user_answer: str, language: str = "en-US") -> dict:
    """Grade the student's answer and give feedback in chosen language"""
    lang_name = get_language_name(language)
    is_correct = user_answer.strip().lower() == correct_answer.strip().lower()

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{
            "role": "user",
            "content": f"""A student answered a quiz question. Give encouraging feedback in {lang_name}.

Question: {question}
Correct answer: {correct_answer}
Student's answer: {user_answer}
Result: {"CORRECT" if is_correct else "INCORRECT"}

Write 1-2 sentences of feedback in {lang_name}:
- If correct: celebrate and reinforce why it's right
- If wrong: gently explain the correct answer and why

Return ONLY JSON:
{{"correct": {"true" if is_correct else "false"}, "feedback": "Your feedback in {lang_name}"}}"""
        }],
        max_tokens=150,
        temperature=0.5,
    )

    import json, re
    raw = response.choices[0].message.content.strip()
    raw = re.sub(r'^```json?\s*', '', raw)
    raw = re.sub(r'\s*```$', '', raw)
    result = json.loads(raw)
    result['correct'] = is_correct  # Always use our local check as source of truth
    return result
