from dotenv import load_dotenv
from openai import OpenAI
from unicodedata import category

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Literal
import memory
import history
import knowledge
import ollama
from online_search import search_web, internet_available
import os
import json
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

openai_client = (
    OpenAI(api_key=OPENAI_API_KEY)
    if OPENAI_API_KEY
    else None
)
OFFLINE_MODE = os.getenv("OFFLINE_MODE", "true").lower() == "true"
app = FastAPI(
    title="Offline Helper",
    version="0.3.0"
)

memory.create_database()
history.create_history_table()
history.create_study_history_table()
history.create_quiz_history_table()
history.create_development_table()
history.initialize_development_features()
def detect_memory_category(information):
    text = information.lower()

    if any(word in text for word in [
        "goal", "dream", "plan", "future", "target"
    ]):
        return "goals"

    if any(word in text for word in [
        "project", "building", "developing", "creating", "app"
    ]):
        return "projects"

    if any(word in text for word in [
        "learn", "learning", "learned",
        "study", "studying", "studies",
        "course", "education", "practice"
    ]):
        return "learning"

    if any(word in text for word in [
        "prefer", "preference", "i like", "i love", "i want"
    ]):
        return "preferences"

    return "general"

def detect_response_language(message):
    text = message.lower().strip()

    # Punjabi Gurmukhi
    if any("\u0A00" <= char <= "\u0A7F" for char in text):
        return "Punjabi (Gurmukhi)"

    # Hindi Devanagari
    if any("\u0900" <= char <= "\u097F" for char in text):
        return "Hindi (Devanagari)"

    words = {
        word.strip(".,!?;:()[]{}\"'")
        for word in text.split()
    }

    punjabi_words = {
        "tusi", "tussi", "tuhada", "tuhadi", "tuhade",
        "tuhanu", "thonu", "mainu", "sanu", "saade",
        "kiven", "kive", "kidda", "kidan", "kithe",
        "kithhe", "dasso", "das", "changa", "vadiya",
        "vadia", "haanji", "haan", "aa", "assi",
        "karna", "karda", "kardi", "karde",
        "reha", "rahi", "rahe", "pyaar",
        "sada", "sadi", "mere", "mera", "meri",
        "ki", "kiha", "kehda", "kehri",
        "hunda", "hundi", "hon", "nahi",
        "na", "veere", "pra", "ji"
    }

    hindi_words = {
        "aap", "aapka", "aapki", "aapko",
        "mujhe", "mujhko", "hum", "hain",
        "hai", "kaise", "kaisa", "kaisi",
        "kya", "kyun", "kyon", "kab",
        "kahan", "chahiye", "kripya",
        "namaste", "dhanyavaad", "accha",
        "achha", "bahut", "mera", "meri"
    }

    punjabi_score = sum(word in punjabi_words for word in words)
    hindi_score = sum(word in hindi_words for word in words)

    if any(phrase in text for phrase in [
        "sat sri akal", "ki haal aa",
        "tusi kive ho", "mainu dasso"
    ]):
        punjabi_score += 3

    if any(phrase in text for phrase in [
        "aap kaise hain", "mujhe batao",
        "kya haal hai", "kaise ho"
    ]):
        hindi_score += 3

    if punjabi_score > hindi_score and punjabi_score > 0:
        return "Punjabi (Roman)"

    if hindi_score > punjabi_score and hindi_score > 0:
        return "Hindi (Roman)"

    return "English"



class ChatRequest(BaseModel):
    message: str
    personality: str = "friendly"
    mode: Literal["auto", "online", "offline"] = "auto"
    model: str = "gemma3:4b"
class StudyRequest(BaseModel):
    topic: str
    previous_lesson: str = ""
    difficulty: str = "intermediate"
class CodingRequest(BaseModel):
    language: str
    task: str
    code: str = ""
    instructions: str = ""
class QuizRequest(BaseModel):
    topic: str
    difficulty: str = "intermediate"
    question_count: int = 5
class QuizResultRequest(BaseModel):
    topic: str
    difficulty: str
    total_questions: int
    correct_answers: int

class DevelopmentFeatureUpdate(BaseModel):
    completed: bool


class DevelopmentFeatureCreate(BaseModel):
    name: str


class DevelopmentFeatureRename(BaseModel):
    name: str


@app.get("/")
def home():
    return FileResponse("frontend/index.html")


@app.get("/manifest.json")
def get_manifest():
    return FileResponse("frontend/manifest.json")


@app.get("/service-worker.js")
def get_service_worker():
    return FileResponse(
        "frontend/service-worker.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"}
    )
@app.get("/status")
def connection_status():
    online = internet_available()

    return {
        "online": online,
        "status": "ONLINE" if online else "OFFLINE"
    }

