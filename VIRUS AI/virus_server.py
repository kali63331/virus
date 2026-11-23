from dotenv import load_dotenv
from openai import OpenAI
from unicodedata import category

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import memory
import history
import knowledge
import ollama
from online_search import search_web, internet_available
import os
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

    # Clean words
    words = {
        word.strip(".,!?;:()[]{}\"'")
        for word in text.split()
    }

    # Roman Punjabi
    punjabi_words = {
        "tusi", "tuhada", "tuhadi", "tuhade",
        "tuhanu", "thonu", "mainu", "sanu",
        "kiven", "kive", "kidda", "kidan",
        "kithhe", "kithe", "dasso", "das",
        "changa", "vadia", "vadiya", "haanji",
        "aa", "assi", "tussi", "karna",
        "reha", "rahi", "rahe", "pyaar",
        "sada", "sadi", "mere"
    }

    # Roman Hindi
    hindi_words = {
        "aap", "aapka", "aapki", "aapko",
        "mujhe", "mujhko", "hum", "hain",
        "hai", "kaise", "kaisa", "kaisi",
        "kya", "kyun", "kyon", "kab",
        "kahan", "mera", "meri", "mere",
        "chahiye", "kripya", "namaste",
        "dhanyavaad", "bataiye", "bataye",
        "batao", "raha", "rahi", "rahe",
        "accha", "achha", "bahut"
    }

    punjabi_score = sum(word in punjabi_words for word in words)
    hindi_score = sum(word in hindi_words for word in words)

    # Common Punjabi phrases
    if any(phrase in text for phrase in [
        "sat sri akal", "ki haal aa",
        "tusi kive ho", "mainu dasso"
    ]):
        punjabi_score += 3

    # Common Hindi phrases
    if any(phrase in text for phrase in [
        "aap kaise hain", "mujhe batao",
        "kya haal hai", "kaise ho"
    ]):
        hindi_score += 3

    if punjabi_score > hindi_score and punjabi_score > 0:
        return "Punjabi (Gurmukhi)"

    if hindi_score > punjabi_score and hindi_score > 0:
        return "Hindi (Devanagari)"

    return "English"


class ChatRequest(BaseModel):
    message: str
    personality: str = "friendly"
    mode: str = "offline"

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


@app.post("/chat")
def chat(request: ChatRequest):
    message = request.message.strip()
    lower_message = message.lower()
    topic = message.rstrip("?.!।")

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

    else:  # Automatic internet detection
        if internet_available():
            print("Internet available: ONLINE mode")

            online_results = search_web(message, 5)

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
                "Use a warm, supportive, friendly tone. "
                "Be encouraging and approachable."
            ),
            "professional": (
                "Use a polite, professional and organized tone. "
                "Be clear and avoid unnecessary casual language."
            ),
            "technical": (
                "Use a technical and precise tone, especially for "
                "programming, IT and cybersecurity topics. "
                "Explain technical terms clearly."
            ),
            "casual": (
    "Talk like a normal person having a friendly conversation. "
    "Use everyday words, natural expressions, and a relaxed style. "
    "Avoid textbook-style explanations and overly formal sentences. "
    "You may use contractions like 'it's', 'you're', and 'that's'. "
    "Keep answers engaging, simple, and natural without sounding robotic."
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
            response = ollama.chat(
            model="gemma3:4b",
            messages=[
                {
                    "role": "system",
                    "content": (
                      "You are Offline Helper, a multilingual assistant supporting "
"Punjabi (Gurmukhi), Hindi (Devanagari), and English. "
                        + personality_instruction
+ f" IMPORTANT: Your response language MUST be {response_language}. "
+ "Reply entirely in this language. Do not switch languages. "
+ " LANGUAGE RULES: "
                        "Identify the language of the user's message. "
                    
"Punjabi language rules: "
"Always reply in natural, fluent Punjabi using Gurmukhi script. "
"Write as an educated native Punjabi speaker would speak in everyday conversation. "
"Use simple, familiar Punjabi words and correct Punjabi grammar. "
"Prefer natural Punjabi sentence structures instead of translating English sentences word for word. "
"Keep standard technical terms such as IP address, Python, DNS, server, and computer in English when appropriate. "
"Explain the meaning of technical terms in simple Punjabi. "
"Do not invent Punjabi words or use awkward translations. "
"Do not mix Hindi, Urdu, or Devanagari into Punjabi answers. "
"Use short, complete, meaningful sentences. "
"If you are unsure about a Punjabi word, use a simpler expression that you know is correct. "
"Example: For an IP address, explain that it is a unique address used to identify a device on a network. "
"Example of natural Punjabi: 'IP address ਇੱਕ ਖਾਸ ਪਤਾ ਹੁੰਦਾ ਹੈ, ਜਿਸ ਨਾਲ ਨੈੱਟਵਰਕ ਵਿੱਚ ਕਿਸੇ ਡਿਵਾਈਸ ਦੀ ਪਛਾਣ ਹੁੰਦੀ ਹੈ।' "
"Check Punjabi spelling and grammar before responding. "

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
"If the user mixes Punjabi and English, reply mainly in Punjabi using Gurmukhi. "
"If the user mixes Hindi and English, reply mainly in Hindi using Devanagari. "
"If the user's language is unclear, use simple English. "
"Always preserve the user's intended meaning. "
                        "Use simple, common words and natural sentence structure. "
                        "Never mix Gurmukhi and Devanagari. "
                        "Keep answers concise, clear, useful, and conversational. "
                        "Most answers should be between 60 and 120 words. "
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
                "num_predict": 300,
                "temperature": 0.3,
                "top_p": 0.8,
                "repeat_penalty": 1.15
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

        if not suggestions:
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

            if any("\u0A00" <= char <= "\u0A7F" for char in message):
                suggestions = [
                    f"{topic} ਬਾਰੇ ਹੋਰ ਮਹੱਤਵਪੂਰਨ ਜਾਣਕਾਰੀ ਦਿਓ।",
                    f"{topic} ਨਾਲ ਜੁੜੀਆਂ ਮੁੱਖ ਘਟਨਾਵਾਂ ਕਿਹੜੀਆਂ ਹਨ?"
                ]

            elif any("\u0900" <= char <= "\u097F" for char in message):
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
        "suggestions": suggestions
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
    StaticFiles(directory="frontend"),
    name="static"
)