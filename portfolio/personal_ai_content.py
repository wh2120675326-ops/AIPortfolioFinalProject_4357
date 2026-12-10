"""Owner-confirmed setup and the Portfolio integration; no invented outcomes."""
PROJECT = {
    "summary": "A bilingual portfolio assistant that answers questions about Hui's work using an existing personal knowledge base.",
    "description": "Hui Wang's AI Assistant connects a conversation to source material about his projects, skills, and experience. Visitors can ask a quick question anywhere on the portfolio or explore the same conversation in a dedicated live demo.",
    "business_problem": "A portfolio contains several projects with different tools and technical details. Visitors need a quick way to find relevant information, ask follow-up questions, and understand the work at their own level. File Search makes supporting material from a curated personal knowledge base available to the assistant.",
    "tools_used": "OpenAI Responses API\nFile Search\nVector Store\nRetrieval-Augmented Generation (RAG)\nPython\nDjango\nJavaScript\nBootstrap\nApple Web design library",
    "key_features": "A floating chat widget and a full-page live demo share one conversation.\nAnswers use the existing personal knowledge base through File Search.\nEnglish and Chinese conversations with short, direct responses.\nFollow-up questions, suggested questions, and New Chat.\nServer-side API access with input, context, rate, and concurrency limits.",
    "role": "I configured the assistant in OpenAI Platform, tested its model and System Prompt in Playground, and prepared the personal knowledge base. The Portfolio integration connects that configuration to a shared Django backend and two reusable chat interfaces.",
    "challenges": "The integration must keep two entry points synchronized while isolating visitors, bound API usage, and handle network failures without inventing responses. The tested System Prompt asks the assistant to acknowledge missing information, but AI answers can still be mistaken. Temporary conversations and request counters reset after a server restart.",
    "lessons_learned": "This implementation separates retrieval, conversation state, and interface state. RAG gives the model access to relevant source material; the Django backend controls session isolation and request limits. Keeping the knowledge base in the existing Vector Store allows its content to be updated without changing the chat components.",
    "image": "images/projects/personal-ai-assistant.png",
    "image_alt": "The implemented assistant interface with its welcome message, suggested questions, message input, and New Chat control.",
    "links": [], "is_placeholder": False,
}