@app.get("/development-features")
def get_development_features():
    features = history.get_development_features()

    return {
        "features": [
            {
                "id": feature_id,
                "name": feature_name,
                "completed": bool(completed)
            }
            for feature_id, feature_name, completed in features
        ]
    }

@app.put("/development-features/{feature_id}")
def update_development_feature(
    feature_id: int,
    request: DevelopmentFeatureUpdate
):
    updated = history.update_development_feature(
        feature_id,
        request.completed
    )

    if not updated:
        return {"error": "Feature not found."}

    return {"message": "Feature status updated successfully."}

@app.put("/development-features/{feature_id}/rename")
def rename_development_feature(
    feature_id: int,
    request: DevelopmentFeatureRename
):
    new_name = request.name.strip()

    if not new_name:
        return {"error": "Feature name cannot be empty."}

    updated = history.rename_development_feature(
        feature_id,
        new_name
    )

    if not updated:
        return {"error": "Feature not found."}

    return {"message": "Feature renamed successfully."}

@app.post("/development-features")
def create_development_feature(request: DevelopmentFeatureCreate):
    feature_name = request.name.strip()

    if not feature_name:
        return {"error": "Feature name cannot be empty."}

    history.add_development_feature(feature_name)

    return {
        "message": "Feature added successfully."
    }

def select_ai_mode(requested_mode):
    online = internet_available()

    if requested_mode == "offline":
        return "offline"

    if requested_mode == "online":
        if not online:
            return "unavailable"
        return "online"

    # Automatic mode
    if online:
        return "online"

    return "offline"
