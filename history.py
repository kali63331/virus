
import sqlite3
from datetime import datetime

DB_NAME = "virus_memory.db"


def create_history_table():
    connection = sqlite3.connect(DB_NAME)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_message TEXT NOT NULL,
            assistant_reply TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()

def create_study_history_table():
    connection = sqlite3.connect(DB_NAME)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS study_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            lesson TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    connection.commit()
    connection.close()


def save_study_lesson(topic, lesson):
    connection = sqlite3.connect(DB_NAME)

    connection.execute(
        """
        INSERT INTO study_history
        (topic, lesson, created_at)
        VALUES (?, ?, ?)
        """,
        (
            topic,
            lesson,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
    )
    connection.commit()
    connection.close()

    return "Study lesson saved successfully!"


def get_study_history():
    connection = sqlite3.connect(DB_NAME)

    cursor = connection.execute(
        """
        SELECT id, topic, lesson, created_at
        FROM study_history
        ORDER BY id DESC
        """
    )

    study_history = cursor.fetchall()
    connection.close()

    return study_history


def save_chat(user_message, assistant_reply):
    connection = sqlite3.connect(DB_NAME)

    connection.execute(
        """
        INSERT INTO chat_history
        (user_message, assistant_reply, created_at)
        VALUES (?, ?, ?)
        """,
        (
            user_message,
            assistant_reply,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
    )

    connection.commit()
    connection.close()

    return "Conversation saved successfully!"


def get_chat_history():
    connection = sqlite3.connect(DB_NAME)

    cursor = connection.execute(
        """
        SELECT id, user_message, assistant_reply, created_at
        FROM chat_history
        ORDER BY id
        """
    )

    history = cursor.fetchall()
    connection.close()

    return history


if __name__ == "__main__":
    create_history_table()
    print("Offline Helper conversation history is ready!")

def create_quiz_history_table():
    connection = sqlite3.connect(DB_NAME)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS quiz_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            total_questions INTEGER NOT NULL,
            correct_answers INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


def save_quiz_result(topic, difficulty, total_questions, correct_answers):
    connection = sqlite3.connect(DB_NAME)

    connection.execute(
        """
        INSERT INTO quiz_history
        (topic, difficulty, total_questions, correct_answers, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            topic,
            difficulty,
            total_questions,
            correct_answers,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
    )

    connection.commit()
    connection.close()

    return "Quiz result saved successfully!"


def get_quiz_history():
    connection = sqlite3.connect(DB_NAME)

    cursor = connection.execute(
        """
        SELECT id, topic, difficulty, total_questions,
               correct_answers, created_at
        FROM quiz_history
        ORDER BY id DESC
        """
    )

    quiz_history = cursor.fetchall()
    connection.close()

    return quiz_history


def delete_quiz_result(quiz_id):
    connection = sqlite3.connect(DB_NAME)

    cursor = connection.execute(
        "DELETE FROM quiz_history WHERE id = ?",
        (quiz_id,)
    )

    connection.commit()
    deleted = cursor.rowcount > 0
    connection.close()

    return deleted


def clear_quiz_history():
    connection = sqlite3.connect(DB_NAME)

    connection.execute("DELETE FROM quiz_history")

    connection.commit()
    connection.close()

    return True
def delete_quiz_result(quiz_id):
    connection = sqlite3.connect(DB_NAME)

    cursor = connection.execute(
        "DELETE FROM quiz_history WHERE id = ?",
        (quiz_id,)
    )
def clear_quiz_history():
    connection = sqlite3.connect(DB_NAME)

    connection.execute("DELETE FROM quiz_history")

    connection.commit()
    connection.close()

    return True
    connection.commit()
    deleted = cursor.rowcount > 0
    connection.close()

    return deleted
    quiz_history = cursor.fetchall()
    connection.close()

    return quiz_history

def create_development_table():
    connection = sqlite3.connect(DB_NAME)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS development_features (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            feature_name TEXT NOT NULL UNIQUE,
            completed INTEGER NOT NULL DEFAULT 0
        )
    """)

    connection.commit()
    connection.close()

def add_development_feature(feature_name):
    connection = sqlite3.connect(DB_NAME)

    connection.execute(
        """
        INSERT OR IGNORE INTO development_features (feature_name)
        VALUES (?)
        """,
        (feature_name,)
    )

    connection.commit()
    connection.close()


def get_development_features():
    connection = sqlite3.connect(DB_NAME)

    cursor = connection.execute(
        """
        SELECT id, feature_name, completed
        FROM development_features
        ORDER BY id
        """
    )

    features = cursor.fetchall()
    connection.close()

    return features

def update_development_feature(feature_id, completed):
    connection = sqlite3.connect(DB_NAME)

    cursor = connection.execute(
        """
        UPDATE development_features
        SET completed = ?
        WHERE id = ?
        """,
        (1 if completed else 0, feature_id)
    )
def rename_development_feature(feature_id, new_name):
    connection = sqlite3.connect(DB_NAME)

    cursor = connection.execute(
        """
        UPDATE development_features
        SET feature_name = ?
        WHERE id = ?
        """,
        (new_name, feature_id)
    )

    connection.commit()
    updated = cursor.rowcount > 0
    connection.close()

    return updated
    connection.commit()
    updated = cursor.rowcount > 0
    connection.close()

    return updated

def initialize_development_features():
    features = [
        "Development List Tracker",
        "Search Chat History",
        "Personal Memory Management",
        "AI Robot Improvements",
        "App Launching with Permission",
        "Calling and Messaging with Permission",
        "Improved Mobile/PWA Experience",
        "Private Phone-to-PC Connection",
        "Optional Online Information Search"
    ]

    for feature in features:
        add_development_feature(feature)
