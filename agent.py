
# agent.py
import streamlit as st
import time
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import os
from rag_module import RAGModule


class FeedbackAgent:
    def __init__(self, groq_api_key=None, gemini_api_key=None):
        """Interactive feedback agent + follow-up generator + email notifications."""
        load_dotenv()

        self.rag = RAGModule(groq_api_key=groq_api_key)
        self.rag.gemini_api_key = gemini_api_key

        # Load email config from .env
        self.admin_email = os.getenv("ADMIN_EMAIL")  # your email
        self.smtp_user = os.getenv("SMTP_USER")
        self.smtp_pass = os.getenv("SMTP_PASS")
        self.smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", 587))

        if "feedback_log" not in st.session_state:
            st.session_state.feedback_log = []

    # ----------------------------------------------------
    # 💬 Main Feedback UI
    # ----------------------------------------------------
    def collect_feedback_ui(self, question, answer, idx: int):
        st.markdown("---")
        st.markdown("### 💬 What did you think of this answer?")

        col1, col2, col3 = st.columns(3)
        feedback_type = None

        with col1:
            if st.button("😍 Loved it", key=f"good_{idx}"):
                feedback_type = "positive"
        with col2:
            if st.button("😐 It’s okay", key=f"neutral_{idx}"):
                feedback_type = "neutral"
        with col3:
            if st.button("😞 Not helpful", key=f"bad_{idx}"):
                feedback_type = "negative"

        comment = st.text_area(
            "📝 Additional feedback (optional):",
            key=f"comment_{idx}",
            placeholder="Write what you liked or didn’t like...",
            height=80
        )

        if feedback_type:
            feedback_data = {
                "question": question,
                "answer": answer[:400] + ("..." if len(answer) > 400 else ""),
                "feedback": feedback_type,
                "comment": comment,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            }

            st.session_state.feedback_log.append(feedback_data)
            st.success("✅ Thanks for your feedback!")

            # Send email notification
            self._send_feedback_email(feedback_data)

            # Suggest follow-ups
            st.markdown("### 🤔 Suggested follow-up questions:")
            followups = self.generate_followups(question, answer)
            for i, f in enumerate(followups):
                if st.button(f"💡 {f}", key=f"followup_{idx}_{i}"):
                    st.session_state.question_input = f
                    st.rerun()

    # ----------------------------------------------------
    # 💌 Send Feedback via Email
    # ----------------------------------------------------
    def _send_feedback_email(self, feedback):
        """Send feedback details to admin email via SMTP."""
        if not self.admin_email or not self.smtp_user or not self.smtp_pass:
            st.warning("⚠️ Email credentials not set in .env, skipping email notification.")
            return

        try:
            subject = f"🧠 New Feedback from RAG App ({feedback['feedback']})"
            body = f"""
            <h3>New Feedback Received</h3>
            <p><b>Time:</b> {feedback['timestamp']}</p>
            <p><b>Feedback:</b> {feedback['feedback']}</p>
            <p><b>Question:</b> {feedback['question']}</p>
            <p><b>Answer (excerpt):</b> {feedback['answer']}</p>
            <p><b>Comment:</b> {feedback['comment']}</p>
            """

            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.smtp_user
            msg["To"] = self.admin_email
            msg.attach(MIMEText(body, "html"))

            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_pass)
                server.sendmail(self.smtp_user, self.admin_email, msg.as_string())
            print("✅ Feedback email sent successfully.")
        except Exception as e:
            print(f"❌ Email send failed: {e}")

    # ----------------------------------------------------
    # 💡 Generate HTML-focused Follow-Up Questions
    # ----------------------------------------------------
    def generate_followups(self, question, answer):
        """Uses LLM to generate HTML-related follow-up questions."""
        try:
            prompt = (
                f"You are an expert HTML tutor.\n"
                f"Given this Q&A, suggest 3 short, HTML-related follow-up questions.\n"
                f"Q: {question}\nA: {answer}\n\n"
                f"Examples of good follow-ups:\n"
                f"- Can you show an HTML example of this?\n"
                f"- How does this tag behave in browsers?\n"
                f"- What are best practices in HTML for this?\n"
                f"Return 3 unique questions, one per line."
            )

            text = self.rag.call_groq(prompt)
            lines = [l.strip("-• ") for l in text.split("\n") if l.strip()]
            return lines[:3] or [
                "Can you show an example in HTML?",
                "What are common mistakes using this tag?",
                "How does this relate to HTML5 features?",
            ]
        except Exception as e:
            st.warning(f"⚠️ Could not generate follow-ups: {e}")
            return []