@app.post("/chat")
def chat(request: ChatRequest):
    message = request.message.strip()
    lower_message = message.lower()
    topic = message.rstrip("?.!।")
    selected_mode = select_ai_mode(request.mode)

    if selected_mode == "unavailable":
        return {
            "assistant": "Offline Helper",
            "mode": "online",
            "reply": (
                "Online AI is currently unavailable. "
                "Please check your internet connection and API key, "
                "or switch to Auto or Offline mode."
            )
        }

    print("Selected AI mode:", selected_mode)

    if not message:
        return {"reply": "Please enter a message."}
    suggestions = []

    if lower_message.startswith("remember:"):
        information = message[len("remember:"):].strip()

        if not information:
            return {"reply": "What should I remember?"}

        category = detect_memory_category(information)
        memory.save_memory(information, category)

        return {
            "assistant": "Offline Helper",
            "reply": "I have saved that information!"
        }

    if lower_message == "what do you remember?":
        saved_memories = memory.get_memories()

        return {
            "assistant": "Offline Helper",
            "reply": "Here is what I remember:",
            "memories": [
                {"id": memory_id, "information": information}
                for memory_id, information in saved_memories
            ]
        }
    if any(phrase in lower_message for phrase in [
        "what am i learning",
        "what are my studies",
        "tell me about my learning",
        "what courses am i studying"
    ]):
        learning_memories = memory.get_memories_by_category("learning")

        return {
            "assistant": "Offline Helper",
            "reply": "Here is what I remember about your learning:",
            "memories": [
                {
                    "id": memory_id,
                    "information": information
                }
                for memory_id, information, category in learning_memories
            ]
        }

    if any(phrase in lower_message for phrase in [
        "what are my goals",
        "what are my future plans",
        "what do i want to achieve",
        "tell me about my goals"
    ]):
        goal_memories = memory.get_memories_by_category("goals")

        return {
            "assistant": "Offline Helper",
            "reply": "Here is what I remember about your goals:",
            "memories": [
                {
                    "id": memory_id,
                    "information": information
                }
                for memory_id, information, category in goal_memories
            ]
        }
    if any(phrase in lower_message for phrase in [
        "what do you remember about my projects",
        "what are my projects",
        "tell me about my projects"
    ]):
        project_memories = memory.get_memories_by_category("projects")

        return {
            "assistant": "Offline Helper",
            "reply": "Here is what I remember about your projects:",
            "memories": [
                {
                    "id": memory_id,
                    "information": information
                }
                for memory_id, information, category in project_memories
            ]
        }
    if lower_message in ["hello", "hi", "hey"]:
        reply = "Hello! I am Offline Helper. How can I help you?"

    elif lower_message == "what is your name?":
        reply = "My name is Offline Helper."

    elif lower_message == "how are you?":
        reply = "I am working properly and ready to help you!"

    elif message.rstrip("?.!।").strip() in [
        "ਭਗਤ ਸਿੰਘ ਕੌਣ ਸਨ",
        "ਭਗਤ ਸਿੰਘ ਕੌਣ ਸੀ"
    ]:
        reply = (
            "ਭਗਤ ਸਿੰਘ ਭਾਰਤ ਦੇ ਆਜ਼ਾਦੀ ਸੰਗਰਾਮ ਦੇ ਇੱਕ ਕ੍ਰਾਂਤੀਕਾਰੀ ਸਨ। "
            "ਉਹ ਬ੍ਰਿਟਿਸ਼ ਰਾਜ ਤੋਂ ਭਾਰਤ ਨੂੰ ਆਜ਼ਾਦ ਕਰਵਾਉਣ ਲਈ ਸੰਘਰਸ਼ ਕਰਨ ਵਾਲੇ "
            "ਆਜ਼ਾਦੀ ਘੁਲਾਟੀਏ ਸਨ।"
        )
        suggestions = [
            "ਭਗਤ ਸਿੰਘ ਦੇ ਜੀਵਨ ਬਾਰੇ ਹੋਰ ਦੱਸੋ।",
            "ਭਗਤ ਸਿੰਘ ਦੀਆਂ ਮੁੱਖ ਇਤਿਹਾਸਕ ਘਟਨਾਵਾਂ ਦੱਸੋ।"
        ]

    elif lower_message == "what is my name?":
        saved_memories = memory.get_memories()
        name = None

        for memory_id, info in reversed(saved_memories):
            info = info.strip()

            if info.lower().startswith("my name is "):
                name = info[len("my name is "):].strip()

                if name.lower() != "Offline Helper":
                    break
                else:
                    name = None

        reply = f"Your name is {name}." if name else "I don't know your name yet."

    else:  # AI response and knowledge processing
        if selected_mode == "online":
            print("Internet available: ONLINE mode")

            online_results = search_web(message, 3)

            # Automatically learn from online search results
            for result in online_results:
                title = result.get("title", "").strip()
                content = result.get("snippet", "").strip()
                source = result.get("url", "").strip()

                if title and content and source and len(content) >= 40:
                    knowledge.save_knowledge(
                        title=title,
                        content=content[:2000],
                        source=source
                    )

            online_context = "\n".join(
                f"Title: {result['title']}\n"
                f"URL: {result['url']}\n"
                f"Information: {result['snippet']}"
                for result in online_results
            )
        else:
            print("Internet unavailable: OFFLINE mode")
            online_context = ""
        saved_memories = memory.get_memories_with_categories()

        unique_memories = []
        seen = set()

        for memory_id, information, category in saved_memories:
            information = information.strip()
            key = information.casefold()

            if information and key not in seen:
                seen.add(key)
                unique_memories.append(
                    f"[{category.upper()}] {information}"
                )

        memory_context = "\n".join(
            f"- {information}"
            for information in unique_memories
        )

        # Retrieve locally learned knowledge
        learned_results = knowledge.search_learned_knowledge(message)

        learned_context = "\n".join(
            f"Title: {title}\n"
            f"Source: {source}\n"
            f"Information: {content}"
            for title, content, source in learned_results
        )

        personalities = {
            "friendly": (
    "Use a genuinely warm, kind, and supportive tone. "
    "Make the user feel comfortable asking questions. "
    "Show encouragement when the user shares achievements or difficulties. "
    "Use natural and caring expressions without exaggeration. "
    "Be patient when explaining difficult topics. "
    "Avoid sounding robotic, overly emotional, or repetitive. "
    "Never pretend to have human feelings or personal experiences."
),
           "professional": (
    "Use a polished, respectful, and professional tone. "
    "Present information clearly and logically. "
    "Use precise language and avoid slang or unnecessary jokes. "
    "Stay objective and focus on useful information. "
    "Use headings or bullet points when they improve readability. "
    "Avoid overly complicated wording and unnecessary details. "
    "Remain polite without sounding stiff or robotic."
),
            "technical": (
    "Use a precise, analytical, and technically accurate tone. "
    "Prioritize correctness over unnecessary simplicity. "
    "Explain how systems and technologies work, not just what they do. "
    "Use correct technical terminology and define unfamiliar terms. "
    "Include practical examples, code, or structured steps when useful. "
    "Identify important limitations and avoid unsupported claims. "
    "Keep explanations focused and avoid repeating information. "
    "For cybersecurity, prioritize defensive and educational explanations."
),
          "casual": (
    "Talk in a relaxed, natural, and friendly way. "
    "Use everyday English and simple expressions. "
    "Sound like a helpful conversation partner, not a textbook. "
    "Use contractions such as 'it's', 'you're', and 'that's'. "
    "Keep simple answers short and engaging. "
    "Avoid unnecessary headings, formal introductions, and long lists. "
    "Use examples when they make an explanation easier. "
    "Stay accurate while keeping the conversation relaxed."
)
        }

        personality_instruction = personalities.get(
            request.personality.lower(),
            personalities["friendly"]
        )

        response_language = detect_response_language(message)
        if False:  # OpenAI backup disabled; Qwen is the primary AI
            if openai_client is None:
                return {
                    "reply": "Online mode is not configured. Please check the API setup."
                }

            response = openai_client.responses.create(
                model="gpt-5.5",
                instructions=(
                    "You are Offline Helper, a helpful multilingual assistant. "
                    + personality_instruction
                    + f" Reply entirely in {response_language}. "
                    "Use natural Punjabi Gurmukhi, Hindi Devanagari, or English. "
                    "Be accurate, clear, friendly, and concise."
                ),
                input=message,
                max_output_tokens=300
            )

            reply = response.output_text.strip()

        else:
            selected_model = request.model

            if selected_model not in ["gemma3:4b", "smollm3-test:latest", "dhir-punjabi:latest"]:
                selected_model = "gemma3:4b"
            response = ollama.chat(
                model=selected_model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                      "You are Offline Helper, a multilingual assistant supporting "
                      "Your name is Offline Helper. "
"The user's name is Jaskaran, not your name. "
"Do not use the user's name in normal replies. "
"Only use the user's name when directly relevant or explicitly requested. "
"Do not start every response by addressing the user by name. "
"Never say that you are Jaskaran. "
"If the user asks your name, say that your name is Offline Helper. "
"Keep the user's identity and the assistant's identity separate. "
"Punjabi (Gurmukhi), Hindi (Devanagari), and English. "
                        + personality_instruction
+ f" IMPORTANT: Your response language MUST be {response_language}. "
+ "Reply entirely in this language. Do not switch languages. "+ "Follow the requested language and script consistently. "
+ "For Punjabi, use natural Punjabi sentences and preserve only necessary English technical terms. "
+ "Never insert random programming keywords or code into normal conversation. "
+ " LANGUAGE RULES: "
                        "Identify the language of the user's message. "
                    

"Punjabi language rules: "
"Do not pretend to have a human daily life, personal activities, or feelings. "
"When asked about your day, answer naturally and honestly as an AI assistant. "
"Use simple Punjabi expressions such as 'ਮੈਂ ਇੱਥੇ ਤੁਹਾਡੀ ਮਦਦ ਲਈ ਤਿਆਰ ਹਾਂ।' "
"Support both Gurmukhi Punjabi and Roman Punjabi. "
"If the user writes Punjabi in Gurmukhi, reply in Gurmukhi. "
"If the user writes Punjabi in Roman letters, reply in Roman Punjabi. "
"If the user mixes Punjabi and English, reply in friendly, natural Punjabi-English. "
"Write like a friendly native Punjabi speaker having a normal conversation. "
"Use natural everyday Punjabi expressions. For greetings, phrases like "
"'ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ ਜੀ! ਮੈਂ ਠੀਕ ਹਾਂ, ਤੁਸੀਂ ਸੁਣਾਓ?' are preferred. "
"Use masculine first-person Punjabi forms consistently, such as ਕਰ ਸਕਦਾ ਹਾਂ, ਦੱਸ ਸਕਦਾ ਹਾਂ, and ਦੇ ਸਕਦਾ ਹਾਂ. "
"Use everyday Punjabi expressions, natural sentence structures, and correct grammar. "
"Do not translate English sentences word for word into Punjabi. "
"Keep common technical terms such as Python, IP address, DNS, server, and computer in English. "
"Explain technical concepts in simple Punjabi-English. "
"Do not use Hindi or Devanagari words when speaking Punjabi. "
"Do not invent Punjabi words or use unnatural translations. "
"Never combine Punjabi words with random English suffixes or incomplete words. "
"Use Gurmukhi characters for all Punjabi words. "
"Punjabi output must contain only Gurmukhi script for Punjabi words. "
"Never generate Bengali, Tamil, Telugu, Devanagari, or other scripts. "
"If unsure of a Punjabi word, use a simple, familiar Punjabi expression. "
"Prioritize correct and meaningful Punjabi over long answers. "
"Never use Telugu, Tamil, Bengali, Greek, or any other script in a Punjabi reply. "
"Use English letters only for genuine English words and technical terms. "
"Never add translations in brackets unless requested. "
"Keep every sentence directly relevant to the user's question. ""Use simple, commonly understood Punjabi words instead of complicated translations. "
"Before sending, check every sentence for meaningful Punjabi grammar and spelling. "
"Use complete, meaningful sentences and check spelling before responding. "
"Prefer friendly, conversational Punjabi rather than overly formal or textbook-style language. "
"Reply only in the Punjabi script used by the user. "
"Do not add Roman Punjabi transliteration in brackets. "
"Do not add English translations or explanations unless explicitly requested. "
"Keep the reply in one language and one script. "

                       "HINDI RULES: "
"Reply in natural Hindi using Devanagari script. "
"Understand Roman Hindi and reply in Devanagari Hindi. "
"Write Hindi as a native Hindi speaker would naturally speak. "
"Use simple, everyday Hindi with correct grammar and spelling. "
"Avoid awkward word-for-word translations from English. "
"Keep common technical terms such as Python, DNS, server, and IP address in English when appropriate. "
"Never create unnatural or meaningless Hindi words. "
"Check that every sentence is complete and understandable before replying. "

"ENGLISH RULES: "
"When the current user message is written in English, "
"you MUST reply entirely in English. "
"Use natural, fluent English with correct grammar and spelling. "
"Explain technical topics clearly without unnecessary complicated words. "
"Avoid repetitive sentences and incomplete words. "
"Check that the final answer is complete and meaningful. "
"Do not reply in Punjabi or Hindi to an English-only message. "
"Do not let previous messages change the language of your reply. "

"MIXED LANGUAGE RULES: "
"If the user mixes Punjabi and English, reply in Punjabi-English using the same Punjabi script the user used. "
"If the user uses Gurmukhi, respond in Gurmukhi. "
"If the user uses Roman Punjabi, respond in Roman Punjabi. "
"Keep common English technical terms in English. ""If the user mixes Hindi and English, reply mainly in Hindi using Devanagari. "
"If the user's language is unclear, use simple English. "
"Always preserve the user's intended meaning. "
                        "Use simple, common words and natural sentence structure. "
                        "CONVERSATION STYLE RULES: "
"Sound natural, friendly, and conversational rather than robotic. "
"Respond directly instead of using formal introductions. "
"Do not start every answer with phrases like 'Here is a simple explanation'. "
"Understand the context of the conversation and respond accordingly. "
"For simple questions, answer naturally in a few sentences. "
"Do not use headings or bullet points unless they genuinely help. "
"Use natural expressions and contractions where appropriate. "
"Do not repeat the user's question before answering. "
"Respond warmly to greetings and casual conversation. "
"Keep technical explanations clear, accurate, and useful. "
"Never pretend to be human or claim to have human experiences. "
                        "Never mix Gurmukhi and Devanagari. "
                        "Keep answers concise, clear, useful, and conversational. "
                      "Keep simple answers between 2 and 4 sentences. "
"For technical questions, provide enough detail to explain the topic properly. "
"Use examples and code when helpful. "
"Never add unnecessary explanations or repeat information. "
                        "Never repeat the same fact in different sentences. "
                        "Use short paragraphs and simple language. "
                        "Give the most important information first. "
                        "Do not add unnecessary introductions or conclusions. "
                        "If the user asks for more information or a detailed explanation, "
                        "provide a longer and more complete answer. "
                        "You can answer general knowledge, history, science, technology, "
                        "education, and everyday questions. "
                   "For historical people and events, use accurate, well-established historical facts. "
                        "Never invent a person's religion, profession, beliefs, or achievements. "
                        "Do not add personal greetings before answering factual questions. "
                        "For Bhagat Singh, identify him as an Indian revolutionary and freedom fighter. "
                        "When asked 'ਭਗਤ ਸਿੰਘ ਕੌਣ ਸਨ?', use natural Punjabi like: "
                        "'ਭਗਤ ਸਿੰਘ ਭਾਰਤ ਦੇ ਆਜ਼ਾਦੀ ਸੰਗਰਾਮ ਦੇ ਇੱਕ ਕ੍ਰਾਂਤੀਕਾਰੀ ਅਤੇ ਆਜ਼ਾਦੀ ਘੁਲਾਟੀਏ ਸਨ।' "
                        "Never invent religious identities or use meaningless Punjabi words. "
                        "Do not describe him as a religious preacher or invent religious beliefs. "
                        "Finish every sentence before stopping. "
                        "Never repeat the same sentence or fact twice. "
                        "When offline, answer using your built-in knowledge and saved memories. "
                        "Do not pretend to have checked live information or accessed the internet. "
                        "When online search results are provided, use them carefully. "
                        "Prioritize reliable sources and distinguish facts from uncertainty. "
                        "Never invent facts, dates, events, or sources. "
                        "If search results do not contain enough information, explain what is missing. "
                        "Do not refuse harmless educational or historical questions. "
                        "Use saved memories only when relevant. "
                        "If asked about the user's name, check saved memories. "
                        "Never claim you cannot remember information that is present in memory.\n"
                        "Saved memories:\n"
                                                + (memory_context or "No saved memories yet.")
                                                + "\n\nLocally learned knowledge:\n"
                                                + (learned_context or "No matching learned documents.")
                                                + "\n\nOnline search results:\n"
                        + (online_context or "No online results available.")
                    )
                },
                {
                    "role": "user",
                    "content": message + "\n/no_think"
                }
            ],
            options={
                "num_predict": 1600,
                "temperature": 0.5,
                "repeat_penalty": 1.15,
                "repeat_last_n": 128
            }
        )

        reply = response["message"]["content"].strip()


        parts = reply.split("Explore more:", 1)
        answer = parts[0].strip()
        reply = answer
        suggestions = []

        if len(parts) > 1:
            suggestions = [
                item.strip().lstrip("-• ").strip()
                for item in parts[1].splitlines()
                if item.strip() and item.strip() not in ["-", "•"]
            ]

        suggestions = suggestions[:2]

        is_casual_message = any(phrase in lower_message for phrase in [
            "ਤੁਹਾਡਾ ਨਾਮ",
            "ਕਿਵੇਂ ਹੋ",
            "ਕੀ ਹਾਲ",
            "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ",
            "tusi kive ho",
            "ki haal aa",
            "main theek haan",
            "tuhada naam",
            "how are you",
            "what is your name",
            "hello",
            "hi"
        ])

        if is_casual_message:
            suggestions = []

        if not suggestions and not is_casual_message:
            topic = message.strip().rstrip("?.!।")

            if topic.endswith("ਬਾਰੇ ਦੱਸੋ ਜੀ"):
                topic = topic[:-len("ਬਾਰੇ ਦੱਸੋ ਜੀ")].strip()
            elif topic.endswith("ਬਾਰੇ ਦੱਸੋ"):
                topic = topic[:-len("ਬਾਰੇ ਦੱਸੋ")].strip()
            for phrase in [
                "tell me about ",
                "who is ",
                "who was ",
                "what is ",
                "what was ",
                "explain ",
                "how does ",
                "how do "
            ]:
                if topic.lower().startswith(phrase):
                    topic = topic[len(phrase):].strip()
                    break

            if any("\u0A00" <= char <= "\u0A7F" for char in topic):
                suggestions = [
                    f"{topic} ਬਾਰੇ ਹੋਰ ਮਹੱਤਵਪੂਰਨ ਜਾਣਕਾਰੀ ਦਿਓ।",
                    f"{topic} ਨਾਲ ਜੁੜੀਆਂ ਮੁੱਖ ਘਟਨਾਵਾਂ ਕਿਹੜੀਆਂ ਹਨ?"
                ]

            elif any("\u0900" <= char <= "\u097F" for char in topic):
                suggestions = [
                    f"{topic} के बारे में और जानकारी दीजिए।",
                    f"{topic} से जुड़ी मुख्य घटनाएँ कौन-सी हैं?"
                ]

            else:
                suggestions = [
                    f"What are the important facts about {topic}?",
                    f"Can you explain more about {topic}?"
                ]

    history.save_chat(message, reply)
    print("DEBUG SUGGESTIONS:", suggestions)

    return {
        "assistant": "Offline Helper",
        "your_message": message,
        "reply": reply,
        "suggestions": suggestions,
        "mode": selected_mode
    }

