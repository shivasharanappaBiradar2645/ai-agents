import os
from langchain_ollama import ChatOllama
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph,MessagesState,START
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import InMemorySaver
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import ApplicationBuilder, MessageHandler,CommandHandler,ContextTypes, filters


@tool
def multiply(a: int, b: int) -> int:
    """Multiply two integers"""
    return a * b

@tool
def get_word_length(word: str) -> int:
    """Return the number of characters in a word"""
    return len(word)

tools = [multiply, get_word_length]
llm = ChatOllama(model="gemmamy", temperature=0).bind_tools(tools)

SYSTEM = SystemMessage(
    "You are a helpful assistant on Telegram. Use tools for any math or counting. "
    "Reply in plain text, no LaTeX. Keep answers short."
)


def call_model(state: MessagesState):
    return {"messages": [llm.invoke([SYSTEM] + state["messages"])]}

builder = StateGraph(MessagesState)
builder.add_node("model", call_model)
builder.add_node("tools", ToolNode(tools))
builder.add_edge(START, "model")
builder.add_conditional_edges("model", tools_condition)
builder.add_edge("tools", "model")

agent = builder.compile(checkpointer=InMemorySaver())


ALLOWED_USER_ID = os.environ.get("ALLOWED_USER_ID")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Hi! Ask me anything. I can do math and count letters.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if ALLOWED_USER_ID and str(update.effective_user.id) != str(ALLOWED_USER_ID):
        return  
    
    chat_id = update.effective_chat.id
    await context.bot.send_chat_action(chat_id, ChatAction.TYPING)

    config = {
        "configurable": {"thread_id": str(chat_id)},
        "recursion_limit": 12,
    }
    try:
        result = await agent.ainvoke(
            {"messages": [("user", update.message.text)]}, config
        )
        reply = result["messages"][-1].content or "(no response)"
    except Exception as e:
        reply = f"Error: {e}"

    await update.message.reply_text(reply[:4000])  

def main():
    app = ApplicationBuilder().token(os.environ["TELEGRAM_TOKEN"]).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Bot running... press Ctrl+C to stop")
    app.run_polling()


if __name__ == "__main__":
    main()