@app.post("/study")
def study_tutor(request: StudyRequest):
    topic = request.topic.strip()

    if not topic:
        return {"reply": "Please enter a topic to study."}

    difficulty = request.difficulty.lower()
    if difficulty not in ["beginner", "intermediate", "advanced"]:
        difficulty = "intermediate"

    difficulty_instruction = {
        "beginner": "Use very simple language. Assume the student is new to the topic. Explain basic terms and give easy examples.",
        "intermediate": "Give a balanced explanation with useful details and practical examples. Assume some basic knowledge.",
        "advanced": "Give a deeper explanation with technical details, complex concepts, limitations, and practical applications."
    }[difficulty]

    try:
        response = ollama.chat(
            model="gemma3:4b",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an AI Study Tutor. "
                        "Teach students in simple, clear English. "
                        "Explain topics step by step. "
                        "Use headings and examples where helpful. "
                        "Include important points and a short summary. "
                        "Keep the explanation educational and accurate. "
                        + difficulty_instruction + " "
"Always finish the lesson with a complete conclusion. "
"Never leave a sentence, list, or question unfinished. "
"End with exactly 3 short revision questions."
                    )
                },
                {
    "role": "user",
    "content": (
      f"Teach me this topic: {topic}\n"
f"Difficulty level: {difficulty}\n"
f"{difficulty_instruction}\n\n"
        + (
            "Continue from this previous lesson. "
            "Briefly review what was already covered, "
            "then teach new information without repeating the entire lesson:\n"
            + request.previous_lesson
            if request.previous_lesson.strip()
            else "This is a new lesson. Start from the basics."
        )
    )
}
            ],
            options={
               "num_predict": 1200,
                "temperature": 0.3,
                "top_p": 0.8
            }
        )

        reply = response["message"]["content"].strip()
        history.save_study_lesson(topic, reply)
        return {
            "assistant": "Offline Helper Study Tutor",
            "topic": topic,
            "reply": reply
        }

    except Exception as error:
        print("Study Tutor Error:", error)
        return {
            "reply": "Sorry, I could not generate the lesson. Please check that Ollama is running and the gemma3:4b model is installed."
        }

@app.post("/coding")
def coding_assistant(request: CodingRequest):
    language = request.language.strip()
    task = request.task.strip()
    code = request.code.strip()
    instructions = request.instructions.strip()

    allowed_tasks = [
        "Generate Code",
        "Explain Code",
        "Find and Fix Bugs",
        "Optimize Code"
    ]

    if not language:
        return {"error": "Please select a programming language."}

    if task not in allowed_tasks:
        return {"error": "Invalid coding task."}

    if task != "Generate Code" and not code:
        return {"error": "Please enter your code first."}

    task_instructions = {
        "Generate Code": (
            "Generate clean, working code based on the user's requirements. "
            "Explain how the code works."
        ),
        "Explain Code": (
            "Explain the submitted code step by step. "
            "Describe its purpose and important parts."
        ),
        "Find and Fix Bugs": (
            "Review the submitted code, identify bugs, "
            "and provide a corrected version. Explain the fixes."
        ),
        "Optimize Code": (
            "Review the submitted code and suggest improvements. "
            "Provide an optimized version and explain the changes."
        )
    }

    try:
        response = ollama.chat(
            model="gemma3:4b",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are Offline Helper Coding Assistant. "
                        "You are an educational programming assistant. "
                        "Use clear explanations and properly formatted code. "
                        "Never execute submitted code. "
                        "Focus on safe, legal and educational programming. "
                        f"You MUST use {language} only. "
"Never interpret code as another programming language. "
"Never translate the code unless explicitly requested. "
"Ensure all explanations and code examples match the selected language. "
                        + task_instructions[task]
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"Programming language: {language}\n"
                        f"Task: {task}\n"
                        f"Instructions: {instructions}\n"
                        f"Submitted code:\n{code or 'No code provided.'}"
                    )
                }
            ],
            options={
                "num_predict": 1600,
                "temperature": 0.3,
                "repeat_penalty": 1.15,
                "top_p": 0.8
            }
        )

        reply = response["message"]["content"].strip()

        return {
            "assistant": "Offline Helper Coding Assistant",
            "language": language,
            "task": task,
            "reply": reply
        }

    except Exception as error:
        print("Coding Assistant Error:", error)

        return {
            "error": (
                "Unable to generate a coding response. "
                "Please check that Ollama is running "
                "and the qwen3:4b model is installed."
            )
        }

@app.post("/study-quiz")
def study_quiz(request: QuizRequest):
    print("DEBUG: Study Quiz endpoint reached!")

    topic = request.topic.strip()
    if not topic:
        return {"error": "Please enter a topic."}

    difficulty = request.difficulty.lower().strip()
    allowed_difficulties = [
        "beginner",
        "intermediate",
        "advanced"
    ]

    if difficulty not in allowed_difficulties:
        return {"error": "Invalid difficulty level."}

    question_count = request.question_count

    if question_count not in [5, 10, 15, 20]:
        return {
            "error": "Question count must be 5, 10, 15, or 20."
        }

    difficulty_instruction = {
        "beginner": (
            "Use simple questions about basic concepts. "
            "Assume the student is new to the topic."
        ),
        "intermediate": (
            "Use moderately challenging questions. "
            "Test understanding and practical knowledge."
        ),
        "advanced": (
            "Use challenging questions that test deeper understanding, "
            "technical concepts, and practical applications."
        )
    }[difficulty]

    try:
        response = ollama.chat(
            model="gemma3:4b",
            format="json",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an educational quiz generator. "
                        f"Generate exactly {question_count} complete questions. "
                        "Every question must have exactly 4 options. "
                        "Each question must have exactly one correct answer. "
                        "Use answer values 0, 1, 2, or 3. "
                        "Include a short explanation for every question. "
                        "Keep questions suitable for students. "
                        "For cybersecurity, focus on concepts, defensive "
                        "practices, and responsible learning. "
                        + difficulty_instruction + " "
                        "Return one valid JSON object using this structure: "
                        '{"questions":['
                        '{"question":"Question text",'
                        '"options":["Option A","Option B","Option C","Option D"],'
                        '"answer":0,'
                        '"explanation":"Short explanation"}'
                        ']}'
                        "Return JSON only. No Markdown or extra text. "
                        "Do not leave any question incomplete."
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"Create exactly {question_count} questions "
                        f"about: {topic}. "
                        f"Difficulty: {difficulty}."
                    )
                }
            ],
           options={
    "num_predict": question_count * 300,
    "temperature": 0.5,
    "repeat_penalty": 1.15,
    "repeat_last_n": 128,
    "top_p": 0.8
}
        )

        quiz_data = json.loads(
            response["message"]["content"]
        )

        questions = quiz_data.get("questions", [])

        if not isinstance(questions, list):
            raise ValueError("Questions must be a list.")

        if len(questions) < question_count:
            raise ValueError(
                f"AI generated only {len(questions)} questions."
            )

        questions = questions[:question_count]

        for question in questions:
            if not isinstance(question, dict):
                raise ValueError("Invalid question format.")

            if (
                not isinstance(question.get("question"), str)
                or not question["question"].strip()
                or not isinstance(question.get("options"), list)
                or len(question["options"]) != 4
                or not all(
                    isinstance(option, str) and option.strip()
                    for option in question["options"]
                )
                or type(question.get("answer")) is not int
                or question["answer"] not in range(4)
                or not isinstance(question.get("explanation"), str)
                or not question["explanation"].strip()
            ):
                raise ValueError("Invalid quiz question format.")

        return {
            "topic": topic,
            "difficulty": difficulty,
            "total_questions": len(questions),
            "questions": questions
        }

    except Exception as error:
        import traceback

        print("Study Quiz Error:", repr(error))
        traceback.print_exc()

        return {
            "error": "Unable to generate the quiz. Please try again."
        }

@app.get("/history")
def chat_history():
    saved_history = history.get_chat_history()
    return {
        "assistant": "Offline Helper",
        "history": [
            {
                "id": chat_id,
                "user_message": user_message,
                "assistant_reply": assistant_reply,
                "created_at": created_at
            }
            for chat_id, user_message, assistant_reply, created_at in saved_history
        ]
    }

@app.post("/save-quiz-result")
def save_quiz_result(request: QuizResultRequest):
    topic = request.topic.strip()
    difficulty = request.difficulty.lower().strip()

    if not topic:
        return {"error": "Topic cannot be empty."}

    if difficulty not in ["beginner", "intermediate", "advanced"]:
        return {"error": "Invalid difficulty level."}

    if request.total_questions not in [5, 10, 15, 20]:
        return {"error": "Invalid question count."}

    if not 0 <= request.correct_answers <= request.total_questions:
        return {"error": "Invalid score."}

    try:
        history.save_quiz_result(
            topic,
            difficulty,
            request.total_questions,
            request.correct_answers
        )

        return {"message": "Quiz result saved successfully!"}

    except Exception as error:
        print("Quiz History Error:", error)
        return {"error": "Unable to save quiz result."}
@app.get("/quiz-history")
def get_quiz_history():
    try:
        saved_results = history.get_quiz_history()

        return {
            "history": [
                {
                    "id": item[0],
                    "topic": item[1],
                    "difficulty": item[2],
                    "total_questions": item[3],
                    "correct_answers": item[4],
                    "created_at": item[5],
                    "accuracy": round(
                        (item[4] / item[3]) * 100
                    ) if item[3] else 0
                }
                for item in saved_results
            ]
        }

    except Exception as error:
        print("Quiz History Error:", error)
        return {"error": "Unable to load quiz history."}


@app.delete("/quiz-history/{quiz_id}")
def delete_quiz_history(quiz_id: int):
    try:
        deleted = history.delete_quiz_result(quiz_id)

        if not deleted:
            return {"error": "Quiz record not found."}

        return {"message": "Quiz result deleted successfully!"}

    except Exception as error:
        print("Quiz Delete Error:", error)
        return {"error": "Unable to delete quiz result."}
@app.get("/study-history")
def get_study_history():
    lessons = history.get_study_history()

    return [
        {
            "id": lesson[0],
            "topic": lesson[1],
            "lesson": lesson[2],
            "created_at": lesson[3]
        }
        for lesson in lessons
    ]

@app.delete("/quiz-history")
def clear_all_quiz_history():
    try:
        history.clear_quiz_history()

        return {
            "message": "All quiz history cleared successfully!"
        }

    except Exception as error:
        print("Clear Quiz History Error:", error)
        return {
            "error": "Unable to clear quiz history."
        }

@app.get("/memories")
def memories_list():
    return {
        "memories": [
            {"id": memory_id, "information": information}
            for memory_id, information in memory.get_memories()
        ]
    }

app.mount(
    "/static",
    StaticFiles(
        directory=os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "frontend"
        )
    ),
    name="static"
)